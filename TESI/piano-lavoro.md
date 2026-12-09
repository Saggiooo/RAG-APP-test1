# Piano di lavoro — tesi RAG adattivo

Documento vivo: lo aggiorno a ogni passo. **Le cose che devi fare tu sono marcate con 👤.**
Le evidenze scientifiche (risultati, osservazioni) stanno in [`tesi-evidenze-v3.md`](tesi-evidenze-v3.md).

Ultimo aggiornamento: 8 dicembre 2026 (sera).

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
| 2 | Scrivere 100 domande nel CSV (76 su un documento + 12 `compare` + 12 `unanswerable`) | 👤 Simone + Claude | 100/100 in `test/dataset_tesi.csv`; da rivedere: le 24 `compare`/`unanswerable` |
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

### B. Domande (100)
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

Distribuzione (decisa l'08/12, 100 domande): fact 24, exact 12, multihop 13, table 13, visual 14, compare 12, unanswerable 12.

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
test/eval/run.sh test/benchmark_pipelines.py --dataset test/dataset_tesi_split.csv --project-id <ID> --model qwen3:8b --repetitions 3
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
- **04/12/2026** — Rinominato il paragrafo 1.3 da "I limiti del RAG "Naive"" a **"I limiti del RAG di base"** (parola più comune). Aggiornato `indice tesi saggese.pdf`; da cambiare a mano anche nel Google Doc.
- **04/12/2026** — Rinominato il paragrafo 2.5 da "Routing e cascate attente al costo" a **"Routing e cascate per ridurre i costi"**. Aggiornato `indice tesi saggese.pdf`; da cambiare a mano anche nel Google Doc.
- **05/12/2026** — Iniziato il **dataset**: metodo deciso con Simone (un documento alla volta per le domande su un solo file; poi un giro per i `compare` tra documenti e uno per le `unanswerable`). Claude legge il testo completo e controlla le pagine come immagini, propone ~7–9 candidate per documento in `test/dataset_bozze/<documento>.md` con risposta, pagina e citazione; verifica che la risposta stia nella pagina e in un chunk indicizzato; Simone tiene/scarta e riformula con parole sue (`origin`). Prima bozza: UniBS (9 candidate; nessuna `table`/`visual` perché il documento è solo testo).
- **05/12/2026** — Su indicazione di Simone, Claude ha preparato tutte le **90 domande su un solo documento** in un unico file, `test/dataset_bozze/domande.md` (fact 30, exact 15, multihop 15, table 15, visual 15; 3 per sintetico, 3–8 per esterno). Pagine verificate sui chunk indicizzati; le `visual` lette sulle immagini. Notato che per alcuni PDF lunghi (Banca d'Italia) la numerazione stampata differisce da quella del PDF: nel dataset si usa sempre la pagina del PDF. Prossimo: revisione di Simone, poi `compare` e `unanswerable`.
- **05/12/2026** — Seconda lettura di Claude delle 90 domande prima della revisione di Simone. Sostituite o riformulate 15 domande e corrette 3, stessa distribuzione per tipo. Motivi: 4 `visual` avevano la risposta anche nel testo o nell'OCR della figura (S07-1, E07-3, E12-5, E13-2), 1 `visual` era una lettura approssimata dell'asse (S03-1), E01-2 era un falso multihop (tutto in un chunk), e c'erano troppe risposte numeriche (aggiunte 2 domande "perché", 3 elenchi, 1 procedura, 1 sì con eccezioni). Aggiunta al riepilogo del file la tabella della **forma della risposta** (valore singolo 26, più valori 21, sì/no con condizioni 17, procedura 8, elenco 5, calcolo 5, definizione 5, perché 3). Restano 2 `visual` recuperabili dall'OCR (E12-4, E13-1), tenute come controllo. Prossimo: revisione di Simone.
- **08/12/2026** — Simone ha rivisto e modificato le 90 domande (`origin` = `human_edited` per tutte). Claude le ha convertite nel dataset della valutazione `test/dataset_tesi.csv` con lo script `test/dataset_bozze/domande_to_csv.py` (il file markdown `test/dataset_bozze/domande.md` resta la fonte; lo script si può rilanciare). Colonne del template più `answer_form` (forma della risposta, per l'analisi in 5.5) e `origin`. Fonti con il percorso relativo del corpus (`esterni/…`, `sintetici/…`), pagine del PDF. Controllo sul catalogo del progetto 2: 20/20 documenti, 110 coppie file/pagina gold, tutte con chunk indicizzati. `gold_chunk_ids` ancora vuoti. Prossimo: 15 `compare` + 15 `unanswerable`, poi `annotate_golds.py` e `split_dataset.py`.
- **08/12/2026** — Simone ha deciso che 120 domande sono troppe per la tesi: **totale 100** = 76 su un solo documento + 12 `compare` + 12 `unanswerable`. Claude ha tolto 14 domande dalle 90, scelte tra le più deboli: doppioni (E01-5, stessa età al primo figlio di E01-7; E04-1 ed E04-6, stessi articoli di E04-2; E06-2, stesso requisito di E06-5), risposte note a memoria o indovinabili (E02-3 Governatore, E03-2 ed E03-3 età e durata dei mandati, E08-1 ore per CFU, E06-4 ufficio RTD), una `visual` che il testo risolve già (E02-8: p. 208 dice che la quota è "più contenuta" tra i più fragili), una domanda con due richieste scollegate (E07-1), e risposte solo numeriche su documenti con molte domande (E01-3, E02-4, E13-4). Nuova distribuzione delle 76: fact 24, exact 12, multihop 13, table 13, visual 14; sintetici 21, esterni 55 (da 3 a 6 per documento). Gli ID delle domande rimaste non cambiano. File rinominato `test/dataset_bozze/domande.md` (senza numero, perché crescerà con le 24 nuove); `test/dataset_tesi.csv` rigenerato (76 righe, le rimaste identiche a prima). Prossimo: 12 `compare` + 12 `unanswerable`.
- **08/12/2026** — Claude ha preparato le **12 `compare` e le 12 `unanswerable`** in `test/dataset_bozze/domande.md` (sezioni `--COMPARE--` e `--SENZA RISPOSTA--`, ID C01–C12 e N01–N12), con lo stesso metodo delle altre (lettura diretta del catalogo, non tramite le pipeline). **Compare**: 6 coppie di documenti che non si sovrappongono, così la divisione per documento resta possibile: ISTAT–Banca d'Italia (Pil 2024, previsione e consuntivo del Pil 2025, disoccupazione), UniBS–DiSCo (crediti per la borsa, mobilità all'estero), scuola Le Querce–Piacenza–impianti di Valdoria (terremoto, esercitazioni, uso della palestra), LibreOffice–AgID (formati .odt, .doc/.docx), Europa in 12 lezioni–AI Act (regolamenti direttamente applicabili), Gazzetta 1945–Costituzione (Regno e Repubblica). Tutte le 124 coppie file/pagina gold hanno chunk nel catalogo. **Unanswerable**: 12 domande in tema la cui risposta non c'è in nessun documento (controllato cercando i termini chiave in tutti i 10.319 chunk): 1 con premessa falsa (Ardesia a 4 gruppi), 8 con il dato assente nel documento giusto (es. tasse UniBS, importo dell'assegno unico, indennità dei parlamentari), 3 che un modello può "sapere" a memoria o successive al documento (autorità italiana per l'AI Act, Brexit, EPUB in Writer 3.6); per ognuna è annotato il documento più vicino, solo per l'analisi degli errori. Lo script `domande_to_csv.py` ora legge anche le due nuove sezioni (fonti multiple, `answerable` = false); `test/dataset_tesi.csv` rigenerato: 100 righe, le 76 precedenti identiche; `origin` = `llm_draft` per le 24 nuove finché Simone non le rivede. Divisione di prova con `split_dataset.py` (seed 2026): 49 validation / 51 test, 9 e 11 documenti, nessun documento in comune, 6+6 compare e 6+6 unanswerable (file di prova non salvato nel repo). Prossimo: revisione di Simone delle 24, poi `annotate_golds.py` e `split_dataset.py`.
- **08/12/2026** — Su richiesta di Simone, controllo di validità delle 12 `compare`: per ognuna Claude ha verificato nel catalogo che **nessuno dei due documenti contenga anche l'informazione dell'altro** (altrimenti la domanda si risolve con un solo documento). Ne sono cadute 3: C03 (la Tavola 7.2 della Banca d'Italia ha già la disoccupazione 2024 e 2025), C09 (AgID p. 135 dice già che LibreOffice usa ODT come formato principale), C12 (la Costituzione cita il 2 giugno 1946, quindi basta da sola per dire che nel 1945 non c'era la Repubblica). Sostituite con: C03 salari contro prezzi (2019-2024 dall'ISTAT, 2025 dalla Banca d'Italia), C09 esportazione in PDF da Writer + classificazione AgID del PDF, C12 chi firmava i decreti del 1945 (Umberto di Savoia, Luogotenente) + XIII disposizione della Costituzione su Casa Savoia. Riformulate C08 (le condizioni d'uso della palestra ora richiedono il regolamento di Valdoria, prima bastava il piano della scuola) e C10 (l'elenco dei formati Word richiede la schermata di Writer); C02 ora attribuisce correttamente la previsione al FMI (Tavola 1.1 del Rapporto ISTAT). Ogni `compare` in `domande.md` ha ora la riga "Perché servono entrambi". Le coppie di documenti non cambiano, quindi la divisione di prova resta valida. CSV rigenerato, 122 coppie file/pagina gold tutte con chunk.
- **08/12/2026** — Corretto un difetto del motore al momento della domanda (non tocca ingestion, chunk o modelli: il corpus congelato resta valido). In `query_features` (`rag_engine/pipelines.py`) le parole che segnalano una domanda visiva o complessa venivano cercate come **pezzi di parola**: "asse" scattava dentro "assegnate", "tassi", "classe"; "cause" dentro "causerà". Effetto: falso "intento visivo", per cui la cascata salta Agentic e chiama subito la visione cloud (S02-2, N09, N10 nel dataset). Ora valgono solo **parole o frasi intere**. Test aggiunti in `test/test_pipeline_core.py` (12/12 ok), motore ricostruito. Sul dataset di 100 domande l'intento visivo scatta ora solo per E06-5 (contiene "tabella", che è nella lista per scelta), E07-3 ("curve") ed E12-5 ("schermata"); le altre 12 `visual` arrivano alla visione solo se i tre livelli testuali falliscono (da ricordare per H4).
- **08/12/2026** — Su indicazione di Simone: (1) cancellato **BLIP** (`Salesforce/blip-image-captioning-base`, 1,9 GB) dalla cache modelli del motore (`/models`): non era più usato dalla pipeline attiva (resta citato solo nei provider archiviati, che hanno una cache propria); cache ora 2,6 GB. (2) Modello di visione cloud cambiato da `gpt-5.6-luna` a **`gpt-6-luna`** (default in `config.py`, `docker-compose.yml`, `.env.example`, selettore dell'app, README, `PIPELINE_ARCHITECTURE.md`, `TESI/cascata-livelli.md` e PDF). I risultati delle prove già fatte restano con il nome vecchio, che è quello realmente usato allora. Test 12/12, `docker compose config` ok, motore ricostruito (`VISION_MODEL=gpt-6-luna`), frontend ricompilato. Il nuovo modello non è ancora stato provato con una chiamata reale: serve la chiave OpenAI di Simone.
- **08/12/2026** — **Prova pilota del modello generatore** (su richiesta di Simone, prima del benchmark): stesse 12 domande (S01-2, S04-1, S06-1, E01-4, E04-4, E05-2, E09-2, E12-2, C01, C04, N01, N07) su `hybrid_reranked` e `agentic_iterative`, un modello alla volta, top_k 4, stesso prompt, ragionamento ("think") spento per i Qwen3, senza scrivere nel catalogo; memoria e swap del Mac campionati ogni 2 s. Risultati (giudizio di Claude sulle risposte, 18 confrontabili): **qwen2.5:7b** 10/18 corrette, mediana 13,7 s (`hybrid_reranked`) e 19,3 s (agentic), 4,5 GB in Ollama; **qwen3.5:9b** 14/18 ma 20,6 s e 23,7 s, picchi a 74 s, 8,2 GB in Ollama e swap fino a 9,6 GB (formato nvfp4/MLX, 7,6 GB su disco) → **scartato e cancellato**; **qwen3:8b** 14/18, mediana 13,4 s e 17,5 s, 4,8 GB in Ollama, risposte più brevi (~160 token contro ~215), JSON del pianificatore valido 12/12. Errori residui di qwen3:8b: S01-2 ed E01-4 solo senza Agentic, E09-2 (dimentica la maggiorazione STEM). Evidenza **E10**. Script e risultati grezzi della prova erano nella scratchpad di sessione, cancellati il 09/12 su richiesta di Simone: restano i numeri in E10. Proposta: passare a **qwen3:8b** come generatore unico, con `think` spento nel codice (oggi il motore non lo passa a Ollama) — da decidere con Simone prima del benchmark.
- **08/12/2026** — Dalla prova pilota: **N07 non era davvero senza risposta**. La Relazione della Banca d'Italia (p. 183, nota) dice che nel settore finanziario la vigilanza sull'uso dell'IA spetta a Banca d'Italia, Ivass e Consob, e i modelli rispondevano così. Riformulata in "Quale autorità italiana controlla il rispetto dell'AI Act per i sistemi di IA usati negli ospedali?" (risposta attesa: non è nei documenti; p. 183 resta come distrattore dichiarato). Rigenerato `test/dataset_tesi.csv`: cambiano solo domanda e risposta attesa di N07. Con la nuova formulazione qwen3:8b rifiuta correttamente senza Agentic, ma con Agentic cade nel distrattore: è una `unanswerable` difficile, come deve essere.
- **08/12/2026** — Simone ha scelto **`qwen3:8b`** come generatore unico (risposte, pianificatore e correzione di Agentic). Modifiche: `DEFAULT_LLM=qwen3:8b` (config, `docker-compose.yml`, `.env.example`); nuova variabile `OLLAMA_THINK` (default `false`) passata come `think` a ogni chiamata Ollama in `rag_engine/llm.py` (Ollama la accetta anche sui modelli senza ragionamento) ed esposta in `/status` insieme a `default_llm`; `benchmark_pipelines.py` ora usa `qwen3:8b` di default e salva nel manifest digest, formato e quantizzazione del modello Ollama (`generator_model_info`); README, DOCUMENTAZIONE, PIPELINE_ARCHITECTURE, `cascata-livelli.md` e il comando del benchmark qui sopra aggiornati. Non tocca ingestion, chunk o indici. Verifiche: `docker compose config --quiet` ok, `test_pipeline_core.py` 12/12 e `test_cascade.py` 8/8 ok, motore ricostruito (`/status`: `default_llm=qwen3:8b`, `ollama_think=false`), una domanda reale su `agentic_iterative` (S04-1) risponde correttamente con JSON del pianificatore valido. `qwen2.5:7b` cancellato da Ollama il 09/12.
- **08/12/2026** — Revisione della generazione prima del benchmark (modello `qwen3:8b` e ragionamento spento erano già impostati). **Trovato un difetto**: la chiamata a Ollama non fissava il contesto, e Ollama 0.40 ne usa ~2.048 token tagliando l'**inizio** del prompt, cioè le regole (prova diretta: prompt di 44.400 caratteri → 2.050 token valutati). Nel mini-dataset del 01/12 le 2 risposte visuali superavano il limite. Correzioni: (1) opzioni uguali per ogni chiamata Ollama (risposta, piano, correzione): `num_ctx` 8192, `temperature` 0, `seed` 2026, `num_predict` 1024, configurabili da `.env` (`OLLAMA_NUM_CTX`, `OLLAMA_TEMPERATURE`, `OLLAMA_SEED`, `OLLAMA_NUM_PREDICT`) e registrate nello snapshot del motore (`ollama_options`), quindi nel manifest di ogni run; identiche tra chiamate per non far ricaricare il modello. (2) Prompt di risposta **`grounded-citations-v2`**: risposta diretta in 1–2 frasi, numeri e unità esatti, niente conoscenze proprie, nei confronti il dato di ogni fonte, risposte parziali dichiarate, rifiuto con frase fissa "Non posso rispondere: l'evidenza non contiene questa informazione." (riconosciuta dal rilevatore del benchmark), blocchi "Analisi VLM" usabili come evidenza delle immagini. Test: `test_pipeline_core.py` 14/14 (2 nuovi) e `test_cascade.py` 8/8 ok, motore ricostruito. Prova reale con `hybrid_reranked`: N01 (Ardesia a 4 gruppi) → rifiuto corretto con la frase fissa; S01-3 (codice A09) → risposta vaga perché la riga A09 della tabella di p. 12 non è entrata nei 4 chunk: errore di **recupero**, non di generazione (caso da tenere per l'analisi degli errori). Aggiornati `TESI/cascata-livelli.md` e PDF.
- **08/12/2026** — Su decisione di Simone, tolte "tabella" e "tabelle" dalle parole che segnalano una domanda visiva (`VISUAL_MARKERS` in `rag_engine/pipelines.py`): le tabelle sono estratte come testo da TableFormer, quindi la parola da sola non deve far saltare Agentic e mandare pagine alla visione cloud (le domande `table` misurano la lettura delle tabelle come testo). Test aggiunto; `test_pipeline_core.py` + `test_cascade.py` 22/22 ok, motore ricostruito. Sulle 100 domande l'intento visivo scatta ora solo per E07-3 ("curve") ed E12-5 ("schermata"), entrambe `visual`; E06-5 non più.
- **09/12/2026** — Pulizia su richiesta di Simone: cancellati da Ollama `qwen2.5:7b` (4,7 GB; resta solo `qwen3:8b` come generatore, più `embeddinggemma:300m` non usato dal motore), i file temporanei della prova pilota (script, log, campioni di memoria, risposte grezze) e la riga di prova di S04-1 nel registro delle domande del progetto 2 (`query_runs`). Nel registro restano 3 domande di prova lanciate dall'altra sessione (A09 due volte, N01), non toccate.
- **09/12/2026** — **Passo 4 avviato: proposta dei chunk gold.** `annotate_golds.py suggest` sul progetto 2 (corpus `bf72e0b91f4a`, 10.319 chunk) → `test/gold_review.csv`: 88 domande con risposta (le 12 `unanswerable` non hanno gold), 531 candidati, testo dei chunk fino a 1.200 caratteri. Corretto lo script: con più pagine gold (compare, multihop) i 5 migliori candidati *complessivi* lasciavano scoperte delle pagine (C03, C04) o un intero documento (C10); ora prende i 5 migliori **per pagina gold**. Verificato: ogni pagina gold ha almeno un candidato. Prossimo: Simone segna `x` sui chunk che contengono la risposta → `apply` → `split_dataset.py`.
- **09/12/2026** — **Preselezione dei chunk gold** (su richiesta di Simone). Claude ha letto i candidati di `test/gold_review.csv` domanda per domanda e ha messo `x` sui chunk che contengono la risposta, con una colonna `nota` che spiega le scelte non ovvie: 141 chunk per 88 domande, ogni fonte gold delle `compare` coperta. Il campo `testo` ora contiene il chunk intero (l'anteprima di 1.200 caratteri tagliava il valore del 16/6 in E05-3). Aggiunto a mano un chunk che non era tra i 5 candidati (E07-4: pane 30 %, salumi 19 %, formaggi 13 %). Prova di `apply` su una copia: 88 domande aggiornate, dataset non toccato. **Da rivedere da Simone** prima di `apply` (nella tesi: "chunk gold proposti da LLM e verificati a mano"). Emersi dalla lettura, utili per Cap. 5.6: (a) 12 domande hanno la risposta **solo nell'immagine** (grafici, piante, schermate; nota `visual:`), e in E12-5 l'OCR della schermata non contiene il carattere né la dimensione; (b) **E06-1**, classificata `exact`, è di fatto visuale: le stelle della Tabella 1 AgID sono icone e la colonna "Stelle raggiungibili" è vuota nel testo estratto; (c) **E05-1**: l'OCR della Gazzetta rende "600" come "Soo", quindi il valore è recuperabile solo dalla pagina-immagine; (d) E02-1 e C02 citano anche lo 0,7 % corretto per il calendario, che è a p. 58, fuori dalle pagine gold (p. 57).
- **09/12/2026** — **Passo 4 chiuso: chunk gold applicati e divisione fatta.** Simone ha rivisto le `x` senza modifiche; controllo finale di Claude: 141 chunk, tutti presenti nel corpus del progetto 2, almeno uno per ciascuna delle 88 domande con risposta, ogni fonte gold coperta; i valori delle risposte attese sono nei chunk scelti (a volte scritti in lettere, es. "duecento", "sessantasei centodecimi", o calcolati, es. E09-2 6.571,11 × 1,2), tranne le domande visuali dichiarate. `apply` → `test/dataset_tesi.csv`: cambiata solo la colonna `gold_chunk_ids`. Decisioni (delegate da Simone): **E06-1** era già `visual` con `requires_visual` = true nel dataset (la nota precedente si riferiva alla sola etichetta del CSV di revisione), nessuna modifica; **E02-1 e C02**: tolto lo 0,7 % corretto per il calendario dalla risposta attesa, perché sta a p. 58, fuori dalla pagina gold, e la domanda chiede la crescita del Pil (0,5 %); così un sistema che recupera la pagina giusta non viene penalizzato per un dato che non c'è. `split_dataset.py` (seed 2026) → `test/dataset_tesi_split.csv`: 49 validation / 51 test, 9 e 11 documenti, nessun documento condiviso, 68 e 73 chunk gold. Prossimo: revisione di Simone delle 24 `llm_draft` (C01–C12, N01–N12; se cambiano fonti o pagine, rifare `suggest`/`apply` per quelle e la divisione), poi benchmark.
- **09/12/2026** — **Verifica delle 12 `unanswerable` (N01–N12)**, su richiesta di Simone. Ricerca per espressioni regolari su tutti i 10.319 chunk del progetto 2 (testo, tabelle e OCR delle figure), con sinonimi e varianti per ogni domanda, poi lettura dei chunk trovati. Esito: **nessuna delle 12 ha risposta nel corpus**. Distrattori confermati, già annotati nelle bozze: N01 il manuale ha solo PRO 2G e 3G (p. 5-6); N02 "Piscina - corsia singola" 12/22/28 € all'ora (Allegato B, p. 16), tariffa di concessione e non biglietto, "nuoto libero" assente; N03 gli azionisti compaiono solo come 3,4 % del valore distribuito (p. 17), nessuna quotazione; N04 solo soglie (2.000 m², 5 ettari, 5.000 m²), nessuna superficie regionale; N05 Castelmare: solo cenni generici alla mortalità (p. 1) e un titolo in bibliografia (p. 11); N06 Art. 69 senza importo; N07 nessun nome di autorità italiana per l'AI Act fuori dal settore finanziario (Banca d'Italia p. 183), nessuna legge italiana sull'IA (le "legge n. 132" del corpus sono del 2014, 2016 e 2018 e non riguardano l'IA); N08 "lasagne" assente; N09 l'Art. 20 rimanda al portale, le "tasse universitarie" a p. 50 sono del bando DiSCo Lazio, non UniBS; N10 Banca d'Italia p. 69 dà famiglie (6,3 milioni) e figli (10 milioni) ma nessun importo né spesa totale, quindi non si ricava nemmeno per calcolo; N11 "EPUB" assente nella guida di Writer (solo "e-book" generico, p. 410); N12 solo il referendum del 23/6/2016 (p. 7 e 111) e "l'effetto Brexit" (ISTAT p. 70), nessuna data di uscita.
- **09/12/2026** — **Simone ha rivisto le 24 domande proposte da Claude** (C01–C12, N01–N12) senza modifiche. `origin` = `human_edited` per tutte le 100 domande (aggiornati `ORIGIN_BY_SECTION` in `domande_to_csv.py` e la colonna nel dataset). Riportata in `domande.md` anche la correzione di E02-1 e C02 (tolto lo 0,7 % corretto per il calendario), così la sorgente e il dataset coincidono: rigenerando da `domande.md` si ottiene lo stesso `test/dataset_tesi.csv`, a parte i `gold_chunk_ids` (che vengono da `apply`). Fonti e pagine invariate, quindi gold e divisione restano validi; `test/dataset_tesi_split.csv` rigenerato solo per la colonna `origin`, assegnazione validation/test identica. **Dataset pronto per il benchmark.**
