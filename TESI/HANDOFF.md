# Handoff — tesi RAG adattivo (stato al 2 dicembre 2026)

> Da incollare (o far leggere) all'inizio di una nuova chat: «Leggi `TESI/HANDOFF.md`, poi `TESI/piano-lavoro.md` e `TESI/tesi-evidenze-v3.md`, e riprendiamo».

## 1. Chi e cosa
- **Simone Saggese**, laurea **triennale**, sessione invernale 2026/27. Lingua: italiano. Preferisce risposte **brevi e azionabili** (niente report lunghi).
- **Tesi in una frase:** un sistema RAG local-first che parte dal metodo di recupero più economico e sale (reranker → agente → visione cloud) **solo quando l'evidenza trovata è insufficiente**; si dimostra su domande italiane che la qualità resta vicina a quella delle pipeline avanzate sempre attive, con molto meno costo (latenza, token, chiamate, cloud).
- Il relatore ha chiesto di **non allargare lo scope**: gran parte del lavoro è già fatta.
- **Lunghezza obiettivo: 40–45 pagine** (+ appendice).

## 2. Documenti della tesi
| Cosa | Dove |
|---|---|
| Tesi di lavoro (testo che Simone scrive) | Google Docs, **TESI v3** (giallo = da togliere, blu = da aggiungere). Esiste anche TESI v2. |
| Versione rivista completa Cap. 1–3 (riferimento) | `~/Desktop/TESI v4 - Versione rivista (Cap 1-3).pdf` |
| **Versione compatta triennale (indice attuale)** | `~/Desktop/TESI v5 - Versione compatta (triennale).pdf` — testo v4 solo tagliato/accorpato, note blu dove servono raccordi |
| Piano di lavoro (stato, compiti 👤 di Simone, comandi, registro attività) | `TESI/piano-lavoro.md` — **tenerlo aggiornato a ogni passo** |
| Registro evidenze per la tesi (E1–E6, correzioni, fatti dal codice, letteratura, ipotesi) | `TESI/tesi-evidenze-v3.md` |
| Ricerca letteratura 2025–2026 (report + note) | `TESI/ricerca/` |
| Materiale superato | `_old/` (non estendere) |

**Indice attuale (v5):** Intro · 1 Stato dell'arte (1.1 Transformer→modelli locali, 1.2 RAG, 1.3 limiti Naive, 1.4 costo complessità) · 2 Tecnologie (2.1 OCR→Docling, 2.2 VLM, 2.3 Recupero: E5/BM25+RRF/reranker, 2.4 Da RAG statico ad adattivo, 2.5 Routing e cascate) · 3 Architettura (3.1 servizi, 3.2 archivio condiviso versionato, 3.3 ingestion e chunking, 3.4 pipeline come livelli di costo, 3.5 provenienza/citazioni/telemetria) · **4 La cascata** (4.1 livelli e costo, 4.2 sufficienza, 4.3 regola di arresto e calibrazione, 4.4 escalation visuale) · **5 Valutazione** (5.1 domande, 5.2 corpus/dataset, 5.3 sistemi confrontati, 5.4 metriche e giudice, 5.5 risultati, 5.6 errori e limiti) · Conclusioni · Bibliografia · Appendice A.
Il giudice LLM va spiegato in **5.4** (con brevi estratti di codice; codice completo in appendice).

## 3. Software (repo `my-rag-app`)
- Prodotto: `backend/` (FastAPI :8765), `app/` (React/Electron), `rag_providers/pipeline_rag/` (motore :8906), Ollama sull'host (:11434). Docker Compose con 3 container. Leggere `AGENTS.md`.
- **8 pipeline** sullo stesso archivio: bm25_only, dense_naive, hybrid_rrf, hybrid_reranked, agentic_iterative, adaptive_selective, **escalation_cascade** (nuova, contributo della tesi), selective_multimodal.
- **Cascata:** `rag_engine/cascade.py` (feature + regola di arresto `SufficiencyGate`: `heuristic_v1` o logistica da JSON via `CASCADE_GATE_MODEL`) e `_run_cascade` in `pipelines.py`. Config env: `CASCADE_LEVELS`, `CASCADE_THRESHOLDS`, `CASCADE_VISUAL` (off/intent/intent_or_failure), `CASCADE_GATE_MODEL`. Test: `test/test_cascade.py` (+ `test/test_pipeline_core.py`, 20 test in tutto, passano).
- **Script di valutazione** in `test/eval/`, si lanciano con `test/eval/run.sh <script> ...` (gira nel container del motore):
  `annotate_golds.py` (proposta/conferma chunk gold) · `split_dataset.py` (validation/test per documento) · `benchmark_pipelines.py` (in `test/`) · `judge_answers.py` (judge / sample / agreement) + `judge_anthropic.py` · `calibrate_gate.py` · `simulate_cascade.py` (politiche, router solo-domanda, casuale, oracolo, curve, APGR/CPT) · `analyze_results.py` (IC bootstrap, McNemar, Wilcoxon, Holm, report.md + SVG).
  Catena provata end-to-end su mini-dataset: `test/fixtures/eval_mini/` (progetto motore id 900).
- **Giudice:** Claude Opus 5.5 (`claude-opus-5-5`, effort medium, output strutturato, fallback registrato) per la run finale; Claude Haiku 5.5 per le prove. Chiave: **Simone la esporta nel proprio terminale** (`export ANTHROPIC_API_KEY=...`) e lancia lui il comando; non passa in chat né in file (la lettura da `.env` è stata bloccata dai permessi: non riproporla).

## 4. Corpus
- `~/Documents/Vario/PROGETTI RAG TESI/CORPUS_TESI/` (resta fuori dal repo; in Docker è `/documents/CORPUS_TESI`; progetto app id 2 "Corpus Tesi").
  - `esterni/`: 13 PDF pubblici, 2.098 pagine (ISTAT, Banca d'Italia, Costituzione, AI Act, Gazzetta 1945 scansionata, AgID, CREA, UniBS, LazioDisco, INPS, Piacenza, LibreOffice, UE in 12 lezioni 2017).
  - `sintetici/`: 7 documenti inventati scritti da Simone con un LLM (4 erano in `~/Desktop/documenti-prova/` da spostare). Riportare i risultati anche separati esterni/sintetici.
- Ingestion Docling ≈ 5,5 s/pagina → preparazione corpus completo ≈ 3 ore.
- `PROGETTI RAG TESI/_PROVA_SCRIPT/` = copie di prova, eliminabile.

## 5. Da fare (in ordine)
1. ⚠️ **Commit**: la cascata (`cascade.py`, modifiche a pipelines/config/registry/engine), `test/eval/`, `test/test_cascade.py`, `TESI/` e il riordino in `_old/` **non sono ancora committati**.
2. ⚠️ **Ricostruire il motore Docker** (`docker compose up -d --build`): il container è precedente alla modifica che espone `retrieval_input_tokens`/`retrieval_output_tokens` (serve alla simulazione dei costi).
3. 👤 Simone: completa i 7 sintetici in `sintetici/` e scrive **~80–100 domande** in `test/dataset_tesi.csv` (categorie e regole nel piano di lavoro; parafrasare, unanswerable plausibili).
4. Claude: `annotate_golds.py suggest` → 👤 Simone segna `x` → `apply` → `split_dataset.py`.
5. Benchmark completo (3 ripetizioni per la latenza) → giudice (Simone lancia con la chiave) → `sample` 60 → 👤 Simone annota → `agreement`.
6. `calibrate_gate.py` (validation) → `simulate_cascade.py` (test) → `analyze_results.py` → scrivere Cap. 4 e 5.
7. Opzionale (deciso "A sì, B dopo"): run con generatore cloud come tetto di riferimento, risultati separati.

## 6. Avvertenze
- `rag_providers/old-provider/` **non va spostato**: l'avvio locale Electron/VS Code usa `old-provider/agent_rag/.venv` per far girare `pipeline_rag`.
- Locale, web e cloud: risultati sempre separati; RSS è un'istantanea, non il picco; token-F1 non è RAGAS.
- Evidenza chiave E1: la regola `heuristic_v1` dice "sufficiente" anche su domande fuori corpus (E5 dà similarità alte a tutto) → motivazione della calibrazione (Cap. 4).
- Citazioni arXiv 2026 nella ricerca sono quasi tutte preprint: verificarle prima della bibliografia.
- Simone vuole che ogni passo venga **segnato nel piano di lavoro**.
