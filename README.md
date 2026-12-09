# RAG Studio — Selective Adaptive RAG

> **Versione:** 5.0 · motore multi-pipeline con indici condivisi

RAG Studio è un laboratorio locale per confrontare strategie di Retrieval-Augmented Generation sullo stesso corpus e sugli stessi chunk. Le pipeline non possiedono copie separate dei documenti: dichiarano gli artifact di cui hanno bisogno e riutilizzano uno store centrale versionato.

Il solo provider attivo è `rag_providers/pipeline_rag`. Le vecchie implementazioni `agent_rag` e `naive_rag` sono archiviate in `rag_providers/old-provider` e non vengono avviate da Docker.

Documenti principali:

- [Architettura delle pipeline](PIPELINE_ARCHITECTURE.md)
- [Piano di lavoro della tesi](TESI/piano-lavoro.md)
- [Registro delle evidenze](TESI/tesi-evidenze-v3.md)
- Materiale superato (report di settembre, proposta capitoli 3–5, benchmark di gennaio): cartella [`_old/`](_old)
- [Documentazione v4 e storico](DOCUMENTAZIONE.md)

## Pipeline disponibili

| ID | Pipeline | Artifact persistenti |
|---|---|---|
| `bm25_only` | BM25 Only | chunk comuni + SQLite FTS5 |
| `dense_naive` | Dense Naive | chunk comuni + E5 |
| `hybrid_rrf` | Hybrid RRF | E5 + FTS5 |
| `hybrid_reranked` | Hybrid + Reranker | stessi indici; cross-encoder query-time |
| `agentic_iterative` | Agentic Iterative | stessi indici; planner e correzione query-time |
| `adaptive_selective` | Adaptive Selective | router query/evidence-aware sugli indici testuali |
| `escalation_cascade` | Escalation Cascade | indici testuali; livello visuale opzionale se l'indice CLIP esiste |
| `selective_multimodal` | Selective Multimodal Adaptive-k | indici testuali + indice CLIP di pagine, tabelle e figure |

Tutte e otto le pipeline consumano la stessa ingestion PDF strutturata di Docling: ordine di lettura, titoli, testo, OCR, tabelle ricostruite, didascalie e coordinate normalizzate. Un quality gate per pagina riconosce text layer mancanti o corrotti e li sostituisce con OCR completo `ita+eng` soltanto quando produce testo sensibilmente migliore; la decisione resta auditabile in `ocr_quality.json`. I paragrafi della stessa sezione e pagina vengono fusi in chunk di circa 1000 caratteri con il titolo della sezione in testa (profilo `structure-v5`, dettagli in [PIPELINE_ARCHITECTURE.md](PIPELINE_ARCHITECTURE.md)). Le tabelle diventano chunk Markdown interrogabili anche da BM25 e Dense, spezzati per righe con l'intestazione ripetuta; pagine e crop di tabelle/figure sono inoltre artifact visuali. Solo `selective_multimodal` costruisce l'indice CLIP; `selective_multimodal` ed `escalation_cascade` (come ultimo livello) lo interrogano e passa gli elementi recuperati al modello vision cloud OpenAI. Retrieval CLIP, OCR e preselezione restano locali; vengono trasmesse soltanto le immagini top-k selezionate.

`escalation_cascade` esegue i livelli testuali in ordine di costo (`CASCADE_LEVELS`, default `hybrid_rrf,hybrid_reranked,agentic_iterative`) e si ferma al primo la cui evidenza supera la regola di arresto. La regola di default è la confidence di sufficienza `heuristic_v2`, condivisa con adaptive, agentic e multimodale: stessa forma e stessi pesi della v1, ma normalizzazione della similarità densa e soglie (una per l'evidenza senza reranker, una per quella riordinata) tarate sul solo validation con `test/eval/sufficiency_signals.py` e `test/eval/calibrate_sufficiency.py` (variabili `SUFFICIENCY_*`; `CASCADE_THRESHOLDS` vuoto = soglie tarate). Con la scala v1 la confidence saturava con E5 e l'evidenza risultava sufficiente nel 100% dei casi; `CASCADE_GATE_MODEL` permette di caricare una regressione logistica calibrata (JSON). Il livello visuale cloud è l'ultimo e dipende da `CASCADE_VISUAL` (`off`, `intent`, `intent_or_failure`). Ogni livello salva feature (comprese la copertura lessicale dei termini della domanda, `query_coverage` e `best_chunk_coverage`), punteggio e decisione nel trace, per la calibrazione offline. Con `CASCADE_REFUSAL_ESCALATION=1` (default) la cascata sale di livello anche quando la risposta generata con l'evidenza del livello è un rifiuto pieno, cioè inizia con la frase di rifiuto del prompt ("Non posso rispondere"); una risposta parziale che usa la frase solo per la parte mancante non fa salire: riprende dal livello successivo e rigenera; in streaming l'interfaccia riceve un evento `reset` e sostituisce la risposta. `CASCADE_REFUSAL_MAX_STEPS` (default 1, 0 = illimitato) limita le salite per rifiuto: con 1 si sale per rifiuto solo dal livello 1 al 2, oltre decide il gate. Il controllo locale della risposta su numeri e citazioni (`answer_check`) è usato solo nella simulazione (`--answer-check`). Effetto non ancora validato (vedi `TESI/cascata-livelli.md`). La pipeline multimodale va alla visione per parola visiva nella domanda, evidenza testuale insufficiente o figura presente su una pagina dell'evidenza testuale; al VLM manda i ritagli di quelle figure e, solo se la domanda ha un intento visivo esplicito, anche le pagine preselezionate da una baseline locale **CLIP single-vector** con adaptive-k euristico (al massimo `MAX_VISUAL_PAGES` immagini). Se il VLM chiude con `ESITO: INSUFFICIENTE`, le immagini vengono scartate e la risposta usa solo l'evidenza testuale. Non è una riproduzione di ColPali o ViSAR.

## Storage

Per ogni progetto il motore crea, fuori dalla cartella dei documenti:

```text
DATA_DIR/projects/<project_id>/
├── catalog.sqlite
├── documents/<document+hash>/
│   ├── canonical.json
│   ├── document.md
│   ├── visual_manifest.json
│   ├── pages/
│   ├── tables/        # Markdown, CSV, HTML, JSON e crop
│   └── figures/       # crop e testo OCR associato
└── indexes/
    ├── dense/<model+hash>/
    └── visual/<model+hash>/
```

SQLite conserva documenti, hash, chunk, provenance (pagina, sezione, modalità e bounding box), FTS5, elementi visuali, artifact e decisioni del router. Gli array NumPy vengono caricati con memory mapping. Una modifica al prompt o al reranker non causa una reindicizzazione; una modifica a parser, chunking, embedding o rappresentazione visuale sì. Per un benchmark testuale riproducibile si può impostare `PDF_PARSER=pdfium`; il default applicativo è `docling` e il fallback PDFium/OCR viene marcato nel catalogo e riprovato alla preparazione successiva.

## Avvio con Docker

```bash
cp .env.example .env
mkdir -p data/documents/mio-progetto
ollama pull qwen3:8b
docker compose up --build
```

Se era già in esecuzione la vecchia configurazione con i container separati `rag-agent` e `rag-naive`, usare una volta:

```bash
docker compose up -d --build --remove-orphans
```

Il comando sostituisce i container dello stack ma non elimina i volumi persistenti.

- UI: [http://localhost:8081](http://localhost:8081)
- Backend: [http://localhost:8765](http://localhost:8765)
- RAG engine per benchmark locali: `http://127.0.0.1:8906`
- Nell'app Docker il progetto usa internamente `/documents/mio-progetto`, ma il file explorer mostra il percorso reale configurato con `DOCUMENTS_DIR`.
- Su macOS è consigliato Ollama nativo, configurato come in `.env.example`.
- Il selettore mostra soltanto modelli generativi realmente disponibili: il backend valida ogni tag con Ollama `/api/show`, esclude i modelli embedding-only e i riferimenti cloud ritirati, e separa modelli locali e Ollama Cloud.

La vision è esclusivamente cloud tramite OpenAI Responses API: `gpt-6-luna` è il default orientato al costo, mentre `gpt-5.6-terra` può essere impostato con `VISION_MODEL` per l'esperimento qualità/costo. La chiave si inserisce nelle impostazioni dell'app e viene inoltrata per richiesta senza essere persistita dal backend. Senza chiave, la pipeline dichiara la modalità degradata e continua con retrieval visuale locale più OCR/testo pagina. Cambiare il VLM non richiede reindicizzazione.

## Sviluppo locale ed Electron

```bash
python3 -m venv rag_providers/pipeline_rag/.venv
rag_providers/pipeline_rag/.venv/bin/pip install -r rag_providers/pipeline_rag/requirements.txt

python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt

npm install
npm run dev
```

Electron avvia sia il motore RAG sia il backend. Per impostazione predefinita salva lo stato nella directory `userData` dell'app; `RAG_STUDIO_DATA_DIR` consente di scegliere una root differente.

## Maxi confronto

1. Copiare e compilare il dataset:

```bash
cp test/dataset_pipelines_template.csv test/dataset_pipelines.csv
```

2. Preparare una volta tutti gli artifact ed eseguire il confronto paired:

```bash
python test/benchmark_pipelines.py \
  --dataset test/dataset_pipelines.csv \
  --project-id 1 \
  --folder /percorso/assoluto/documenti \
  --prepare-all \
  --model qwen3:8b \
  --repetitions 5
```

Per includere la vision cloud nel subset multimodale, esportare `OPENAI_API_KEY` prima del benchmark. Il runner invia la chiave per richiesta ma registra nel manifest soltanto la presenza della credenziale, mai il valore.

Ogni run salva risposta completa, evidenza esatta, route, citazioni e tempi component-level in una directory immutabile sotto `test/results/`. Il `manifest.json` fissa hash del dataset, versione del corpus, modelli, revisioni, profilo di ingestion, versione del prompt, configurazione e stato degli artifact. Se il dataset include `gold_chunk_ids`, il runner calcola anche Recall@k e nDCG sui chunk stabili; con `ground_truth` calcola un token-F1 deterministico e con `answerable=false` misura il corretto rifiuto. Queste misure non vengono chiamate RAGAS e non sostituiscono una valutazione umana o un judge esplicitamente dichiarato.

Per annotare i chunk gold dopo la preparazione:

```bash
curl 'http://127.0.0.1:8906/projects/1/chunks?limit=1000'
```

Per ispezionare la rappresentazione prodotta per un PDF:

```bash
curl 'http://127.0.0.1:8906/projects/1/documents'
curl 'http://127.0.0.1:8906/projects/1/documents/<document_id>/structure'
curl 'http://127.0.0.1:8906/projects/1/visual-elements/<visual_id>/image' -o elemento.jpg
```

## Verifica rapida

```bash
python3 -m py_compile backend/main.py rag_providers/pipeline_rag/main.py rag_providers/pipeline_rag/rag_engine/*.py
rag_providers/pipeline_rag/.venv/bin/python test/test_pipeline_core.py -v
npm run build
docker compose config --quiet
```

## Limiti dichiarati

- `adaptive_selective` usa attualmente un router deterministico `rules_v1`; il catalogo registra le decisioni necessarie per addestrare una versione supervisionata dopo la creazione del dataset.
- La confidence dell'evidenza è `heuristic_v2`: soglie tarate su 49 domande di validation (etichetta: l'evidenza contiene un chunk gold), non una probabilità calibrata; AUROC 0,63–0,74 a seconda del recupero.
- L'indice visuale è CLIP single-vector; un retriever late-interaction può essere aggiunto come nuovo artifact senza cambiare le pipeline testuali.
- Le metriche automatiche non sostituiscono gold retrieval e valutazione umana.
