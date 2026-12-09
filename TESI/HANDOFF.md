# Handoff — tesi RAG adattivo (stato al 9 dicembre 2026)

> Da incollare all'inizio di una nuova chat: «Leggi `TESI/HANDOFF.md`, poi `TESI/piano-lavoro.md` e `TESI/tesi-evidenze-v3.md`, e riprendiamo».

## 1. Chi e cosa
- **Simone Saggese**, laurea **triennale**, sessione invernale 2026/27. Lingua: italiano. Vuole risposte **brevi e azionabili**, ma con il *perché* delle scelte; ogni passo va **segnato nel piano di lavoro** (`TESI/piano-lavoro.md`, sezione "Registro attività").
- **Tesi in una frase:** un sistema RAG local-first che parte dal metodo di recupero più economico e sale (reranker → agente → visione cloud) **solo quando l'evidenza trovata è insufficiente**; si dimostra su domande italiane che la qualità resta vicina a quella delle pipeline avanzate sempre attive, con molto meno costo (latenza, token, chiamate, cloud).
- Il relatore ha chiesto di **non allargare lo scope**. Lunghezza obiettivo **40–45 pagine**, **senza appendice** (decisione di Simone, 2/12).

## 2. Documenti della tesi
| Cosa | Dove |
|---|---|
| Tesi di lavoro (testo che Simone scrive) | Google Docs, **TESI v3** (giallo = da togliere, blu = da aggiungere) |
| Versione rivista Cap. 1–3 (riferimento) | `TESI/Versioni tesi offline (ufficiali su google)/TESI v4 - Versione rivista (Cap 1-3).pdf` |
| **Versione compatta triennale (indice attuale)** | `TESI/Versioni tesi offline (ufficiali su google)/TESI v5 - Versione compatta (triennale).pdf` |
| Piano di lavoro + registro attività | `TESI/piano-lavoro.md` |
| Registro evidenze (E1–E8, letteratura, ipotesi) | `TESI/tesi-evidenze-v3.md` |
| Ricerca letteratura 2025–2026 | `TESI/ricerca/` |
| Schema della cascata livello per livello (modelli + codice) | `TESI/cascata-livelli.md` e `.pdf` (PDF rigenerabile dal markdown) |
| Materiale superato | `_old/` (non estendere) |

**Indice (v5):** Intro · 1 Stato dell'arte · 2 Tecnologie (OCR→Docling, VLM, recupero E5/BM25+RRF/reranker, RAG adattivo, routing e cascate) · 3 Architettura (servizi, archivio condiviso versionato, **ingestion e chunking**, pipeline come livelli di costo, provenienza/telemetria) · **4 La cascata** (livelli e costo, sufficienza, regola di arresto e calibrazione, escalation visuale) · **5 Valutazione** (domande, corpus/dataset, sistemi confrontati, metriche e giudice, risultati, errori e limiti) · Conclusioni · Bibliografia. **Nessuna appendice**: i pochi dettagli utili dell'ex Appendice A della v5 vanno in una riga nei capitoli (3.2, 3.3, 3.5), il resto si toglie con i rimandi. Il giudice LLM si spiega a parole in 5.4. Il 3.4 diventa "Le otto pipeline". Indice pulito in `TESI/Versioni tesi offline (ufficiali su google)/indice tesi saggese.pdf`.

## 3. Software (repo `my-rag-app`)
- Prodotto: `backend/` (FastAPI :8765), `app/` (React/Electron), `rag_providers/pipeline_rag/` (motore :8906), Ollama sull'host (:11434). Docker Compose con 3 container. Leggere `AGENTS.md`.
- **8 pipeline, tutte sullo stesso archivio**: l'ingestion è una sola e comune, le pipeline differiscono solo al momento della domanda (confronto equo: cambia solo la strategia di ricerca).

| Pipeline | Cosa fa | Ruolo nella tesi |
|---|---|---|
| `bm25_only` | ricerca per parole | riferimento minimo |
| `dense_naive` | ricerca semantica E5, top-k fisso | "Naive RAG" |
| `hybrid_rrf` | BM25 + E5 fusi con RRF | **livello 1** della cascata |
| `hybrid_reranked` | + cross-encoder sui 16 candidati | **livello 2** |
| `agentic_iterative` | LLM scompone, cerca più volte, si corregge | **livello 3** (avanzata, costosa) |
| `adaptive_selective` | sceglie la strada *prima* di cercare, dalla domanda | alternativa adattiva da battere |
| **`escalation_cascade`** | parte dal livello 1 e sale solo se l'evidenza è insufficiente | **contributo della tesi** |
| `selective_multimodal` | testo, poi pagine-immagine (CLIP) → visione cloud OpenAI | riferimento per le domande visuali |

- **Cosa si dimostra:** qualità della cascata vicina a 4/5/8 sempre attive, a costo molto minore; controlli con router casuale e router "solo domanda" (la regola di arresto serve davvero) e oracolo (tetto massimo); regola di arresto calibrata su validation e misurata su test.
- **Cascata:** `rag_engine/cascade.py` (`SufficiencyGate`: `heuristic_v1` o logistica da JSON via `CASCADE_GATE_MODEL`) + `_run_cascade` in `pipelines.py`. Env: `CASCADE_LEVELS`, `CASCADE_THRESHOLDS`, `CASCADE_VISUAL`, `CASCADE_GATE_MODEL`.
- **CLIP resta.** Non è mai stato deciso di toglierlo (è stato tolto BLIP, il vecchio captioning). La ricerca dice che CLIP è debole sulle pagine di documento, quindi lo si usa solo come **preselezione locale** delle immagini da mandare alla visione cloud, nel solo livello visuale. Costa ~3–4 min di indicizzazione sul corpus. BLIP è stato anche cancellato dalla cache modelli del motore (09/12, −1,9 GB).
- **Visione cloud:** OpenAI **`gpt-6-luna`** (dal 09/12, prima `gpt-5.6-luna`), dettaglio `high`, max 900 token. Non ancora provato con una chiamata reale: serve la chiave OpenAI di Simone (basta E12-5 dall'app).
- **Script di valutazione** in `test/eval/`, lanciati con `test/eval/run.sh <script> ...` (girano in un container del motore): `ingest_corpus.py` (nuovo, vedi §5) · `annotate_golds.py` · `split_dataset.py` · `benchmark_pipelines.py` (in `test/`) · `judge_answers.py` + `judge_anthropic.py` · `calibrate_gate.py` · `simulate_cascade.py` · `analyze_results.py`. Catena provata end-to-end su `test/fixtures/eval_mini/` (progetto motore 900: **non toccarlo**, i suoi chunk gold sono del vecchio profilo).
- **Giudice:** Claude Opus 5.5 (`claude-opus-5-5`) per la run finale, Claude Haiku 5.5 per le prove. **Simone esporta la chiave nel proprio terminale** (`export ANTHROPIC_API_KEY=...`) e lancia lui; la chiave non passa in chat né in file (non proporre di leggerla da `.env`).
- **Test:** `test/test_pipeline_core.py` (14), `test/test_cascade.py` (8), `test/test_chunking.py` (15; uno gira solo nel container perché serve Docling). Si lanciano come file: `rag_providers/old-provider/agent_rag/.venv/bin/python test/test_chunking.py` (non `-m unittest`: il nome `test` collide con la libreria standard). Nel container: `docker compose run --rm --no-deps -T -v "$PWD:/repo" -w /repo -e DATA_DIR=/tmp/t rag-engine python test/test_chunking.py`.

## 4. Corpus
- `~/Documents/Vario/PROGETTI RAG TESI/CORPUS_TESI/` (fuori dal repo; in Docker è `/documents/CORPUS_TESI`; progetto app id **2** "Corpus Tesi").
  - `esterni/`: 13 PDF pubblici, 2.098 pagine (ISTAT, Banca d'Italia, Costituzione, AI Act, Gazzetta 1945 scansionata, AgID, CREA, UniBS, LazioDisco, INPS, Piacenza, LibreOffice 515 pag., UE in 12 lezioni).
  - `sintetici/`: **7/7 presenti** (01–07, ~115 pagine), scritti da Simone con un LLM. Risultati da riportare anche separati esterni/sintetici.
- **Dopo l'ingestion completa il corpus va congelato** fino alla fine degli esperimenti: aggiungere o modificare un PDF cambia la versione del corpus e obbliga a rifare i benchmark (gli ID dei chunk dei documenti invariati restano invece stabili).
- L'app **non** rifà l'ingestion a ogni apertura: è incrementale per hash SHA-256 del file. Si rielabora solo un file nuovo/modificato/rinominato; tutto il corpus solo se cambia il profilo di ingestion.

## 5. Cosa è stato fatto il 2 dicembre (questa sessione)
1. Commit `dd08829` (cascata, script di valutazione, `TESI/`, riordino `_old/`; `_old/data_documents/` escluso da git: contiene un biglietto, uno screenshot e vecchi indici) e `7cac2dc`. Sintetici 05–07 spostati da `~/Desktop/documenti-prova/` in `sintetici/`.
2. **Revisioni dei modelli fissate davvero**: prima `EMBED_MODEL_REVISION=default` era solo un'etichetta e i modelli si caricavano nell'ultima versione. Ora E5 `614241f6…`, reranker `1427fd65…` (nuova `RERANKER_MODEL_REVISION`), CLIP `327ab672…` sono caricati per commit Hugging Face e registrati nello stato del motore.
3. **Audit dell'ingestion e correzioni** (evidenze E7, E8). Nuovo profilo **`docling-structure-v5-merged-osdguard-adaptive-ocr-c1000-o200-docling2.125.0`**:
   - *Memoria*: Docling tiene in RAM ~250 MB per pagina; 30 pagine facevano terminare il processo (exit 137), i PDF da 242–515 pagine sarebbero falliti. Ora converte a **finestre di 8 pagine** (`DOCLING_PAGE_WINDOW`), picco ~4,5 GB stabile.
   - *Chunking*: prima chunk medi di 156 caratteri e titoli come chunk isolati (185 su 1.292). Ora paragrafi della stessa pagina e sezione **fusi fino a 1000 caratteri con il titolo della sezione in testa a ogni chunk**; la sezione prosegue oltre il cambio pagina; tabelle spezzate **per righe con intestazione ripetuta**.
   - *OCR capovolto*: Docling ruotava i ritagli OCR secondo la stima di Tesseract anche con confidenza bassa → testo senza senso nella Gazzetta. Ora rotazione solo con confidenza ≥ 5 (`OCR_OSD_MIN_CONFIDENCE`; patch documentata in `docling_parser._install_osd_guard`).
   - Indici `document_index` prima scartati in silenzio → ora tabelle; loghi ripetuti su ≥ 3 pagine scartati; didascalie non più duplicate; pagine con sola tabella non mandate all'OCR.
   - L'avvio dall'app ha un timeout di 30 min nel backend: la run lunga si lancia con lo script dedicato.
4. **Log di ingestion per la tesi**: il motore scrive `/data/projects/<id>/ingestion_logs/<run>.jsonl` (+ `.summary.json`): configurazione e macchina, ogni finestra di 8 pagine, ogni documento (tempi per fase Docling, pagine OCR, tabelle, figure, chunk con statistiche, elementi scartati, chunk "sospetti", picco RAM campionato), fasi E5 e CLIP (modulo `rag_engine/ingestion_log.py`). Lo script `test/eval/ingest_corpus.py` fa controlli preliminari, mostra l'avanzamento con **percentuale e tempo residuo**, ha `--watch` per riagganciarsi, e alla fine scrive `test/results/ingestion/<run>/report.md`, `per_document.csv`, `events.jsonl`, `summary.json`.
5. **Prove**: progetto 901 (2 PDF) e **campione 902** (10 pagine centrali di ognuno dei 20 PDF): 20/20 ok, 0 finestre fallite, **3,09 s/pagina** (da 0,92 AI Act a 6,86 Gazzetta scansionata), OCR 45 % / tabelle 29,5 % / layout 22 % del tempo Docling, picco RAM 4,35 GB, 980 chunk (da 2,3 a 11,4 per pagina). Report in `test/results/ingestion_prove/` (campione: `20261202T131753Z-b19106`). **Stima corpus completo: ~2 ore, ~1 GB su disco** (80 % immagini di pagina; gli indici veri < 100 MB).
6. Lettura del campione: il costo di ingestion dipende dal **tipo** di documento (tabelle, scansioni) più che dalle pagine; il costo offline è una tantum e separato dal costo per domanda (Cap. 4.1); i documenti con molti chunk per pagina occupano più candidati → riportare risultati anche per documento/tipo.
7. Documentazione aggiornata: `PIPELINE_ARCHITECTURE.md`, `README.md`, `.env.example`, `docker-compose.yml`; evidenze E5 corretta (i vecchi 5,5 s/pag erano dovuti alla scansione), nuove E7–E8; piano di lavoro aggiornato.

## 6. Da fare (in ordine)
1. ✅ **Commit** fatto (`253a9e8`, 02/12 sera).
2. ✅ **Ingestion completa** finita (02/12 sera), **corpus congelato**: 20/20 documenti, 2.213 pagine, 10.319 chunk, 0 errori; Docling 1 h 58 min (3,20 s/pag), E5 11 min, CLIP 4 min, 946 MB su disco (indice vero 54 MB, 71 % immagini di pagina → evidenza **E9** su scalabilità). Due run perché la prima è stata terminata per memoria esaurita a pagina 272 della guida LibreOffice (memoria non restituita al sistema: corretto con `malloc_trim` + `MALLOC_ARENA_MAX=2`; ora ogni documento salva il proprio profilo e la ripresa salta i completati, vedi E7). Report: `test/results/ingestion/20261202T141910Z-b63afc/` (documenti 1–11) e `20261202T162445Z-066677/` (12–20 e indici). **Non toccare parser, chunking o modelli da qui in avanti.**
3. **Domande del dataset** (`test/dataset_tesi.csv`, obiettivo **100**, deciso da Simone l'08/12: fact 24, exact 12, multihop 13, table 13, visual 14, compare 12, unanswerable 12). Metodo proposto:
   - Claude legge **direttamente i PDF** (testo, tabelle, pagine con grafici come immagini), **non** tramite le pipeline (le domande non devono dipendere da ciò che il sistema trova), e propone ~150 candidate con risposta, file e pagina, secondo la distribuzione del piano (fact 30, exact 15, multihop 15, compare 15, table 15, visual 15, unanswerable 15);
   - Simone le rivede: tiene, scarta, corregge e soprattutto **riformula con parole sue** (le domande scritte da un LLM ricopiano il testo e favoriscono BM25);
   - colonna `origin` (`llm_draft` / `human_edited`) per dichiarare il metodo (Cap. 5.1, 5.6); il giudice è anch'esso Claude → citarlo tra i limiti (la validazione umana su 60 risposte serve a questo).
   - Stato (08/12): 76 domande su un solo documento riviste e modificate da Simone (`human_edited`) in `test/dataset_tesi.csv` (fonte `test/dataset_bozze/domande.md`, conversione con `domande_to_csv.py`; 14 delle 90 iniziali tolte, motivi nel piano); pagine gold verificate sul catalogo. Aggiunte da Claude le 12 `compare` (C01–C12, 6 coppie di documenti disgiunte) e le 12 `unanswerable` (N01–N12): **100/100**, le 24 nuove da rivedere (`origin` = `llm_draft` finché Simone non le rivede). Divisione di prova: 49/51, nessun documento condiviso.
3b. ✅ **Modello generatore: `qwen3:8b`** (deciso da Simone l'08/12 dopo la prova pilota, evidenza **E10**: 14/18 risposte corrette contro 10/18 di `qwen2.5:7b`, stessa latenza, 4,8 GB in memoria; `qwen3.5:9b` scartato e cancellato). Nel motore: `DEFAULT_LLM=qwen3:8b`, ragionamento spento con `OLLAMA_THINK=false` (passato a ogni chiamata Ollama in `rag_engine/llm.py`, visibile in `/status`), default di `benchmark_pipelines.py` aggiornato e digest del modello Ollama salvato nel manifest di ogni run. Motore ricostruito e provato. Durante il benchmark chiudere le altre app: lo swap del Mac parte già da 4–5 GB.
3c. ✅ **Revisione del motore al momento della domanda (08–09/12)** — non tocca ingestion, chunk o indici, quindi il corpus congelato resta valido; tutto da fare **prima** del benchmark:
   - **Contesto di Ollama**: senza `num_ctx` Ollama usa ~2.048 token e taglia l'*inizio* del prompt (le regole); nel mini-dataset le 2 risposte visuali ne erano colpite. Ora ogni chiamata Ollama (risposta, piano, correzione) manda le stesse opzioni: `num_ctx` 8192, `temperature` 0, `seed` 2026, `num_predict` 1024 (`OLLAMA_*` in `.env`), registrate in `/status` (`ollama_options`) e quindi nel manifest.
   - **Prompt di risposta `grounded-citations-v2`**: risposta diretta, numeri esatti, niente conoscenze proprie, dato di ogni fonte nei confronti, risposte parziali dichiarate, rifiuto con frase fissa "Non posso rispondere: l'evidenza non contiene questa informazione." (riconosciuta dal rilevatore del benchmark), "Analisi VLM" usabile come evidenza. Prova reale: N01 → rifiuto corretto; S01-3 → risposta vaga per errore di **recupero** (la riga A09 di p. 12 non entra nei 4 chunk).
   - **Parole che segnalano domanda visiva/complessa**: ora solo parole intere ("asse" scattava in "assegnate": falso intento visivo su S02-2, N09, N10) e senza "tabella/tabelle" (le tabelle si leggono come testo). Sulle 100 domande la cascata va subito al visuale solo per E07-3 ed E12-5; le altre 12 `visual` ci arrivano solo se falliscono i tre livelli testuali (da ricordare per H4).
   - Test 22/22, motore ricostruito, frontend compilato. **Niente ancora committato** (modifiche di questa sessione e dell'altra nel working tree).
4. `annotate_golds.py suggest` (servono i chunk della run completa) → Simone segna `x` → `apply` → `split_dataset.py`.
5. Benchmark completo (3 ripetizioni per la latenza) → giudice (Simone lancia con la chiave) → `sample` 60 → Simone annota → `agreement`.
6. `calibrate_gate.py` (validation) → `simulate_cascade.py` (test) → `analyze_results.py` → scrivere Cap. 4 e 5.
7. Opzionale (deciso "A sì, B dopo"): run con generatore cloud come tetto di riferimento, risultati separati.
8. Pulizia (solo su conferma di Simone): dati dei progetti di prova 901 e 902 nel motore (107 MB); `_PROVA_SCRIPT/` nella cartella corpus.

## 7. Questioni aperte (da decidere prima della run completa, se si vuole)
- **OCR dei grafici**: legge solo i numeri degli assi (rumore); l'informazione utile è nella didascalia. Si potrebbero scartare le righe fatte solo di numeri. Cambia il parser → farlo *prima* della run o mai.
- **OCR su PDF digitali con tabelle** (es. manuale Ardesia: 29 s di OCR senza immagini): tempo sprecato, testo corretto. Non toccare ora.
- Docling non distingue grafici da figure (classificazione immagini non attiva): le domande `visual` sui grafici dipenderanno dal livello visuale.

## 8. Avvertenze
- `rag_providers/old-provider/` **non va spostato** (l'avvio locale usa `old-provider/agent_rag/.venv`).
- Locale, web e cloud: risultati sempre separati; RSS è un'istantanea, il "picco" nei log è *campionato*; token-F1 non è RAGAS.
- Evidenza chiave E1: `heuristic_v1` dice "sufficiente" anche su domande fuori corpus → motivazione della calibrazione (Cap. 4).
- Citazioni arXiv 2026 della ricerca: quasi tutte preprint, verificarle prima della bibliografia.
- Cambiare parser, chunking, Docling o modelli di embedding = nuovo profilo = **ingestion da rifare** e chunk gold da riannotare: dopo la run completa non toccarli.
