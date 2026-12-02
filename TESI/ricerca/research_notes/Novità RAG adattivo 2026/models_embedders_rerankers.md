# Modelli per RAG italiano local-first (embedder, reranker, sparse/late interaction, LLM locali, encoder per routing): stato a fine novembre 2026

Data delle note: 2026-11-26. Stack attuale: `intfloat/multilingual-e5-small` + FTS5 BM25 + RRF k=60 + `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` + Ollama `qwen2.5:7b`.
Metodo: ricerche web e fetch delle pagine primarie (model card HF, Ollama library, Jina, arXiv). Molti risultati di ricerca vengono da aggregatori. Per questo indico per ogni fatto se l'ho verificato su una pagina primaria [P] o se viene solo da una fonte secondaria [S]. Le affermazioni non verificate in questa sessione (conoscenza pregressa, fino a giugno 2026) stanno in "Inferences" o "Gaps", etichettate.

---

## 1. Embedder multilingue piccoli e medi (fine 2026) e prestazioni in italiano

### Takeaway
Le novità più rilevanti per una macchina consumer sono due. Microsoft **harrier-oss-v1** (marzo/aprile 2026, MIT; 270M / 0.6B / 27B) dichiara 66.5 / 69.0 / 74.3 su MTEB(Multilingual, v2). Google **EmbeddingGemma 2** (6 ottobre 2026, Apache 2.0, ~270M di testo su 740M totali, multimodale) arriva a 61.36. Entrambe sono molto sopra multilingual-e5-small, ma nessuna delle due pubblica numeri per l'italiano. Il confronto va quindi misurato sul proprio gold set, cambiando solo l'embedder.

### Cited Findings
**EmbeddingGemma 2 (Google DeepMind): release del 6 ottobre 2026, la novità principale del periodo set-nov 2026**
- Annunciato il 6 ottobre 2026. Un unico spazio di embedding per testo, codice, immagini, video e audio. Pesi su HF (`google/embeddinggemma-2`) e Kaggle, licenza Apache 2.0 senza il gate di licenza Gemma della v1 [S] — [aiweekly](https://aiweekly.co/alerts/google-ships-embeddinggemma-2-740m-multimodal-embedder-apache-20); [mixed-news](https://mixed-news.com/en/?p=35813); [fonearena](https://www.fonearena.com/blog/494313/google-embeddinggemma-2.html)
- 740M parametri totali: modello di testo da 270M (130M transformer + 140M embedder), encoder visivo da 170M, encoder audio da 300M. Output a 768 dimensioni con Matryoshka (MRL) a 128/256/512/768, contesto di 8.192 token, licenza Apache 2.0 [P] — [HF model card](https://huggingface.co/google/embeddinggemma-2)
- MTEB multilingual v2 (768d): **61.36**, contro 61.15 di EmbeddingGemma 1 (+0.21). MTEB Code: 78.68 contro 68.76. MTEB English v2: 68.46. Nessun risultato per lingua, quindi nemmeno per l'italiano [P] — [HF model card](https://huggingface.co/google/embeddinggemma-2)
- Prompt asimmetrici: query `task: search result | query: {q}` (anche `question answering`, `fact checking`); documenti `title: {title} | text: {content}` oppure `title: none` [P] — [HF model card](https://huggingface.co/google/embeddinggemma-2)
- Paper: arXiv 2610.37364 (2026) [P, citato nella card] — [HF model card](https://huggingface.co/google/embeddinggemma-2)
- Ollama: il tag `embeddinggemma-2` (270m–740m, embedding/vision/audio) è nella library, aggiornato circa un mese fa. `embeddinggemma` (300m, v1) resta disponibile [P] — [Ollama library](https://ollama.com/library)
- Una fonte secondaria riporta che il leaderboard MTEB non conteneva ancora i punteggi di EmbeddingGemma 2 a ottobre 2026 [S] — [supermemory blog](https://supermemory.ai/blog/best-open-source-embedding-models-benchmarked-and-ranked/)

**Microsoft harrier-oss-v1: marzo-aprile 2026**
- Tre taglie: 270M (640 dimensioni), 0.6B (1.024), 27B (5.376), tutte con contesto di 32.768 token. Licenza MIT. Architettura decoder-only (`gemma3_text` per la 270M) con last-token pooling. Le versioni 270M e 0.6B sono distillate da embedder più grandi [P] — [HF harrier-oss-v1-270m](https://huggingface.co/microsoft/harrier-oss-v1-270m)
- MTEB v2 multilingual: 66.5 (270M), 69.0 (0.6B), 74.3 (27B). L'italiano è tra le lingue supportate, ma non ci sono punteggi per lingua [P] — [HF harrier-oss-v1-270m](https://huggingface.co/microsoft/harrier-oss-v1-270m)
- Annuncio del blog Bing (aprile 2026): medie MMTEB su 131 task. La 27B era prima nel leaderboard al 16 marzo 2026 [S/vendor] — [Bing blog](https://blogs.bing.com/search/April-2026/Microsoft-Open-Sources-Industry-Leading-Embedding-Model)
- Formato delle query: `Instruct: {task}\nQuery: {query}`; i documenti non hanno istruzione. Supporta sentence-transformers (`prompt_name="web_search_query"`) [P] — [HF harrier-oss-v1-270m](https://huggingface.co/microsoft/harrier-oss-v1-270m)
- Un aggregatore indica harrier-oss-v1-27b in testa a MTEB(Multilingual, v2) con 74.27, verificato il 14 ottobre 2026 [S] — [supermemory blog](https://supermemory.ai/blog/best-open-source-embedding-models-benchmarked-and-ranked/)
- Ollama: harrier **non** compare nella sezione embedding della library [P] — [Ollama library](https://ollama.com/library)

**IBM Granite Embedding Multilingual R2: aprile/maggio 2026**
- Famiglia di encoder per il retrieval: 200+ lingue, supporto "enhanced" per 52 lingue più codice, contesto di 32.768 token. Il flagship da 311M è su architettura ModernBERT, c'è anche una variante compatta da 97M. Segue la strategia di campionamento linguistico di mmBERT [P] — [arXiv 2605.13521](https://arxiv.org/html/2605.13521v1)
- Multilingual MTEB Retrieval (18 task): 65.2 secondo una card, 64.0 secondo il listing Kaggle (discrepanza non risolta) [S] — [HF card](https://huggingface.co/ibm-granite/granite-embedding-311m-multilingual-r2); [Kaggle](https://www.kaggle.com/refs/hf-model/ibm-granite/granite-embedding-311m-multilingual-r2)
- Ollama ha solo `granite-embedding` 30m/278m, cioè la generazione precedente (R1), aggiornata circa un anno fa [P] — [Ollama library](https://ollama.com/library)

**LightOn DenseOn / mDenseOn (luglio 2026)**
- arXiv 2607.27178 (29 luglio 2026): DenseOn (149M, dense) e LateOn (149M, ColBERT). Le versioni multilingue mDenseOn e mLateOn (307M, su mmBERT-base) sono addestrate su dati tradotti in 8 lingue. BEIR: DenseOn 56.20, LateOn 57.22 nDCG@10. Il paper non riporta MMTEB. DenseOn degrada sulle lingue fuori dal translate-train, LateOn generalizza meglio [P] — [arXiv 2607.27178](https://arxiv.org/abs/2607.27178)

**Già disponibili in Ollama (generazioni precedenti)**
- `qwen3-embedding` 0.6b/4b/8b, `bge-m3` 567m, `snowflake-arctic-embed2` 568m, `granite-embedding` 30m/278m, `embeddinggemma` 300m, `nomic-embed-text`, `mxbai-embed-large`. Nessun reranker nella library [P] — [Ollama library](https://ollama.com/library)
- Una guida secondaria su embedder per il tedesco (lingua europea, proxy imperfetto per l'italiano) confronta BGE-M3, Qwen3-Embedding ed E5 [S] — [wz-it](https://wz-it.com/en/blog/best-embedding-models-german/)

### Inferences
- **Candidato principale per un ablation "solo embedder"**: `harrier-oss-v1-270m` (MIT, ~270M, MMTEB 66.5) oppure `harrier-oss-v1-0.6b` (69.0). Dichiarano il punteggio più alto per parametro tra i modelli piccoli verificati. `EmbeddingGemma 2` (61.36, Apache 2.0, su Ollama) è l'opzione più comoda da integrare tramite Ollama, ma sul testo multilingue migliora poco rispetto alla v1.
- **Alternativa encoder-only con contesto lungo**: Granite Embedding 311M Multilingual R2 (Apache 2.0, secondo la conoscenza pregressa della licenza IBM Granite, da verificare). Attenzione: il numero riportato è MTEB *Retrieval* e non è confrontabile direttamente con la media MMTEB di harrier o EmbeddingGemma.
- **Conoscenza pregressa (pre-giugno 2026, non riverificata in questa sessione)**: Qwen3-Embedding (giugno 2025, Apache 2.0) dichiarava circa 64.3 MMTEB per la 0.6B e circa 70.6 per l'8B. EmbeddingGemma 1 (settembre 2025) 61.15, coerente con la card della v2. BGE-M3 (gennaio 2024, MIT) è dense, sparse e multi-vector in un solo modello. multilingual-e5-small (2023/2024, MIT) è sensibilmente sotto tutti questi su MMTEB. Il valore esatto va preso dal leaderboard.
- Ogni sostituzione cambia anche il formato dei prompt: si passa dai prefissi `query:`/`passage:` a `Instruct:...\nQuery:` per harrier e a `task: search result | query:` per EmbeddingGemma 2. Il prompt fa parte della variabile sperimentale e va versionato insieme all'artifact degli embedding (vedi AGENTS.md: un solo cambiamento per volta, artifact di chunk identico).
- Dimensioni: harrier-270m a 640d ed EmbeddingGemma 2 a 768d (MRL fino a 128) contro 384d di e5-small. L'indice vettoriale va rigenerato e l'impatto su RAM e disco va misurato.

### Utilità per la tesi
- Si può citare harrier-oss-v1 ed EmbeddingGemma 2 come stato dell'arte 2026 dei piccoli embedder multilingue open, con l'avvertenza che **nessuno pubblica numeri per l'italiano**. Questo giustifica una valutazione locale su un gold set italiano (Recall@k e nDCG sui chunk ID stabili).
- Esperimento proposto: e5-small → harrier-oss-v1-270m (oppure EmbeddingGemma 2), con BM25, RRF, reranker e LLM invariati. Prima metriche di retrieval, poi end-to-end.
- I punteggi MMTEB pubblicati vanno riportati come "vendor-reported" (il leaderboard può cambiare).

### Gaps
- Nessuna fonte con risultati per lingua (italiano) per harrier, EmbeddingGemma 2, Granite R2. Il task set MTEB italiano andrebbe estratto dal leaderboard (non consultato direttamente in questa sessione).
- Data esatta di rilascio di harrier: la card non la riporta. Il blog è di aprile 2026, la classifica citata è del 16 marzo.
- jina-embeddings v4/v5, Snowflake Arctic Embed 2, nomic-embed v2 MoE: non verificati in questa sessione. Da conoscenza pregressa: jina-embeddings-v4 (giugno 2025, circa 3.8B, CC-BY-NC) e Arctic Embed 2 (dicembre 2024, Apache 2.0). Su un "jina-embeddings-v5" non ho una fonte verificata.
- Non ho trovato release di embedder testuali multilingue a novembre 2026 oltre a EmbeddingGemma 2 (ottobre).
- Punteggio MMTEB esatto di multilingual-e5-small non verificato.

---

## 2. Reranker (2025–2026) e latenza su CPU/MPS

### Takeaway
Il reranker nuovo più forte nella classe sotto 1B è **jina-reranker-v3.5** (27 luglio 2026, 0.6B, listwise, 131K di contesto, BEIR 63.20 / MIRACL 74.11), ma ha licenza **CC-BY-NC-4.0**. Per una tesi non commerciale va bene, a patto di dichiararlo. Le alternative con licenza permissiva sono Qwen3-Reranker-0.6B e mxbai-rerank-v2 (Apache 2.0). Rispetto a mmarco-mMiniLMv2 (circa 118M) il salto di qualità atteso è grande, ma costa latenza.

### Cited Findings
- jina-reranker-v3.5: rilascio 2026-07-27 (paper NeurIPS 2026 datato 20 luglio 2026), 0.6B (597M), contesto 131K, 24 lingue di training e 93 supportate. Licenza CC-BY-NC-4.0, uso commerciale tramite Elastic Sales [P] — [Jina model page](https://jina.ai/models/jina-reranker-v3.5/)
- Benchmark del vendor: v3.5 BEIR 63.20, MIRACL 74.11, RTEB 70.95, Struct-IR 48.3; v3 rispettivamente 62.10 / 72.20 / 68.01 / 38.7; Qwen3-Reranker-4B BEIR 62.28 [P, vendor-reported] — [Jina model page](https://jina.ai/models/jina-reranker-v3.5/)
- Inferenza listwise 1.22×–1.56× più veloce di v3 (misurata su A100 con FlashAttention-2, non su Mac). Disponibili quantizzazioni GGUF e supporto MLX per Apple Silicon [P] — [Jina model page](https://jina.ai/models/jina-reranker-v3.5/)
- Secondo un aggregatore, nella tabella Jina Qwen3-Reranker-4B ha MIRACL 76.56 e resta in testa su multilingue, legal/medical e structured; i numeri non coincidono del tutto con la pagina primaria [S] — [jina-reranker-v3 page / search summary](https://jina.ai/models/jina-reranker-v3/)
- jina-reranker-v3: 597M, listwise multilingue ("last but not late interaction", 64 documenti in un solo passaggio) [S] — [alphasignal](https://alphasignal.ai/news/jina-ai-s-jina-reranker-v3-ranks-64-documents-together-in-one-pass); [Jina v3 page](https://jina.ai/models/jina-reranker-v3/)
- Qwen3-Reranker 0.6B/4B/8B e mxbai-rerank-large-v2 sono Apache 2.0; i pesi CC-BY-NC di Jina non vanno usati in prodotti a pagamento [S] — [futureagi](https://futureagi.com/blog/best-rerankers-for-rag-2026/); [reranker.uk](https://reranker.uk/models/jina-reranker)
- Cohere Rerank 5 Pro/Fast (21 ottobre 2026, 32K, multilingue): una sola fonte aggregatrice, ed è comunque un servizio cloud [S, non verificato] — [xerj](https://xerj.org/compare/best-reranker-models-2026)
- Ollama non ha reranker nella library ufficiale [P] — [Ollama library](https://ollama.com/library)

### Inferences
- **Conoscenza pregressa (non riverificata)**: Qwen3-Reranker è del giugno 2025 ed è un cross-encoder basato su LLM che produce yes/no logit. bge-reranker-v2-m3 (2024, Apache 2.0, circa 568M, XLM-R) è il baseline multilingue di riferimento. mxbai-rerank-v2 (base 0.5B / large 1.5B, marzo 2025, Apache 2.0, su Qwen2.5).
- Latenza: non ho trovato misure affidabili su CPU o MPS. Stima ragionata: un cross-encoder da 0.6B costa circa 5 volte i FLOP di MiniLM-L12 (circa 118M) per coppia. Con 20–50 candidati da circa 300 token su MPS si passa verosimilmente dalle decine di ms a qualche centinaio di ms per query, da misurare. I modelli listwise (jina v3/v3.5) fanno un solo forward con tutti i candidati: il costo cresce col contesto totale ma si evitano N forward.
- Per un ablation pulito, prima **bge-reranker-v2-m3** (stessa famiglia cross-encoder, licenza permissiva), poi **Qwen3-Reranker-0.6B** (LLM-based), poi eventualmente **jina-reranker-v3.5** (listwise, NC). Uno per volta, con lo stesso pool di candidati da RRF.

### Utilità per la tesi
- Il reranker è probabilmente la leva con il miglior rapporto guadagno/costo nello stack attuale: mmarco-mMiniLMv2 è un modello del 2022/2023 distillato su MS MARCO tradotto.
- La licenza va documentata (CC-BY-NC contro Apache 2.0) e insieme vanno registrati latenza p50/p95 su Apple Silicon e la revisione del modello.

### Gaps
- Nessun benchmark di reranking specifico per l'italiano trovato (MIRACL non include l'italiano, secondo la conoscenza pregressa; da verificare).
- Nessuna misura pubblica di latenza su MPS o CPU Mac per questi reranker.
- Date e numeri primari di Qwen3-Reranker, bge-reranker-v2-m3 e mxbai-rerank-v2 non riverificati in questa sessione.
- Non ho trovato reranker open nuovi di settembre–novembre 2026 oltre a quelli citati.

---

## 3. Sparse appreso (SPLADE, BGE-M3 sparse) e late interaction (ColBERT, PyLate): vale la pena?

### Takeaway
Nel 2026 la novità open più interessante è **mLateOn** di LightOn (307M, su mmBERT, luglio 2026). Il paper mostra che la late interaction generalizza meglio del dense alle lingue non viste in training. Per un corpus italiano piccolo e locale, però, il guadagno marginale rispetto a "dense migliore + BM25 + reranker forte" è incerto e il costo di indice e memoria è alto. È un esperimento opzionale, non una priorità.

### Cited Findings
- LateOn (149M) BEIR 57.22 contro DenseOn 56.20. mLateOn/mDenseOn (307M) multilingue su 8 lingue tradotte. La late interaction generalizza meglio a lingue e script fuori dal training [P] — [arXiv 2607.27178](https://arxiv.org/abs/2607.27178)
- Granite R2 e mmBERT condividono la stessa linea di ricetta multilingue (mmBERT usa il campionamento linguistico annealed) [P] — [arXiv 2605.13521](https://arxiv.org/html/2605.13521v1); [mmBERT arXiv 2509.06888](https://arxiv.org/pdf/2509.06888)

### Inferences
- **Conoscenza pregressa (non riverificata)**: SPLADE-v3 (marzo 2024) è solo inglese, quindi non adatto. Lo sparse di BGE-M3 è multilingue ed è ottenibile dallo stesso modello del dense, il che lo rende l'opzione "sparse appresa" più economica da provare come terzo ramo RRF. PyLate (LightOn) è la libreria di riferimento per addestrare e servire ColBERT; Jina-ColBERT-v2 (2024) è multilingue ma CC-BY-NC.
- Con FTS5 BM25 già presente, uno sparse appreso porta soprattutto espansione lessicale (sinonimi, morfologia italiana). L'effetto va misurato separatamente per query lessicali e semantiche.
- La late interaction moltiplica lo storage, perché c'è un vettore per token. Con un corpus da tesi è gestibile, ma serve un indice dedicato (PLAID/FastPLAID) oppure un reranking ColBERT sui top-k.

### Utilità per la tesi
- Nello stato dell'arte si può citare LateOn/mLateOn come prova 2026 che la late interaction resta competitiva a parametri ridotti. Nell'esperimento conviene limitarsi al massimo a "BGE-M3 sparse come terza lista RRF" oppure "mLateOn come reranker di secondo stadio", sempre una variabile per volta.

### Gaps
- Licenza dei modelli LightOn non indicata nella pagina arXiv.
- Nessun numero per l'italiano su mLateOn/mDenseOn. Non ho verificato se l'italiano sia tra le 8 lingue di translate-train.
- Nessun nuovo modello sparse multilingue del 2026 trovato.

---

## 4. LLM generativi locali bravi in italiano su Mac via Ollama (fine 2026)

### Takeaway
`qwen2.5:7b` è superato di due o tre generazioni. Sono disponibili in Ollama **Qwen3.5** (febbraio/marzo 2026, 0.8B–122B, Apache 2.0, 201 lingue, contesto nativo 262K, thinking **attivo per default**), **Gemma 4** (aprile 2026, e2b/e4b/12b/26b/31b, thinking attivabile), **Qwen3.6/3.8 27B** (troppo grandi per poca RAM) e **gpt-oss 20b**. Per un Mac consumer i candidati realistici sono `qwen3.5:9b` (o 4b) e `gemma4:12b`/`e4b`, con il thinking **disattivato** nel percorso base e attivato solo nell'escalation.

### Cited Findings
**Disponibilità in Ollama (pagina library consultata il 26/11/2026)** [P] — [Ollama library](https://ollama.com/library)
- `qwen3.5`: 0.8b–122b, vision/tools/thinking (aggiornato circa un mese fa). `qwen3.6`: 27b, 35b (circa 3 settimane fa). `qwen3.8`: 27b (circa 2 settimane fa). `qwen3.8-flash-next`: preview dell'architettura Qwen4.
- `gemma4`: e2b, e4b, 12b, 26b, 31b, con vision/tools/thinking/audio. `gemma3` 270m–27b.
- `gpt-oss`: 20b, 120b (tools/thinking). `mistral-small3.2` 24b, `ministral-3` 3b/8b/14b, `magistral` 24b (thinking), `mistral-medium-3.5` 128b. `llama4` (MoE 16x17b/128x17b), `llama3.1` 8b.
- `qwen2.5` (il modello attuale): aggiornato l'ultima volta circa 2 anni fa.

**Qwen3.5**
- Qwen3.5-9B: licenza Apache 2.0, contesto nativo 262.144 token (fino a circa 1M con YaRN), 201 lingue e dialetti. **Thinking mode di default**: si disattiva con `enable_thinking=False`. Gli switch `/think` e `/nothink` di Qwen3 non sono supportati ufficialmente. Citazione datata febbraio 2026 [P] — [HF Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B)
- Benchmark multilingue della 9B: MMMLU 81.2, MMLU-ProX (29 lingue) 76.3, INCLUDE 75.6, WMT24++ (55 lingue) 72.6 [P, vendor] — [HF Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B)
- Campionamento consigliato senza thinking (generale): temperature 0.7, top_p 0.8, top_k 20, presence_penalty 1.5 [P] — [HF Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B)
- Serie small (0.8B/2B/4B/9B) open source il 2 marzo 2026 (alcune fonti dicono 1 marzo), Apache 2.0. Sul contesto delle 2B/4B le fonti secondarie sono in conflitto (262K contro 32K) [S] — [blog.mean.ceo](https://blog.mean.ceo/qwen-3-5-small-model-series-release/); [ai-tldr](https://ai-tldr.dev/releases/alibaba-qwen-3-5-small/)

**Gemma 4**
- Rilascio intorno al 2 aprile 2026 (le fonti oscillano tra il 31 marzo e il 3 aprile). Variante 12B "Unified" il 3 giugno 2026. Contesto 128K per E2B/E4B e 256K per 12B/26B-A4B MoE/31B. Thinking attivabile con un token "think" nel system prompt [S] — [Wikipedia Gemma](https://en.wikipedia.org/wiki/Gemma_(language_model)); [Gemma 4 model card](https://ai.google.dev/gemma/docs/core/model_card_4); [Gemma 4 Technical Report arXiv 2607.02770](https://arxiv.org/pdf/2607.02770)
- Dimensioni Ollama secondo le guide: gemma4 12B circa 7.7–8.0 GB, E4B circa 6.6–9.5 GB [S] — [morphllm](https://www.morphllm.com/best-ollama-models)

**Qwen3.8 / Qwen3.6**
- Qwen3.8-27B: rilasciato il 14 agosto 2026, dense vision-language, Apache 2.0 (Qwen3.8-Max ha licenza custom) [S] — [eWeek](https://www.eweek.com/news/alibaba-qwen3-8-27b-license-apac-china/); [NYU Shanghai RITS](https://rits.shanghai.nyu.edu/ai/qwen3-8-27b-one-gpu/)
- Download Ollama di circa 18 GB [S] — [morphllm](https://www.morphllm.com/best-ollama-models)
- Le release ufficiali non contengono un confronto like-for-like con i Qwen precedenti (osservazione di MLQ.ai riportata da eWeek) [S] — [eWeek](https://www.eweek.com/news/alibaba-qwen3-8-27b-license-apac-china/)
- Ollama v0.40.16 (9 novembre 2026): Qwen3.8 Flash Next richiede circa 27 GiB di memoria in meno su Apple Silicon [S, non verificato sulle release notes ufficiali] — [ollamaherd](https://ollamaherd.com/guides/ollama-release-notes)
- Qwen4-Max (16 novembre) è solo hosted, senza pesi open [S] — [search summary, betterclaw/pasqualepillitteri](https://www.betterclaw.io/blog/gemma-4-vs-qwen-3-5)

**Modelli italiani**
- Italia 10B (iGenius): base model del 5 novembre 2024, contesto 16K, uso commerciale limitato (la versione NVIDIA è "research and development only") [S] — [llmreference](https://www.llmreference.com/model/italia-10b); [NVIDIA build](https://build.nvidia.com/igenius/italia_10b_instruct_16k/modelcard). Italia-9B-Instruct-v0.1 su HF — [HF](https://huggingface.co/iGeniusAI/Italia-9B-Instruct-v0.1)
- **Domyn-Small** (Domyn, l'ex iGenius): modello di reasoning da 10B che estende Italia 10B. Licenza MIT, pesi bf16 su `domyn/Domyn-Small-v1.0`, annunciato il 13 maggio 2026, paper arXiv 2607.20448 [S/P parziale] — [Domyn news](https://www.domyn.com/news/domyn-small-a-european-10b-reasoning-language-model); [HF papers 2607.20448](https://huggingface.co/papers/2607.20448.md). Esistono quantizzazioni MLX della community (oQ4/oQ8) — [HF Basher17](https://huggingface.co/Basher17/Domyn-Small-v1.0-oQ4)
- Domyn Large (260B, orientato al proprietario) su Microsoft Foundry da aprile 2026 [S] — [Microsoft news IT](https://news.microsoft.com/source/emea/?lang=it&p=241881)
- Velvet-14B (Almawave) 43.09 contro Minerva-7B-instruct 35.70 e Gemma-3-27b-it 57.42 su un leaderboard italiano (CLiC-it 2025) [S] — [ACL Anthology 2025.clicit-1.61](https://aclanthology.org/2025.clicit-1.61.pdf)
- Minerva (Sapienza): da 350M a 7B, addestrato da zero in italiano; ITA-Bench, 18 benchmark [S] — [Accademia della Crusca](https://accademiadellacrusca.it/it/tema-del-mese)
- EngGPT2-16B-A3B confrontato con LLM italiani e internazionali (arXiv 2605.07731, 2026); risultati non estratti [S] — [arXiv 2605.07731](https://arxiv.org/pdf/2605.07731)
- Un articolo di Tom's Hardware Italia del 2026 mappa cinque tentativi di LLM italiano (Minerva, Italia 10B, Velvet, Domyn...); pagina non accessibile (403) — [Tom's Hardware](https://www.tomshw.it/business/llm-italiani-mappa-minerva-italia-10b-velvet-domyn-2026)

### Inferences
- I modelli italiani "nativi" (Minerva 7B, Velvet 14B, Italia/Domyn 10B) nei leaderboard italiani disponibili restano sotto i modelli generalisti multilingue (Gemma 3 27B era già sopra Velvet-14B nel 2025). Non risultano tag ufficiali in Ollama, quindi l'uso richiede un GGUF o un Modelfile manuale. Per la tesi vanno citati come contesto, non come generatore di default.
- **Costo del thinking**: Qwen3.5 parte in thinking per default, quindi passando da `qwen2.5:7b` a `qwen3.5` **senza** `think: false` (API Ollama) si moltiplicano i token generati e la latenza, e il confronto diventa sbilanciato. Il flag di thinking va trattato come variabile sperimentale separata: base = non-thinking, escalation = thinking. Token di reasoning e latenza vanno registrati a parte.
- RAM: con 16 GB `qwen3.5:9b` o `gemma4:12b` in Q4 (circa 6–8 GB) lasciano margine per embedder e reranker. I modelli da 27B (qwen3.6/3.8, gemma4 31b) richiedono realisticamente 32 GB o più. gpt-oss:20b (MoE, conoscenza pregressa: circa 13–14 GB) sta al limite su 16 GB.
- Contesto: 128K–262K nominali, ma il KV cache in Ollama dipende da `num_ctx`. Va fissato esplicitamente (per esempio 8K–16K) e registrato a ogni run.

### Utilità per la tesi
- Upgrade del generatore come esperimento a sé: `qwen2.5:7b` → `qwen3.5:9b` (non-thinking), con retrieval invariato e prompt invariato salvo il template della chat. Poi `gemma4:12b` come secondo punto di confronto.
- La modalità thinking è un meccanismo naturale per l'escalation adattiva. Va però documentato il costo (token di reasoning, latenza), riportato come metrica a sé.
- Per il selettore di modelli (AGENTS.md): verificare via `/api/show` la capability `completion` dei nuovi tag (`qwen3.5`, `gemma4`), oltre a `thinking`.

### Gaps
- Nessun benchmark italiano indipendente (ITA-Bench, INVALSI, leaderboard CLiC-it) trovato per Qwen3.5, Gemma 4 o Qwen3.8.
- Date esatte e repo ufficiali di Qwen3.6/Qwen3.8 non verificati su pagine primarie (molti mirror HF della community).
- Llama: nessuna release open 2026 trovata nella library (llama4 risale a circa un anno fa).
- Velvet: nessuna nuova release 2026 verificata.
- Dimensioni esatte dei tag Ollama e quantizzazioni di default non verificate.

---

## 5. Modelli piccoli per routing e classificazione di sufficienza (encoder 2025–2026)

### Takeaway
Gli encoder di riferimento per fare fine-tuning di un classificatore multilingue leggero (routing, "contesto sufficiente?") sono **mmBERT** (settembre 2025, sostituto di XLM-R) ed **EuroBERT** (2025). Granite R2 (2026) dimostra che la ricetta mmBERT funziona anche per il retrieval. Per un classificatore di sufficienza conviene mmBERT-small/base, fine-tunato su etichette prodotte dal proprio gold set.

### Cited Findings
- mmBERT è un encoder multilingue presentato come sostituto migliorato e drop-in di XLM-R, con annealed language learning su oltre 1.800 lingue. Su XNLI e PAWS-X mmBERT-base supera EuroBERT-210m nelle lingue condivise. EuroBERT resta migliore sul code retrieval [P] — [arXiv 2509.06888](https://arxiv.org/pdf/2509.06888)
- Granite Embedding R2 usa ModernBERT e la strategia di campionamento di mmBERT [P] — [arXiv 2605.13521](https://arxiv.org/html/2605.13521v1)
- mDenseOn e mLateOn (luglio 2026) sono costruiti su mmBERT-base, a conferma della sua adozione come backbone multilingue nel 2026 [P] — [arXiv 2607.27178](https://arxiv.org/abs/2607.27178)

### Inferences
- **Conoscenza pregressa (non riverificata)**: mmBERT-small (circa 140M) e mmBERT-base (circa 307M) hanno contesto 8K e licenza MIT. EuroBERT 210m/610m/2.1B (marzo 2025) copre le principali lingue europee, italiano incluso. ModernBERT (dicembre 2024) è solo inglese, quindi va evitato per l'italiano.
- In alternativa al fine-tuning si può usare un piccolo LLM in Ollama (`qwen3.5:0.8b`/`2b`, `gemma4:e2b`) come classificatore zero-shot con output strutturato. Costa più latenza ma non richiede addestramento. Un encoder fine-tunato è più veloce e più riproducibile.

### Utilità per la tesi
- Router o sufficiency classifier: baseline euristica (score del reranker, margine top-1/top-2) contro mmBERT-small fine-tunato contro LLM piccolo zero-shot. Lo stesso dataset va usato per tutti e tre.

### Gaps
- Nessun encoder multilingue nuovo di settembre–novembre 2026 trovato.
- Licenze e taglie di mmBERT ed EuroBERT non riverificate in questa sessione.
- Nessun benchmark italiano specifico per encoder trovato.
