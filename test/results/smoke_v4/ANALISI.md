# Quarta prova breve: confronto con la terza (09/12/2026)

La prova è identica alla terza: 14 domande, 8 pipeline, 1 ripetizione, prima qwen3:8b in locale e poi gpt-6-luna in cloud, serie separate. Cambia solo il codice: salita su rifiuto della cascata limitata a 1 passo (`CASCADE_REFUSAL_MAX_STEPS=1`), copertura lessicale nel trace del gate, niente riscaldamento con il generatore cloud. Valutazione manuale (Claude) in `qwen3_8b/valutazione_manuale.csv` e `gpt-6-luna/valutazione_manuale.csv`: per le risposte identiche alla terza resta il giudizio di allora, quelle cambiate sono state rilette.

## Esiti

| | qwen3:8b terza | qwen3:8b quarta | luna terza | luna quarta |
|---|---:|---:|---:|---:|
| Corrette (con rifiuti corretti) | 63/112 | 63/112 | 71/112 | 73/112 |
| Errate | 31 | 31 | 6 | 6 |
| Rifiuti su domanda con risposta | 0 | 0 | 17 | 18 |
| Parziali | 18 | 18 | 18 | 15 |
| Cascata corrette | 9/14 | 9/14 | 9/14 | 9/14 |

## Cosa si vede

1. **qwen è deterministico.** 110 risposte su 112 sono identiche alla terza prova. Cambiano solo le due della cascata su N05 e N07 (domande senza risposta): con la salita su rifiuto ora passano dal livello 1 al 2 e il rifiuto resta corretto. La pipeline è riproducibile: le differenze tra le prove si possono attribuire al codice.
2. **luna non è deterministico.** 101 risposte su 112 hanno un testo diverso, pur con lo stesso recupero (chunk recall identico). Il giudizio cambia però solo in 4 casi: E02-2 con rrf e reranker passa da parziale a corretta; E13-3 con adapt passa da errata a rifiuto; C04 con la cascata peggiora. Per la serie cloud il benchmark va quindi letto con cautela: una sola ripetizione misura anche la variabilità del modello (±2 risposte su 112 qui).
3. **La salita su rifiuto può peggiorare una risposta parziale.** C04 con luna: al livello 1 la risposta era parziale (25 crediti giusti, dato di Brescia dichiarato mancante con la frase di rifiuto). Il rifiuto ha fatto salire la cascata al reranker, i cui appunti non contengono i 25 crediti, e la risposta finale è diventata errata (20 crediti). Una risposta parziale che dichiara cosa manca viene trattata come un rifiuto pieno.
4. **Il costo è contenuto con il limite a 1 passo:** qwen cascata 8,3 → 8,5 s di media (massimo 12,4 → 20,4 s, N07), luna 3,1 → 3,5 s. Salite: qwen 2 (N05, N07), luna 3 (C04, N05, N07); nessuna è arrivata alla visione.
5. **Le domande senza risposta salgono comunque di un livello** (N05, N07 con entrambi i generatori): è il costo atteso della salita su rifiuto, che non sa distinguere "non c'è nel corpus" da "non l'ho trovato".

## Tempi e costi

- Somma delle latenze: qwen 19,0 → 17,6 min, luna 7,5 → 7,0 min (differenze di carico della macchina: rrf qwen 8,6 → 7,7 s senza modifiche al codice di rrf).
- Visione: ≈ 0,0012 $ per serie. Generazione con luna: ≈ 0,035 $ per 112 risposte.
- Riscaldamento: con luna ora viene saltato (nessun errore 400).

## Da decidere prima del benchmark

- ✅ Deciso dopo questa prova: la cascata sale solo sul rifiuto pieno (risposta che inizia con la frase di rifiuto). Il caso C04 non si ripete: il rifiuto parziale non fa più salire.
- `CASCADE_REFUSAL_MAX_STEPS` 1 o 2: si decide con la simulazione sulla validazione.

## Limiti

14 domande, 1 ripetizione, valutatore unico (Claude, non Simone).
