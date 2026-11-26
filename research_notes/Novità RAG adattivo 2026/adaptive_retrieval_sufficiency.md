# Adaptive retrieval decisions in RAG: when to retrieve, when evidence is sufficient, when to escalate (2025–Nov 2026)

Scope note: research done 2026-11-26. Items marked **[verified abs]** were checked on their arXiv abstract page in this session. **[snippet]** means the information comes from search snippets or third-party summaries only. **[background]** means a well-known pre-2025 paper cited from prior knowledge with its arXiv ID, not re-fetched in this session. Dates below are arXiv v1 submission dates unless stated otherwise.

The thesis system escalates BM25/dense, then hybrid RRF, then cross-encoder rerank, then agentic multi-query with correction, then visual/cloud VLM. It stops at a hand-tuned sufficiency score (dense similarity, margin, coverage, reranker sigmoid, threshold 0.52). The literature below is organised around that design.

## Q1. What is new in adaptive RAG after Adaptive-RAG, Self-RAG, CRAG, FLARE, DRAGIN, SeaKR, Probing-RAG and UAR? Which methods use internal states, retrieval-score features, or small classifiers?

### Takeaway
2026 work has moved from "invent a new trigger" to two things. One is **evaluation discipline**: budget-matched frontiers, harm rates, threshold transfer, and query-only controls. The other is **cheap, calibrated gates on pre-LLM retrieval features**, i.e. logistic regression with Platt scaling on score-list statistics. That second family is the closest to the thesis design. Several Sep–Nov 2026 preprints show such gates help, but they also show that retrieval-score features must be proven against a query-only baseline, and that calibration does not transfer across domain-difficulty shifts.

### Cited Findings

**Background (2023–2024, the families the thesis must position against) [background]**
- Adaptive-RAG (Jeong et al., NAACL 2024) trains a T5-Large query-complexity classifier to route among no-retrieval, single-step, and multi-step retrieval. It is a small-classifier, pre-retrieval, query-only router — [arXiv 2403.14403](https://arxiv.org/abs/2403.14403); the method description is confirmed in [2604.03455](https://arxiv.org/html/2604.03455v1).
- Self-RAG (Asai et al., ICLR 2024) uses learned reflection tokens (Retrieve, ISREL, ISSUP, ISUSE) and needs a fine-tuned generator — [arXiv 2310.11511](https://arxiv.org/abs/2310.11511).
- CRAG (Yan et al., 2024) has a lightweight T5 retrieval evaluator that outputs Correct, Incorrect, or Ambiguous, and triggers web search or knowledge refinement. It is the closest ancestor of "judge the retrieved evidence, then escalate" — [arXiv 2401.15884](https://arxiv.org/abs/2401.15884).
- FLARE (Jiang et al., EMNLP 2023) retrieves when the probability of an upcoming token is low. It uses generation-confidence signals — [arXiv 2305.06983](https://arxiv.org/abs/2305.06983).
- DRAGIN (Su et al., ACL 2024) triggers on token entropy, attention, and semantic weight. It uses internal states — [arXiv 2403.10081](https://arxiv.org/abs/2403.10081).
- SeaKR (Yao et al., 2024) triggers on self-aware uncertainty read from FFN hidden states. It uses internal states — [arXiv 2406.19215](https://arxiv.org/abs/2406.19215).
- Probing-RAG (Baek et al., 2024) puts probes on intermediate hidden layers to decide retrieval. It uses internal states plus a small classifier — [arXiv 2410.13339](https://arxiv.org/abs/2410.13339).
- UAR (Cheng et al., 2024) uses unified classifiers for intent, knowledge, time-sensitivity, and self-awareness. It is a small classifier — [arXiv 2406.12534](https://arxiv.org/abs/2406.12534).

**2025 key items**
- Moskvoretskii et al., "Adaptive Retrieval Without Self-Knowledge? Bringing Uncertainty Back Home" (ACL 2025 long, pp. 6355–6384) — [arXiv 2501.12835](https://arxiv.org/abs/2501.12835), [ACL Anthology](https://aclanthology.org/2025.acl-long.319/).
  - The authors compare 35 adaptive retrieval methods, including 27 uncertainty-estimation methods, on 6 QA datasets with 10 metrics.
  - Simple uncertainty methods are more efficient than complex pipelines, using fewer than 1 retriever call and at most 2 LM calls per question.
  - They beat baselines on single-hop questions and match them on multi-hop questions.
  - An oracle "Ideal" estimator shows a large remaining gap.
- TARG, "Retrieval as a Decision: Training-Free Adaptive Gating for Efficient RAG" (Nov 2025, revised Apr 2026) — [arXiv 2511.09803](https://arxiv.org/abs/2511.09803), [html v2](https://arxiv.org/html/2511.09803v2) **[snippet]**.
  - The model drafts a short answer without context, estimates uncertainty from it, and retrieves only above a threshold.
  - The authors report 70–90% less retrieval than always-retrieve, with equal or better EM/F1.

**2026 (Jan–Aug)**
- RAGRouter-Bench (Feb 2026) is a benchmark for adaptive RAG routing grounded in query–corpus compatibility. Adaptive routing beats fixed strategies on cost-effectiveness — [arXiv 2602.00296](https://arxiv.org/abs/2602.00296) **[snippet]**.
- "Lightweight Query Routing for Adaptive RAG: A Baseline Study on RAGRouter-Bench" (Apr 2026) uses lighter classifiers in the Adaptive-RAG style. It warns that a majority-class baseline can show large token savings with weak macro-F1, so savings alone are misleading — [arXiv 2604.03455](https://arxiv.org/html/2604.03455v1) **[snippet]**.
- ReaLM-Retrieve, "When to Retrieve During Reasoning: Adaptive Retrieval for Large Reasoning Models" (Apr 2026, listed as SIGIR 2026), targets retrieval during long reasoning chains. It reports 1.8 retrieval calls vs. 2.1 for Self-RAG, and F1 71.2 vs. 61.9 — [arXiv 2604.26649](https://arxiv.org/html/2604.26649) **[snippet]**.
- CA-RAG, "Cost-Aware Query Routing in RAG: Empirical Analysis of Retrieval Depth Tradeoffs" (Jun 2026), routes each query to one of a discrete catalog of strategy bundles. It reports 26% fewer billed tokens than always-heavy retrieval at equivalent quality — [arXiv 2606.02581](https://arxiv.org/abs/2606.02581) **[snippet]**.
- "The Coverage Illusion" (Hussain & Nielbo, 26 May 2026) is a production case study of the Danish National Encyclopedia RAG **[verified abs]** — [arXiv 2605.27220](https://arxiv.org/abs/2605.27220).
  - It covers 20,000 query–workflow pairs and 5 workflows.
  - Synthetic queries suggested HyDE or expansion was needed for more than 90% of queries. Real traffic needed it for only 27.8%.
  - Pre-retrieval routing cannot detect this gap, so the authors propose a **post-retrieval cheap-to-expensive cascade** that escalates only when a step fails.
  - Results: +0.140 composite over Always-HyDE, −31.8% latency, and 72.2% of queries served without LLM augmentation. No training is needed.
- "When Should Active RAG Retrieve? A Budget-Aware Evaluation of Utility, Calibration, and Cost" (Qian et al., 27 Jul 2026, KDD 2026 Workshop on Evaluation and Trustworthiness of Agentic AI) **[verified abs]** — [arXiv 2607.24010](https://arxiv.org/abs/2607.24010).
  - Retrieval is framed as utility: it is useful only if it flips a wrong no-retrieval answer to correct.
  - Simple uncertainty and retrieval-score baselines often rival learned routers. Router rankings change across datasets and budgets.
  - Retrieval harm (correct answer turned wrong) is non-negligible.
  - Thresholds calibrated on past data can miss the target usage rate on future data.
  - The authors recommend reporting frontiers, realized usage, threshold-transfer error, harm rates, and cost breakdowns.

**2026 (Sep–Nov, priority window)**
- "Beyond the Query: Do Retrieval Signals Improve Adaptive Multimodal RAG Routing?" (Li, Zhang, Ming; 11 Sep 2026; cs.LG; no venue) **[verified abs]** — [arXiv 2609.12437](https://arxiv.org/abs/2609.12437).
  - The setting is document, audio, and video RAG, deciding RUN/SKIP for re-retrieval, reranking, or multimodal steps.
  - The authors matched query-only routers against query+retrieval-signal routers.
  - On held-out data, retrieval signals did **not** reliably improve routing over query-only. Some signals predict whether a step helps, but that does not translate into better RUN/SKIP decisions.
  - In the authors' words, "the incremental value of retrieval signals must be demonstrated rather than assumed."
- "Per-Query Gating of LLM Rerankers for Multi-Hop Retrieval" (A. Bacellar, 19 Sep 2026; cs.IR; no venue; code included) **[verified abs]** — [arXiv 2609.22880](https://arxiv.org/abs/2609.22880).
  - On top of HippoRAG2, LLM rerankers cost about $0.2–0.3 per 1k queries and about 1 s of tail latency. They improve top-K coverage in 7 of 9 cells, by up to +34.8 pp.
  - The gate uses 27 score and lexical statistics from two retrieval lists, plus a PCA of a small query embedding. All choices are made within the training fold.
  - Rule 1 skips 51% of reranker calls at −1.2 pp average LastHop@K. Harmful skips total 190 vs. 136 beneficial. A random gate at the same skip rate loses 2–11 pp.
  - Rule 2 sets a budget on harmful skips using **Platt-calibrated** harm probabilities. At a 1 pp budget it skips 42% at −0.8 pp, but realised harm exceeded the budget in 6 cells (1.45 vs. 0.83 pp, attributed to "selection optimism").
  - Platt scaling cut ECE from 0.094 to 0.025, but discrimination stayed weak (AUC 0.16–0.70).
  - The author publicly corrected an earlier "73% lossless" claim, which rested on an oracle fallback.
- "Predictable Failure in Multi-Hop Retrieval: Score-Distributional Confidence Scoring and Abstention" (A. Bacellar, v1 18 Sep 2026, v2 18 Oct 2026; cs.IR) **[verified abs]** — [arXiv 2609.22056](https://arxiv.org/abs/2609.22056).
  - RegimeAbstain uses a Retrieval Confidence Score: a **logistic function of up to 9 query/ANN-score structural features**, with no LLM call, computed in under 1 ms (the under-1 ms figure is from a search snippet).
  - The proposed metric is the Confident-Wrong-Answer Rate (CWAR). Baseline CWAR ranges from 14.5% to 62.1% across 5 regimes.
  - On MuSiQue (LLM-judge pipeline) at 50% coverage, CWAR fell from 39.5% to 20.6%. ECE was 0.035. Transfer MuSiQue→2Wiki cost −0.5 pp AUC.
  - Formal claims: confident-failure reduction is possible only if retrieval features carry information about retrieval success. This is weaker in dense-only pipelines. No single ANN feature dominates across regimes; query length dominates on MuSiQue and hop-1 concentration on HoVer.
- "Confidence-Based Adaptive Retrieval Fails Where It Matters Most: A Paradox in Biomedical QA" (She et al., 23 Nov 2026; listed cs.CV; "accepted to BIBM 2027 Workshop" per the page, which is an odd venue year, so treat as unverified) **[verified abs]** — [arXiv 2611.33210](https://arxiv.org/abs/2611.33210).
  - On standard medical exam questions, confidence AUROC is 0.78–0.89, but retrieval changes accuracy only by −1.4 to +2.4%.
  - On specialist questions, AUROC drops to 0.506 (near random), while retrieval helps by +11.2%.
  - Five uncertainty signals fail the same way: first-token probability, margin, entropy, sampling consistency, and verbalized confidence.
  - Five post-hoc recalibrations also fail (best AUROC 0.507).
  - Conclusion: when target-domain calibration is unknown, always-retrieve is safer.
- VikingRAG (Sep 2026) works on structured documents. It finds that judging whether one-round evidence is sufficient is the hard part of adaptive escalation, and its checker still misses needed escalations in more than 5% of cases on many datasets — [arXiv 2609.11390](https://arxiv.org/pdf/2609.11390) **[snippet]**.
- "Beyond Retrieval Failure: Understanding Why LLMs Miss Evidence in Multi-Hop RAG" (arXiv 2610.21184, Oct 2026) — [PDF](https://arxiv.org/pdf/2610.21184) **[title only, content not verified]**.

### Inferences
- The thesis heuristic (dense similarity, margin, coverage, reranker sigmoid) belongs to the **retrieval-score-feature, post-retrieval** family, like CRAG's evaluator, RegimeAbstain, the per-query reranker gate, and the Coverage Illusion cascade. It is not an internal-state method like DRAGIN, SeaKR, or Probing-RAG. This is a defensible choice for a system with local Ollama models and a cloud VLM, because hidden states are not uniformly accessible and the costly step (the cloud VLM) is precisely what needs gating.
- The Coverage Illusion is the strongest published precedent for the thesis' "cheap → expensive, stop when sufficient" architecture. Its argument that pre-retrieval routing cannot see corpus coverage justifies post-retrieval sufficiency checks over an Adaptive-RAG-style query classifier.
- The 2609.12437 result is a direct threat to the thesis' claims. The thesis should include a **query-only control** (for example, logistic regression on query length, token count, presence of visual or "screenshot" intent, and filename match) and show that retrieval features add value over it.
- The 2611.33210 and 2609.22880 results argue for reporting **harmful-stop rates** (stopped early when escalation would have fixed the answer), not just accuracy and cost.

### Gaps
- No full-text numbers were obtained for ReaLM-Retrieve, CA-RAG, RAGRouter-Bench, or VikingRAG; their figures come from snippets.
- No Sep–Nov 2026 paper was found that trains internal-state probes specifically for escalation in cascades. Search coverage of October–November 2026 arXiv listings was thin, and the search index returned almost no 2610/2611 IDs. A direct arXiv listing crawl would be needed.

## Q2. "Sufficient context" (Joren et al., ICLR 2025) and follow-ups: autoraters for context sufficiency, selective generation and abstention

### Takeaway
Sufficient context separates "is the context enough to answer?" from "is it relevant?". It shows that combining a sufficiency signal with model confidence improves selective accuracy. The 2026 follow-ups (SURE-RAG, S2G-RAG, RINSE, the Search-R1 stopping judge) move toward **cheap, local, set-level sufficiency verifiers built from interpretable features**. RINSE (Sep 2026) is the most directly transferable: coverage of question parts, an answer-containing passage, and a small-LM sufficiency judgment, at 36.5 ms per query.

### Cited Findings
- Joren et al., "Sufficient Context: A New Lens on Retrieval Augmented Generation Systems" (ICLR 2025) — [arXiv 2411.06037](https://arxiv.org/abs/2411.06037), [ICLR proceedings](https://proceedings.iclr.cc/paper_files/paper/2025/hash/33dffa2e3d2ab74a783d1a8c292f66d9-Abstract-Conference.html), [Google Research blog](https://research.google/blog/deeper-insights-into-retrieval-augmented-generation-the-role-of-sufficient-context/), [code](https://github.com/hljoren/sufficientcontext).
  - The paper defines sufficient context and builds an LLM autorater with about 93% accuracy.
  - Its selective generation combines the sufficiency label with self-rated confidence to decide whether to abstain.
  - It reports up to +10 points of selective accuracy at equal coverage, especially on HotpotQA multi-hop (figures from search summary of the paper).
- RefusalBench (NeurIPS 2025) tests whether models refuse when the context is insufficient — **[snippet; title and venue only]**, cited in the search results around [2411.06037](https://arxiv.org/pdf/2411.06037).
- S2G-RAG, "Structured Sufficiency and Gap Judging for Iterative Retrieval-Augmented QA" (Apr 2026) — [arXiv 2604.23783](https://arxiv.org/pdf/2604.23783) **[snippet]**.
  - The judge outputs both sufficiency and what is missing (the gap), which drives the next query.
  - It rarely accepts insufficient evidence, but it often rejects evidence that is actually sufficient. It is conservative, which means over-escalation.
- SURE-RAG, "Sufficiency and Uncertainty-Aware Evidence Verification for Selective RAG" (Qiu, Han, Huang; arXiv 2605.03534, May 2026, mirror dates conflict) — [arXiv](https://arxiv.org/abs/2605.03534), [html](https://arxiv.org/html/2605.03534v1) **[snippet + third-party summaries]**.
  - Claim–passage pairs are scored as support, refute, or neutral by a shared verifier, then aggregated into **4 interpretable feature blocks: coverage, relation strength, uncertainty, and retrieval**.
  - The output is SUPPORTED, REFUTED, or INSUFFICIENT, which maps to answer or abstain.
  - Reported Macro-F1 is 0.8951 vs. 0.7284 for GPT-4o on controlled sufficiency in HotpotQA-RAG v3.
  - On HaluBench the ranking reverses (0.3343 vs. 0.7389 unsafe-F1), showing that sufficiency verification and hallucination detection are distinct tasks.
  - One review says retrieval uncertainty was the largest single contributor in the ablation (unverified).
- RINSE, "Relevance Is Not Sufficient Evidence: Detecting Evidence Gaps Before Generation in RAG" (Chen, Hua, Xiao; 27 Sep 2026; cs.CL/IR/LG; 22 pp.) **[verified abs]** — [arXiv 2609.37469](https://arxiv.org/abs/2609.37469).
  - 12 generators still answered 40.0–99.3% of insufficient-evidence questions even when told to abstain.
  - Existing test sets leak labels through lexical overlap or evidence position, so the authors build a paired benchmark using substitution, deletion, and question-swap.
  - RINSE combines (i) whether every part of the question is covered, (ii) whether any passage contains an answer, and (iii) whether a small LM judges the passages jointly sufficient.
  - It scores 0.837 (chance 0.5) vs. the best of 10 prior methods at 0.746 and a frontier API model at 0.784. Worst-dataset score is 0.684.
  - It runs locally before generation in 36.5 ms per question on 1 GPU.
- "When Should Multi-Round RAG Stop? Structured Stopping Judgments and Retrieval Reduction in Search-R1" (W. Luo, 13 Aug 2026) **[verified abs]** — [arXiv 2608.13237](https://arxiv.org/abs/2608.13237).
  - The author adapts the S2G-RAG judge as a Qwen3.5-2B model trained on 3,009 states from 900 HotpotQA questions, then inserted into a frozen Search-R1.
  - Retrieval calls fell by only 3.70%, at −0.625 pp EM.
  - The author states that this does not establish safe stopping or lower total cost. It is a sobering negative result.
- "When Iterative RAG Beats Ideal Evidence" (arXiv 2601.19827, v4) diagnoses early-stopping miscalibration in both directions: stopping on insufficient evidence and continuing when evidence is already sufficient — [html](https://arxiv.org/html/2601.19827v4) **[snippet]**.
- TASR, "Training-Free Adaptive Stopping for Iterative Retrieval" (Jun 2026), stops when the answer repeats across rounds and the calibrated probability of correctness exceeds 0.25 — [arXiv 2606.13814](https://arxiv.org/pdf/2606.13814) **[snippet]**.

### Inferences
- The thesis' "coverage" feature already approximates RINSE's (i). Adding (ii), an "answer-bearing passage" check (for example, NLI or extractive QA span confidence over the top-k), and optionally (iii), a small local Ollama judge, would ground the sufficiency score in the 2026 literature at low cost.
- SURE-RAG's four feature blocks (coverage, relation strength, uncertainty, retrieval) are an almost one-to-one justification for a **feature-based, interpretable** sufficiency score like the thesis', as opposed to a black-box LLM judge.
- S2G-RAG and 2608.13237 suggest that LLM-judge stopping tends to be conservative and yields small savings. For the thesis, this argues for keeping the cheap feature-based gate as the primary stopper and using an LLM judge only at the boundary, around the 0.52 threshold.
- TASR's "answer stability across rounds" is a cheap extra signal for the agentic multi-query stage.

### Gaps
- No full-text verification was done for SURE-RAG and S2G-RAG numbers.
- No 2026 Google follow-up to Sufficient Context was found.
- RefusalBench details were not verified.

## Q3. Uncertainty estimation and calibrated confidence for RAG: semantic entropy, conformal prediction, selective prediction, risk–coverage curves, conformal abstention

### Takeaway
2026 brought conformal and risk-controlled calibration directly to **cascaded RAG** (BalanceRAG), retrieval-only abstention (RegimeAbstain), and context selection. It also brought robustness warnings: conformal factuality is fragile under distribution shift and distractors, and realised harm can exceed promised budgets because of selection optimism. Risk–coverage curves, AUC of accuracy–coverage, ECE, and confident-wrong rates are now the standard way to report these results.

### Cited Findings
- Semantic entropy (Farquhar et al., Nature 2024) is the reference generation-uncertainty method. It clusters sampled answers by meaning and computes entropy over clusters **[background]** — [Nature 630, 625–630](https://www.nature.com/articles/s41586-024-07421-0).
- TRAQ (Li et al., NAACL 2024) gives a conformal end-to-end correctness guarantee for retrieval-augmented QA and is cited as the main conformal baseline in 2026 work **[background]** — [arXiv 2307.04642](https://arxiv.org/abs/2307.04642).
- BalanceRAG, "Joint Risk Calibration for Cascaded RAG" (Jia et al., 19 May 2026, cs.CL; no venue) **[verified abs]** — [arXiv 2605.20084](https://arxiv.org/abs/2605.20084).
  - The cascade is LLM-only, then escalate to RAG if uncertain, then abstain if neither branch is trustworthy.
  - Each pair of thresholds is treated as a point on a 2-D grid. **Sequential graphical testing** selects pairs that keep system-level error among accepted answers at or below a target risk.
  - It also supports multi-risk calibration that bounds retrieval usage at the same time.
  - The authors claim it meets the target risk with more coverage and fewer retrieval calls than always-RAG. The abstract gives no numbers.
- "Is Conformal Factuality for RAG-based LLMs Robust? Novel Metrics and Systematic Insights" (Mar 2026) proposes correctness–informativeness trade-off metrics. Conformal filtering is fragile under distribution shift and distractors — [arXiv 2603.16817](https://arxiv.org/pdf/2603.16817) **[snippet]**.
- "Principled Context Engineering for RAG: Statistical Guarantees via Conformal Prediction" (Nov 2025) applies conformal guarantees to context selection — [arXiv 2511.17908](https://arxiv.org/pdf/2511.17908) **[title/snippet only]**.
- FinAbstain (Jul 2026) is a multimodal RAG for financial forecasting. It combines temperature scaling, **isotonic regression**, conformal prediction, and a hybrid uncertainty score. Empty or multi-class prediction sets trigger abstention — [arXiv 2607.24875](https://arxiv.org/html/2607.24875v1) **[snippet]**.
- RegimeAbstain (2609.22056) reaches ECE 0.035 with a logistic score on ANN features and introduces the CWAR metric at fixed coverage **[verified abs]** — [arXiv](https://arxiv.org/abs/2609.22056).
- In the per-query reranker gate (2609.22880), Platt scaling cut ECE from 0.094 to 0.025, but realised harm still exceeded the calibrated budget (1.45 vs. 0.83 pp) **[verified abs]** — [arXiv](https://arxiv.org/abs/2609.22880).
- "Entropic Claim Resolution: Uncertainty-Driven Evidence Selection for RAG" (Mar 2026) — [arXiv 2603.28444](https://arxiv.org/pdf/2603.28444) **[title only]**.
- Tooling: `conformal-rag`, a community GitHub repo claiming FDR-bounded hallucination abstention, is unvetted — [GitHub](https://github.com/vagi5314/conformal-rag). The curated list [awesome-conformal-prediction](https://github.com/valeman/awesome-conformal-prediction) covers the broader field.

### Inferences
- BalanceRAG's framing (thresholds per cascade stage, chosen jointly to control system-level risk) is the most principled way to justify **multiple thresholds** in the thesis' 5-stage escalation, instead of one global 0.52.
- A cheaper student-feasible version of BalanceRAG is a grid search over per-stage thresholds on a validation set, picking the cheapest configuration whose upper confidence bound on error (for example, Clopper–Pearson) is at or below the target. This is a Learn-Then-Test or conformal-risk-control style procedure. It should be labeled as such, not as BalanceRAG.
- Semantic entropy is likely too expensive for every query on local Ollama, since it needs several samples. It is suitable only as a final-stage check before the cloud VLM.

### Gaps
- No numeric results were obtained for BalanceRAG or the conformal factuality robustness paper.
- No Sep–Nov 2026 conformal-RAG paper was verified beyond 2609.22056.
- The "Conformal Abstention" page found during search (tmls.nyc) is a non-academic write-up and was not used.

## Q4. Benchmarks and evaluations comparing adaptive retrieval strategies for cost vs. quality

### Takeaway
The consistent finding from 2025–2026 is that **simple, cheap signals match or beat complex learned routers once budgets are matched**. Rankings are unstable across datasets and budgets. Retrieval can hurt. Savings-only metrics are misleading. Thresholds drift.

### Cited Findings
- Moskvoretskii et al. (ACL 2025): uncertainty methods are at least as good as complex pipelines and much cheaper, with fewer than 1 retriever call and at most 2 LM calls per question, across 35 methods and 6 datasets — [arXiv 2501.12835](https://arxiv.org/abs/2501.12835).
- Qian et al. (KDD 2026 workshop): simple baselines often rival learned routers; harm is non-negligible; threshold transfer error exists; rankings are unstable — [arXiv 2607.24010](https://arxiv.org/abs/2607.24010).
- RAGRouter-Bench (Feb 2026): adaptive routing beats fixed strategies on cost-effectiveness — [arXiv 2602.00296](https://arxiv.org/abs/2602.00296) **[snippet]**.
- 2604.03455: a majority-class router can fake large token savings with weak macro-F1 — [arXiv](https://arxiv.org/html/2604.03455v1) **[snippet]**.
- 2609.12437: retrieval signals do not reliably beat query-only routing on held-out data — [arXiv](https://arxiv.org/abs/2609.12437).
- 2611.33210: confidence-based routing collapses under domain-difficulty shift (AUROC 0.506) — [arXiv](https://arxiv.org/abs/2611.33210).
- Coverage Illusion: synthetic queries badly overestimate how often escalation is needed (more than 90% vs. 27.8%) — [arXiv 2605.27220](https://arxiv.org/abs/2605.27220).

### Inferences
- The thesis evaluation should include the following:
  - A plot of quality vs. mean cost, with cost measured in stages reached, LLM/VLM calls, tokens, latency, and cloud images sent.
  - Fixed baselines: always-stage-1, always-full-cascade, and an oracle that stops at the first stage with a correct answer.
  - A random gate at the same stop rate.
  - A query-only gate.
  - A harm audit: early stops that were wrong but would have been fixed by escalation, versus escalations that turned a correct answer wrong.
- The Coverage Illusion warns against tuning the 0.52 threshold only on synthetic or LLM-generated questions. If possible, the thesis should collect a small set of real user queries over its own corpus, consistent with the AGENTS.md rule on chunk-ID golds.

### Gaps
- Full numeric tables from 2607.24010 were not retrieved.

## Q5. RL-trained reasoning and search agents (Search-R1, R1-Searcher, DeepResearch) that learn when to search, and efficiency-aware variants that penalise over-search

### Takeaway
Search-R1-style agents over-search, especially on multi-hop tasks. 2025–2026 variants add over-search penalties, minimal-sufficient-depth rewards, or boundary-aware rewards that contrast search-on and search-off rollouts. Bolting a trained stopping judge onto a frozen Search-R1 saved only about 3.7% of calls. These methods require RL training of the policy model, which is out of scope for a master's thesis on local models, but they are useful for positioning.

### Cited Findings
- Search-R1 (Jin et al., 2025) trains interleaved reasoning and search with RL using outcome reward **[background]** — [arXiv 2503.09516](https://arxiv.org/abs/2503.09516).
- R1-Searcher (Song et al., 2025) uses two-stage outcome-based RL for search **[background]** — [arXiv 2503.05592](https://arxiv.org/abs/2503.05592).
- β-GRPO, "Search Wisely: Mitigating Sub-optimal Agentic Searches By Reducing Uncertainty" (May 2025), rewards only confident, correct search decisions. Its over-search rate is 19.89% vs. 21.10% for Search-R1-GRPO — [arXiv 2505.17281](https://arxiv.org/html/2505.17281), [code](https://github.com/mianzhang/Search-R1) **[snippet]**.
- MMSearch-R1 (Jun 2025) teaches large multimodal models when to search, which is relevant to the thesis' visual stage — [arXiv 2506.20670](https://arxiv.org/html/2506.20670v1) **[title only]**.
- RECON (Oct 2025) adds reasoning with condensation for efficient RAG — [arXiv 2510.10448](https://arxiv.org/pdf/2510.10448) **[title only]**.
- AutoSearch (Apr 2026) generates intermediate answers at each step to find the **minimal sufficient search depth**. It rewards reaching that depth and penalises searching beyond it. The authors report that Search-R1 and StepSearch have high over-search ratios on multi-hop tasks — [arXiv 2604.17337](https://arxiv.org/html/2604.17337) **[snippet]**.
- SAAS (May 2026) is a self-aware RL method for over-search mitigation. It builds a boundary-aware reward by contrasting search-disabled and search-enabled rollouts, and uses staged optimisation to avoid reward hacking — [arXiv 2605.29796](https://arxiv.org/pdf/2605.29796) **[snippet]**.
- GraphRAG-Router (Apr 2026) is an RL-based router across GraphRAG and LLM modules — [arXiv 2604.16401](https://arxiv.org/html/2604.16401v1) **[snippet]**.
- The Search-R1 stopping-judge add-on saved only 3.70% of calls at −0.625 pp EM (Aug 2026) — [arXiv 2608.13237](https://arxiv.org/abs/2608.13237).
- Survey: "Deep Research: A Survey of Autonomous Research Agents" (Aug 2025) — [arXiv 2508.12752](https://arxiv.org/pdf/2508.12752).

### Inferences
- AutoSearch's "minimal sufficient depth" is the RL analogue of the thesis' "stop at the first sufficient stage". The thesis can use the same concept for its **oracle labels**: for each validation query, the label is the cheapest stage whose answer or evidence is correct. Those labels can train or tune a supervised gate without any RL.
- SAAS's contrast between search-on and search-off rollouts corresponds to measuring escalation utility per query (answer at stage k vs. stage k+1), which also matches the utility framing in 2607.24010.

### Gaps
- No Sep–Nov 2026 RL over-search paper was verified.
- No numbers were verified for AutoSearch or SAAS.

## Q6. Practical, cheap techniques a student could add in a few weeks

### Takeaway
The best-supported recipe from 2025–2026 has six steps:
1. Log per-stage features and outcomes.
2. Derive "cheapest sufficient stage" labels.
3. Fit a **logistic regression on retrieval-score features, with a query-only control**.
4. Calibrate it with Platt or isotonic scaling on a held-out split.
5. Choose per-stage thresholds on a validation set under an explicit risk or cost budget.
6. Report risk–coverage or cost–quality frontiers, ECE, harmful-stop rate, and threshold transfer on a test split.

Every component has a 2026 precedent.

### Cited Findings
- Logistic score on retrieval and ANN features, with no LLM call: up to 9 features, ECE 0.035, transfers across datasets — [2609.22056](https://arxiv.org/abs/2609.22056).
- Gate on 27 score and lexical statistics from two retrieval lists plus query-embedding PCA, Platt-calibrated, all choices made in the training fold, with a random-gate control — [2609.22880](https://arxiv.org/abs/2609.22880).
- Interpretable sufficiency features (coverage, relation strength, uncertainty, retrieval) — [SURE-RAG 2605.03534](https://arxiv.org/abs/2605.03534) **[snippet]**.
- Three-signal pre-generation sufficiency detector (question coverage, answer-bearing passage, small-LM judge) running in 36.5 ms — [RINSE 2609.37469](https://arxiv.org/abs/2609.37469).
- Training-free cheap→expensive post-retrieval cascade — [Coverage Illusion 2605.27220](https://arxiv.org/abs/2605.27220).
- Joint per-stage threshold calibration with a risk guarantee — [BalanceRAG 2605.20084](https://arxiv.org/abs/2605.20084).
- Answer-stability stopping for iterative rounds — [TASR 2606.13814](https://arxiv.org/pdf/2606.13814) **[snippet]**.
- Reporting checklist (frontiers, realized usage, threshold-transfer error, harm rate, cost breakdown) — [2607.24010](https://arxiv.org/abs/2607.24010).
- Isotonic regression and temperature scaling used as RAG abstention calibrators — [FinAbstain 2607.24875](https://arxiv.org/html/2607.24875v1) **[snippet]**.
- Warning that calibration may not survive domain-difficulty shift — [2611.33210](https://arxiv.org/abs/2611.33210).
- Warning that budgets set on calibrated probabilities can be exceeded through selection optimism — [2609.22880](https://arxiv.org/abs/2609.22880).

### Inferences (concrete plan for the thesis; "Utilità per la tesi")
- **Utilità per la tesi — feature logging.** At each stage, log dense top-1 score, top1–top2 margin, score entropy and slope over the top-k, BM25 top-1, RRF agreement (overlap between the BM25 and dense top-k), query-term coverage, cross-encoder top-1 sigmoid and margin, number of distinct sources, filename-match flag, visual-intent flag, query length, and stage index. Store them with the chunk IDs from `/projects/<id>/chunks`, which keeps the AGENTS.md reproducibility rules.
- **Utilità per la tesi — labels.** For each validation query, run the full cascade once offline, judge each stage's evidence against the chunk-ID golds (for example, Recall@k at least 1 for the gold chunk) and optionally the answer. Label y_k = 1 if stage k's evidence is sufficient. The "cheapest sufficient stage" is the oracle. This mirrors AutoSearch's minimal sufficient depth and the utility framing of 2607.24010.
- **Utilità per la tesi — model.** Replace the hand-weighted sum with logistic regression in scikit-learn (`LogisticRegression` plus `CalibratedClassifierCV(method="sigmoid" | "isotonic")`), either one model per stage or one model with a stage feature. Prefer Platt (sigmoid) on small data, since isotonic needs more samples. The current hand-tuned 0.52 score becomes a baseline row in the results table.
- **Utilità per la tesi — controls.** Compare four gates: (a) the current heuristic at 0.52, (b) logistic regression on retrieval features, (c) logistic regression on query-only features, and (d) a random gate at the same stop rate. This answers the 2609.12437 critique directly.
- **Utilità per la tesi — thresholds.** Choose per-stage thresholds on validation to minimise expected cost subject to harmful-stop rate at or below ε. Optionally use a binomial upper bound on harm, as a simplified Learn-Then-Test or BalanceRAG-inspired procedure, and label it as simplified. Report realised vs. targeted harm on test, since 2609.22880 shows over-runs.
- **Utilità per la tesi — metrics.** Report the following:
  - risk–coverage curves and AUC of accuracy–coverage;
  - ECE and a reliability diagram;
  - CWAR (confidently stopped yet wrong);
  - mean stages reached, cloud VLM calls, and images sent;
  - latency p50/p95;
  - harm rate (escalation made a correct answer worse);
  - threshold-transfer error across two corpora or two question sets.

  Keep local-only and cloud-VLM results separate, as AGENTS.md requires.
- **Utilità per la tesi — sufficiency upgrade (optional, about 1 week).** Add a RINSE-like "answer-bearing passage" feature from a local NLI or extractive-QA model over the top-3. Call a small local Ollama judge only when the calibrated probability lies near the threshold, for example between 0.4 and 0.65. This keeps the expensive judge rare.
- **Utilità per la tesi — positioning.** Present the thesis as a post-retrieval, feature-based, calibrated cascade (CRAG, Coverage Illusion, RegimeAbstain, per-query gating). It is not an internal-state method (DRAGIN, SeaKR, Probing-RAG) and not an RL agent (Search-R1, AutoSearch, SAAS). Cite Moskvoretskii et al. and 2607.24010 to argue that simple calibrated signals are competitive. Cite 2611.33210 and 2609.12437 as threats to validity.

### Gaps
- None of the 2026 papers above is peer-reviewed at a main venue except where noted: ReaLM-Retrieve is listed as SIGIR 2026 (snippet) and 2607.24010 is a KDD 2026 workshop paper. Most are single arXiv preprints, and several of the most relevant (2609.22056, 2609.22880) have a single author and a self-reported correction history. Cite them as preprints.
- No head-to-head study was found that compares Platt and isotonic calibration specifically for RAG sufficiency gates at small validation sizes (a few hundred queries).
