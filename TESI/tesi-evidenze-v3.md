# Evidenze per la tesi — v3

Registro delle osservazioni emerse durante lo sviluppo e le prove. Ogni voce indica **cosa** è stato osservato, **come** (fonte o prova) e **dove usarlo** nella tesi. Le prove qualitative non sono risultati sperimentali: servono come motivazione e come ipotesi da verificare nel Capitolo 5.

Ultimo aggiornamento: 9 dicembre 2026.

---

## 1. Escalation Cascade — prima prova reale

**Setup:** Docker locale, progetto `PRIMO` (2 documenti: `biglietto.pdf` e uno screenshot PNG), generatore `qwen2.5:7b` via Ollama, `top_k=4`, regola di arresto `heuristic_v1` (soglie non calibrate: 0.62 per `hybrid_rrf`, 0.52 per `hybrid_reranked`), nessuna chiave OpenAI.

| Domanda | Livelli eseguiti | Punteggio gate (soglia) | Stop | Esito risposta |
|---|---|---|---|---|
| "Qual è la data del viaggio indicata nel biglietto?" | hybrid_rrf | 0.7785 (0.62) | sufficient_evidence | il modello dice che la data non è presente |
| "Quali sono le politiche aziendali sulla sostenibilità energetica?" (**fuori corpus**) | hybrid_rrf | 0.7313 (0.62) | sufficient_evidence | rifiuto corretto del generatore |
| "Cosa si vede nello screenshot?" | hybrid_rrf, hybrid_reranked, selective_multimodal | 0.7392 / 0.6033 / — | visual_intent | descrizione corretta dello screenshot (via OCR) |

**Evidenza E1 — la regola euristica non distingue l'evidenza utile da quella inutile.**
Una domanda il cui argomento non esiste nel corpus ottiene 0.73, quasi quanto una domanda pertinente (0.78). Il gate dichiara "sufficiente" e la cascata si ferma al primo livello. Il rifiuto corretto arriva solo grazie al generatore.
- *Causa probabile:* E5 produce similarità coseno elevate (circa 0.7–0.9) anche tra testi poco correlati, e la confidence `heuristic_v1` dà peso 0.45 alla similarità densa. Su un corpus di 2 documenti qualsiasi frammento è "il più vicino".
- *Dove usarlo:* Capitolo 4.2–4.3, come motivazione della calibrazione; Capitolo 5 come baseline `heuristic_v1` da battere.
- *Da verificare:* su dataset reale, misurare AUROC e calibrazione (ECE) di `heuristic_v1` sulle domande senza risposta.

**Evidenza E2 — l'escalation visuale per intento funziona senza cloud.**
Con intento visivo ("screenshot") la cascata salta l'agente e va al livello visuale. Senza chiave OpenAI il sistema degrada esplicitamente (warning) e usa l'OCR della pagina, e la risposta è comunque corretta per uno screenshot ricco di testo.
- *Dove usarlo:* Capitolo 4.4 (uso controllato del cloud); Capitolo 5 come confronto "visuale locale (OCR)" vs "visuale cloud (VLM)".

**Evidenza E3 — costo dei livelli (indicativo, una sola esecuzione).**
`hybrid_rrf` impiega 0.04–0.16 s a caldo (3.1 s la prima volta, caricamento modelli); `hybrid_reranked` aggiunge circa 2.4 s su CPU; il livello visuale, solo OCR, circa 2.2 s. L'agente non è stato misurato in questa prova.
- *Dove usarlo:* Capitolo 4.1 (modello di costo). Va rimisurato con ripetizioni, separando l'avvio a freddo da quello a caldo.

---

## 1b. Corpus e ingestion — osservazioni del 1/12/2026

**Evidenza E4 — l'OCR "ufficiale" dei documenti storici è inaffidabile.**
La Gazzetta Ufficiale n. 73 del 19/06/1945, scaricata dal sito ufficiale, ha già uno strato di testo OCR, ma è molto rumoroso ("Pistituzione", "ItEGNO", "CONB1¾10NI"). Nella prova dello strumento di annotazione, la domanda sul prezzo dell'abbonamento ("L. 600", in una tabella della pagina 1) **non ha nessun frammento che contenga la risposta**: il dato si è perso nell'estrazione.
- *Dove usarlo:* Capitolo 2.1.1 (limiti dell'OCR) e 3.3.1 (controllo di qualità OCR); Capitolo 5.6 come classe di errore "OCR o parsing errato". È anche un caso naturale per il livello visuale (la risposta c'è nell'immagine della pagina, non nel testo).

**Evidenza E5 — costo offline dell'ingestion con Docling.**
Progetto di prova (2 PDF, 44 pagine): ingestion 240,5 s, embedding 21,3 s, indice visuale 4,8 s, totale 266,8 s; CPU del motore 328%, picco RAM 4,2 GB (Docker, Mac, CPU). Sono circa **5,5 s per pagina**: il corpus completo (1.982 pagine dei 12 PDF pubblici) richiederebbe circa 3 ore.
- *Dove usarlo:* Capitolo 4.1 / 5 come "costo offline" separato dalla latenza online (va riportato, ma non entra nel costo per domanda).
- *Correzione del 02/12:* i 5,5 s/pagina erano dominati dalla Gazzetta scansionata (≈11 s/pag). Sul campione di 10 pagine per ognuno dei 20 PDF (200 pagine, profilo `structure-v5`) la media è **3,09 s/pagina**, da 0,92 (AI Act, testo digitale semplice) a 6,86 (Gazzetta scansionata); fasi Docling: OCR 45 %, tabelle 29,5 %, layout 22 %. Stima corpus intero (~2.210 pagine): circa 2 ore. Disco: ~0,4 MB/pagina, quasi tutto immagini di pagina. Report: `test/results/ingestion_prove/20261202T131753Z-b19106/report.md`.
- *Corpus completo (02/12, profilo `structure-v5`, due run per il crash di E7):* 20/20 documenti pronti, 0 falliti, 0 fallback PDFium, 0 finestre Docling fallite; **2.213 pagine in 1 h 58 min di Docling + chunking (3,20 s/pagina)**, embedding E5 di 10.319 chunk 11 min 09 s, indice visuale CLIP 3 min 52 s: circa **2 h 13 min** di preparazione effettiva (escluse le ~13 min perse con il crash). 10.319 chunk (≈ 4,7 per pagina): testo 7.847, tabelle 1.178, figure 922, note 280, OCR 92; 48 pagine sostituite dall'OCR adattivo; 3 chunk "sospetti" su tutto il corpus. Fasi Docling (seconda run): OCR 44,5 %, layout 28 %, tabelle 22,5 %. Disco del progetto: 946 MB. CPU media del motore ≈ 364 %. Log: `/data/projects/2/ingestion_logs/20261202T141910Z-b63afc.jsonl` (documenti 1–11) e `20261202T162445Z-066677.jsonl` (12–20 e indici); report in `test/results/ingestion/20261202T162445Z-066677/` e `20261202T141910Z-b63afc/` (prima run, rigenerato dal log).

**Evidenza E7 — Docling su CPU: memoria e conversione a finestre.**
Docling tiene in RAM le immagini di tutte le pagine della conversione corrente: misurati ≈ 2,5 GB di base + ≈ 250 MB per pagina (5 pagine 3,0 GB; 10 pagine 4,1 GB; 15 pagine 5,4 GB); 30 pagine della guida LibreOffice superano la memoria del container Docker (7,6 GB) e il processo viene terminato (exit 137). Con finestre di 8 pagine il picco resta ≈ 4,5 GB indipendentemente dalla lunghezza del PDF (5 finestre consecutive, nessun accumulo). Senza questa misura i PDF da 242–515 pagine del corpus non sarebbero elaborabili.
- *Aggiornamento 02/12 (run completa):* le finestre non bastavano da sole. Dentro un PDF lungo l'RSS saliva comunque di ≈ 10 MB/pagina (guida LibreOffice: 3,3 GB a pagina 1 → 5,9 GB a pagina 272) perché la memoria liberata da Python non tornava al sistema (frammentazione glibc); a pagina 272 il kernel della VM Docker (8 GB) ha terminato il motore. Con `malloc_trim(0)` dopo ogni finestra e `MALLOC_ARENA_MAX=2` l'RSS alle stesse pagine resta piatto a 1,1–1,5 GB (istantanee per finestra). Il picco *campionato* della guida LibreOffice risulta comunque 7,7 GB: è la somma degli RSS del processo e dei sottoprocessi Tesseract, che conta più volte le pagine condivise, quindi sovrastima; non va riportato come picco reale. La run interrotta ha mostrato anche un secondo requisito: la ripresa deve essere per documento (profilo salvato per file), altrimenti un crash costringe a ripetere ore di lavoro.
- *Dove usarlo:* Capitolo 3.3 (ingestion) come vincolo pratico del local-first su hardware consumer.

**Evidenza E8 — difetti di ingestion trovati con l'audit e corretti prima della run.**
(a) chunk troppo piccoli (media 156 caratteri, 185 titoli come chunk isolati su 1.292) perché il chunker spezzava le unità lunghe ma non univa quelle corte → profilo `structure-v5`: fusione per sezione e pagina fino a 1.000 caratteri con il titolo in testa (UniBS: da ~1.100 a 147 chunk, mediana 788 caratteri); (b) testo capovolto senza senso nella Gazzetta: Docling applica la rotazione stimata da Tesseract (OSD) a ogni ritaglio senza guardare la confidenza (0,72 sul ritaglio errato) → rotazione solo con confidenza ≥ 5; (c) indici etichettati `document_index` scartati in silenzio → trattati come tabelle; (d) logo d'intestazione indicizzato come figura su 28 pagine su 28 → figure identiche su ≥ 3 pagine scartate; (e) tabelle spezzate in pezzi con la sola intestazione o soli separatori → divisione per righe con intestazione ripetuta.
- *Dove usarlo:* Capitolo 3.3 (scelte di chunking motivate da dati) e 5.6 (limiti: la qualità del parsing condiziona tutte le pipeline allo stesso modo).

**Evidenza E6 — granularità dei frammenti.**
Gli stessi 44 pagine producono 1.292 chunk (circa 29 per pagina): Docling divide in unità strutturali piccole (paragrafi, voci di elenco, celle) prima del chunking a 1.000 caratteri. Più frammenti significano più "distrattori" per il retrieval, ma anche evidenza più precisa.
- *Da verificare:* distribuzione della lunghezza dei chunk sul corpus completo; eventuale effetto su Recall@k con top_k=4.
- *Aggiornamento 02/12:* superata dal profilo `structure-v5` (vedi E8a): sul campione di 200 pagine 980 chunk (≈ 4,9 per pagina).

**Evidenza E9 — occupazione su disco: l'indice è in scala, il resto è cache (02/12/2026).**
Il progetto del corpus completo occupa 946 MB contro ~80 MB di PDF (≈ 12×), ma l'indice che serve al recupero è una piccola parte:

| Componente | Peso | Quota |
|---|---:|---:|
| Immagini di pagina JPEG (2.213, ~300 KB l'una, `images_scale=2`) | 676 MB | 71 % |
| Tabelle (md/html/csv/json + ritagli) | 81 MB | 9 % |
| Output Docling grezzo (`canonical/*.json`) | 75 MB | 8 % |
| Ritagli delle figure | 69 MB | 7 % |
| **Indice vero**: catalogo SQLite con BM25 (29 MB) + vettori E5 (16 MB) + indice CLIP (9 MB) | **54 MB** | **6 %** |

L'indice (≈ 0,7× il corpus) è nella norma dei motori di ricerca (0,5–1,5× il testo). Il resto sono artifact intermedi tenuti per anteprima, livello visuale e verificabilità, tutti rigenerabili dal PDF.
- *Come scalerebbe un'azienda con GB di documenti:* (1) **disco**: immagini di pagina generate al volo dal PDF (PDFium ≈ 50 ms/pagina) solo per le poche pagine inviate al livello visuale, oppure a risoluzione ridotta e solo per pagine con figure/tabelle, o su storage a oggetti; JSON grezzo eliminato dopo il chunking. (2) **tempo, il vero collo di bottiglia**: a 3,2 s/pagina su CPU un milione di pagine richiede ≈ 37 giorni su un portatile → GPU per Docling, worker in parallelo, percorso veloce (PDFium) per i PDF digitali puliti e Docling/OCR solo per scansioni e pagine complesse (qui l'OCR pesa il 45 % del tempo anche su PDF digitali). (3) **vettori**: 10 mila chunk = 15 MB, 10 milioni = 15 GB → quantizzazione int8/binaria e un database vettoriale (pgvector, FAISS, Qdrant). (4) **ingestion incrementale** (già presente: si rielabora solo ciò che cambia).
- *Dove usarlo:* Capitolo 5.6 (limiti) o conclusioni, paragrafo "scalabilità", con la tabella. Messaggio: la parte che serve al recupero è il 6 % del disco; il costo vero è il parsing/OCR su CPU, non lo spazio. Non si modifica ora: il corpus è congelato e cambiare le immagini cambierebbe l'indice visuale.

**Evidenza E10 — scelta del modello generatore: prova pilota (08/12/2026).**
Stesse 12 domande del dataset (fact, table, multihop, calcolo, perché, compare, unanswerable) su `hybrid_reranked` e `agentic_iterative`; un modello alla volta in Ollama, top_k 4, stesso prompt `grounded-citations-v1`, ragionamento spento per i Qwen3; Mac M-series 16 GB con la VM Docker (7,65 GB) accesa. Giudizio di Claude sulle 18 risposte confrontabili (escluse quelle uguali per tutti e N07, riformulata durante la prova).

| Modello | Formato | Corrette | Mediana reranked | Mediana agentic | Picco | Memoria Ollama | Token in uscita (mediana reranked) |
|---|---|---:|---:|---:|---:|---:|---:|
| qwen2.5:7b | GGUF Q4_K_M, 4,7 GB | 10/18 | 13,7 s | 19,3 s | 31 s | 4,5 GB | 214 |
| qwen3.5:9b | nvfp4 (MLX), 7,6 GB | 14/18 | 20,6 s | 23,7 s | 74 s | 8,2 GB | 372 |
| qwen3:8b | GGUF Q4_K_M, 5,2 GB | 14/18 | 13,4 s | 17,5 s | 33 s | 4,8 GB | 165 |

- Errori tipici di qwen2.5:7b: riga sbagliata in tabella (S01-2), maggiorazione inventata nel calcolo (E09-2), attribuzione sbagliata tra fonti (C01 con Agentic). qwen3.5:9b sbaglia la soglia "oltre 5 ettari" (S04-1) e satura la memoria (swap fino a 9,6 GB). qwen3:8b: qualità come il 9b, costo come il 7b; dimentica la maggiorazione STEM in E09-2.
- Il pianificatore di Agentic produce JSON valido 12/12 con tutti e tre; con Agentic migliorano soprattutto le domande "perché" e le tabelle (E01-4, S01-2), a conferma del ruolo del livello 3.
- *Limiti:* 12 domande, una ripetizione, giudizio non cieco di Claude; swap del Mac già alto all'avvio (4–5 GB). È un criterio di scelta, non un risultato. Le risposte grezze non sono state conservate (cancellate il 09/12).
- *Dove usarlo:* Capitolo 5.3 (sistemi confrontati: perché quel generatore) e 5.6 (limiti hardware: con 16 GB il generatore locale deve stare sotto ~5 GB).

**Evidenza E11 — prove brevi del 09/12: misure corrette prima del benchmark.**
Tre prove su 14 domande × 8 pipeline (`test/results/smoke_v2/`, `smoke_v3/`). Correzioni emerse e applicate:
- *Tempi:* il primo item di ogni pipeline pagava il caricamento del modello e la cache KV di Ollama faceva sembrare la cascata 2–3 volte più veloce (stesso prompt della pipeline precedente). Ora l'ordine è "pipeline per pipeline" con una domanda di riscaldamento non misurata per pipeline, e i tempi interni di Ollama sono registrati separati (caricamento, lettura del prompt, scrittura). Con un generatore cloud il riscaldamento si salta.
- *Costo della visione:* token e costo di gpt-6-luna registrati per ogni chiamata. La prima stima (0,0024 $) non tornava con il pannello OpenAI (0,0027 $) perché mancavano le scritture in cache (0,125 $/M token); aggiunte, ora coincide (0,002728 $). Dopo le correzioni sotto: 8 chiamate e 11 immagini su 14 domande, ≈ 0,00015 $ a chiamata.
- *Evidenza visiva inutile:* la visione mandava figure non pertinenti. Ora il VLM chiude con `ESITO: SUFFICIENTE|PARZIALE|INSUFFICIENTE`; con INSUFFICIENTE le immagini si scartano e si risponde con il testo (7 scarti su 8 nella terza prova). Le pagine CLIP si mandano solo con intento visivo esplicito; senza intento si mandano solo le figure delle pagine già trovate dal testo (immagini da 36 a 11 nella verifica senza chiave).
- *Simulazione offline:* considerava la visione solo con intento esplicito, mentre il motore la usa anche dopo il fallimento dei livelli testuali (`intent_or_failure`, segnalato da Simone). Corretta; l'equivalenza per il livello visuale è dichiarata come approssimazione (4.1).
- *Giudice:* la rubrica v2 valuta tre cose separate: correttezza, errori aggiuntivi (precisione) e fedeltà all'evidenza. Giudice finale Claude Sonnet 5.5 con Message Batches (−50 %), validato sulle 60 annotazioni di Simone.
- *Dove usarlo:* 5.2–5.4 (protocollo di misura), 5.6 (limiti: una sola misura per prova breve).

**Evidenza E12 — il generatore locale è il primo collo di bottiglia (terza prova, 09/12).**
Stesso recupero, cambia solo il generatore: qwen3:8b (locale) contro gpt-6-luna (cloud, risultati separati). Valutazione manuale di Claude in `test/results/smoke_v3/*/valutazione_manuale.csv`.

| | qwen3:8b | gpt-6-luna |
|---|---:|---:|
| Corrette (con rifiuti corretti) | 63/112 | 71/112 |
| Errate | 31 | 6 |
| Rifiuti su domanda con risposta | 0 | 17 |
| Durata della run | ≈ 20 min | ≈ 7,6 min |
| Generazione per risposta | 8,1 s | 2,8 s |

- qwen sbaglia leggendo evidenza giusta (calcolo STEM in E09-2, primo e secondo gruppo invertiti in E13-1, regola del 100 % presentata come generale in E10-2); luna no.
- Quando il dato manca, luna rifiuta (come chiede il prompt) e qwen inventa: i 17 rifiuti di luna sono fallimenti di recupero, non di lettura.
- Con qwen la generazione è ≈ 80 % del tempo (≈ 3,5 s lettura del prompt a ≈ 450 token/s, ≈ 3,6 s scrittura a ≈ 32 token/s). Recupero, reranker e visione costano uguale con i due generatori → le latenze delle pipeline vanno riportate scomposte.
- *Limiti:* 14 domande, una ripetizione, valutatore unico.
- *Dove usarlo:* 5.5 (analisi di sensibilità al generatore), 5.6 (errori: lettura contro recupero).

**Evidenza E13 — dove si perde il dato: il recupero, per pipeline (terza prova).**
- Su 14 domande le 8 pipeline si riducono a 4 comportamenti di recupero: `adaptive_selective` sceglie sempre `dense_naive` (14/14), `escalation_cascade` si ferma sempre al livello 1 `hybrid_rrf` (14/14), `agentic_iterative` e `selective_multimodal` recuperano gli stessi chunk di `hybrid_reranked`.
- Mancate comuni a tutte (E01-8, E02-2: chunk recall 0 ovunque): limite del corpus o della formulazione. Mancate specifiche: E04-4 (bm25 e denso no, ibrido sì), E13-3 (solo bm25; la fusione RRF perde il chunk), E10-2 (solo il denso), C04 (solo rrf). Nessun metodo vince sempre.
- Chunk recall medio 0,56–0,60: circa il 40 % dei chunk giusti non arriva al generatore, qualunque sia il generatore.
- *Dove usarlo:* 5.5–5.6 (analisi degli errori per tipo di recupero).

**Evidenza E14 — il gate euristico satura; copertura e salita su rifiuto non bastano (09/12).**
- `heuristic_v1` al livello 1 vale sempre ≥ 0,725 contro una soglia di 0,62: la similarità densa del nostro E5 sta tra 0,85 e 0,94 e satura la sua componente, reranker assente (+0,125 fisso) e 4 chunk (+0,15 fisso). Non separa i casi: E02-2 (recall 0) ha 0,884, E13-1 (recall 1) ha 0,849. Conferma E1 e H3 con il corpus vero.
- Aggiunti due segnali: copertura lessicale dei termini della domanda (feature per la calibrazione) e salita su rifiuto (`CASCADE_REFUSAL_ESCALATION`). Sulle 14 domande la copertura separa poco (E01-8 copertura 1,00 con recall 0) e la salita su rifiuto non cambia le corrette (qwen 9 → 9, luna 8 → 8), aumentando la latenza (qwen da 8,4 a 13,5 s). Cause: le domande senza risposta salgono inutilmente fino alla visione; i livelli 1–3 condividono lo stesso insieme di candidati ibridi, quindi un livello più alto raramente trova ciò che il primo ha perso; luna rifiuta con parole diverse dalla frase imposta.
- Limite alle salite per rifiuto (`CASCADE_REFUSAL_MAX_STEPS`, default 1): qwen 9/14 con latenza media 10,2 s (massima 21,6 s) contro 13,5 s (45,5 s) senza limite; luna 8/14, 4,3 s contro 5,8 s. Il controllo su numeri e citazioni peggiora qwen (8/14) per i falsi allarmi sui calcoli.
- **Ritaratura heuristic_v2 (09/12):** la confidence satura con E5 e rende "sufficiente" il 100% delle evidenze in tutte le pipeline adattive. Ritarate su validation solo normalizzazione e soglie; AUROC rrf 0,51 → 0,63, dense 0,64 → 0,74, reranked 0,69 → 0,73. Il livello 2 della cascata non recupera ciò che il livello 1 perde (stesso insieme di candidati: gold in 8 di 22 domande per entrambi). *Dove usarlo:* 3.x (taratura sul validation, perché due soglie), 5.6 (limite dei livelli non diversi).
- Quarta prova (dal vivo, con il limite a 1): qwen identico (110/112 risposte uguali, cascata 9/14 in entrambe); luna cambia il testo di 101 risposte su 112 con lo stesso recupero (non deterministico) ma il giudizio solo in 4. In C04 la salita su rifiuto parte da una risposta parziale e porta a una risposta errata: salire su un rifiuto parziale può peggiorare.
- *Dove usarlo:* 4.3 (perché la regola va calibrata e perché i livelli devono essere diversi tra loro), 5.6 (limiti della cascata). Da validare sul benchmark completo.

**Corpus della tesi (scaricato il 1/12/2026):** 12 PDF pubblici in `CORPUS_TESI/esterni/`, 1.982 pagine in totale: ISTAT Rapporto annuale 2025 (242), Banca d'Italia Relazione annuale 2025 (228), Costituzione (72), AI Act IT (144), Gazzetta Ufficiale 1945 n. 73 (16), AgID Linee guida open data (148), CREA Linee guida alimentazione 2018 (231), UniBS Regolamento didattico 2026 (28), LazioDisco Bando DSU 2026/27 (72), INPS Libretto Giovani (49), Piano protezione civile Piacenza 2024 (237), LibreOffice Guida Writer 3.6 (515); il 2/12 aggiunto L'Europa in 12 lezioni, Commissione europea, ed. 2017 (116), totale 13 PDF e 2.098 pagine. Più 7 documenti sintetici scritti da Simone con un LLM in `CORPUS_TESI/sintetici/` → riportare i risultati anche separati per origine.

---

## 2. Correzioni emerse rileggendo la tesi (v1 → v3)

| # | Affermazione originale | Problema | Correzione |
|---|---|---|---|
| T1 | La ricerca vettoriale "eccelle nel trovare parole chiave" (1.4) | È il contrario: il dense retrieval è debole su termini esatti | Motiva BM25 e il retrieval ibrido (2.3.2) |
| T2 | Memory mapping "permette indici più grandi della RAM" (3.2.1) | La ricerca esatta legge comunque tutti i vettori | Dichiarare il limite; un indice ANN va trattato come lavoro futuro |
| T3 | File `embeddings.npy`, `chunks.json`, manifest a timestamp | Appartengono al vecchio sistema | Ora `vectors.npy` + `row_ids.json` + catalogo SQLite; versionamento con SHA-256 |
| T4 | Il "cuore" del sistema è un router agentico LLM (2.4) | In contraddizione con il nuovo contributo | L'agente è un livello della cascata |
| T5 | "Totale riservatezza", "perdita trascurabile", "stato dell'arte", "fino a 10x" | Affermazioni assolute o non misurate | Riformulate in modo qualificato |
| T6 | Formule e variabili come immagini | Perse nell'esportazione PDF | Riscritte come testo; in Docs usare l'editor di equazioni |
| T7 | Frasi "nel sistema attuale / è stato riprogettato" | Tono da changelog | Descrivere il sistema proposto in modo diretto |

---

## 3. Fatti verificati nel codice (da citare con precisione)

- **Chunking:** `RecursiveCharacterTextSplitter`, `chunk_size=1000`, `chunk_overlap=200`, separatori `\n\n`, `\n`, `. `, `; `, spazio. L'intestazione delle tabelle viene ripetuta in ogni frammento.
- **Chunk ID:** SHA-256 di documento, profilo di ingestion, posizione, pagina, sezione, modalità, bbox e testo.
- **Versione del corpus:** hash del profilo di ingestion e, per ogni documento, di percorso, SHA-256, parser e stato.
- **Docling:** `do_ocr=True`, `do_table_structure=True`, `generate_picture_images=True`, `images_scale=2.0`; versione fissata (default 2.125.0); fallback su PDFium.
- **Gate OCR per pagina:** si riprova con OCR se il testo ha meno di 40 caratteri, meno di 3 parole, meno del 28% di caratteri alfabetici o più del 50% di simboli. Il testo OCR viene adottato solo se il punteggio di qualità supera l'originale di almeno 0.12. Ogni decisione è salvata in `ocr_quality.json`.
- **Retrieval:** pool di reranking di 16 candidati; RRF con k=60; contesto massimo 18.000 caratteri; da 2 a 6 pagine visive (adaptive-k sul distacco tra punteggi: gap ≥ 0.18 con punteggio normalizzato ≤ 0.55).
- **Agente:** al massimo 3 sotto-domande e 1 solo ciclo correttivo.
- **Telemetria:** la RAM registrata è un'istantanea RSS, **non il picco**; la CPU è quella del solo motore e **non include Ollama**.
- **Citazioni:** la verifica automatica controlla solo che gli ID citati esistano, **non** che la frase sia supportata dal frammento.
- **Docker:** la cartella dei documenti è montata in lettura e scrittura, non in sola lettura.

---

## 4. Evidenze dalla letteratura 2025–2026 (da verificare prima di citare)

Fonte: ricerca del 26/11/2026, dettagli in `TESI/ricerca/reports/Novità RAG adattivo 2026.md`. Quasi tutti sono preprint.

- **Segnali semplici bastano, se calibrati:** Moskvoretskii et al., ACL 2025 (arXiv 2501.12835). Su 35 metodi di adaptive retrieval, segnali di incertezza semplici eguagliano metodi complessi a costo inferiore. → Supporta E1: serve calibrazione, non un router complesso.
- **Controllo obbligatorio:** "Beyond the Query" (arXiv 2609.12437): i segnali di retrieval non battono sempre un router che guarda solo la domanda. → Aggiungere un router solo-domanda tra le baseline (4.5).
- **Precedenti diretti della cascata:** RASER (arXiv 2606.02488), che ottiene F1 pari al baseline con il 41–49% dei token; "The Coverage Illusion" (arXiv 2605.27220), dove solo il 27.8% delle query reali ha avuto bisogno di escalation.
- **Gate logistico calibrato sulle feature di retrieval:** RegimeAbstain (arXiv 2609.22056); gating del reranker per singola query (arXiv 2609.22880): salta il 51% delle chiamate con −1.2 punti di qualità.
- **Soglie per stadio con controllo d'errore:** BalanceRAG (arXiv 2605.20084).
- **Metriche qualità/costo:** RouteLLM (PGR, APGR, CPT); cascade routing di Dekoninck et al. (arXiv 2410.10347).
- **CLIP debole sulle pagine di documento:** su ViDoRe v1, Jina-CLIP ottiene 17.7 nDCG@5, contro 65.5 di BM25 sull'OCR e 81.3 di ColPali. → Giustifica "prima il testo" e CLIP solo come preselezione.
- **Adaptive-k visuale:** ViSAR (arXiv 2609.02486). Citarlo come lavoro correlato; l'euristica del sistema non ne è una riproduzione.
- **Modelli decisionali tipo Jev:** nessun paper; seguono il nome dell'opzione invece della definizione (arXiv 2609.26758: AUC da 93.8% a 23.2%). Usarli al più come condizione cloud separata.

---

## 5. Ipotesi da verificare nel Capitolo 5

- **H1:** con la regola calibrata, la cascata raggiunge una qualità vicina ad Agentic sempre attivo con meno latenza e meno token.
- **H2:** la regola basata sull'evidenza batte un router solo-domanda e un router casuale con lo stesso tasso di arresto.
- **H3:** `heuristic_v1` è mal calibrata (vedi E1): AUROC basso sulle domande senza risposta.
- **H4:** il livello visuale migliora le domande visive senza aumentare il costo di quelle testuali.
- **H5 (09/12):** a parità di recupero, un generatore più forte riduce soprattutto le risposte errate (E12); gli errori che restano dipendono dal recupero (E13).

---

## 6. Cose ancora da fare (stato software)

- [x] Pipeline `escalation_cascade` con traccia per livello (feature, punteggio, decisione)
- [ ] Dataset di 100 domande italiane (scritte, in `test/dataset_tesi.csv`) con chunk corretti, diviso in validation e test (mancano chunk gold e divisione)
- [x] Script di simulazione offline della cascata (curva qualità/costo, oracolo; politica visuale e salita su rifiuto come nel motore)
- [ ] Gate logistico calibrato (`CASCADE_GATE_MODEL`)
- [x] Router di controllo: solo-domanda e casuale (in `simulate_cascade.py`)
- [ ] Giudice LLM (Claude Sonnet 5.5 con Message Batches, rubrica v2), validato sulle 60 annotazioni di Simone (codice pronto, da lanciare)
- [ ] Analisi statistica: intervalli bootstrap, McNemar/Wilcoxon, correzione Holm
