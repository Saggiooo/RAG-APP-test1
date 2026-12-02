# Risultati sperimentali

Split: **tutte** · domande: **11** · giudizi: `judgments.csv` · politica visuale: `intent`

## Retrieval delle pipeline statiche

| Pipeline | Recall@k chunk | nDCG chunk | Recall fonte | Recall pagina |
|---|---:|---:|---:|---:|
| hybrid_rrf | 0.500 | 0.373 | 1.000 | 0.889 |
| hybrid_reranked | 0.875 | 0.829 | 1.000 | 1.000 |
| agentic_iterative | 0.750 | 0.740 | 1.000 | 1.000 |
| selective_multimodal | 0.875 | 0.829 | 1.000 | 1.000 |
| escalation_cascade | 0.500 | 0.373 | 1.000 | 0.889 |

## Qualità e costo delle politiche

| Politica | Accuratezza [IC95%] | Latenza media s [IC95%] | p95 s | Token | Chiamate LLM | Immagini cloud | Escalation |
|---|---:|---:|---:|---:|---:|---:|---:|
| static:hybrid_rrf | 45.5% [0.0%, 0.0%] | 9.91 [7.70, 12.25] | 16.63 | 916 | 1.00 | 0.00 | 0.0% |
| static:hybrid_reranked | 72.7% [0.0%, 0.0%] | 9.17 [7.23, 11.52] | 15.59 | 926 | 1.00 | 0.00 | 0.0% |
| static:agentic_iterative | 54.5% [0.0%, 0.0%] | 15.28 [12.96, 17.64] | 21.79 | 1231 | 2.00 | 0.00 | 0.0% |
| static:selective_multimodal | 63.6% [0.0%, 0.0%] | 8.61 [6.07, 11.14] | 16.40 | 1076 | 1.00 | 0.00 | 0.0% |
| cascade_heuristic | 45.5% [0.0%, 0.0%] | 10.56 [8.09, 13.07] | 16.63 | 1036 | 1.00 | 0.00 | 9.1% |
| cascade_logistic | 72.7% [0.0%, 0.0%] | 11.19 [8.46, 14.57] | 20.96 | 1111 | 1.18 | 0.00 | 100.0% |
| router_query_only | 72.7% [0.0%, 0.0%] | 10.29 [7.34, 14.57] | 20.96 | 1075 | 1.09 | 0.00 | 100.0% |
| router_random | 69.2% [42.2%, 91.3%] | 10.94 [8.70, 13.49] | 18.17 | 1109 | 1.18 | 0.00 | 100.0% |
| oracle | 72.7% [0.0%, 0.0%] | 9.25 [7.56, 11.02] | 14.19 | 909 | 1.00 | 0.00 | 27.3% |

## Confronti appaiati (stesse domande)

McNemar esatto sulla correttezza, Wilcoxon sulla latenza; p corretti con Holm su tutti i test.

| Confronto | n | Δ accuratezza [IC95%] | p McNemar (Holm) | Latenza A/B | p Wilcoxon (Holm) |
|---|---:|---:|---:|---:|---:|
| cascata calibrata vs agente sempre attivo | 11 | 18.2% [0.0%, 45.5%] | 1.0000 | 0.73 | 0.0977 |
| cascata calibrata vs reranker sempre attivo | 11 | 0.0% [0.0%, 0.0%] | 1.0000 | 1.22 | 0.2197 |
| gate calibrato vs gate euristico | 11 | 27.3% [0.0%, 54.5%] | 1.0000 | 1.06 | 1.0000 |
| evidenza vs sola domanda | 11 | 0.0% [0.0%, 0.0%] | 1.0000 | 1.09 | 1.0000 |
| cascata calibrata vs livello piu' economico | 11 | 27.3% [0.0%, 54.5%] | 1.0000 | 1.13 | 1.0000 |

## Metriche di routing (stile RouteLLM, costo = latenza)

- **heuristic**: APGR=0.600, CPT(50%)=0.807, CPT(80%)=0.807 
- **logistic**: APGR=1.200, CPT(50%)=0.655, CPT(80%)=0.655 

## Accuratezza per categoria

| Categoria | hybrid_rrf | hybrid_reranked | agentic_iterative | selective_multimodal | cascade_heuristic | cascade_logistic | oracle |
|---|---:|---:|---:|---:|---:|---:|---:|
| exact | 50.0% | 100.0% | 50.0% | 50.0% | 50.0% | 100.0% | 100.0% |
| fact | 40.0% | 80.0% | 60.0% | 60.0% | 40.0% | 80.0% | 80.0% |
| multihop | 0.0% | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| table | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| unanswerable | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

![Qualità vs costo](quality_cost.svg)
