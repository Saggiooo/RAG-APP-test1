# Piano di lavoro — tesi RAG adattivo

Documento vivo: lo aggiorno a ogni passo. **Le cose che devi fare tu sono marcate con 👤.**
Le evidenze scientifiche (risultati, osservazioni) stanno in [`tesi-evidenze-v3.md`](tesi-evidenze-v3.md).

Ultimo aggiornamento: 1 dicembre 2026 (sera).

---

## Flusso complessivo

```
1. Corpus (PDF)  →  2. Domande  →  3. Chunk corretti  →  4. Divisione validation/test
        ↓
5. Benchmark (tutte le pipeline su tutte le domande)
        ↓
6. Giudice LLM  →  7. Validazione umana del giudice (60 risposte)
        ↓
8. Calibrazione regola di arresto (solo validation)
        ↓
9. Simulazione cascata + router di controllo (solo test)
        ↓
10. Statistica, tabelle e grafici → Capitolo 5
```

---

## Stato

| # | Passo | Chi | Stato |
|---|---|---|---|
| 0 | Pipeline `escalation_cascade` | Claude | ✅ fatto (26/11) |
| 1a | Scaricare 13 PDF pubblici in `CORPUS_TESI/esterni/` | Claude | ✅ fatto (1–2/12) — 2.098 pagine |
| 1b | Scrivere 7 PDF sintetici in `CORPUS_TESI/sintetici/` (totale corpus: 20 documenti) | 👤 Simone | ✅ 7/7 presenti (05–07 spostati da `~/Desktop/documenti-prova/` il 02/12) |
| 2 | Scrivere ~120 domande nel CSV | 👤 Simone | da fare |
| 3 | Script che propone i chunk corretti (`annotate_golds.py`) | Claude | ✅ scritto e provato |
| 3b | Confermare i chunk proposti | 👤 Simone | da fare |
| 4 | Script divisione validation/test per documento (`split_dataset.py`) | Claude | ✅ scritto e provato |
| 5 | Benchmark (`benchmark_pipelines.py`, aggiornato con token di recupero e immagini cloud) | Claude | ✅ aggiornato e provato |
| 6 | Script giudice LLM (`judge_answers.py judge`), Claude Opus 5.5 | Claude | ✅ scritto e provato |
| 6b | Lanciare il giudice dal proprio terminale con la chiave Anthropic | 👤 Simone | da fare (al passo 6) |
| 7 | Valutare a mano 60 risposte (`human_review.csv`) | 👤 Simone | da fare |
| 8 | Script calibrazione (`calibrate_gate.py`) | Claude | ✅ scritto e provato |
| 9 | Script simulazione + router di controllo (`simulate_cascade.py`) | Claude | ✅ scritto e provato |
| 10 | Script statistica e grafici (`analyze_results.py`) | Claude | ✅ scritto e provato |

---

## 👤 Cosa devi fare tu, in dettaglio

### A. Corpus
- Cartella: `~/Documents/Vario/PROGETTI RAG TESI/CORPUS_TESI/`
  - `esterni/` → i 12 PDF pubblici (li scarico io).
  - `sintetici/` → i tuoi documenti scritti con l'LLM. **Mettili qui**, non in `esterni/`, così nella tesi possiamo separare i risultati.
- Nell'app crea un progetto che punta a `/documents/CORPUS_TESI`. La preparazione parte da sola (può durare più di un'ora per via di Docling).

### B. Domande (circa 120)
Compila il file `test/dataset_tesi.csv` (lo creo a partire dal template). Colonne:

| Colonna | Cosa scrivere | Esempio |
|---|---|---|
| `question_id` | codice univoco | `q001` |
| `category` | una tra: `fact`, `exact`, `multihop`, `compare`, `table`, `visual`, `unanswerable` | `table` |
| `question` | la domanda | `Quanto vale il PIL 2025 secondo la Banca d'Italia?` |
| `ground_truth` | la risposta corretta, breve | `+0,5% in termini reali` |
| `gold_sources` | file che contengono la risposta, separati da `;` | `esterni/02_BancaItalia_Relazione_annuale_2025.pdf` |
| `gold_pages` | `file#pagina`, separati da `;` | `esterni/02_BancaItalia_Relazione_annuale_2025.pdf#12` |
| `gold_chunk_ids` | **lascia vuoto**: lo compila lo strumento del punto C | |
| `answerable` | `true`, oppure `false` per le domande senza risposta | `true` |
| `requires_visual` | `true` se la risposta sta solo in un'immagine o grafico | `false` |

Regole d'oro:
1. **Usa parole diverse dal testo** del documento (parafrasa): altrimenti favorisci BM25.
2. Per i documenti scritti con l'LLM questo è ancora più importante.
3. Le domande `unanswerable` devono essere **plausibili** (stesso tema del corpus), non palesemente fuori tema.
4. Le domande `compare` coinvolgono due documenti diversi.

Distribuzione: fact 30, exact 15, multihop 15, compare 15, table 15, visual 15, unanswerable 15.

### C. Conferma dei chunk corretti (circa 1 giorno)
Lancio io lo strumento: produce `test/gold_review.csv` con, per ogni domanda, 5 frammenti candidati presi dalle pagine che hai indicato.
Tu apri il CSV (Excel o Numbers) e scrivi **`x`** nella colonna `seleziona` accanto ai frammenti che contengono la risposta. Poi lo rilancio e i chunk vengono inseriti nel dataset.

### D. Validazione del giudice (circa 2 ore)
Ti preparo `test/results/.../human_review.csv` con 60 risposte. Per ognuna scrivi nella colonna `verdetto_umano` uno di:
`corretta`, `parziale`, `errata`, `rifiuto_corretto`, `rifiuto_errato`.
Non vedrai il giudizio del modello (per non influenzarti).

### E. Tempo di preparazione del corpus
Docling impiega circa **5,5 secondi a pagina** (misurato): i 12 PDF pubblici (1.982 pagine) richiedono circa **3 ore**. Il PDF più pesante è la guida LibreOffice (515 pagine). Se vuoi ridurre i tempi puoi tenerne solo i primi capitoli (ad esempio 100–150 pagine): dimmelo e lo taglio io.

### F. Giudice: Claude Opus 5.5 (deciso il 1/12)
Il giudice valuta le risposte, non fa parte del sistema: può stare in cloud. Usiamo **Claude Opus 5.5** (`claude-opus-5-5`) per la run finale e **Claude Haiku 5.5** (`claude-haiku-5-5`) per le prove intermedie. Entrambi sono di famiglia diversa da Qwen (generatore locale) e da GPT (eventuale generatore cloud), quindi non c'è il rischio che il giudice favorisca il proprio modello. Costo stimato per la run finale: circa 5 $.
Il sistema studiato resta local-first; nella tesi va scritto "valutazione con giudice cloud, validato su 60 risposte annotate a mano".

👤 **Cosa fare:** al passo 6 lanci tu il giudice dal tuo terminale, con la chiave impostata solo per quella sessione:
```bash
export ANTHROPIC_API_KEY="sk-ant-...la-tua-chiave..."
test/eval/run.sh test/eval/judge_answers.py judge --run <RUN> --judge-model claude-opus-5-5
```
Non scrivere la chiave in chat e non salvarla in file del progetto. Se la chiave manca, lo script si ferma subito con un messaggio chiaro.

Lo script registra per ogni giudizio il modello che ha risposto davvero, l'eventuale fallback, i token e l'ID della richiesta (riproducibilità). Restano disponibili anche `--judge-provider openai` e `--judge-provider ollama`.

---

## Lunghezza della tesi (triennale): obiettivo 40–45 pagine

| Capitolo | Pagine | Note |
|---|---|---|
| Introduzione | 2 | |
| 1. Stato dell'arte | 4 | LLM, RAG, limiti, costo della complessità: essenziale |
| 2. Tecnologie abilitanti | 6 | OCR+Docling 1,5 pp; retrieval 2 pp; RAG adattivo e cascate 2,5 pp |
| 3. Architettura | 6–7 | Solo concetti; niente codice né strutture dati complete |
| 4. La cascata | 7–8 | Contributo: priorità |
| 5. Valutazione | 10–11 | Risultati: priorità |
| Conclusioni | 2 | |
| Bibliografia | 2 | |

---

## Comandi (li lancio io, qui per riferimento)

Tutti gli script girano nel container del motore tramite `test/eval/run.sh` (ha già le librerie). `<RUN>` è la cartella creata dal benchmark in `test/results/pipelines_<data>`.

```bash
# 3. proporre i chunk corretti, poi applicare la tua revisione
test/eval/run.sh test/eval/annotate_golds.py suggest --dataset test/dataset_tesi.csv --project-id <ID> --out test/gold_review.csv
test/eval/run.sh test/eval/annotate_golds.py apply --dataset test/dataset_tesi.csv --review test/gold_review.csv --out test/dataset_tesi.csv
# 4. divisione validation/test per documento
test/eval/run.sh test/eval/split_dataset.py --dataset test/dataset_tesi.csv --out test/dataset_tesi_split.csv
# 5. benchmark: tutte le pipeline su tutte le domande
test/eval/run.sh test/benchmark_pipelines.py --dataset test/dataset_tesi_split.csv --project-id <ID> --model qwen2.5:7b --repetitions 3
# 6-7. giudice, campione per te, accordo
test/eval/run.sh test/eval/judge_answers.py judge --run <RUN> --judge-model claude-opus-5-5
test/eval/run.sh test/eval/judge_answers.py sample --run <RUN> --n 60
test/eval/run.sh test/eval/judge_answers.py agreement --run <RUN>
# 8. calibrazione (solo validation)
test/eval/run.sh test/eval/calibrate_gate.py --run <RUN> --dataset test/dataset_tesi_split.csv
# 9. simulazione (solo test)
test/eval/run.sh test/eval/simulate_cascade.py --run <RUN> --dataset test/dataset_tesi_split.csv
# 10. statistica, tabelle e grafico
test/eval/run.sh test/eval/analyze_results.py --run <RUN> --sim <RUN>/simulation_test --dataset test/dataset_tesi_split.csv
```

---

## Registro attività (cosa abbiamo fatto)

- **26/11/2026** — Implementata `escalation_cascade` (livelli hybrid_rrf → hybrid_reranked → agentic → visuale), regola di arresto sostituibile, 8 test. Prima prova: la regola euristica non distingue domande fuori corpus (evidenza E1).
- **01/12/2026** — Scelti e verificati 12 PDF pubblici (ISTAT, Banca d'Italia, Costituzione, AI Act, Gazzetta 1945 scansionata, AgID, CREA, UniBS, LazioDisco, INPS, Piacenza, LibreOffice). Scaricati i 12 PDF (tutti validi, 1.982 pagine). Scritti gli script di valutazione in `test/eval/`: annotazione dei chunk, divisione, giudice con accordo umano, calibrazione, simulazione con router di controllo e oracolo, statistica con grafico. Il motore ora espone anche i token del solo recupero. Prova completa su un mini-dataset (progetto 900, 2 PDF, 11 domande) in `test/fixtures/eval_mini/`: emerse le evidenze E4 (OCR della Gazzetta 1945 che perde i dati della tabella), E5 (5,5 s/pagina di ingestion) ed E6.
- **01/12/2026 (sera)** — Deciso il giudice cloud OpenAI (`gpt-5.6-terra`) al posto di un modello locale: lo script registra il modello esatto usato e i token. La chiave la imposta Simone nel proprio terminale al momento del lancio (non passa da Claude né da file del progetto). Valutati i primi 4 documenti sintetici: idonei (inventati, ben strutturati, tabelle); da migliorare con almeno un grafico o schema nei prossimi.
- **01/12/2026 (sera)** — Catena completa provata end-to-end sul mini-dataset (11 domande × 5 pipeline, 55 risposte, 0 errori): benchmark → giudice → campione umano → accordo (kappa) → calibrazione → simulazione con router di controllo e oracolo → report markdown + grafico SVG. Tutto funziona; i numeri del mini-test NON sono risultati (troppe poche domande: la calibrazione su 7 domande non può scegliere soglie utili, come atteso). Output in `test/fixtures/eval_mini/results/`.
- **01/12/2026 (sera)** — Giudice definitivo: **Claude Opus 5.5** (run finale, circa 5 $) e Claude Haiku 5.5 per le prove. Implementato con l'SDK ufficiale `anthropic` (modulo `test/eval/judge_anthropic.py`): output strutturato con i 5 verdetti, effort `medium`, fallback lato server registrato per ogni giudizio. L'SDK si installa al volo nel container di valutazione (`test/eval/requirements-eval.txt`). Senza chiave lo script si ferma subito.
- **02/12/2026** — Chiarito che è una **laurea triennale**: obiettivo poi fissato a **40–45 pagine**; la versione rivista dei capitoli 1–3 va sfoltita (vedi tabella "Lunghezza della tesi").
- **02/12/2026** — Creato sul Desktop `TESI v5 - Versione compatta (triennale).pdf` (26 pagine): testo della v4 solo tagliato e accorpato secondo il nuovo indice da 40–45 pagine (24 sottocapitoli invece di 33), dettagli tecnici in Appendice A, note blu dove servono raccordi. Capitoli 1–3 = 14 pagine (target 15–17).
- **02/12/2026** — Corpus chiuso a **20 documenti**: 13 esterni + 7 sintetici. Aggiunto il 13° esterno: *L'Europa in 12 lezioni* (Commissione europea, ed. 2017, 116 pagine, "riutilizzo autorizzato con citazione della fonte").
- **02/12/2026** — Riordinata la cartella del progetto: materiale superato spostato in `_old/` (report di settembre, `infopertesi.md`, `gemini/`, screenshot, vecchi benchmark e risultati di gennaio, `TESI v1.md`, proposta capitoli 3–5, vecchie copie in `data/documents`); ricerca della letteratura spostata in `TESI/ricerca/`. `rag_providers/old-provider` resta al suo posto perché l'avvio locale (Electron/VS Code) usa il suo ambiente Python.
- **02/12/2026** — Deciso: il corpus resta in `~/Documents/Vario/PROGETTI RAG TESI/CORPUS_TESI/` (fuori dal repository, già visibile a Docker come `/documents/CORPUS_TESI`).
- **02/12/2026 (pomeriggio)** — Spostati i sintetici 05–07 in `CORPUS_TESI/sintetici/` (ora 7/7). Commit `dd08829` di cascata, script `test/eval/`, test, `TESI/` e riordino `_old/` (`_old/data_documents/` escluso da git: contiene un biglietto, uno screenshot e vecchi indici). 20 test passano. Ricostruito il motore Docker (ora espone i token del solo recupero).
- **02/12/2026** — Fissate davvero le revisioni dei modelli: prima `EMBED_MODEL_REVISION=default` era solo un'etichetta e i modelli si caricavano senza `revision`. Ora E5 (`614241f6…`), reranker (`1427fd65…`, nuova variabile `RERANKER_MODEL_REVISION`) e CLIP (`327ab672…`) sono caricati per commit Hugging Face e registrati nello stato del motore. Motore ricostruito e verificato. Da fare prima dell'ingestion del corpus.
- **02/12/2026 (pomeriggio)** — Audit completo dell'ingestion prima della run sul corpus. Trovati e corretti: memoria esaurita su PDF lunghi (Docling ora lavora a finestre di 8 pagine, evidenza E7), chunk troppo piccoli (nuovo chunking per sezione, profilo `structure-v5`), testo OCR capovolto, indici scartati, loghi ripetuti, tabelle spezzate male (evidenza E8). Aggiunto il **log di ingestion** (`ingestion_logs/*.jsonl` nel motore) e lo script `test/eval/ingest_corpus.py` che fa controlli preliminari, mostra l'avanzamento e scrive `report.md` per la tesi. 34 test passano. Prova su 2 PDF (progetto 901) e **campione di 10 pagine per ognuno dei 20 PDF** (progetto 902): 0 errori, 3,09 s/pagina, picco RAM 4,4 GB, report in `test/results/ingestion_prove/`. Stima corpus completo: circa 2 ore, circa 1 GB su disco.
- **02/12/2026 (sera)** — Avviata l'**ingestion completa** del corpus (progetto 2, 20 documenti, 2.213 pagine, profilo `structure-v5`) dal terminale dell'app con `ingest_corpus.py`. Log del motore: `/data/projects/2/ingestion_logs/20261202T141910Z-b63afc.jsonl`; il report finirà in `test/results/ingestion/20261202T141910Z-b63afc/`. Lanciata con il codice non ancora committato (dopo `7cac2dc`).
- **02/12/2026 (sera)** — Deciso: **niente appendice**. Dall'Appendice A della v5 si salvano solo poche righe nei capitoli (formula N×D×4 byte nel 3.2; OCR e struttura delle tabelle, chunking per sezione fino a 1000 caratteri nel 3.3; 2–3 campi di Evidence nel 3.5; giudice descritto a parole nel 5.4); il resto si toglie insieme ai rimandi. Il vecchio codice `RecursiveCharacterTextSplitter` di A.4 non descrive più il chunking attuale. Creato `Versioni tesi offline (ufficiali su google)/indice tesi saggese.pdf` con il solo indice (senza appendice, senza numeri di pagina, 3.4 = "Le otto pipeline").
- **02/12/2026 (sera)** — La run `20261202T141910Z-b63afc` si è **interrotta dopo 1 h 35 min** (11/20 documenti completati, 1.739/2.213 pagine): il kernel della VM Docker (8 GB) ha ucciso il motore per memoria esaurita a ~5,9 GB di RSS, a pagina 272/515 della guida LibreOffice. Causa: dentro un PDF lungo l'RSS cresceva di circa 10 MB per pagina (3,3 → 5,9 GB) anche liberando gli oggetti Docling: memoria liberata ma non restituita al sistema (frammentazione glibc). Correzioni: dopo ogni finestra si scarica il backend PDF e si chiama `malloc_trim(0)`; `MALLOC_ARENA_MAX=2` nel compose. Secondo difetto: il profilo di ingestion veniva salvato solo a fine run, quindi una run interrotta avrebbe rielaborato tutto; ora ogni documento salva il proprio profilo (`doc_profile:<file>`) e la ripresa salta quelli già completati. Per gli 11 documenti già fatti il profilo è stato impostato dal log (controllando hash e stato). Chunk e ID non cambiano. Ripresa con la run `20261202T162445Z-066677` (dal documento 12). Per la tesi (E7): il report finale va composto da due log.
- **02/12/2026 (sera)** — **Ingestion completa terminata.** 20/20 documenti pronti, 0 errori, 2.213 pagine, 10.319 chunk, 946 MB su disco; Docling 1 h 58 min (3,20 s/pag), embedding 11 min, indice visuale 4 min. Con la correzione la RAM per finestra è rimasta a 1,1–1,5 GB. Numeri in E5/E7 di `tesi-evidenze-v3.md`; report `test/results/ingestion/20261202T162445Z-066677/`. Da qui il corpus è **congelato**: niente modifiche a parser, chunking o modelli, altrimenti cambiano gli ID dei chunk gold.
- **02/12/2026 (sera)** — Analizzato il peso su disco (946 MB contro ~80 MB di PDF): l'indice vero è 54 MB (6 %), il 71 % sono immagini di pagina rigenerabili. Salvato come evidenza **E9** con le strategie di scalabilità (pagine al volo, percorso veloce senza OCR per PDF digitali, GPU, vettori quantizzati) per il paragrafo sui limiti. Prossimo passo, su ok di Simone: dataset di ~120 domande.
