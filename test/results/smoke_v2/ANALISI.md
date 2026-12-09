# Seconda prova breve — 09/12/2026, dopo le correzioni

Identica alla prima (`test/results/smoke/`): 14 domande del validation (2 per categoria), 8 pipeline, 1 ripetizione, progetto 2 (corpus `bf72e0b91f4a`), qwen3:8b, visione gpt-6-luna. Cambia solo il codice: scarto dell'evidenza visuale dichiarata insufficiente, riscaldamento per pipeline, tempi interni di Ollama, token e costo della visione. Il codice non committato è in `code_diff.patch`, HEAD in `git_state.txt`.

Run: `pipelines_20261209_145940/` (manifest, 112 trace, CSV, riepilogo), `console.log`. Durata ≈ 21 minuti, 112/112 risposte, nessun errore. La chiave non compare in nessun file.

## Tabella (solo metriche automatiche; il giudice non è ancora stato usato)

| Pipeline | Pagina | Chunk | nDCG | F1 | Rispondibilità | Latenza prova 1 (s) | Latenza prova 2 (s) | Lettura prompt (s) | Generazione (s) |
|---|---|---|---|---|---|---|---|---|---|
| `bm25_only` | 0,57 | 0,56 | 0,38 | 0,28 | 1,00 | 8,8 | 8,3 | 4,5 | 3,5 |
| `dense_naive` | 0,61 | 0,56 | 0,44 | 0,28 | 1,00 | 8,6 | 9,0 | 4,7 | 3,5 |
| `hybrid_rrf` | 0,64 | 0,58 | 0,51 | 0,27 | 1,00 | 7,2 | 8,6 | 4,0 | 3,4 |
| `hybrid_reranked` | 0,69 | 0,60 | 0,55 | 0,28 | 1,00 | 9,5 | 10,5 | 4,3 | 3,8 |
| `agentic_iterative` | 0,69 | 0,60 | 0,52 | 0,28 | 1,00 | 13,9 | 15,7 | 1,6 | 3,7 |
| `adaptive_selective` | 0,61 | 0,56 | 0,44 | 0,28 | 1,00 | **4,5** | 8,3 | 2,9 | 3,5 |
| `escalation_cascade` | 0,64 | 0,58 | 0,51 | 0,27 | 1,00 | **4,6** | 7,9 | 3,3 | 3,4 |
| `selective_multimodal` | 0,69 | 0,60 | 0,55 | 0,27 | 1,00 | 12,5 | 13,4 | 3,6 | 3,8 |

"Rispondibilità" = rifiuto giusto sulle `unanswerable` e nessun rifiuto sulle altre (rilevatore corretto). "Lettura prompt" e "Generazione" sono i tempi interni di Ollama per la risposta finale.

## Cosa conferma

1. **Latenze ora confrontabili.** Cascata (7,9 s) e `adaptive_selective` (8,3 s) non sono più 2–3 volte più veloci delle pipeline di cui ripetono il prompt (`hybrid_rrf` 8,6 s, `dense_naive` 9,0 s): l'effetto della cache di Ollama è sparito con l'ordine per pipeline. Il riscaldamento ha assorbito un caricamento del modello di 4,4 s (prima pipeline); nessuna risposta misurata ha caricato il modello.
2. **Generazione deterministica.** Le 7 pipeline senza visione danno **le stesse risposte, parola per parola, in entrambe le prove (14/14 ciascuna)** (temperature 0, seed fisso). Solo `selective_multimodal` cambia (6/14 uguali), perché la visione cloud non è deterministica. Conseguenza per il benchmark: le 3 ripetizioni servono per la variabilità delle latenze e della visione, non per le risposte testuali.
3. **Scarto dell'evidenza visuale.** 8 chiamate alla visione: 6 con esito `INSUFFICIENTE` → immagini scartate (E01-8, E10-2, E13-3, C01, C04, N05), 1 `PARZIALE` (E02-2) e 1 `SUFFICIENTE` (E13-1) tenute. Errori di rispondibilità di `selective_multimodal` da 1 a 0 (E13-3 non rifiuta più). C01 ora è giusta (ISTAT 0,7 %, Banca d'Italia 0,8 %), come `hybrid_reranked`.
4. **Costo esatto.** L'API riporta le scritture in cache (`cache_write_tokens`): costo calcolato sul dato vero, non sul limite alto. Nessuna risposta troncata (stato `completed` in 8/8).

## Cosa resta da tenere presente

- **E02-2 è giusta (+3,3 %), ma non per lo scarto**: l'esito era `PARZIALE`, le immagini sono rimaste; è cambiata l'analisi del VLM (non deterministica). Non va contata come effetto della correzione.
- **Visione poco mirata:** 6 chiamate su 8 non trovano niente nelle immagini. La regola "figura su una pagina dell'evidenza" manda spesso figure non pertinenti. Lo scarto limita il danno alla risposta, non la spesa. Da discutere nella tesi (precisione dell'instradamento visuale).
- **E13-1:** solo con la visione la risposta è giusta (S&D, 189); `hybrid_reranked` inverte primo e secondo gruppo. È l'unico caso della prova in cui la visione aggiunge valore.
- **E10-2 (errore di lettura, non del dataset):** tutte le pipeline dicono "esonero del 100 %". Il 100 % vale solo per chi nei 6 mesi precedenti ha fatto alternanza o apprendistato con lo stesso datore (p. 11); la regola generale è il 50 % (p. 10, chunk gold, che `hybrid_reranked` non recupera). L'F1 premia comunque queste risposte (molte parole in comune): esempio del perché serve il giudice.
- **E01-8, E09-2, E13-3:** errori già visti, invariati (recupero, STEM dimenticata, calcolo 216/751 non fatto).
- **Lettura del prompt > generazione** per quasi tutte le pipeline (≈ 4 s contro ≈ 3,5 s): con qwen3:8b il costo in tempo dipende soprattutto da quanta evidenza si passa.

## Costo della visione

| | Valore |
|---|---|
| Chiamate | 8 (36 immagini) |
| Token input / di cui scritti in cache | 16.546 / 16.522 |
| Token output / di cui ragionamento | 2.786 / 1.921 (69 %) |
| Costo totale | **0,0035 $** |
| Costo per chiamata | **0,00043 $** (0,00033–0,00059) |
| Latenza API | 3,0–7,5 s |

Rispetto alla prima prova (0,00034 $ per chiamata) l'output è quasi doppio: più ragionamento e la riga di esito. Stima per il benchmark completo (100 domande × 3 ripetizioni, visione su ≈ 57 % delle domande come qui): ≈ 170 chiamate → **≈ 0,07 $**. Durata stimata: ≈ 7–8 ore (112 risposte in 21 minuti → 2.400 risposte).
