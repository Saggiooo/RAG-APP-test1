# Risultati sperimentali

Split: **tutte** · domande: **14** · giudizi: `giudizi_manuali_claude.csv` · politica visuale: `intent_or_failure`

## Retrieval delle pipeline statiche

| Pipeline | Recall@k chunk | nDCG chunk | Recall fonte | Recall pagina |
|---|---:|---:|---:|---:|
| bm25_only | 0.556 | 0.385 | 0.958 | 0.569 |
| dense_naive | 0.556 | 0.439 | 0.958 | 0.611 |
| hybrid_rrf | 0.583 | 0.510 | 0.958 | 0.639 |
| hybrid_reranked | 0.597 | 0.547 | 0.958 | 0.694 |
| agentic_iterative | 0.597 | 0.516 | 0.958 | 0.694 |
| adaptive_selective | 0.556 | 0.439 | 0.958 | 0.611 |
| escalation_cascade | 0.583 | 0.510 | 0.958 | 0.639 |
| selective_multimodal | 0.597 | 0.547 | 0.958 | 0.694 |

## Qualità e costo delle politiche

| Politica | Accuratezza [IC95%] | Precisa | Fedele | Latenza media s [IC95%] | p95 s | Token | Chiamate LLM | Immagini cloud | Costo cloud $ | Escalation |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| static:hybrid_rrf | 64.3% [35.7%, 85.7%] | – | – | 8.62 [7.84, 9.55] | 11.48 | 1606 | 1.00 | 0.00 | 0.00000 | 0.0% |
| static:hybrid_reranked | 57.1% [28.6%, 78.6%] | – | – | 10.52 [9.29, 11.84] | 14.77 | 1598 | 1.00 | 0.00 | 0.00000 | 0.0% |
| static:agentic_iterative | 57.1% [28.6%, 78.6%] | – | – | 15.66 [14.20, 17.40] | 19.65 | 1869 | 2.00 | 0.00 | 0.00000 | 0.0% |
| static:selective_multimodal | 57.1% [35.7%, 78.6%] | – | – | 13.36 [10.90, 15.96] | 21.52 | 3206 | 1.00 | 2.57 | 0.00025 | 0.0% |
| cascade_heuristic | 64.3% [35.7%, 85.7%] | – | – | 8.45 [7.65, 9.30] | 11.02 | 1606 | 1.00 | 0.00 | 0.00000 | 0.0% |
| router_random | 64.3% [35.7%, 85.7%] | – | – | 8.45 [7.70, 9.28] | 11.02 | 1606 | 1.00 | 0.00 | 0.00000 | 0.0% |
| oracle | 71.4% [50.0%, 92.9%] | – | – | 10.03 [7.98, 12.94] | 17.33 | 2006 | 1.07 | 0.43 | 0.00004 | 7.1% |

Precisa = corretta e senza affermazioni sbagliate in piu'; Fedele = tutte le affermazioni supportate dall'evidenza passata al generatore (rifiuti puri esclusi). Entrambe dal giudice, rubrica v2.

## Confronti appaiati (stesse domande)

McNemar esatto sulla correttezza, Wilcoxon sulla latenza; p corretti con Holm su tutti i test.

| Confronto | n | Δ accuratezza [IC95%] | p McNemar (Holm) | Latenza A/B | p Wilcoxon (Holm) |
|---|---:|---:|---:|---:|---:|

## Metriche di routing (stile RouteLLM, costo = latenza)

- **heuristic**: APGR=–, CPT(50%)=–, CPT(80%)=– PGR non definito: la pipeline forte non supera quella economica su questo test

## Accuratezza per categoria

| Categoria | hybrid_rrf | hybrid_reranked | agentic_iterative | selective_multimodal | cascade_heuristic | oracle |
|---|---:|---:|---:|---:|---:|---:|
| compare | 50.0% | 50.0% | 50.0% | 50.0% | 50.0% | 50.0% |
| exact | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| fact | 50.0% | 50.0% | 50.0% | 50.0% | 50.0% | 50.0% |
| multihop | 50.0% | 0.0% | 0.0% | 0.0% | 50.0% | 50.0% |
| table | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% |
| unanswerable | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| visual | 0.0% | 0.0% | 0.0% | 50.0% | 0.0% | 50.0% |

## Accuratezza per origine dei documenti

`sintetici` = documenti scritti per la tesi; `esterni` = documenti pubblici reali.

| Origine | n | hybrid_rrf | hybrid_reranked | agentic_iterative | selective_multimodal | cascade_heuristic | oracle |
|---|---:|---:|---:|---:|---:|---:|---:|
| esterni | 11 | 54.5% | 45.5% | 45.5% | 45.5% | 54.5% | 63.6% |
| senza_risposta | 2 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| sintetici | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

![Qualità vs costo](quality_cost.svg)
