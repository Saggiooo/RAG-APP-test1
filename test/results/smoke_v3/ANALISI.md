# Terza prova breve: qwen3:8b contro gpt-6-luna come generatore (09/12/2026)

Stesse 14 domande, stesse 8 pipeline, stesso recupero (pagina e chunk recall identici tra le due run): cambia **solo il generatore**.
1 ripetizione. Valutazione manuale con le etichette della rubrica v2 in `qwen3_8b/valutazione_manuale.csv` e `gpt-6-luna/valutazione_manuale.csv`. Le metriche automatiche si ottengono con `python3 test/results/smoke_v3/confronta.py`.
Classi di risultato separate (AGENTS.md): qwen = `local-only`, luna = `cloud-model`.

## Esiti (112 risposte per generatore)

| Esito | qwen3:8b | gpt-6-luna |
|---|---|---|
| corretta + rifiuto corretto | **63** (56 %) | **71** (63 %) |
| parziale | 18 | 18 |
| errata (fatti sbagliati) | **31** | **6** |
| rifiuto su domanda con risposta (etichetta rubrica: `rifiuto_errato`) | 0 | 17 |

Nota: `rifiuto_errato` non è un errore di contenuto. La domanda ha una risposta nel corpus, ma il sistema dichiara che l'evidenza recuperata non la contiene. Per l'utente è un fallimento (niente risposta), ma un fallimento onesto: in quasi tutti i casi l'evidenza recuperata davvero non conteneva il dato (E01-8: pagina gold mai recuperata; E13-3: i 216 seggi sono recuperati solo da bm25, dove luna risponde giusto). Negli stessi casi qwen risponde comunque e sbaglia (`errata`). Rispetto a qwen, luna sposta 25 risposte da errata a corretta (8) o a rifiuto (17).

Risposte corrette per pipeline:

| Pipeline | bm25 | dense | rrf | rerank | agent | adapt | casc | multi |
|---|---|---|---|---|---|---|---|---|
| qwen3:8b | 8 | 6 | 9 | 8 | 8 | 6 | 9 | 9 |
| gpt-6-luna | 8 | 9 | 8 | 9 | 10 | 9 | 9 | 9 |

## Cosa si vede

1. **Il generatore conta, ma non spiega tutto.** Con luna le risposte corrette passano da 63 a 71 (+8). Il guadagno più grande è sulle errate: da 31 a 6. Dove qwen sbaglia leggendo un'evidenza giusta, luna legge bene: E09-2 (calcolo +20 % STEM 8/8 contro 3/8), E13-1 (primo e secondo gruppo invertiti da qwen in 4 pipeline, 8/8 con luna), E10-2 (luna non presenta il 100 % come regola generale).
2. **Luna preferisce astenersi.** 17 rifiuti errati: quando l'evidenza recuperata non contiene il dato, luna lo dice invece di inventarlo (E01-8, E13-3) o di dedurlo (E04-4). qwen in quei casi risponde, spesso sbagliando (E13-3: 326 seggi inventati). Per la tesi è un comportamento migliore (più fedele) ma va riportato separato dalla correttezza.
3. **Il limite rimasto è il recupero.** E01-8 (pagina gold mai recuperata) e C04 (60 CFU di Brescia mai recuperati) restano non corrette con entrambi i generatori: nessun generatore compensa un'evidenza mancante.
4. **Con luna le pipeline si avvicinano tra loro** (8–10 contro 6–9): le differenze tra pipeline misurate con qwen sono in parte rumore del generatore. Il confronto tra pipeline va letto con il giudice su 100 domande, non su 14.
5. **Le risposte di qwen sono deterministiche:** 110 su 112 identiche alla seconda prova. Cambiano solo 2 risposte di `selective_multimodal`, per via della rimozione delle pagine CLIP senza intento visivo (E02-2 passa da parziale a corretta).

## Tempi e costi (da `confronta.py`)

- Latenza media per risposta: qwen 8–16 s, luna 2,5–7,5 s (generazione in cloud: 2,2–3,4 s).
- **La generazione locale è il collo di bottiglia.** Durata della run: qwen ≈ 20 min, luna ≈ 7,6 min. Generazione: qwen 15,1 min su 19 di somma delle latenze (≈ 80 %), luna 5,2 min. Per risposta qwen impiega 8,1 s: ≈ 3,5 s per leggere il prompt (≈ 1.590 token a ≈ 450 token/s) e ≈ 3,6 s per scrivere (≈ 115 token a ≈ 32 token/s). Luna impiega ≈ 2,8 s pur scrivendo 2,6 volte più token (≈ 300).
- Il resto pesa uguale con i due generatori: recupero 0–8 s per 14 domande, reranker ≈ 1,3–1,7 s a domanda, visione ≈ 1–2 s a domanda solo in `multi`. In `agentic_iterative` i passi di riformulazione sono più lenti con qwen (≈ 100 s contro ≈ 40 s su 14 domande) perché usano il generatore.
- Costo della generazione con luna: circa 0,035 $ per 112 risposte (≈ 0,0003 $ a risposta; stima prudente, tutto l'input contato come scrittura in cache).
- Visione (solo `selective_multimodal`): 8 chiamate, 11 immagini, 7 evidenze visive scartate per INSUFFICIENTE, circa 0,001 $ per run.
- Il riscaldamento della run con luna è fallito (8 × 400) perché va senza chiave. Non ha toccato le risposte. Corretto: con un generatore cloud ora viene saltato.

## Limiti

14 domande, 1 ripetizione, un solo valutatore (Claude, non Simone). Indicazioni da verificare sul benchmark completo con il giudice e l'accordo umano.
