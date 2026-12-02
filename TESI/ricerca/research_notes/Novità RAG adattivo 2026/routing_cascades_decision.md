# Routing, cascades e modelli decisionali per LLM/RAG (2025–2026, focus set–nov 2026)

Note di ricerca per la tesi su RAG adattivo con escalation progressiva (pipeline economiche prima, poi rerank, agentic e VLM cloud). Data di raccolta: 26/11/2026.
Legenda affidabilità: **[V]** = abstract o pagina letti in questa sessione; **[S]** = solo snippet di ricerca o fonte secondaria; **[K]** = conoscenza pregressa (ID arXiv non riverificato in questa sessione, da controllare prima di citarlo in tesi).

---

## 1. Routing e cascades di LLM: stato dell'arte e novità 2026

### Takeaway
Nel 2026 il campo si è consolidato: c'è una survey di riferimento (Moslem & Kelleher, mar–apr 2026), un benchmark unificato su larga scala (LLMRouterBench, gen 2026) e una teoria che unifica routing e cascading (Dekoninck et al., "cascade routing"). Le novità di set–nov 2026 si spostano verso l'economia del router stesso, cioè il costo della supervisione e il break-even (SaveRouter, 29/09/2026), e verso cascade apprese via RL senza quality estimator (RLCascadeRouter, ago 2026). Secondo la survey restano aperte le cascade multi-stadio con policy di escalation apprese, che è proprio il caso della tesi.

### Cited Findings
**Survey e tassonomia 2026**
- [V] *Dynamic Model Routing and Cascading for Efficient LLM Inference: A Survey*, Y. Moslem & J. D. Kelleher (ADAPT/Trinity College Dublin), arXiv:2603.04445, v2 del 21/04/2026. Il **routing** sceglie un modello per query; il **cascading** interroga i modelli in sequenza dal più piccolo e scala solo se la risposta sembra insufficiente. Le sei famiglie: difficulty-aware (BEST-Route, vLLM Semantic Router, EmbedLLM, GraphRouter, IRT-Router), preference-aligned (RouteLLM, Arch-Router, P2L, Eagle, Zooter), clustering (UniRoute, Avengers-Pro), RL e bandit (Router-R1/PPO, R2-Reasoner/GRPO, SCOPE, MetaLLM, MixLLM, PILOT, GreenServ, TI-UCB), uncertainty-based (probe, perplexity, CP-Router conformale, LLM-as-judge), cascades (FrugalGPT, Cascade Routing, AutoMix, Self-REF, LM-Blender) — [arXiv 2603.04445](https://arxiv.org/html/2603.04445v2)
- [V] Lo spazio di design della survey ha tre assi: **quando** si decide (pre-generation, post-generation, multi-stage, online), **con quali informazioni** (query, metadati del modello, segnali della risposta, feedback) e **come** (euristica, supervisionato, bandit, policy RL) — [arXiv 2603.04445](https://arxiv.org/html/2603.04445v2)
- [V] Problemi aperti dichiarati: generalizzazione a pool di modelli nuovi; **cascade multi-stadio, dove le policy di escalation apprese sono "largely unexplored"**; segnali di risposta combinati con apprendimento online; ottimizzazione multi-obiettivo (qualità, costo, latenza) senza pesi fissi; multimodalità con costi diversi per modalità; safety. La survey non cita lavori di routing specifici per RAG — [arXiv 2603.04445](https://arxiv.org/html/2603.04445v2)

**Benchmark**
- [V] RouterBench: oltre 405k output precalcolati di 11 LLM su 7 task. RouterEval: oltre 200M record di performance da più di 8.500 LLM su 12 benchmark. MixInstruct: 110k esempi con preferenze pairwise. MMR-Bench: routing multimodale VLM (numeri riportati dalla survey) — [arXiv 2603.04445](https://arxiv.org/html/2603.04445v2)
- [S] **LLMRouterBench** (arXiv:2601.07206, gen 2026): oltre 400K istanze, 21 dataset, 33 modelli e 10 baseline di routing. Copre sia il routing orientato alla performance sia quello costo-qualità e usa una cascade stile FrugalGPT con profondità massima 2 — [arXiv 2601.07206](https://arxiv.org/html/2601.07206v1)
- [S] **RouterArena** (arXiv:2510.00202, v3 del 27/11/2025, poster ICLR 2026): piattaforma aperta con leaderboard accuratezza-costo, dataset su 44 categorie con 5 livelli di difficoltà e valutazione automatica dei router. In v3 i primi sono MIRT-BERT 66.9, Azure-Router 66.7, NIRT-BERT 66.1, GPT-5 64.3 e vLLM-SR 64.3; GPT-5 ha costo molto più alto — [arXiv 2510.00202](https://arxiv.org/html/2510.00202v3), [ICLR 2026](https://iclr.cc/virtual/2026/poster/10011126)
- [S] **TwinRouterBench** (arXiv:2605.18859, mag 2026): routing agentico. La traccia statica ha 970 prefissi su 520 istanze (SWE-bench, BFCL, mtRAG, QMSum, PinchBench) con protocollo "downgrade-and-cascade" — [arXiv 2605.18859](https://arxiv.org/html/2605.18859v2)

**Metodi nuovi 2026**
- [V] **SaveRouter**: *Routing Should Pay for Itself: Sparse Supervision for Economical LLM Routing*, G. Lai, …, H.-J. Ye, arXiv:2609.37402, 29/09/2026. Addestrare un router richiede di far girare tutti i candidati su query storiche, un costo anticipato che spesso supera i risparmi. SaveRouter raccoglie feedback in modo selettivo e usa circa il 33–41% del feedback disponibile restando competitivo o migliore. Riduce il volume di deployment necessario al break-even di circa 1.9–9.5× rispetto al router convenzionale più rapido. Inoltre il livello di supervisione che minimizza il costo di serving non coincide con quello che si ripaga prima — [arXiv 2609.37402](https://arxiv.org/abs/2609.37402)
- [S] **RLCascadeRouter** (arXiv:2608.15817, ago 2026): cascade routing senza quality estimator, addestrato con RL e valutato su LLMRouterBench — [arXiv 2608.15817](https://arxiv.org/pdf/2608.15817)
- [S] *Cluster, Route, Escalate* (arXiv:2606.27457, giu 2026): framework a cascata per serving cost-aware. Dettagli non letti — [arXiv 2606.27457](https://arxiv.org/pdf/2606.27457)
- [S] *Routing, Cascades, and User Choice for LLMs* (arXiv:2602.09902, feb 2026): dettagli non letti — [arXiv 2602.09902](https://arxiv.org/pdf/2602.09902)

**Teoria delle cascade**
- [V] Dekoninck, Baader, Vechev (ETH Zurich), *A Unified Approach to Routing and Cascading for LLMs*, arXiv:2410.10347 (v5; la pagina non indica la venue). Il routing ottimo sotto budget è un problema lineare: si sceglie il modello che massimizza qualità − λ·costo, mescolando le scelte a pari merito (Teorema 1). Il cascading diventa una sequenza di problemi di routing su "supermodelli" (Teorema 2). La **cascade routing**, che a ogni passo può andare su qualunque modello non ancora eseguito, è provata ottima (Teorema 3), con un lemma di pruning sui guadagni marginali negativi — [arXiv 2410.10347](https://arxiv.org/html/2410.10347)
- [V] Lo stesso lavoro mostra che le **cascade a soglia sono ottime solo sotto condizioni restrittive** (Corollario 1). Il fattore critico è la qualità degli stimatori: *ex-ante* per il routing e *post-hoc* per il cascading. Numeri: su RouterBench la cascade routing batte le baseline di circa 1–4% di AUC; su SWE-Bench ottiene circa 54.1 AUC contro 40.5 del routing e 38.5 della cascade baseline; con stimatori scadenti il guadagno scende a circa 1.2% — [arXiv 2410.10347](https://arxiv.org/html/2410.10347)
- [V] Lavori di teoria citati lì: Jitkrittum et al. 2023 (quando la deferral basata su confidenza fallisce), Gupta et al. 2024 (incertezza a livello di token nelle cascade). FrugalGPT, Varshney & Baral 2022, Damani et al. 2024 e Nie et al. 2024 risultano casi speciali dello schema a soglia — [arXiv 2410.10347](https://arxiv.org/html/2410.10347)

**Background 2023–2025** [K, ID da verificare]
- FrugalGPT (Chen, Zaharia, Zou; arXiv:2305.05176, 2023): cascade di API con scorer e soglie.
- AutoMix (arXiv:2310.12963; NeurIPS 2024): auto-verifica few-shot e meta-verifier POMDP per decidere l'escalation.
- Hybrid LLM (Ding et al.; arXiv:2404.14618; ICLR 2024): router di difficoltà small/large con soglia regolabile.
- RouterBench (Hu et al.; arXiv:2403.12031, 2024).
- GraphRouter (arXiv:2410.03834; ICLR 2025): router su grafo eterogeneo query–task–modello.
- MixLLM (arXiv:2502.18482; NAACL 2025): routing come contextual bandit con apprendimento online.
- RouterEval (arXiv:2503.10657, 2025).

### Inferences
- La cascade della tesi (naive → rerank → agentic → VLM cloud) è esattamente la "cascade multi-stadio con escalation" che la survey 2026 indica come poco esplorata. Si può presentare come contributo, purché sia motivato onestamente: è un caso di studio su un singolo dominio e su hardware consumer.
- Il risultato di Dekoninck et al. giustifica il confronto fra una **cascade a soglia** e una **cascade routing** offline, cioè permettere di saltare stadi (per esempio andare direttamente al VLM sulle query "screenshot"). Il guadagno atteso dipende dalla qualità dello stimatore post-hoc (evidence sufficiency).
- SaveRouter mostra un punto metodologico utile: anche il costo dei "run di tutte le pipeline su tutte le domande" per raccogliere supervisione va dichiarato. Si può riportare il break-even, cioè dopo quante query la policy appresa si ripaga.

### Gaps
- Non ho letto i numeri completi di LLMRouterBench, RLCascadeRouter, *Cluster, Route, Escalate* e *Routing, Cascades, and User Choice* (solo snippet).
- Non ho trovato report pubblici 2026 verificabili di Martian o NotDiamond (non cercati per limiti di budget).
- Gli ID [K] vanno ricontrollati su arXiv.

---

## 2. Routing specifico su pipeline RAG / strategie di retrieval

### Takeaway
Esiste ormai una piccola letteratura 2026 sul routing **fra paradigmi RAG** (non fra modelli): RAGRouter-Bench (5 paradigmi, 7.727 query), CA-RAG (profondità di retrieval scelta per utilità), RASER (escalation selettiva da one-shot RAG) e un lavoro di settembre 2026 che **mette in dubbio il valore dei segnali di retrieval** rispetto a un router basato solo sulla query. Quest'ultimo è direttamente rilevante per l'ipotesi "evidence insufficiency → escalate".

### Cited Findings
- [V] *Lightweight Query Routing for Adaptive RAG: A Baseline Study on RAGRouter-Bench*, P. Bansal & S. Agarwal, arXiv:2604.03455, 03/04/2026. RAGRouter-Bench (Wang et al. 2026) ha 7.727 query su 4 domini: MuSiQue 3.356, QuALITY 1.200, legale UltraDomain 1.277, medico GraphRAG-Bench 1.896. Le etichette sono factual 52.9%, reasoning 17.1% e summarization 30.0%. I costi in token sono relativi: LLM-Only 1.0×, NaiveRAG 1.4×, GraphRAG 2.1×, HybridRAG 2.8×, IterativeRAG 3.5×. Il benchmark afferma che "no single paradigm universally dominates" — [arXiv 2604.03455](https://arxiv.org/html/2604.03455v1)
- [V] Risultati dello stesso studio: TF-IDF + SVM raggiunge 93.2% di accuratezza, macro-F1 0.928 e 28.1% di risparmio simulato rispetto ad always-IterativeRAG. MiniLM + SVM fa 27.4% e 0.897; le feature strutturali + MLP fanno 30.2% e 0.788. Il majority-class risparmia il 60% ma ha macro-F1 0.231. L'"oracolo" basato sul tipo di query risparmia il 35.2%, e gli autori avvertono che **non è un upper bound sui risparmi**. Valutazione con 5-fold stratificato e risparmi calcolati post hoc dai rapporti di costo. Il dominio medico è il più difficile (0.803) — [arXiv 2604.03455](https://arxiv.org/html/2604.03455v1)
- [V] Limite dichiarato: il mapping tipo → paradigma (factual → Naive, reasoning → Hybrid, summarization → Iterative) è una semplificazione, e i classificatori ignorano i segnali del corpus — [arXiv 2604.03455](https://arxiv.org/html/2604.03455v1)
- [S] **CA-RAG**, *Cost-Aware Query Routing in RAG: Empirical Analysis of Retrieval Depth Tradeoffs*, arXiv:2606.02581 (preprint Preprints.org apr 2026). Sceglie la profondità di retrieval massimizzando un'utilità pari alla qualità stimata meno penalità di latenza e token. Riporta il 26% di token fatturati in meno rispetto ad always-heavy e il 34% di latenza media in meno rispetto ad always-direct, con qualità simile. **Il benchmark ha solo 28 query** — [arXiv 2606.02581](https://arxiv.org/html/2606.02581v1)
- [V] **RASER**, *Recoverability-Aware Selective Escalation Router for Multi-Hop QA*, Y. Li, Z. Yan, T. Käfer, arXiv:2606.02488, 01/06/2026, under review. Molte domande multi-hop sono già risolte da un one-shot RAG. RASER-2 sceglie fra one-shot e PRUNE; RASER-3 fra one-shot, PRUNE e IRCoT. Usa 6 feature ricavate dal one-shot RAG e **nessuna chiamata LLM extra per decidere**. È competitivo in F1 con il 41–49% dei token di always-prune, su 6 LLM e 3 benchmark — [arXiv 2606.02488](https://arxiv.org/abs/2606.02488)
- [V] *Beyond the Query: Do Retrieval Signals Improve Adaptive Multimodal RAG Routing?*, Q. Li, Q. Zhang, N. Ming, arXiv:2609.12437, 11/09/2026. Confronta router solo-query con router query + segnali di retrieval su RAG documentale, audio e video, a parità di tutto il resto. Sul test finale held-out **i segnali di retrieval non danno un miglioramento affidabile**; alcuni predicono se uno step successivo aiuterà, ma questo non si traduce in decisioni RUN/SKIP migliori. Conclusione metodologica: "retrieval-state features should not be credited with routing value unless they improve over a matched query-only control" — [arXiv 2609.12437](https://arxiv.org/abs/2609.12437)
- [S] *Return or Revise? Learning When Revision Helps Retrieval-Augmented QA* (arXiv:2609.30087, set 2026): decisione appresa su quando rivedere una risposta RAG. Solo titolo visto — [arXiv 2609.30087](https://arxiv.org/pdf/2609.30087)
- [V] Background: Adaptive-RAG (Jeong et al., 2024, NAACL) addestra un classificatore di complessità che sceglie fra 3 strategie di retrieval, citato come precursore in [arXiv 2604.03455](https://arxiv.org/html/2604.03455v1). [K] ID arXiv:2403.14403.

### Inferences
- **Controllo obbligatorio per la tesi.** Se la policy di escalation usa segnali di evidenza (score del retriever, margine del reranker, giudizio di sufficienza), va confrontata con un router **solo-query** addestrato e valutato sugli stessi split. Senza questo controllo un revisore può obiettare con 2609.12437.
- RASER è il precedente più vicino al design "cheap first + feature dal primo stadio + escalation senza chiamata LLM extra". Conviene citarlo e, se possibile, replicarne lo stile: feature economiche dal primo passaggio.
- La lezione di RAGRouter-Bench sull'oracolo vale anche qui: riportare sempre insieme risparmio e qualità, perché la policy "sempre la pipeline più economica" massimizza il risparmio e distrugge la qualità.
- I numeri di CA-RAG (28 query) mostrano il rischio dei campioni piccoli: per la tesi servono intervalli di confidenza (bootstrap) sulle curve.

### Gaps
- Non ho trovato un "RAGRouter" del 2025–2026 che routi fra pipeline con un bandit contestuale. MixLLM, PILOT e GreenServ lo fanno fra LLM, non fra pipeline RAG.
- Non ho trovato una formulazione MDP/RL esplicita "quando scalare" per pipeline RAG locali. Router-R1 e R2-Reasoner sono su modelli.
- Non ho letto il paper originale di RAGRouter-Bench (Wang et al. 2026), solo la sua descrizione secondaria.

---

## 3. Inquadramento decision-theoretic (value of information, learning-to-defer, selective prediction)

### Takeaway
In questa sessione non ho trovato un paper 2025–2026 che leghi in modo esplicito *value of information* e *learning-to-defer* al RAG. L'inquadramento teorico più solido disponibile è quello di Dekoninck et al.: routing ottimo come massimizzazione di qualità − λ·costo, e cascade come sequenza di routing che dipende da stimatori ex-ante e post-hoc. Nel 2026 si aggiungono le versioni RAG "pratiche" (CA-RAG con utilità esplicita, RASER con trade-off esplicito costo-accuratezza) e i metodi conformali (CP-Router).

### Cited Findings
- [V] La policy ottima sotto budget sceglie argmax(q̂ − λ·c), con randomizzazione fra scelte a pari merito. Le cascade a soglia sono un caso speciale, ottimo solo sotto condizioni restrittive — [arXiv 2410.10347](https://arxiv.org/html/2410.10347)
- [S] CA-RAG massimizza un'utilità esplicita con qualità stimata e penalità per latenza e token — [arXiv 2606.02581](https://arxiv.org/html/2606.02581v1)
- [V] RASER-3 incorpora un trade-off esplicito costo-accuratezza nella scelta dell'azione — [arXiv 2606.02488](https://arxiv.org/abs/2606.02488)
- [V] Fra i metodi uncertainty-based la survey cita CP-Router (conformal prediction), probe, perplexity e LLM-as-judge come segnali di deferral — [arXiv 2603.04445](https://arxiv.org/html/2603.04445v2)
- [V] Self-REF può decidere escalate, accept o reject, con fallback a un default sicuro (astensione). Firewall Routing evita di mandare al modello grande le query giudicate irrisolvibili — [arXiv 2603.04445](https://arxiv.org/html/2603.04445v2)

### Inferences
- Formulazione consigliata per la tesi: a ogni stadio k, scala a k+1 se E[ΔQualità | segnali] > λ·Δcosto_k. È il **valore atteso dell'informazione** dello stadio successivo. La soglia per stadio è l'approssimazione standard; la sweep su λ (o sulle soglie) produce la frontiera di Pareto.
- L'opzione "astenersi o dire non lo so" (Self-REF, Firewall) è utile per un RAG su corpus privato: se neanche l'agentic trova evidenza, non chiamare il cloud. È un ramo da simulare offline.
- Selective prediction (coverage-risk) e la curva qualità-costo sono duali: si possono riportare entrambe.

### Gaps
- Nessuna fonte verificata 2025–2026 su "value of information" applicato esplicitamente a RAG. La query mirata ha restituito solo lavori adiacenti.
- Non ho verificato il paper CP-Router (solo citato dalla survey).

---

## 4. Metodologia di valutazione per router e cascade (simulazione offline)

### Takeaway
Gli strumenti standard sono: **PGR, APGR e CPT** (RouteLLM), **AUC della curva qualità-costo** (Dekoninck, RouterBench), **frontiera di Pareto**, e il confronto con l'**oracolo** (il modello o la pipeline più economica che risponde correttamente). La simulazione offline "eseguo tutto una volta, poi simulo le policy" è esattamente il paradigma dei benchmark a output precalcolati (RouterBench, LLMRouterBench). Le trappole note sono: oracolo non come upper bound ingenuo, risparmio senza qualità, supervisione che costa.

### Cited Findings
- [V] RouteLLM (Ong, Almahairi, Wu, Chiang, Wu, Gonzalez, Kadous, Stoica; arXiv:2406.18665 v4 del 23/02/2025; ICLR 2025 secondo gli snippet). **Costo c** = frazione di query mandate al modello forte. **PGR** = (qualità_router − qualità_weak)/(qualità_strong − qualità_weak). **APGR** = area sotto la curva PGR–costo, approssimata come media del PGR su 10 livelli di costo da 0 a 100%. **CPT(x%)** = frazione minima di chiamate al modello forte per raggiungere PGR = x% — [arXiv 2406.18665](https://arxiv.org/html/2406.18665v4)
- [V] Numeri RouteLLM: risparmio rispetto a GPT-4 di 3.66× su MT Bench al 95% della qualità, 1.41× su MMLU al 92%, 1.49× su GSM8K all'87%. La matrix factorization ha CPT(50%) = 13.40% e APGR 0.802 su MT Bench. I router addestrati solo su dati Arena sono quasi random su MMLU e GSM8K, quindi serve augmentation in-domain. Router testati: SW ranking, matrix factorization, BERT, causal LLM (Llama 3 8B) — [arXiv 2406.18665](https://arxiv.org/html/2406.18665v4)
- [V] Metriche elencate nella survey: accuratezza del routing, confusion matrix, metriche di task, win rate, **AUC su budget o soglie di deferral**, latenza (TTFT, TPOT), throughput, goodput, costo, frontiere di Pareto, energia e CO2 — [arXiv 2603.04445](https://arxiv.org/html/2603.04445v2)
- [V] Dekoninck et al. usano l'AUC della curva qualità-costo e il confronto con l'interpolazione lineare fra modelli (cascade routing +13–80% rispetto alla linear interpolation) — [arXiv 2410.10347](https://arxiv.org/html/2410.10347)
- [V] Su RAGRouter-Bench l'oracolo per etichetta risparmia il 35.2%, ma una policy che ignora la qualità ne risparmia il 60%: i due assi vanno riportati insieme — [arXiv 2604.03455](https://arxiv.org/html/2604.03455v1)
- [V] SaveRouter propone di valutare il router sia per costo di supervisione sia per risparmio di serving (break-even) — [arXiv 2609.37402](https://arxiv.org/abs/2609.37402)
- [V] Controllo "matched query-only": i segnali di retrieval vanno accreditati solo se migliorano un router solo-query a parità di condizioni — [arXiv 2609.12437](https://arxiv.org/abs/2609.12437)

### Inferences (protocollo proposto per la tesi)
1. **Matrice completa**: per ogni (domanda, pipeline) salvare correttezza o score, costo (token, secondi wall-clock su Mac, chiamate VLM in $), segnali intermedi (score retriever, margine reranker, giudizio di sufficienza) e hash di corpus e dataset, coerentemente con AGENTS.md. È l'equivalente locale di RouterBench.
2. **Policy simulate**: (a) always-X per ogni pipeline; (b) random a pari costo, cioè la linear interpolation, come baseline minima; (c) cascade a soglia con sweep delle soglie; (d) router ex-ante solo-query (TF-IDF+SVM come in 2604.03455); (e) cascade con segnali post-hoc; (f) cascade routing che può saltare stadi; (g) oracolo = pipeline più economica corretta per ogni domanda.
3. **Metriche**: frontiera qualità-costo e sua AUC normalizzata; APGR adattato, con weak = naive e strong = always-full-cascade o always-VLM; CPT(x%) ridefinito come frazione di query che arriva allo stadio costoso; **regret verso l'oracolo** (qualità persa e costo extra); percentuale di chiamate cloud.
4. **Rigore**: le soglie si scelgono su uno split di tuning e si riportano sul test (o in cross-validation stratificata), altrimenti la curva è ottimisticamente distorta. Servono intervalli bootstrap. Il **costo della cascade è cumulativo**, perché gli stadi falliti si pagano, mentre l'oracolo paga solo lo stadio vincente: va reso esplicito.
5. **Separare** i risultati local-only da quelli con VLM cloud (come da AGENTS.md).

### Gaps
- Non ho una definizione formale pubblicata di "oracle regret" per cascade RAG. La definizione sopra è una proposta inferita.
- Non ho verificato se LLMRouterBench o RouterArena definiscano metriche diverse da AUC e accuratezza-costo.

---

## 5. Jev (TypeSafe AI, "System One") come gate/router nella cascade

> Nota del coordinatore: "JEV" = Jev di https://jevai.net/ (TypeSafe AI). Un altro ricercatore copre Jev e i decision model in dettaglio; qui resta solo il legame con routing e cascade.

### Takeaway
Jev è un decision model non generativo, lanciato circa a metà settembre 2026, che restituisce decisioni tipizzate con probabilità: vero/falso, scelta fra opzioni, score. Nella cascade può svolgere la funzione di **deferral rule**, cioè il gate di sufficienza dell'evidenza o il router fra pipeline. Le sue probabilità però vanno usate come soglie solo dopo averne misurato la calibrazione.

### Cited Findings
- [V] Le tre modalità (vero/falso con confidenza, scelta, rating) e gli usi proposti come confidence gate e alternativa a LLM-as-a-judge — [Thoughtworks, 12/10/2026](https://www.thoughtworks.com/insights/blog/generative-ai/jev-decision-models-what-need-know-why)
- [V] Le critiche sulla calibrazione: fallimenti su 7 di 8 dataset in 16.5k predizioni; costo e latenza replicabili con LLM open piccoli — [Han Lee, 20/09/2026](https://leehanchung.github.io/blogs/2026/09/20/jev-return-ai-ml-engineering/)
- [V] AnyJev (arXiv:2610.00831, 30/09/2026) ricava decisioni tipizzate da un singolo prefill di un LLM instruction-tuned, senza training. Corregge i prior di etichetta e il bias di posizione delle opzioni — [arXiv 2610.00831](https://arxiv.org/abs/2610.00831)

### Inferences
- Nel protocollo offline un gate in stile Jev è una delle policy da confrontare: (i) soglia su p(evidenza sufficiente); (ii) scelta diretta della pipeline. Va valutato con le stesse curve qualità-costo, con il controllo solo-query e con ECE e reliability diagram.

### Gaps
- Architettura e metodo "RLCD" di Jev non sono documentati nelle fonti lette (li copre l'altro ricercatore).

<sub>Nota: JEPA (Joint Embedding Predictive Architecture, LeCun; LLM-JEPA arXiv:2509.14252) è un concetto diverso, relativo ai world model, e non pertinente qui.</sub>

---

## 6. Small language models agentici ed efficienza/energia (motivazione)

### Takeaway
Due argomenti citabili motivano "cheap/local first": la position paper NVIDIA sugli SLM agentici (giu 2025) e le misure di energia per prompt pubblicate da Google (ago 2025). Quest'ultima mostra però anche che le stime variano di un ordine di grandezza a seconda del perimetro di misura.

### Cited Findings
- [S] Belcak, Heinrich, Diao, Fu, Dong, Muralidharan, Lin, Molchanov (NVIDIA Research + Georgia Tech), *Small Language Models are the Future of Agentic AI*, arXiv:2506.02153, 02/06/2025. Tesi: gli SLM sono "sufficiently powerful, inherently more suitable, and necessarily more economical" per molte invocazioni agentiche, perché i sotto-task sono ripetitivi e ristretti. Propongono sistemi eterogenei multi-modello quando serve capacità conversazionale generale. Il blog NVIDIA cita Nemotron Nano 2 (9B) e ammette che gli SLM non battono gli LLM su tutti i benchmark — [arXiv 2506.02153](https://arxiv.org/abs/2506.02153), [NVIDIA blog](https://developer.nvidia.com/blog/how-small-language-models-are-key-to-scalable-agentic-ai)
- [S] Google (arXiv:2508.15734, ago 2025): il prompt testuale mediano di Gemini Apps consuma **0.24 Wh**, 0.03 gCO2e e 0.26 mL d'acqua con perimetro completo (acceleratori, host, capacità idle, overhead del datacenter). Il perimetro ristretto, solo TPU/GPU attive, dà **0.10 Wh**. Dati di maggio 2025, non verificati da terzi. Riduzione di 33× rispetto a maggio 2024. Il dichiarato OpenAI di circa 0.34 Wh/prompt è senza metodo. Le stime accademiche EcoLogits per 50 token vanno da 1.83 a 6.95 Wh — [Google Cloud blog](https://cloud.google.com/blog/products/infrastructure/measuring-the-environmental-impact-of-ai-inference), [arXiv 2508.15734](https://arxiv.org/html/2508.15734v1)
- [V] La survey 2026 include energia e carbon footprint fra le metriche di efficienza del routing; GreenServ è fra i router bandit — [arXiv 2603.04445](https://arxiv.org/html/2603.04445v2)

### Inferences
- In tesi l'argomento energetico va usato con cautela: confrontare Wh locali misurati su Mac (powermetrics, energia per query) con stime cloud a perimetro diverso non è omogeneo. Va dichiarato il perimetro, come fa Google con le sue due cifre.
- Il paper NVIDIA è una position paper, non un risultato sperimentale: va citato come motivazione, non come evidenza.

### Gaps
- Non ho cercato misure 2026 di energia per query su Apple Silicon o Ollama.
- Non ho verificato le risposte pubblicate da NVIDIA alla call for discussion.
