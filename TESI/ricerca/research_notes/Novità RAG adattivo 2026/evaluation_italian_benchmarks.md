# RAG evaluation methods/tools 2025–2026 and Italian RAG/QA benchmarks

Research date: 2026-11-26. Legend: **[V]** = verified this session on the primary page; **[S]** = from search snippet / secondary source only; **[BG]** = background from pre-2026 literature, URL given but not re-opened this session (verify before citing in the thesis).

## 1. State of RAG evaluation frameworks (RAGAS, DeepEval, TruLens, ARES, RAGChecker, Opik, Phoenix) and local-judge compatibility

### Takeaway
RAGAS is alive again: **0.4.4 released 14 Nov 2026** (after a 10-month gap since 0.4.3), Apache-2.0, with the 0.4 "collections" metric API replacing legacy `ragas.metrics` classes (deprecated, not removed). DeepEval has first-class Ollama support via CLI. Very little verifiable Sep–Nov 2026 news for the other frameworks surfaced; treat them as background.

### Cited Findings
- **[V] RAGAS 0.4.4** on PyPI: released Nov 14, 2026 (rc1 Nov 13); previous 0.4.3 Jan 13 2026, 0.4.2 Dec 23 2025, 0.4.1 Dec 10 2025; license Apache-2.0; tagline "Evaluation framework for RAG and LLM applications" — [PyPI ragas](https://pypi.org/project/ragas/)
- **[V] 0.4.4 release notes:** fixes CVE-2026-6587 in `MultiModalFaithfulness`/`MultiModalRelevance` (image URLs fetched only from public addresses; local files only with explicit opt-in to one allowed directory). Behaviour change: local image paths no longer loaded by default in the collections API → unloaded images are passed as text with a warning, **so multimodal scores may shift vs. earlier versions**. Also: `import ragas` fixed for `langchain-community` 0.4; sync clients usable inside async metrics; deprecation warnings now point to valid `collections` imports; generic "fix testset generation bugs" (#2568) — [GitHub releases vibrantlabsai/ragas](https://github.com/vibrantlabsai/ragas/releases)
- **[V] 0.4.3 (13 Jan 2026):** added `DSPyOptimizer` (MIPROv2) for metric-prompt optimization; **`FactualCorrectness` language adaptation enabled**; system-prompt support for `InstructorLLM` and `LiteLLMStructuredLLM` — [GitHub releases](https://github.com/vibrantlabsai/ragas/releases)
- **[V] 0.4.0 (Dec 2025):** collections API documented for remaining metrics; context recall, answer relevancy, faithfulness, factual correctness moved to modular `BasePrompt`; `llm_factory` migrated to `instructor.from_provider`; dual adapters Instructor + LiteLLM (LiteLLM is the practical route to Ollama; Ollama not named in notes). Legacy-metric deprecation (#2519) arrived in 0.4.2 — [GitHub releases](https://github.com/vibrantlabsai/ragas/releases)
- **[S]** Note the repo is now under `vibrantlabsai/ragas` (formerly explodinggradients). A **fork `ragas-ng` 2026.11.0 (12 Nov 2026)** removes legacy metrics and drops LangChain integrations — not upstream — [PyPI ragas-ng](https://pypi.org/project/ragas-ng/2026.11.0/)
- **[S] DeepEval + Ollama:** `deepeval set-ollama <model>` sets Ollama as default judge for all metrics; `deepeval unset-ollama` reverts; embeddings via `deepeval set-ollama-embeddings`; default judge otherwise OpenAI — [DeepEval Ollama docs](https://deepeval.com/integrations/models/ollama); a PyPI page lists v3.9.5 (date not confirmed) — [PyPI deepeval 3.9.5](https://pypi.org/project/deepeval/3.9.5/). No Nov-2026 DeepEval release could be verified.
- **[BG] ARES** (Saad-Falcon et al., 2023/NAACL 2024): trains lightweight judges + prediction-powered inference for confidence intervals with a small human-labelled set — [arXiv 2311.09476](https://arxiv.org/abs/2311.09476)
- **[BG] RAGChecker** (Amazon, 2024/NeurIPS D&B): claim-level metrics (claim recall/precision, context utilization, noise sensitivity, hallucination, self-knowledge, faithfulness) via claim extraction + entailment checking — [arXiv 2408.08067](https://arxiv.org/abs/2408.08067)
- **[S] General practice note:** judge should be equal to or stronger than the system model being tested — [practical RAG testing guide](https://serhiismetanskyi.github.io/digital-garden/llm-evaluation/03_practical/14_practical_rag_testing/)

### Inferences
- For the thesis, pin `ragas==0.4.4` (or 0.4.3) and use the `ragas.metrics.collections` API; record version in every run manifest (AGENTS.md requires model revisions/prompts to be preserved). Any metric whose prompt you rewrite, translate to Italian, or re-score with a custom rubric must be labelled "RAGAS-derived/custom", not "official RAGAS" (AGENTS.md rule).
- If the visual subset is scored with RAGAS multimodal metrics, results from <0.4.4 and 0.4.4 are not comparable (image-loading default changed).
- Local judge via Ollama: RAGAS → LiteLLM (`ollama/<tag>`) or OpenAI-compatible endpoint `http://localhost:11434/v1`; DeepEval → native. Both rely on structured JSON output; small local models fail JSON parsing more often → log parse failures as a metric, don't silently drop.
- Framework-agnostic is safer for core metrics: compute Recall@k/nDCG/MRR yourself from gold chunk IDs (deterministic) and use frameworks only for LLM-judged metrics.

### Gaps
- No verifiable Sep–Nov 2026 release info found for TruLens, Opik (Comet), Arize Phoenix, DeepEval; versions not confirmed this session.
- RAGAS docs on whether metric prompts are auto-adapted to Italian (beyond `FactualCorrectness`) not checked.

## 2. LLM-as-a-judge reliability 2025–2026 and validating a local judge

### Takeaway
2026 evidence: judges can be highly self-consistent yet biased and poorly calibrated to humans; raw % agreement overstates validity by ~33–41 points vs. Cohen's κ; no study validates judges against Italian human labels, so the thesis must do its own small human validation.

### Cited Findings
- **[V] "Reliability without Validity"** (Norman, Rivera, Hughes; arXiv 2606.19544v1, 17 Jun 2026): 21 judges, 9 providers, MT-Bench/JudgeBench/RewardBench, ~541k judgments. "Kappa deflation": exact-match agreement exceeds Cohen's κ by 33–41 pp on MT-Bench; rankings shift up to 14 positions across benchmarks; two production judges show test-retest >0.95 together with position bias >0.10 ("consistency–bias paradox"); verbosity bias small (<0.011) under a pairwise rubric; proposes a "Minimum Viable Validation Protocol". **Caveat: arXiv page states a later version was withdrawn by arXiv admin** — cite v1 cautiously — [arXiv 2606.19544v1](https://arxiv.org/abs/2606.19544v1)
- **[V] Multilingual judges** (Doğruöz, Liao, Blaschke, Prange, Li, Adelani; arXiv 2607.02235, 2 Jul 2026): validate per target language; keep humans in loop on at least a small representative subset with statistical confidence estimates; use reference-based metrics where references exist; document annotator language/domain competence. No Italian-specific results; one surveyed judge covering Italian was only human-validated on English. Cites Fu & Liu (2025): average Fleiss' κ ≈0.3 across 25 languages — [arXiv 2607.02235](https://arxiv.org/html/2607.02235v1)
- **[S] Small Qwen3 judges** (0.6B/1.7B/4B): "thinking" variants more robust to positional, verbosity and identity biases; a minimum capacity is needed for hard domains — [arXiv 2509.13332](https://arxiv.org/html/2509.13332v1)
- **[S] Cost-effective improvements** (Apr 2026): small models benefit disproportionately from ensembling; best config up to 85.8% accuracy (+13.5 pp) — [arXiv 2604.13717](https://arxiv.org/abs/2604.13717)
- **[S]** Representation-as-a-judge: probing small-model hidden states approximates full LLM judges (Jan 2026) — [arXiv 2601.22588](https://arxiv.org/abs/2601.22588)
- **[S]** Long-form judge benchmark: judges unstable across scenarios; rubrics/references help but are not sufficient — [arXiv 2606.01629](https://arxiv.org/html/2606.01629v2)
- **[S]** Systematic comparison of prompt designs/rating scales/models (Oct 2026) — [arXiv 2610.05094](https://arxiv.org/pdf/2610.05094) (not opened)
- **[S]** "Dark current" null tests for judge reliability (Jun 2026) — [arXiv 2606.15610](https://arxiv.org/pdf/2606.15610) (not opened)
- **[V] JustifIT-QA** (EMNLP 2026) explicitly evaluates LLMs as judges of Italian legal answer correctness vs. expert ratings (numbers not on abstract page) — [ACL Anthology 2026.emnlp-main.593](https://aclanthology.org/2026.emnlp-main.593/)
- **[BG] Prometheus 2** (2024): open evaluator (7B, 8x7B) for direct assessment and pairwise ranking with custom rubrics — [arXiv 2405.01535](https://arxiv.org/abs/2405.01535)
- **[BG] Atla Selene Mini** (Jan 2025): 8B general-purpose judge — [arXiv 2501.17195](https://arxiv.org/abs/2501.17195) (ID not re-verified)

### Inferences
- Recommended protocol for the thesis (derived from the above): reference-based, rubric-anchored, binary/3-level labels (correct / partially / incorrect; faithful yes/no; abstained correctly yes/no) rather than 1–10 scores; temperature 0; fixed seed; judge ≠ generator family where possible (self-preference bias), or at least a different size; for pairwise, run both orders and count only consistent verdicts.
- Validation: double-annotate a stratified sample (e.g., 40–60 of the ~120 questions × 2–3 pipelines, ~100–150 items), report Cohen's κ (human vs. judge) and human–human κ if a second annotator exists, with bootstrap 95% CI; report raw agreement *and* κ given the kappa-deflation finding. Landis–Koch thresholds are conventional, not derived from these sources.
- Use the judge only for differences that exceed its measured error; report pipeline rankings with and without judge-dependent metrics.
- Paired tests (not from sources above, standard practice): McNemar / exact binomial for binary per-question outcomes, Wilcoxon signed-rank or paired bootstrap/permutation for continuous scores, Holm/BH correction across 7+1 pipelines; with n≈120, CIs are wide (ita-rag-bench reports ±7 pts on Recall@5 with n=135, see §5).

### Gaps
- No Italian-human-validated agreement figures for any open judge (Qwen, Prometheus, Selene) were found.
- Exact contents of the "Minimum Viable Validation Protocol" not read.

## 3. Citation/attribution and claim-level faithfulness (NLI checkers, multilingual)

### Takeaway
MiniCheck and HHEM remain the standard small checkers but evidence is English-centric; HHEM's multilingual claims are inconsistent across sources. For Italian, run your own calibration on the human-annotated subset or use an LLM judge with claim decomposition.

### Cited Findings
- **[S]** Vectara FaithJudge/leaderboard paper (EMNLP 2025 Industry): HHEM updated to HHEM-2.0 "with multilingual capabilities" and longer context; FaithJudge uses LLM judge with human-annotated examples — [arXiv 2505.04847](https://arxiv.org/html/2505.04847v2), [ACL 2025.emnlp-industry.54](https://aclanthology.org/2025.emnlp-industry.54.pdf)
- **[S]** Contradicting/weak source: OWASP AISVS checklist calls HHEM-2.1-Open English-only and lists a commercial HHEM-2.3 with 11 languages (not verified) — [OWASP AISVS](https://github.com/OWASP/AISVS/blob/main/1.0/research/chapters/C07-Model-Behavior/C07-02-Hallucination-Detection.md)
- **[S]** In a 2025 comparison, MiniCheck-RoBERTa-L and Bespoke-MiniCheck score above HHEM-2.1-Open on most English columns — [arXiv 2505.00506](https://arxiv.org/pdf/2505.00506)
- **[S]** 2026 multilingual hallucination work exists (MultiWikiQHalluA; CrossHallu on cross-language generalization of internal signals) but focuses mostly on English/other languages — [arXiv 2605.02504](https://arxiv.org/pdf/2605.02504), [arXiv 2607.04029](https://arxiv.org/pdf/2607.04029)
- **[S]** "Halluscoring 2026" first shared task on hallucination detection and answer verification (arXiv 2609.38355) — language/data not readable; authors suggest Arabic-focused team, Italian coverage unknown — [arXiv 2609.38355](https://arxiv.org/pdf/2609.38355)
- **[BG] MiniCheck** (2024): small fact-checkers at GPT-4 level on LLM-AggreFact, sentence-level grounding — [arXiv 2404.10774](https://arxiv.org/abs/2404.10774); **[BG] AlignScore** (2023): RoBERTa-based alignment function, English — [arXiv 2305.16739](https://arxiv.org/abs/2305.16739)

### Inferences
- Citation correctness can be decomposed into: (a) citation precision — each cited chunk ID entails the sentence it supports; (b) citation recall — each factual sentence has ≥1 supporting citation; (c) gold-overlap — cited chunk IDs ∩ gold chunk IDs. (c) is deterministic and needs no judge; (a)/(b) need NLI or LLM judge.
- For Italian, options: (1) multilingual NLI cross-encoders (e.g., mDeBERTa-XNLI family — not checked this session); (2) translate claim+evidence to English then MiniCheck (adds noise, document it); (3) local LLM judge with claim extraction (RAGChecker-style). Calibrate threshold on the human subset and report κ.

### Gaps
- No Italian benchmark for faithfulness checkers found; HHEM-2.x language support unresolved (conflicting sources).

## 4. Efficiency/cost reporting

### Takeaway
No official 2026 standard; best practice in recent papers is per-stage latency with p50/p95, tokens in/out, and (rarely) energy measured on stated hardware.

### Cited Findings
- **[S]** 2026 controlled experiment: RAG research reports accuracy and latency but energy is largely unmeasured; studies energy–latency–accuracy trade-offs of energy-saving techniques — [arXiv 2601.02522](https://arxiv.org/pdf/2601.02522)
- **[S]** On-device RAG (Snapdragon X Elite, Jun 2026): reports P95 query latency per hardware target (NPU ~17.9 s, CPU ~69.6 s, GPU ~107.4 s) and energy totals over 120 queries — [arXiv 2606.11257](https://arxiv.org/html/2606.11257)
- **[S]** Budget-aware Active-RAG evaluation of utility, calibration and cost (Jul 2026) — [arXiv 2607.24010](https://arxiv.org/pdf/2607.24010) (not opened)
- **[S]** Practitioner guidance: split p95 across embedding/retrieval/rerank/prefill/decode; retrieval ~35% of TTFT (blog, informal) — [technovice latency budget](https://www.technovice.net/post/latency-budget-production-rag)
- **[V]** ita-rag-bench reports indexing time, query latency and notes parse cost ~6 s (PyMuPDF) vs ~513 s (Docling) for ~700 pages on Apple M5 — [ita-rag-bench](https://github.com/massimiliano-dev/ita-rag-bench)

### Inferences
- For the cascade, report per-question: stages executed, escalation level reached, TTFT, total latency p50/p95 (and p99 if n allows), prompt/completion tokens from Ollama `prompt_eval_count`/`eval_count`, retrieval calls, cloud-VLM calls (separately, per AGENTS.md). Report memory as "RSS snapshot" unless true peak is measured. Energy on Mac: `powermetrics` gives an estimate — label as estimate. Warm vs. cold model load must be separated (Ollama keep-alive).
- Report accuracy–cost Pareto plots (correctness vs. mean latency/tokens) to justify adaptive escalation.

### Gaps
- No recognized standards-body guidance for RAG efficiency reporting found.

## 5. Italian benchmarks/datasets usable for RAG/QA

### Takeaway
Two genuinely new 2026 Italian RAG resources: **ita-rag-bench** (Oct 2026, Italian normative PDFs, chunker-independent evidence-span golds, MIT/CC BY 4.0) and **JustifIT-QA** (EMNLP 2026, Italian statutory QA with expert answers + evidence spans). IT-RAG-Bench (May 2026) is synthetic/template-based. EVALITA 2026 and CALAMITA contain no clear RAG track.

### Cited Findings
- **[V] ita-rag-bench** (GitHub massimiliano-dev): end-to-end benchmark of parsing+chunking+embedding+retrieval on 20 Italian normative acts (1990–2025, Gazzetta Ufficiale PDFs, 1–254 pages, tables, one scanned PDF); PDFs fetched by script with SHA-256 check. 150 Italian questions (50 dev / 100 test): factual 87, multi-hop 20, tabular 22, temporal 6, unanswerable 15 (excluded from metrics). **Draft, machine-assisted, not yet human-validated.** Gold = doc_id, article, comma, page, verbatim evidence spans; chunk relevant if it contains the span after normalization or ≥85% token alignment → **gold independent of chunker**. Metrics Recall@1/5/10, MRR@10, nDCG@10, plus indexing time/latency. Run `2026-10-26-mvp` (Apple M5, 32 GB): best hybrid (PyMuPDF+fixed+bge-m3) R@5 0.836 (95% CI 0.78–0.90); best dense 0.780 (Docling+structure+bge-m3); BM25 w/ Italian stemming 0.774; bge-m3 > e5-base by ~9 pts; structure-aware > recursive ~8.7; scanned act zero recall without OCR; glyph-code PDF near-zero with pypdf and Docling. Caveats: questions written reading PyMuPDF output (bias), single domain, ±7 pt CI at n=135. License: code MIT, datasets CC BY 4.0 — [ita-rag-bench](https://github.com/massimiliano-dev/ita-rag-bench)
- **[V] IT-RAG-Bench** (Cirillo, Desiato, Polese, Solimando; arXiv 2605.23618, 22 May 2026): synthetic; 3,200 passages (1,200 Italian Wikipedia, 800 PA FAQs, 1,200 civil-code articles; ~60 tokens each), 640 template-generated queries (seed 42), document-level relevance; 200 queries verified by two native speakers, κ=0.81. nDCG@10: GE2 0.282, mE5-L 0.279, E5-large 0.262, mMPNet 0.243, BGE-M3 0.238, LaBSE 0.189. Code+data stated public at github.com/cciro94/GoogleEmbeddings2-benchmark; dataset license not stated. Text/table inconsistency on Recall@10 (text says GE2 +1.2, table GE2 0.476 vs mE5-L 0.489) — [arXiv 2605.23618](https://arxiv.org/html/2605.23618)
- **[V] JustifIT-QA** (Dalla Noce, Bacciu, Farhang Doust, De Mattei; EMNLP 2026, Budapest, Oct 2026, pp. 13661–13685): "first Italian statutory QA dataset with expert-written answers and fine-grained evidence spans"; DARv2 dense retriever; judge-based critique/refine loop improves expert-rated quality when relevant context is retrieved; evidence extraction remains challenging. Dataset/code/retriever stated released; size, license and repo link not on abstract page — [ACL Anthology](https://aclanthology.org/2026.emnlp-main.593/)
- **[S] Italian legal HF resources:** AndreaSimeri/Italian_Civil_Code (2,969 articles, QA/article retrieval tags, ~2024) — [HF](https://huggingface.co/datasets/AndreaSimeri/Italian_Civil_Code); dossier-legal/italian-legal-corpus (pretraining-style, 4 open-data sources) — [HF](https://huggingface.co/datasets/dossier-legal/italian-legal-corpus); voilaj/swiss-caselaw (Italian ≈8.2%, 81,796 decisions) — [HF](https://huggingface.co/datasets/voilaj/swiss-caselaw). Licenses not checked.
- **[S] EVALITA 2026** (9th edition, workshop Bari 26–27 Feb 2026; 11 tasks accepted, 10 presented; 54 groups, 13 countries). Identified tasks: MultiPRIDE, Cruciverb-IT, ATE-IT, IMPOLS, GSI:detect, SVELA (LLM unlearning verification), EVWSD-ITA (visual WSD), PFB (Prometeia Financial Benchmark). No RAG/QA retrieval task identified — [ILC-CNR EVALITA 2026](https://www.ilc.cnr.it/en/events/evalita-2026/), [ACL Anthology event](https://aclanthology.org/events/evalita-2026/), [SVELA](https://svela-task.github.io)
- **[S] CALAMITA**: rolling Italian LLM benchmark (CLiC-it 2024), >20 tasks / ~100 subtasks; extended community paper arXiv 2512.04759 (Dec 2025; IJCoL vol. 12 no. 1, 2026) covering e.g. factual consistency, summarization, translation, code; no explicit RAG track found — [arXiv 2512.04759](https://arxiv.org/abs/2512.04759v1), [CLiC-it 2024](https://aclanthology.org/2024.clicit-1.116.pdf)
- **[S]** ITALIC, ItaEval, ITA-Bench evaluate Italian LLMs (knowledge/reasoning), not RAG pipelines; e.g., EngGPT2 benchmarked on ITALIC — [arXiv 2605.07731](https://arxiv.org/abs/2605.07731)
- **[S]** Legal RAG Bench (Mar 2026) end-to-end legal RAG benchmark (language not verified) — [arXiv 2603.01710](https://arxiv.org/pdf/2603.01710)
- **[BG] SQuAD-it** (Croce et al., 2018): ~60k automatically translated SQuAD QA pairs, extractive — [GitHub crux82/squad-it](https://github.com/crux82/squad-it) (license not re-checked). **[BG] MKQA** (Apple, 2020): 10k open-domain questions in 26 languages incl. Italian, CC BY-SA 3.0 (verify) — [arXiv 2007.15207](https://arxiv.org/abs/2007.15207). **[BG] MIRACL** (2022): 18 languages, to my knowledge **no Italian** split — [arXiv 2210.09984](https://arxiv.org/abs/2210.09984)

### Inferences
- **Utilità per la tesi:**
  - ita-rag-bench is the closest public analogue (Italian PDFs, Apple Silicon, Docling vs. others, unanswerables, evidence spans). Use as (a) related-work comparison, (b) external validity check: run the 7 pipelines on its 100-question test split with its corpus (CC BY 4.0 data, PDFs public acts) — a public, reproducible second corpus. Note it excludes unanswerables from metrics; the thesis can extend with abstention accuracy.
  - Its span-based, chunker-independent gold is directly relevant: since the thesis' golds are chunk IDs, add a span field so golds survive re-chunking; otherwise any chunking change invalidates Recall@k (AGENTS.md already requires a single versioned chunk artifact).
  - Its finding that BM25+Italian stemming ≈ best dense, and the scanned/glyph PDF failures, motivates the Docling OCR quality gate already in the codebase.
  - JustifIT-QA is a good citation for Italian evidence-grounded QA and Italian judge-vs-expert evaluation; check licence before reuse.
  - IT-RAG-Bench: cite as an example of human validation reporting (200-query sample, κ=0.81) — a template for validating your own dataset; weak as a corpus (template queries, short passages).
  - SQuAD-it/MKQA: only for bootstrapping question styles; translated/open-domain, not document-grounded RAG over PDFs.

### Gaps
- JustifIT-QA size/licence/HF link; IT-RAG-Bench data licence; full EVALITA 2026 task list (10th task unidentified); SQuAD-it and MKQA licences not re-verified this session.
- No Italian multimodal (visual) RAG benchmark found.

## 6. Synthetic question generation for RAG test sets and pitfalls

### Takeaway
RAGAS still ships a testset generator (only generic bug fixes in 0.4.4); 2026 Italian benchmarks show the main pitfalls — template/LLM-generated questions inflate lexical overlap and bias toward the parser whose output the author read — and both mitigate with human verification samples.

### Cited Findings
- **[V]** RAGAS 0.4.4 includes "fix testset generation bugs" (#2568), no detail; no testset changes in 0.4.0 notes — [GitHub releases](https://github.com/vibrantlabsai/ragas/releases)
- **[V]** ita-rag-bench: machine-assisted draft questions written while reading PyMuPDF output "may favor that parser"; human validation on roadmap — [ita-rag-bench](https://github.com/massimiliano-dev/ita-rag-bench)
- **[V]** IT-RAG-Bench: template-generated queries from titles/key phrases; authors call the GE2 vs mE5-L gap within variance for a template benchmark and recommend authentic corpora; 200-query human check κ=0.81 — [arXiv 2605.23618](https://arxiv.org/html/2605.23618)
- **[V]** Multilingual judge paper warns against LLM judges where references may conflict with the model's learned knowledge — relevant to LLM-generated golds — [arXiv 2607.02235](https://arxiv.org/html/2607.02235v1)

### Inferences
- Pitfalls to document: lexical leakage (question copies chunk wording → favours BM25/sparse), generator–judge–system same model family (circularity), single-chunk bias (few true multi-hop), parser bias (questions written from one pipeline's chunks), unanswerables that are trivially out-of-domain (inflates abstention accuracy) — include "near-miss" unanswerables on in-corpus topics.
- Mitigations: write/paraphrase questions from the original PDF view, not from chunks; stratify by type (factual, multi-hop, table, visual, unanswerable); human-validate 100% of the ~120 (feasible) and report a second-annotator κ on a subset; freeze dataset with hash.

### Gaps
- No 2026 paper specifically quantifying RAGAS testset-generator quality in Italian was found.
