# RAG Studio — Documentazione Tecnica e Scientifica

> **Nota di versione:** questo documento descrive prevalentemente l'architettura v4 a provider separati. La v5 usa un motore multi-pipeline, ingestion condivisa e artifact versionati. Per l'architettura corrente vedere [PIPELINE_ARCHITECTURE.md](PIPELINE_ARCHITECTURE.md). Le sezioni v4 restano come storico e non devono essere usate per descrivere gli esperimenti nuovi.

> **Versione:** 4.0 "Thesis Edition" · **Data:** Luglio 2026
> Sistema di Retrieval-Augmented Generation agentico, ibrido e multimodale, 100% locale.

---

## Indice

1. [Abstract](#1-abstract)
2. [Introduzione e motivazione](#2-introduzione-e-motivazione)
3. [Architettura del sistema](#3-architettura-del-sistema)
4. [Pipeline di ingestion e indicizzazione](#4-pipeline-di-ingestion-e-indicizzazione)
5. [Retrieval ibrido: Dense + BM25 + Reranking](#5-retrieval-ibrido-dense--bm25--reranking)
6. [L'agente: planning, query decomposition, self-check](#6-lagente-planning-query-decomposition-self-check)
7. [Generazione e streaming](#7-generazione-e-streaming)
8. [Il confronto sperimentale: Naive vs Agent](#8-il-confronto-sperimentale-naive-vs-agent)
9. [Valutazione: metriche di sistema e metriche RAGAS-style](#9-valutazione-metriche-di-sistema-e-metriche-ragas-style)
10. [Sicurezza](#10-sicurezza)
11. [Deployment con Docker](#11-deployment-con-docker)
12. [Registro delle modifiche v4.0 (cosa è stato sistemato e perché)](#12-registro-delle-modifiche-v40)
13. [Limiti noti e sviluppi futuri](#13-limiti-noti-e-sviluppi-futuri)
14. [Guida rapida](#14-guida-rapida)

---

## 1. Abstract

**RAG Studio** è un sistema di Retrieval-Augmented Generation progettato per rispondere a domande su corpus documentali privati (PDF, DOCX, immagini, testo) eseguendo **ogni componente in locale**: parsing, embedding, retrieval, reranking e generazione. Il contributo principale è duplice:

1. **Un'architettura RAG agentica** che supera il paradigma "embed → top-k → generate": un LLM planner analizza la domanda, sceglie la pipeline (documenti locali, web, immagini), scompone le domande composite in sotto-query, e verifica a posteriori la sufficienza del contesto recuperato, iterando se necessario.
2. **Un framework di confronto sperimentale** tra una baseline naive e la pipeline agentica, a parità di dati e di ingestion, con telemetria completa (latenza per fase, RAM, CPU, token) e valutazione qualitativa automatica di tipo RAGAS (faithfulness, answer relevancy, context precision) tramite LLM-as-judge locale.

Il sistema è distribuito come stack Docker multi-container (frontend, orchestratore, due provider RAG) e come app desktop Electron per l'uso quotidiano.

**Perché è utile:** chiunque abbia documenti sensibili (studi legali, ambulatori, PMI, ricercatori) può interrogarli in linguaggio naturale senza che un solo byte lasci la macchina. E chiunque studi i sistemi RAG trova qui un banco di prova riproducibile per misurare *quanto* le tecniche agentiche migliorano davvero la qualità — e *quanto* costano in latenza e risorse.

---

## 2. Introduzione e motivazione

### 2.1 Il problema

I Large Language Model hanno una conoscenza congelata al momento del training e nessun accesso ai dati privati dell'utente. Il paradigma RAG (Lewis et al., 2020) risolve il problema recuperando passaggi rilevanti da una base documentale e inserendoli nel prompt. Ma il RAG "classico" (naive) ha limiti strutturali ben documentati in letteratura:

| Limite del RAG naive | Conseguenza |
|---|---|
| Top-k fisso | Spreco di contesto su domande semplici, contesto insufficiente su domande ampie |
| Sola similarità vettoriale | Perde match lessicali esatti (codici, sigle, nomi propri) |
| Nessuna comprensione dell'intento | Tratta "riassumi tutto" e "chi è X?" allo stesso modo |
| Una sola query di ricerca | Le domande composite ("confronta A e B") recuperano male entrambe le metà |
| Nessuna verifica | Se il retrieval fallisce, il modello allucina o risponde "non lo so" senza riprovare |

### 2.2 La proposta

RAG Studio affronta ciascun limite con un componente dedicato, mantenendo il vincolo di esecuzione **interamente locale** (privacy by design):

- **Retrieval ibrido** (dense + BM25 + Reciprocal Rank Fusion) per unire ricerca semantica e lessicale;
- **Reranking** con cross-encoder per la precisione sui primi risultati;
- **Planner agentico** per intento, top-k adattivo e query decomposition;
- **Self-check loop** per la verifica di sufficienza del contesto;
- **Multimodalità** (OCR + Vision-Language Model) per rendere ricercabili immagini e figure nei PDF;
- **Web search opzionale** per domande su fatti recenti, con contesto ibrido web+locale.

La baseline naive resta nel sistema **come strumento di misura**: stessa ingestion, stesso embedder, stesso LLM — cambia solo la pipeline di retrieval/reasoning. Ogni differenza misurata è quindi attribuibile alla pipeline, non ai dati.

---

## 3. Architettura del sistema

### 3.1 Vista d'insieme

```mermaid
flowchart LR
    subgraph Client
        FE[Frontend React<br/>Electron o Browser<br/>:5173 / :8080]
    end
    subgraph Orchestrazione
        BE[Backend FastAPI<br/>orchestratore<br/>:8765]
    end
    subgraph Provider RAG
        AG[Agent RAG<br/>:8906]
        NV[Naive RAG<br/>:8907]
    end
    subgraph Inferenza
        OL[Ollama<br/>:11434]
    end
    FE -->|REST + NDJSON stream| BE
    BE -->|/index /query /query'/'stream| AG
    BE -->|/index /query| NV
    AG -->|generate / vision / json| OL
    NV -->|generate| OL
    AG -->|DDGS| WEB[(Web)]
```

### 3.2 Componenti

| Componente | Tecnologia | Porta | Responsabilità |
|---|---|---|---|
| **Frontend** | React 18, Vite, TailwindCSS, Zustand | 5173 (dev) / 8080 (docker) | UI: progetti, file explorer, chat streaming, metriche, temi |
| **Backend orchestratore** | FastAPI | 8765 | CRUD progetti/chat, file explorer sicuro, bridge verso i provider, lista modelli Ollama |
| **Agent RAG** | FastAPI + sentence-transformers + Docling | 8906 | Pipeline agentica completa (ingestion, hybrid retrieval, rerank, planner, streaming) |
| **Naive RAG** | FastAPI + sentence-transformers + Docling | 8907 | Baseline sperimentale: cosine + top-k fisso |
| **Ollama** | Ollama runtime | 11434 | Inferenza LLM e VLM (generazione, planner JSON, captioning) |

**Scelta architetturale — microservizi per provider.** Ogni provider RAG è un processo/container indipendente con lo stesso contratto HTTP (`/index`, `/query`, `/status`). Questo permette di: (a) confrontare pipeline in condizioni identiche puntando il medesimo orchestratore su porte diverse; (b) aggiungere un nuovo approccio (es. GraphRAG) senza toccare il resto; (c) misurare RAM/CPU per-processo senza contaminazione tra pipeline — essenziale per il capitolo sperimentale.

### 3.3 Contratto API dei provider

```
POST /index         {project_id, folder_path}          -> benchmark ingestion/indexing
POST /query         {project_id, question, model,      -> {answer, pipeline, sources,
                     history[]}                            contexts[], benchmark{...}}
POST /query/stream  (solo agent)                       -> NDJSON: meta / delta / done
GET  /status                                           -> feature flags + telemetria
```

Il campo `contexts` (testo dei chunk usati) è stato aggiunto in v4.0 espressamente per la valutazione automatica (§9): senza i contesti effettivi non è possibile calcolare faithfulness e context precision.

---

## 4. Pipeline di ingestion e indicizzazione

### 4.1 Instradamento per formato

| Formato | Parser | Note |
|---|---|---|
| `.pdf` | **Docling** (IBM) con `do_ocr`, `do_table_structure`, `generate_picture_images` | Layout-aware: titoli, colonne, tabelle → Markdown strutturato. Le immagini estratte passano al captioning (§4.3) |
| `.png .jpg .jpeg .bmp .dng` | **Tesseract OCR** (ita+eng) + **VLM/BLIP** | Doppio livello: testo leggibile + descrizione semantica della scena |
| `.docx` | python-docx | Paragrafi **e tabelle** (riga per riga, celle separate da `\|`) |
| `.txt .md .json .py .js` | lettura diretta UTF-8 | |

### 4.2 Chunking structure-aware (novità v4.0)

Il chunking a dimensione fissa distrugge la struttura del documento: un chunk può iniziare a metà di una sezione e finire nella successiva. Poiché Docling produce **Markdown con header**, la v4.0 sfrutta questa struttura:

1. `MarkdownHeaderTextSplitter` divide il testo lungo gli header `#`, `##`, `###`, conservando per ogni sezione il breadcrumb (es. `Bilancio 2024 > Ricavi`);
2. dentro ogni sezione, `RecursiveCharacterTextSplitter` (chunk 1000 caratteri, overlap 200) rifinisce la dimensione;
3. il breadcrumb viene salvato in `meta.section` e mostrato nelle citazioni (`Fonte: bilancio.pdf | Sezione: Ricavi`).

Risultato: chunk semanticamente coerenti e citazioni più precise, a costo zero (la struttura c'era già, prima veniva buttata).

### 4.3 Captioning immagini: catena VLM → BLIP

Le immagini (file immagine e figure interne ai PDF) vengono descritte testualmente per renderle ricercabili. La v4.0 introduce una catena di fallback:

1. **VLM via Ollama** (se `VISION_MODEL` è configurato, es. `qwen2.5vl:7b`): descrizione dettagliata in italiano, comprensione di grafici e valori. Qualità nettamente superiore;
2. **BLIP** (Salesforce, locale): fallback se il VLM non è disponibile; caption brevi e generiche ma sempre funzionanti offline;
3. **Solo OCR/filename** se nessun modello vision è disponibile.

Il testo indicizzato per un'immagine è la fusione: `filename + descrizione visiva + testo OCR`.

### 4.4 Indicizzazione incrementale e persistenza

Ogni progetto ha uno store nascosto nella propria cartella (`.agent_rag_store/`, `.naive_rag_store/`):

| File | Contenuto |
|---|---|
| `store_meta.json` | **(v4.0)** modello di embedding e versione dello store — se l'embedder cambia, lo store viene invalidato e ricostruito (i vettori di modelli diversi non sono confrontabili) |
| `manifest.json` | mappa `filename → mtime` per il diff incrementale |
| `chunks.json` | testo dei chunk + metadati (source, type, chunk_id, section, caption) |
| `embeddings.npy` | matrice `(n_chunks, 384)` float32, **vettori L2-normalizzati** |

L'algoritmo incrementale confronta manifest e filesystem: file nuovi → parse+embed; file modificati (mtime) → delete+reparse; file rimossi → delete. Solo il delta viene processato: su un corpus già indicizzato l'aggiunta di un file costa il parsing di quel solo file.

**Lazy-load (fix v4.0).** In v3 l'indice viveva solo in un dizionario in RAM: un riavvio del provider rendeva ogni `/query` un errore 400 finché non si ri-indicizzava (i CSV dei benchmark di gennaio sono pieni di questi 400). In v4.0 un registry persistente (`projects_registry.json`, in `DATA_DIR`) mappa `project_id → cartella`; alla prima query dopo un riavvio lo store viene ricaricato da disco in modo trasparente.

### 4.5 Embedding multilingue (fix critico v4.0)

La v3 usava `BAAI/bge-small-en-v1.5`, un modello **solo inglese**, su documenti e domande in **italiano**: il retrieval lavorava fuori dominio. La v4.0 adotta di default **`intfloat/multilingual-e5-small`** (384 dim, ~100 lingue), configurabile via `EMBED_MODEL`.

Dettagli implementativi rilevanti:

- I modelli E5 richiedono prefissi asimmetrici: `query: ...` per le domande, `passage: ...` per i chunk. Il codice li applica automaticamente quando il nome del modello contiene "e5".
- Tutti gli embedding sono calcolati con `normalize_embeddings=True`. Con vettori a norma unitaria il prodotto scalare **coincide** con la cosine similarity — in v3 il dot product avveniva su vettori non normalizzati, quindi la soglia di rilevanza `0.22` non aveva significato geometrico coerente (privilegiava sistematicamente i chunk lunghi).

---

## 5. Retrieval ibrido: Dense + BM25 + Reranking

### 5.1 I due ranking di primo livello

**Dense retrieval.** Similarità coseno tra l'embedding della query e la matrice dei chunk: cattura la semantica ("compenso" ≈ "retribuzione") ma è debole sui match esatti.

**BM25 (Okapi).** Ranking lessicale probabilistico sui token del corpus:

```
score(D,Q) = Σ_i IDF(q_i) · f(q_i,D)·(k1+1) / (f(q_i,D) + k1·(1 − b + b·|D|/avgdl))
```

Eccelle dove il dense fallisce: sigle, codici fiscali, numeri di fattura, nomi propri rari. L'indice BM25 è ricostruito in memoria al load del progetto (costo trascurabile per corpus di dimensione desktop).

### 5.2 Fusione: Reciprocal Rank Fusion

I due ranking sono fusi con **RRF** (Cormack et al., 2009), che opera sui *ranghi* — non servono normalizzazioni tra scale di punteggio incompatibili:

```
RRF(d) = Σ_{r ∈ rankings} 1 / (k + rank_r(d))        con k = 60
```

In presenza di **sotto-query multiple** (§6), i contributi RRF di ogni sotto-query si sommano: un chunk rilevante per due sotto-domande sale naturalmente in classifica.

### 5.3 Reranking con Cross-Encoder

Il retrieval di primo livello (bi-encoder) codifica query e documento **separatamente**: è veloce ma approssimato. Il **cross-encoder** (`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`, multilingue) legge la coppia *(query, chunk)* **insieme**, con attenzione incrociata token-a-token, producendo un giudizio di rilevanza molto più accurato.

Strategia a due stadi, standard nell'IR moderno:

1. il retrieval ibrido produce un pool di ~24 candidati (recall-oriented, economico);
2. il cross-encoder riordina il pool e taglia a top-k (precision-oriented, costoso ma su pochi elementi).

Il costo del reranking è misurato separatamente (`rerank_latency_sec`) così l'ablation study può quantificarne il trade-off. Disattivabile con `RERANK_ENABLED=0`.

---

## 6. L'agente: planning, query decomposition, self-check

### 6.1 Il planner (structured output)

Prima del retrieval, un LLM leggero riceve **solo la domanda** (mai i documenti: costo costante) e produce un piano. In v3 l'output era testo libero (`"text_search | 20"`) parsato con split di stringhe — fragile: qualunque variazione di formato mandava il router in fallback. In v4.0 il planner usa lo **structured output JSON di Ollama** (`format: "json"`), che vincola la decodifica a JSON valido:

```json
{
  "pipeline": "text_search | reasoning_search | web_search | visual_search",
  "top_k": 5-25,
  "sub_queries": ["fatturato 2023 di ACME", "fatturato 2024 di ACME"]
}
```

- **pipeline** — instradamento: documenti (puntuale o ampio), web (fatti recenti), immagini;
- **top_k adattivo** — domanda secca → poco contesto (meno token, meno latenza); riassunto → molto contesto;
- **sub_queries** — *query decomposition*: "confronta il fatturato 2023 e 2024" diventa due ricerche mirate, i cui ranking si fondono via RRF (§5.2).

### 6.2 Self-check loop (novità v4.0)

Dopo il retrieval, un secondo passaggio LLM (sempre JSON) esamina la domanda e un'anteprima dei chunk selezionati:

```json
{"sufficient": false, "refined_query": "sanzioni contrattuali per ritardata consegna"}
```

Se il contesto è giudicato insufficiente, l'agente esegue **un** secondo retrieval con la query raffinata, unisce i candidati (dedup) e riordina con il cross-encoder. Il loop è volutamente limitato a 2 iterazioni: nei sistemi agentici il costo cresce linearmente con le iterazioni e i benefici calano rapidamente; il numero di iterazioni effettive è riportato nella telemetria (`agent_iterations`).

### 6.3 Le quattro pipeline

| Pipeline | Retrieval | Uso tipico |
|---|---|---|
| `text_search` | ibrido + rerank, k medio-basso | domande puntuali sui documenti |
| `reasoning_search` | ibrido + rerank, k alto, self-check | riassunti, confronti, analisi |
| `web_search` | DDGS (4 risultati) **+** 4 chunk locali di supporto | fatti recenti, confronto documenti-vs-web |
| `visual_search` | cosine sui soli chunk immagine | "descrivi la foto", "cosa mostra il grafico" |

Il flusso completo di una query agentica:

```mermaid
flowchart TD
    Q[Domanda] --> P[Planner LLM<br/>JSON: pipeline, k, sub-queries]
    P -->|web| W[DDGS + supporto locale]
    P -->|visual| V[Cosine su chunk immagine]
    P -->|text/reasoning| H[Hybrid retrieval per sub-query<br/>Dense + BM25 → RRF]
    H --> R[Cross-Encoder rerank → top-k]
    R --> S{Self-check:<br/>contesto sufficiente?}
    S -->|no, 1 retry| H2[Retrieval query raffinata<br/>merge + rerank] --> G
    S -->|sì| G[Generazione streaming<br/>con citazioni]
    W --> G
    V --> G
```

---

## 7. Generazione e streaming

### 7.1 Prompt di generazione

Il prompt finale contiene: modalità attiva, istruzioni di grounding ("basati SOLO sul contesto, se non c'è dillo"), obbligo di citazione per nome della fonte, contesto formattato con header per chunk (`--- Fonte: bilancio.pdf | Sezione: Ricavi ---`), ultimi 4 turni di storico, domanda. La v3 conteneva istruzioni-toppa ("NON USARE CARATTERI CINESI", ripetuta due volte) che mascheravano un difetto noto di qwen2.5 piccolo; rimosse in favore di un prompt pulito — con modelli aggiornati il problema non si presenta e le toppe consumavano token a ogni chiamata.

### 7.2 Protocollo di streaming NDJSON

In v3 l'utente fissava uno spinner per l'intera latenza end-to-end (anche 30-60 s con modelli locali). In v4.0 la catena Ollama → provider → backend → frontend è streaming end-to-end. Protocollo (una riga JSON per evento):

```
{"type":"meta",  "pipeline":"text_search", "sources":[...], "sub_queries":[...]}
{"type":"delta", "text":"Il fatturato "}
{"type":"delta", "text":"2024 è..."}
{"type":"done",  "benchmark":{ latenze per fase, token, RAM, CPU }}
```

`meta` arriva **prima** della generazione: l'UI mostra subito pipeline scelta e fonti, poi il testo cresce token per token, infine `done` aggancia le metriche cliccabili al messaggio. Il backend fa da proxy trasparente; per i provider privi di endpoint streaming (naive) simula lo stream con i tre eventi in sequenza — il frontend ha **un solo** percorso di codice.

Dettaglio implementativo: gli endpoint FastAPI sono ora `def` sincroni (non `async def` con chiamate bloccanti come in v3, che bloccavano l'event loop durante le chiamate a Ollama): FastAPI li esegue nel threadpool, mantenendo il server reattivo.

---

## 8. Il confronto sperimentale: Naive vs Agent

Il cuore sperimentale della tesi. I due provider condividono **tutto** tranne la pipeline di query:

| Dimensione | Naive RAG | Agent RAG |
|---|---|---|
| Parsing/ingestion | Docling + OCR + captioning | **identico** |
| Embedder | multilingual-e5-small normalizzato | **identico** |
| LLM di generazione | configurabile (stesso) | **identico** |
| Query di ricerca | la domanda, letterale | sub-query dal planner |
| Retrieval | solo cosine | Dense + BM25 + RRF |
| Reranking | ✗ | Cross-encoder |
| Top-k | fisso (15) | adattivo (5-25) |
| Verifica contesto | ✗ | self-check + 1 retry |
| Web/visual | ✗ | ✓ |
| Overhead agentico | 0 chiamate LLM extra | 1-2 chiamate LLM extra |

Ogni risposta trasporta il blocco `benchmark`:

```json
{
  "total_latency_sec": 12.41,
  "routing_latency_sec": 1.02,     // costo del planner (0 per naive, per definizione)
  "retrieval_latency_sec": 0.18,
  "rerank_latency_sec": 0.35,      // v4.0
  "generation_latency_sec": 10.86,
  "ram_usage_mb": 1843.2, "rag_engine_cpu_percent": 41.0,
  "input_tokens": 3210, "output_tokens": 412
}
```

Le ipotesi misurabili: H1 — l'agent migliora le metriche di qualità (§9) rispetto al naive; H2 — il miglioramento ha un costo quantificabile in latenza di routing/rerank; H3 — il top-k adattivo riduce i token di input medi sulle domande semplici. La disattivazione selettiva dei componenti (`RERANK_ENABLED=0`, `AGENT_SELF_CHECK=0`) permette un'**ablation study** a quattro configurazioni senza toccare il codice.

---

## 9. Valutazione: metriche di sistema e metriche RAGAS-style

### 9.1 Metriche di sistema (oggettive)

Raccolte automaticamente su ogni query e aggregate dall'UI (pannello metriche): latenza per fase, RAM del processo, CPU, token in/out. Utili per il capitolo "costo computazionale del RAG locale" — un aspetto poco trattato in letteratura, dove la valutazione avviene quasi sempre su API cloud.

La preparazione degli artifact espone separatamente `ingestion_sec`,
`dense_indexing_sec` e `visual_indexing_sec`; `indexing_sec` è la somma delle due
fasi vettoriali. Durante l'intero job il motore misura inoltre
`rag_engine_cpu_percent` e campiona la memoria RSS dell'albero dei processi per
ottenere `ram_peak_mb`. La metrica `ram_usage_mb` delle query resta invece uno
snapshot RSS e non deve essere interpretata come picco.

### 9.2 Metriche di qualità (RAGAS-style, LLM-as-judge locale)

`_old/test/benchmark_ragas.py` (storico, sostituito dagli script in `test/eval/`) implementa localmente le tre metriche del framework RAGAS (Es et al., 2023), usando un LLM giudice via Ollama con structured output JSON — nessuna API esterna, dunque valutazione anch'essa privacy-preserving e gratuita:

**Faithfulness** — la risposta è fedele al contesto?
Il giudice scompone la risposta in claim atomici e verifica ciascuno contro i chunk recuperati:

```
faithfulness = |claim supportati dal contesto| / |claim totali|
```

Misura direttamente l'allucinazione: un sistema che inventa ha faithfulness bassa anche se la risposta "suona" giusta.

**Answer Relevancy** — la risposta risponde alla domanda?
Doppia stima indipendente: giudizio LLM ∈ [0,1] e cosine similarity embedding domanda↔risposta. Due stimatori con bias diversi: la concordanza tra i due rafforza la validità.

**Context Precision** — il retrieval ha messo i chunk giusti in cima?
Ogni chunk è giudicato rilevante/irrilevante rispetto alla ground truth; lo score è l'**Average Precision** sul ranking:

```
AP = (1/R) · Σ_k  precision@k · rel(k)
```

premiando i sistemi che ordinano bene, non solo che "pescano" bene — esattamente ciò che il reranker dovrebbe migliorare.

Il runner legge un dataset CSV (`question, ground_truth, keywords`), interroga entrambi i provider sulle stesse domande, valuta e produce un CSV + tabella riassuntiva per provider. Gli script storici (`benchmark_final*.py`, ROUGE-L + keyword + cosine) sono archiviati in `_old/test/` per riproducibilità dei risultati di gennaio.

### 9.3 Nota metodologica su LLM-as-judge

Il giudice condivide famiglia con il generatore (self-preference bias noto in letteratura). Mitigazioni adottate: metriche binarie/estrattive dove possibile (claim sì/no, chunk sì/no — meno soggettive di un voto 1-10), doppio stimatore per la relevancy, e possibilità di usare un giudice diverso dal generatore (`--judge`). Da dichiarare nei limiti della tesi.

---

## 10. Sicurezza

Interventi v4.0 (il sistema resta un'app locale, ma le API erano eccessivamente esposte):

1. **Path confinement.** In v3 `GET /file`, `GET /file/b64` e `DELETE /file` accettavano **path assoluti arbitrari**: qualunque processo locale (o pagina web con richieste verso localhost) poteva leggere o cancellare qualunque file dell'utente. Ora `ensure_path_in_projects()` risolve il path (neutralizzando i `../`) e verifica l'appartenenza alla cartella di un progetto registrato; fuori perimetro → `403`. La radice del progetto non è cancellabile.
2. **CORS con allowlist.** In v3 `allow_origins=["*"]` su tutti i servizi. Ora il backend accetta solo le origin note (dev, docker, Electron), configurabili via `ALLOWED_ORIGINS`. I provider restano permissivi ma nel deployment Docker non pubblicano porte se non per i benchmark.
3. **Superficie ridotta.** Il frontend parla solo con l'orchestratore; i provider sono raggiungibili sulla rete interna Docker.

---

## 11. Deployment con Docker

### 11.1 Architettura dei container

```
┌─────────────┐   :8080    ┌──────────────┐   rete interna   ┌─────────────┐
│  frontend    │──────────▶│   backend     │────────────────▶│  agent-rag   │──┐
│  nginx+React │  (browser) │  FastAPI      │                 │  :8906       │  │
└─────────────┘            │  :8765        │────────────────▶│  naive-rag   │  │
                           └──────┬───────┘                  │  :8907       │  │
     volumi: backend-data,        │                          └──────┬──────┘  │
     hf-models, agent-data,       ▼                                 ▼         ▼
     naive-data, documents   host.docker.internal:11434  ←──  Ollama (host o profilo)
```

Scelte di best practice adottate:

- **Multi-stage build** per il frontend (node → nginx): immagine finale ~50 MB senza toolchain;
- **Layer caching**: requirements copiati e installati prima del codice sorgente;
- **Torch CPU-only** installato dall'index PyTorch dedicato: ~5 GB risparmiati rispetto alle build CUDA inutili su container;
- **Volumi nominati** per ogni stato: `hf-models` (cache HuggingFace condivisa tra i provider: embedder/reranker/BLIP scaricati una volta sola), `backend-data` (progetti e chat), `agent-data`/`naive-data` (registry), bind-mount `${DOCUMENTS_DIR} → /documents` per i documenti utente;
- **Healthcheck** su ogni servizio (con `start_period` lungo sui provider: al primo avvio scaricano i modelli);
- **Ollama flessibile**: default sul host (`host.docker.internal` — su Mac è l'unico modo di usare la GPU Metal, i container non vi accedono); in alternativa `--profile ollama` avvia un container Ollama CPU-only, per deployment su server Linux anche con GPU NVIDIA (aggiungendo il runtime nvidia).

### 11.2 Avvio

```bash
cp .env.example .env          # personalizza se serve
mkdir -p data/documents/mio-progetto   # metti qui i tuoi PDF
ollama pull qwen3:8b          # sul host (default)
docker compose up --build     # prima build: ~10-20 min (torch, docling)
# UI:      http://localhost:8080
# Nell'app crea il progetto con path: /documents/mio-progetto
```

**Vincolo dei path in Docker:** i container vedono solo ciò che è montato. Le cartelle-progetto devono stare sotto `DOCUMENTS_DIR` (default `./data/documents`), montata su `/documents` in tutti i servizi, e nei progetti va usato il path *del container* (`/documents/...`). L'app Electron nativa (`npm run dev`) non ha questo vincolo.

---

## 12. Registro delle modifiche v4.0

Sintesi ragionata di ogni intervento (il *perché* conta più del *cosa*):

### Correzioni (bug reali)

| # | Problema (v3) | Fix (v4.0) | Impatto |
|---|---|---|---|
| 1 | Embedder solo-inglese (`bge-small-en`) su corpus italiano | `intfloat/multilingual-e5-small` + prefissi query/passage, configurabile | Il collo di bottiglia n.1 della qualità di retrieval |
| 2 | Dot product su vettori non normalizzati spacciato per cosine; soglia 0.22 senza senso geometrico | `normalize_embeddings=True` ovunque; soglie eliminate in favore del reranker | Ranking corretto, niente bias verso chunk lunghi |
| 3 | Indice solo in RAM: riavvio ⇒ `400` su ogni query (visibile nei CSV benchmark di gennaio) | Registry persistente + lazy-load dallo store su disco | Robustezza; benchmark non più falsati |
| 4 | Router: parsing a stringhe di output LLM libero | Structured output JSON (`format:"json"`) con validazione e fallback | Affidabilità del routing |
| 5 | `GET/DELETE /file` su path arbitrari; CORS `*` | Path confinement alle cartelle progetto; CORS allowlist | Sicurezza (§10) |
| 6 | `duckduckgo-search` deprecato | Migrazione a `ddgs` con fallback import | Web search di nuovo funzionante |
| 7 | `async def` con I/O bloccante (blocco dell'event loop) | Endpoint sincroni eseguiti nel threadpool | Server reattivo sotto carico |
| 8 | Store invalidato silenziosamente al cambio embedder | `store_meta.json` con versioning del modello | Coerenza dei vettori garantita |

### Nuove funzionalità

| # | Feature | Sezione |
|---|---|---|
| 1 | Retrieval ibrido BM25+Dense con RRF | §5.1-5.2 |
| 2 | Reranking cross-encoder multilingue a due stadi | §5.3 |
| 3 | Query decomposition (sub-query dal planner, fusione RRF) | §6.1 |
| 4 | Self-check di sufficienza del contesto con retry mirato | §6.2 |
| 5 | Chunking structure-aware con breadcrumb di sezione | §4.2 |
| 6 | Captioning via VLM Ollama con fallback BLIP | §4.3 |
| 7 | Streaming end-to-end NDJSON (Ollama→provider→backend→UI) | §7.2 |
| 8 | Endpoint `/models` + selettore modelli dinamico da Ollama | — |
| 9 | Benchmark RAGAS-style con LLM-judge locale | §9.2 |
| 10 | Stack Docker completo (4 immagini, compose, volumi, healthcheck) | §11 |
| 11 | Estrazione tabelle dai DOCX | §4.1 |

### Pulizia

Rimossi: endpoint `/query` "versione A" commentato (~130 righe), provider `router_rag` vuoto, `ModelSelector.jsx` duplicato non importato, endpoint mock `/chat` e `/chats/save_legacy`, hack "LM Studio" con stringa sentinella, istruzioni-toppa nel prompt, file `.DS_Store` e `_debug_report_*.json`; CSV dei benchmark spostati in `test/results/`; `.gitignore` esteso (dati utente, registry, `.env`). Nota: `backend/chats/` contiene chat già tracciate da git — per smettere di versionarle: `git rm -r --cached backend/chats`.

---

## 13. Limiti noti e sviluppi futuri

**Limiti attuali:**
- Ricerca esaustiva in RAM (numpy): oltre ~10⁵ chunk servirebbe un indice ANN (FAISS/HNSW). Per corpus desktop è irrilevante e mantiene il sistema semplice.
- Il self-check aggiunge 1 chiamata LLM (~1-3 s locali) anche quando il contesto era già buono.
- LLM-as-judge con possibile self-preference bias (§9.3).
- Il captioning descrive le immagini *in ingestion*: domande visuali fini ("che valore ha la terza barra?") dipendono dalla qualità della caption, non da un'analisi on-demand.

**Direzioni future (in ordine di valore/sforzo):**
1. **ColPali / retrieval visivo late-interaction** — embeddare le pagine PDF come immagini, saltando il collo di bottiglia OCR/caption: stato dell'arte 2025-26 per documenti visivamente ricchi, confronto naturale con la pipeline Docling attuale.
2. **GraphRAG** — estrazione entità/relazioni per domande multi-hop ("come è collegata X a Y?"), dove il RAG vettoriale è strutturalmente cieco.
3. **Valutazione estesa** — dataset più ampio, giudice eterogeneo (famiglia diversa), intervalli di confidenza.
4. **Audio RAG** — Whisper per trascrivere riunioni/lezioni nel corpus.
5. **Quantizzazione degli embedding** (int8/binary) — ridurre memoria e latenza su corpus grandi.

---

## 14. Guida rapida

### Sviluppo locale (Electron, GPU nativa)

```bash
# 1. Ollama attivo con un modello
ollama pull qwen2.5:7b

# 2. Provider agent (terminale 1)
cd rag_providers/agent_rag
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --port 8906

# 3. Provider naive (terminale 2) — opzionale, serve per i confronti
cd rag_providers/naive_rag
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --port 8907

# 4. App (terminale 3) — avvia anche il backend orchestratore
npm install
npm run dev
```

### Docker (stack completo)

```bash
cp .env.example .env
docker compose up --build      # UI su http://localhost:8080
```

### Benchmark qualità

```bash
cd test
python _old/test/benchmark_ragas.py             # storico: genera il template dataset_ragas.csv
# compila il CSV con domande e risposte ideali, poi:
python _old/test/benchmark_ragas.py --judge qwen2.5:7b --providers agent_rag,naive_rag --project-id 1
```

### Variabili d'ambiente principali

| Variabile | Default | Effetto |
|---|---|---|
| `EMBED_MODEL` | `intfloat/multilingual-e5-small` | Modello di embedding (cambio ⇒ re-index automatico) |
| `RERANKER_MODEL` | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | Cross-encoder per il reranking |
| `RERANK_ENABLED` | `1` | `0` per l'ablation senza reranker |
| `AGENT_SELF_CHECK` | `1` | `0` per l'ablation senza self-check |
| `VISION_MODEL` | *(vuoto)* | VLM Ollama per il captioning (es. `qwen2.5vl:7b`); vuoto = BLIP |
| `DEFAULT_LLM` | `qwen3:8b` | Modello di generazione di default (ragionamento spento con `OLLAMA_THINK=false`) |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Endpoint Ollama |

---

*Documento generato per la versione 4.0 del sistema. Per la cronologia completa: `git log`.*
