# Architettura multi-pipeline e Decoupled Evidence Store

## Decisione

La pipeline è una ricetta di query. Non è proprietaria dei documenti, dei chunk o degli embedding. Ogni ricetta dichiara gli artifact richiesti; il motore li costruisce una volta e li condivide tra tutte le pipeline compatibili.

```text
Corpus -> ingestion canonica -> Evidence Store -> artifact derivati -> pipeline query-time
```

Questa separazione rende concreto il concetto di **Decoupled Evidence Store** e permette confronti controllati.

## Livelli

### 1. Corpus e ingestion

`rag_engine/ingestion.py`:

- scandisce ricorsivamente i formati supportati;
- usa SHA-256 invece del solo `mtime`;
- riprova i documenti falliti;
- per i PDF usa Docling come parser canonico condiviso: layout, reading order, OCR, tabelle, figure e formule. La conversione avviene a finestre di `DOCLING_PAGE_WINDOW` pagine (default 8): Docling tiene in RAM le immagini di pagina della conversione corrente (circa 250 MB per pagina a `images_scale=2`), e un PDF di centinaia di pagine convertito in un colpo solo esaurisce la memoria del container. Titoli, sezione corrente e contatori proseguono tra finestre;
- la rotazione OCR stimata da Tesseract (OSD) viene applicata a un ritaglio solo con confidenza ≥ `OCR_OSD_MIN_CONFIDENCE` (default 5): Docling 2.125 la applica sempre e su ritagli piccoli di pagine dritte produce testo capovolto;
- misura la qualità del testo per pagina (tabelle comprese) e applica OCR completo adattivo quando il text layer è assente o corrotto;
- tratta come tabelle anche gli indici che Docling etichetta `document_index`; scarta come decorative le figure identiche ripetute su almeno tre pagine (loghi di intestazione) e le didascalie già incluse in tabelle e figure;
- produce chunk condivisi con path relativo, pagina, sezione, modalità e bounding box. Profilo `structure-v5`: paragrafi consecutivi della stessa pagina e sezione vengono fusi fino a `CHUNK_SIZE` caratteri (default 1000, titolo incluso); il titolo della sezione è anteposto a ogni chunk invece di diventare un chunk autonomo; solo le unità più lunghe del budget vengono spezzate con sovrapposizione `CHUNK_OVERLAP`; le tabelle si spezzano per righe ripetendo titolo e intestazione;
- registra ogni preparazione che elabora qualcosa in `projects/<id>/ingestion_logs/<run_id>.jsonl` (eventi per documento e per finestra Docling: tempi per fase, pagine OCR, tabelle, figure, chunk, elementi scartati, chunk sospetti, RSS campionato) più un `summary.json`. `test/eval/ingest_corpus.py` lancia la preparazione con controlli preliminari e ne ricava `report.md` e `per_document.csv`;
- serializza tabelle in Markdown/CSV/HTML/JSON e salva crop di tabelle, figure e pagine;
- separa gli artifact visuali dall'indicizzazione testuale: le prime sei pipeline non pagano il costo di CLIP/VLM.

La versione del corpus dipende da hash dei file, profilo di ingestion, parser effettivo e stato di ogni documento. Quindi il passaggio da un fallback PDFium a Docling invalida automaticamente gli indici derivati. Lo stesso snapshot viene usato da tutte le pipeline di un run.

### 2. Catalogo

`catalog.sqlite` contiene:

| Tabella | Contenuto |
|---|---|
| `metadata` | root, versione corpus e schema |
| `documents` | path relativo, hash, parser, status ed errore |
| `chunks` | testo e provenance comune |
| `chunks_fts` | indice lessicale FTS5 |
| `visual_elements` | mapping di pagine e regioni (tabelle/figure) → crop e coordinate |
| `artifacts` | fingerprint, stato e configurazione degli indici |
| `query_runs` | route e metriche per addestramento/analisi |

### 3. Artifact

| Artifact | Invalidation key | Utilizzatori |
|---|---|---|
| `text` | corpus + ingestion profile | tutti |
| `sparse` | corpus + tokenizer FTS5 | BM25/Hybrid/Agentic/Adaptive |
| `dense` | corpus + embedding model/revision | Dense/Hybrid/Agentic/Adaptive |
| `visual_pages` | corpus + parser/render profile | Selective Multimodal |
| `visual` | elementi visuali + visual model/revision | Selective Multimodal |

Gli embedding densi riutilizzano le righe con `chunk_id` invariato e calcolano soltanto quelle mancanti. L'array finale è scritto atomicamente e aperto con `mmap_mode="r"`.

### 4. Pipeline

Le definizioni sono in `rag_engine/registry.py`. Una pipeline con reranker, planner o router non crea un nuovo indice perché tali componenti lavorano a query-time.

```text
Dense                = text + dense
Hybrid               = text + dense + sparse
Reranked             = Hybrid + cross-encoder
Agentic              = Reranked + planner + corrective loop
Adaptive             = router(Dense, Hybrid, Reranked, Agentic)
Selective Multimodal = Adaptive text path + visual + adaptive-k + VLM opzionale
```

## Selective Multimodal Adaptive-k

La pipeline moderna esegue:

1. retrieval testuale hybrid + reranker;
2. stima `heuristic_v1` della sufficienza;
3. escalation se la query contiene segnali visuali o l'evidenza testuale è debole;
4. retrieval CLIP su pagine intere e crop di tabelle/figure;
5. filtro source-aware se la domanda nomina un file, uno screenshot o una schermata;
6. selezione training-free di `k` tramite score gap;
7. interpretazione cloud con OpenAI Responses API (`VISION_MODEL`), se la chiave è disponibile;
8. generazione con citazioni pagina/chunk.

Il backend visuale corrente è dichiarato `clip-single-vector`. Non è late interaction. Questo permette un baseline eseguibile ora e lascia un punto di estensione esplicito per ColPali/Qdrant multi-vector.

OCR, parsing, crop e retrieval CLIP restano locali. Solo gli elementi top-k scelti dall'adaptive-k vengono inviati al VLM cloud; provider, modello e livello di dettaglio sono registrati nella route e nel manifest del benchmark attraverso lo snapshot del motore. Il default è OpenAI `gpt-5.6-luna` con dettaglio `high`; `gpt-5.6-terra` è la variante di qualità. La credenziale è per-request e non viene salvata nello store RAG.

## API

```text
GET  /pipelines?project_id=<id>
POST /prepare
GET  /projects/<id>/artifacts
GET  /projects/<id>/chunks
GET  /projects/<id>/documents
GET  /projects/<id>/documents/<document_id>/structure
GET  /projects/<id>/visual-elements/<visual_id>/image
POST /query
POST /query/stream
```

Payload minimo:

```json
{
  "project_id": 1,
  "pipeline_id": "adaptive_selective",
  "question": "Confronta i due documenti",
  "model": "qwen2.5:7b",
  "top_k": 4
}
```

Lo stream NDJSON distingue `meta`, `delta`, `done` ed `error`. `meta` contiene route, warning e citazioni strutturate prima della generazione.

Le metriche separano `rag_latency_sec` (intero percorso retrieval/router), retrieval base esclusivo, routing, reranking, visual e generazione. `ram_usage_mb` è uno snapshot RSS; `rag_engine_cpu_percent` deriva dal CPU time del processo del motore durante la richiesta e non include un server Ollama esterno.

L'endpoint `chunks` esporta gli identificatori stabili, la provenienza e, opzionalmente, il testo. Serve per annotare `gold_chunk_ids` nel dataset senza accedere direttamente a SQLite.

## Correttezza sperimentale

Il confronto testuale deve mantenere costanti:

- corpus version;
- chunk IDs;
- embedding model;
- generator model;
- prompt di risposta;
- context budget;
- hardware e warm/cold policy.

Il confronto multimodale è un secondo esperimento: il costo extra di rendering e visual embedding è parte del metodo e deve essere riportato separatamente dalla latenza online.

## Stato della ricerca implementata

| Componente | Stato | Claim consentito |
|---|---|---|
| Router | `rules_v1` | baseline deterministica, non learned router |
| Sufficienza | `heuristic_v1` | score operativo, non probabilità calibrata |
| Adaptive-k | score-gap locale | metodo ispirato, non riproduzione ViSAR |
| Visual retrieval | CLIP single-vector | multimodal page retrieval baseline |
| Citazioni | validazione sintattica + provenance | non prova automatica di entailment |
| Memory mapping | implementato per array NumPy | non equivale a un indice ANN scalabile |

Queste etichette devono rimanere nei risultati finché dataset e calibrazione non permettono claim più forti.
