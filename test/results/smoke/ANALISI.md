# Prova breve del benchmark — 09/12/2026

**Run:** `pipelines_20261209_130801/` (manifest, 112 tracce JSON complete, `results.csv`, `summary.json`), `console.log` (output completo), `dataset_smoke.csv`, `git_state.txt` (commit del codice: `753b696`, albero pulito), `run_smoke.sh` (comando usato; la chiave OpenAI è stata incollata in un prompt nascosto e non è salvata in nessun file: verificato con una ricerca nei risultati).

**Impostazioni:** progetto 2 (corpus `bf72e0b91f4a`), 14 domande del **validation** (2 per categoria: E04-4, E10-2 fact; E02-1, E08-2 exact; E09-2, E13-3 multihop; S01-2, E02-2 table; E01-8, E13-1 visual; C01, C04 compare; N05, N07 unanswerable), 8 pipeline, 1 ripetizione, `qwen3:8b` (think spento), top-k 4, visione cloud `gpt-6-luna` attiva. 112/112 risposte senza errori. Nessun giudice: le metriche qui sotto sono automatiche.

| Pipeline | Eseguita | Fonte | Pagina | Chunk recall | nDCG | F1 token | Risp./astensione | Immagini | Latenza media (s)* |
|---|---|---|---|---|---|---|---|---|---|
| `bm25_only` | bm25_only | 0.96 | 0.57 | 0.56 | 0.38 | 0.28 | 1.00 | 0 | 8.8 |
| `dense_naive` | dense_naive | 0.96 | 0.61 | 0.56 | 0.44 | 0.28 | 0.93 | 0 | 8.6 |
| `hybrid_rrf` | hybrid_rrf | 0.96 | 0.64 | 0.58 | 0.51 | 0.27 | 0.93 | 0 | 7.2 |
| `hybrid_reranked` | hybrid_reranked | 0.96 | 0.69 | 0.60 | 0.55 | 0.28 | 0.93 | 0 | 9.5 |
| `agentic_iterative` | agentic_iterative | 0.96 | 0.69 | 0.60 | 0.52 | 0.28 | 0.93 | 0 | 13.9 |
| `adaptive_selective` | dense_naive | 0.96 | 0.61 | 0.56 | 0.44 | 0.28 | 0.93 | 0 | 4.5 |
| `escalation_cascade` | hybrid_rrf | 0.96 | 0.64 | 0.58 | 0.51 | 0.27 | 0.93 | 0 | 4.6 |
| `selective_multimodal` | hybrid_reranked, selective_multimodal | 0.96 | 0.69 | 0.60 | 0.55 | 0.25 | 0.86 | 36 | 12.5 |

\* Latenza **non valida** per il confronto: vedi problema 1.

## Problemi trovati e corretti (prima del benchmark completo)

1. **Latenza falsata dalla cache di Ollama.** Il benchmark girava per domanda (tutte le pipeline sulla domanda 1, poi sulla 2…). Quando una pipeline ricostruisce lo stesso prompt della precedente, Ollama riusa il prompt già calcolato: la cascata (ferma al livello 1 = stesso prompt di `hybrid_rrf`) e `adaptive_selective` (sempre `dense_naive`) generano in 2,6–6,5 s invece di 6,2–10,7 s, con risposte e token identici. **Correzione:** `test/benchmark_pipelines.py` ora gira per pipeline (ripetizione > pipeline > domanda), così due richieste consecutive non hanno mai lo stesso prompt; l'ordine è registrato nel manifest (`execution_order`).
2. **Rilevatore di rifiuto troppo largo.** Contava come rifiuto ogni risposta con "l'evidenza non contiene", anche le risposte parziali che il prompt chiede di dichiarare (C04: risposta su DiSCo, "non contiene" su Brescia) → 7 falsi rifiuti. **Correzione:** rifiuto = formula di rifiuto nelle prime 12 parole. Ricalcolato su questa run: errori di rispondibilità da 1–2 a 0 per pipeline, tranne `selective_multimodal` (1, E13-3: rifiuto vero ma sbagliato). Il CSV della run resta con il valore originale (dati grezzi non modificati).

## Cosa si vede (14 domande: solo indicazioni, nessuna conclusione)

- **Visione cloud funzionante:** `selective_multimodal` è andata alla visione su 8/14 domande (tutte per "figura sulla pagina dell'evidenza"), 36 immagini, 2–6 s per chiamata, 1.000–4.000 token in entrata e 85–390 in uscita. Nessuna chiamata degradata o fallita.
- **E13-1 (visual):** solo `selective_multimodal` (con visione), `bm25_only`, `dense_naive` e `adaptive_selective` rispondono giusto (S&D, 189); `hybrid_rrf`, `hybrid_reranked`, `agentic_iterative` e la cascata invertono primo e secondo gruppo.
- **E02-2 (table): la visione peggiora la risposta.** Il VLM dichiara "evidenza visuale insufficiente", ma le figure non pertinenti restano nell'evidenza e qwen3:8b risponde "non sono ripartiti" (sbagliato; le pipeline testuali dicono giusto +3,3 %). Proposta da decidere: se il VLM dichiara l'evidenza insufficiente, scartare l'evidenza visuale.
- **E01-8 (visual):** nessuna pipeline recupera la pagina gold (p. 85); anche la visione riceve pagine sbagliate. Errore di recupero, non di lettura.
- **E09-2:** tutte dimenticano la maggiorazione STEM del 20 % (come nella prova pilota).
- **Unanswerable (N05, N07):** rifiuto corretto in 8/8 pipeline.
- **Cascata e adaptive:** con la regola non tarata la cascata si ferma sempre al livello 1 e `adaptive_selective` sceglie sempre `dense_naive`: atteso prima della calibrazione sul validation; la simulazione offline (passi 8–9) usa le risposte delle singole pipeline.

## Correzioni applicate dopo l'analisi (09/12)

1. **Scarto dell'evidenza visuale insufficiente** (caso E02-2): il VLM chiude con `ESITO: SUFFICIENTE | PARZIALE | INSUFFICIENTE`; con `INSUFFICIENTE` si risponde col solo testo. Non ancora provato con chiamate vere.
2. **Riscaldamento per blocco di pipeline** (senza chiave, nessun costo) e **tempi interni di Ollama** per riga: caricamento, lettura del prompt, generazione.
3. **Token e costo della visione** registrati a parte (`vision_*`, `vision_cost_usd`), listino gpt-6-luna nel manifest.

## Costo della visione in questa prova (stima iniziale: 0,10 $ input / 0,50 $ output per 1M token)

| Domanda | Categoria | Immagini | Token input | Token output | Costo $ |
|---|---|---|---|---|---|
| E01-8 | visual | 4 | 1.776 | 174 | 0,00027 |
| E02-2 | table | 3 | 1.161 | 311 | 0,00027 |
| E10-2 | fact | 6 | 1.392 | 161 | 0,00022 |
| E13-1 | visual | 6 | 3.231 | 85 | 0,00037 |
| E13-3 | multihop | 5 | 4.054 | 93 | 0,00045 |
| C01 | compare | 4 | 1.615 | 165 | 0,00024 |
| C04 | compare | 3 | 1.012 | 387 | 0,00030 |
| N05 | unanswerable | 5 | 1.753 | 134 | 0,00024 |
| **Totale** | | 36 | 15.994 | 1.510 | **0,0024** |

Media 0,0003 $ per domanda con visione, circa 440 token per immagine.

**Confronto col pannello OpenAI (Simone, 09/12):** token identici (input 15.994, output 1.510), costo **0,0027 $** e non 0,0024 $. Il pannello mostra che 14.961 token di input sono stati **scritti in cache**, voce che il listino fattura a 1,25 volte l'input (0,125 $ per 1M); solo 1.033 erano input normali. Ricalcolo: 1.033 × 0,10 + 14.961 × 0,125 + 1.510 × 0,50 = **0,00273 $**, uguale al pannello. Costo per domanda con visione: **≈ 0,00034 $**. Il benchmark ora include la scrittura in cache: usa il numero riportato dall'API se presente, altrimenti conta come scrittura tutto l'input non letto dalla cache (limite alto: 0,00275 $ qui, +0,9 %), e salva l'usage grezzo di ogni chiamata. In questa run i token della visione sono quelli di `retrieval_*` di `selective_multimodal` (nessun pianificatore in quella pipeline); l'output comprende i token di ragionamento, non ancora separati.
