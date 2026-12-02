# Visual document retrieval, multimodal RAG e document parsing/OCR (2025–2026, focus set–nov 2026)

Note di ricerca per la tesi (sistema: Docling + gate OCR ita+eng, rendering pagine, CLIP ViT-B/32 single-vector per retrieval cross-modale di pagina, adaptive-k a score-gap, escalation visiva verso VLM cloud OpenAI come ultimo livello di una cascata a costo crescente).
Data di raccolta: 26 nov 2026. Dove una data non è verificata lo scrivo. Gli ID arXiv del 2026 (es. 2609.xxxxx, 2610.xxxxx, 2611.xxxxx) li ho riportati come restituiti da arXiv/ricerca. Per alcuni ho visto solo l'abstract.

## Q1. Visual retrievers: stato dell'arte, ViDoRe v1/v2/v3, modelli piccoli eseguibili su Mac

### Takeaway
A fine 2026 lo stato dell'arte è dominato da retriever late-interaction (multi-vector) su backbone Qwen3-VL da 4 a 8B: Nemotron ColEmbed V2 8B ha 63.42 nDCG@10 su ViDoRe V3 (feb 2026), VultronRetriever Prime 64.26 (lug 2026). I modelli in stile CLIP crollano sulle pagine di documento: su ViDoRe v1 Jina-CLIP ottiene 17.7, SigLIP 51.4 e BM25 su testo OCR 65.5 (nDCG@5). Per un Mac l'upgrade economico più credibile è un retriever piccolo dedicato ai documenti come ColModernVBERT (250M) o ColSmol (256M/500M), non un CLIP più grande.

### Cited Findings
**Baseline storica, importante per giustificare/criticare CLIP**
- ColPali (Faysse et al., v1 27 giu 2024, ICLR 2025), su ViDoRe v1 con nDCG@5 medio:
  - ColPali 81.3, BiPali 58.8;
  - SigLIP vanilla 51.4, Jina-CLIP 17.7, Nomic-vision 12.9;
  - BM25 su Unstructured+OCR 65.5, BGE-M3 su Unstructured+OCR 66.1, pipeline di captioning con BGE-M3 67.0.
  - Indicizzazione: Unstructured (layout+OCR+captioning) circa 7.22 s/pagina, SigLIP circa 0.12 s/pagina, ColPali circa 0.39 s/pagina.
  — [ColPali arXiv 2407.01449 (HTML v6)](https://arxiv.org/html/2407.01449v6)

**ViDoRe V3 (benchmark)**
- Paper "ViDoRe V3: A Comprehensive Evaluation of RAG in Complex Real-World Scenarios": arXiv 2601.08620, v1 13 gen 2026, v2 21 apr 2026, ACL 2026. Autori Illuin Technology con NVIDIA e CentraleSupélec.
  - Dimensioni: 26.000 pagine, 3.099 query in 6 lingue, 10 corpora enterprise (8 pubblici, 2 privati held-out).
  - Annotazioni: pagine rilevanti, risposta, bounding box dell'evidenza ed etichetta di modalità per ogni box.
  - Risultati: calo di 3–5 punti nDCG@10 sulle query multilingue rispetto a quelle inglesi; i retriever visivi battono quelli testuali sui documenti multimodali.
  — [arXiv 2601.08620](https://arxiv.org/html/2601.08620v1); [HF blog ViDoRe V3](https://huggingface.co/blog/QuentinJG/introducing-vidore-v3); [ACL Anthology](https://aclanthology.org/2026.acl-long.755.pdf)
  - Non ho verificato se l'italiano è tra le 6 lingue. Il blog Vultr elenca EN/FR/DE/ES/IT/PT come lingue supportate dai suoi modelli, ma questo non conferma le lingue del benchmark.
- Metrica: la tabella del leaderboard pubblico mostra nDCG@5, mentre diversi paper riportano nDCG@10. Confrontare solo a parità di metrica. — [ricerca su leaderboard / Omni-Embed-Mini arXiv 2610.02148](https://arxiv.org/pdf/2610.02148)
- ViDoRe V3 Pipeline Leaderboard (HF blog, 27 feb 2026). Valuta pipeline intere con interfaccia `index()`/`search()` e riporta anche i secondi per documento e per query.
  - Al lancio la pipeline più accurata era jina-embeddings-v4 + reranker zerank-2, solo testo.
  - Combinare immagine di pagina e testo OCR migliora Llama-Nemotron-Embed-VL-1B di circa il 6.5% rispetto alla sola immagine.
  - I modelli molto piccoli (mxbai-edge, Llama-Nemotron-Embed-VL-1B) vanno "sorprendentemente bene" con latenza bassissima.
  - Il late-interaction richiede molto più storage.
  — [HF blog pipeline leaderboard](https://huggingface.co/blog/antoineedy/vidore-v3-pipeline-framework-and-leaderboard)
- Un post della community riporta 70.01 di nDCG@10 medio con pipeline "pure-vision" in cima al pipeline leaderboard. Non ho letto il post per intero, numero da verificare. — [HF blog Ryenhails](https://huggingface.co/blog/Ryenhails/pure-vision-vidore-v3)

**Modelli**
- Nemotron ColEmbed V2 (NVIDIA): arXiv 2602.03992, 3 feb 2026, LIR workshop @ ECIR 2026.
  - Varianti: 3B (Eagle 2 + Llama 3.2 3B), 4B (Qwen3-VL-4B), 8B (Qwen3-VL-8B).
  - L'8B era 1° su ViDoRe V3 con 63.42 nDCG@10 medio (snapshot al 3 feb 2026).
  - La licenza dei pesi non è indicata nell'abstract.
  — [arXiv 2602.03992](https://arxiv.org/abs/2602.03992)
- Predecessore llama-nemoretriever-colembed-3b-v1 (2025): media 71.1 nella tabella visual-doc del paper Qwen3-VL-Embedding, con una metrica e un aggregato diversi da ViDoRe V3. — [arXiv 2601.04720](https://arxiv.org/pdf/2601.04720)
- VultronRetriever (Vultr, blog del 16 lug 2026, risultati MTEB mergiati il 3 lug 2026). Fonte vendor.
  - Varianti: Prime 8.4B (#1, 64.26 nDCG@10 su ViDoRe V3, media di 10 task), Core 4.5B (#2; 66.12 nDCG@5 su ViDoRe V2), Flash 0.85B (miglior modello sotto 1B, punteggio non riportato).
  - Embedding a 320 dimensioni, compatibile con colpali_engine, pesi aperti con licenza non indicata.
  - Lingue: EN/FR/DE/ES/IT/PT.
  — [Vultr blog](https://blogs.vultr.com/vidore-v3)
- Qwen3-VL-Embedding / Qwen3-VL-Reranker: arXiv 2601.04720, 8 gen 2026.
  - Taglie 2B e 8B, embedding Matryoshka (MRL), oltre 30 lingue.
  - L'8B ottiene 77.8 su MMEB-V2 (1°).
  - Licenza non indicata nell'abstract (probabilmente Apache 2.0 come gli altri Qwen, ma non verificato).
  — [arXiv 2601.04720](https://arxiv.org/abs/2601.04720)
- jina-embeddings-v4: un solo checkpoint con output single- e multi-vector.
  - ViDoRe V3: 57.54 secondo un listicle vendor.
  - Altro paper: Avg4 64.69 in modalità single-vector contro 70.83 in multi-vector.
  - Licenza non verificata in questa sessione (ricordo CC BY-NC 4.0, da controllare).
  — [Mixpeek](https://mixpeek.com/curated-lists/best-visual-document-retrieval-models); [EVIE arXiv 2610.11553](https://arxiv.org/pdf/2610.11553)
- Altri entranti 2026:
  - ColQwen3.5-4.5B-v3 (athrael-soju): #3 al rilascio, #6 nello snapshot del 20 apr 2026. — [HF model card](https://huggingface.co/athrael-soju/colqwen3.5-4.5B-v3)
  - Ops-ColQwen3 4B (OpenSearch-AI) e ColQwen3-embed 4B/8B (Tomoro), citati dal paper EVIE (ott 2026). — [EVIE arXiv 2610.11553](https://arxiv.org/pdf/2610.11553)
  - Argus-Retriever (giu 2026, MoE region-aware): [arXiv 2606.04300](https://arxiv.org/pdf/2606.04300)
  - DistilVDR (ago 2026, retriever compatto distillato): [arXiv 2608.10636](https://arxiv.org/pdf/2608.10636)
  - Omni-Embed-Mini (ott 2026): [arXiv 2610.02148](https://arxiv.org/pdf/2610.02148)
  - Per questi ultimi ho visto solo titolo e snippet.
- Nemotron 3.5 (NVIDIA, 20 ott 2026): pacchetto di 3 varianti Embed, un Rerank 8B e un Parse da 631M, pesi aperti per uso commerciale. Non sono riuscito a verificare dettagli e punteggi ViDoRe delle varianti Embed (pagina 403). — [build.nvidia.com model card Parse](https://build.nvidia.com/nvidia/nemotron-3.5-parse/modelcard); [Techenclave](https://techenclave.com/news/items/nvidia-releases-nemotron-3-5-models-for-document-search-ranking-and-extraction)

**Piccoli, adatti a Mac/CPU**
- ColModernVBERT (ModernVBERT, arXiv 2510.01149, ott 2025).
  - Encoder multimodale da 250M; media ViDoRe 68.6 contro 69.2 di ColPali.
  - Latenza di encoding query su CPU 0.032 s contro 0.222 s di ColPali, cioè oltre 7× più veloce a parità di qualità.
  — [arXiv 2510.01149](https://arxiv.org/html/2510.01149)
- ColSmol 256M/500M (vidore, base SmolVLM): gli autori di ViDoRe v2 segnalano un leggero overfitting alla distribuzione di training. — [HF colSmol-500M](https://huggingface.co/vidore/colSmol-500M); [ViDoRe v2 arXiv 2505.17166](https://arxiv.org/pdf/2505.17166)
- NeoMME 260M (H company, set 2026): dichiara di battere ColModernVBERT e ColSmol-500M su ViDoRe v1/v2. Claim del vendor. — [HF blog NeoMME](https://huggingface.co/blog/Hcompany/neomme); [arXiv 2609.01657](https://arxiv.org/pdf/2609.01657)
- Efficienza del multi-vector (2026):
  - pooling training-free e ricerca multi-stage: [Visual RAG Toolkit arXiv 2602.12510](https://arxiv.org/pdf/2602.12510)
  - budget di token query-aware (set 2026): [arXiv 2609.07262](https://arxiv.org/pdf/2609.07262)
  - unbalanced optimal transport (ott 2026): [arXiv 2610.23929](https://arxiv.org/pdf/2610.23929)
  - Visti solo i titoli.

### Inferences
- CLIP ViT-B/32 è un retriever generico immagine-testo, non pensato per pagine dense di testo. Per analogia con i numeri ColPali di SigLIP e Jina-CLIP, è plausibile che su ViDoRe stia ben sotto BM25 su OCR. Nella tesi conviene presentarlo come preselezione locale economica e ammettere che è debole come retriever primario. Nella cascata attuale il testo viene prima, e questo è coerente con questo dato.
- Upgrade economico: sostituire CLIP con ColModernVBERT (250M) o ColSmol-256M nello stesso slot. Restano locali e girano su CPU/MPS con latenza di query di decine di ms. Il costo è uno storage multi-vector: circa 1.000 vettori per pagina con ColPali/ColSmol, da verificare per ModernVBERT. Su corpora da tesi (centinaia o migliaia di pagine) è trascurabile.
- In alternativa resta single-vector: jina-v4 in modalità single (licenza da verificare) o Qwen3-VL-Embedding-2B con MRL. Sono più pesanti (2–4B) ma ancora eseguibili su un Mac con 16–32 GB, in fp16 o quantizzati.
- Il dato ViDoRe V3 "immagine + OCR > sola immagine" (+6.5%) sostiene una fusione dello score CLIP o visivo con lo score del testo Docling della stessa pagina, invece di una ricerca visiva isolata.
- Utilità per la tesi:
  - Citare ColPali (Tab. 2) per motivare che CLIP sui documenti è una baseline debole e che la scelta di partire dal testo è sensata.
  - Citare ViDoRe V3 (gen 2026) come benchmark di riferimento corrente, incluso il calo multilingue di 3–5 punti, rilevante per un corpus italiano.
  - Citare Nemotron ColEmbed V2 e VultronRetriever come SOTA (63–64 nDCG@10). Sono modelli da 4–8B, non realistici per una pipeline locale su Mac: questo giustifica il compromesso.
  - Proporre ColModernVBERT come ablation a una variabile, cambiando solo il retriever visivo sullo stesso artifact di ingestion.

### Gaps
- Nessun punteggio ViDoRe di CLIP ViT-B/32 specifico trovato: solo SigLIP e Jina-CLIP da ColPali.
- Mancano le lingue esatte di ViDoRe V3 (presenza dell'italiano) e il leaderboard live di novembre 2026.
- Dettagli, punteggi e licenze di Nemotron 3.5 Embed non verificati.
- Licenze dei pesi di ColModernVBERT, jina-v4, Qwen3-VL-Embedding e Vultron non verificate.
- Nessun dato MMDocIR raccolto in questa sessione.

## Q2. Selezione adattiva dell'evidenza visiva e routing "quando usare la visione"

### Takeaway
L'adaptive-k visivo è un tema attivo nel 2026. ViSAR (set–nov 2026) è il riferimento più vicino al lavoro della tesi: training-free, con budget di pagine, fino a -58.9% di latenza end-to-end senza perdita significativa di accuratezza. Diversi paper mostrano però che il collo di bottiglia è anche come le pagine vengono presentate al VLM (risoluzione, crop, OCR affiancato), non solo quante se ne mandano.

### Cited Findings
- ViSAR (Mialland, Plantevit, Gallois, Robardet): arXiv 2609.02486, v1 2 set 2026, v3 16 nov 2026, cs.IR, CC BY 4.0.
  - Metodo: adaptive-k training-free e budget-aware per retriever late-interaction. Costruisce una matrice di similarità page-level condizionata alla query, con interazioni Query→Page, Page→Query e Page→Page, e sceglie quante pagine recuperare entro un budget.
  - Risultati: fino a -58.9% di latenza RAG end-to-end (58.7% in v2/GitHub) senza perdita di accuratezza statisticamente significativa, con guadagni in alcuni setting. Baseline: top-k fisso ed euristiche adattive.
  - Valutazione: ranking di pagine su MMLongBench e LongDocURL.
  - Codice: GitHub adrienmialland/ViSAR.
  — [arXiv abs 2609.02486](https://arxiv.org/abs/2609.02486); [GitHub ViSAR](https://github.com/adrienmialland/ViSAR)
- "Loud and Clear" (Jo, Jang, Mo): arXiv 2610.21318, 15 ott 2026.
  - Anche con le pagine oracolo il generatore usa male l'evidenza: i metodi precedenti danno solo 0.7K–2.7K token visivi per query.
  - Passare da 1K a 32K token aumenta l'accuratezza di 15.22 punti. A 16K token, aggiungere crop ground-truth vale +3.75.
  - OCR delle regioni rilevanti + immagine batte entrambe le modalità da sole.
  - Il metodo LoC batte ColQwen3 di +8.88 (SciEGQA), +3.09 (ViDoRe-v3) e +4.22 (MMLongBench-Doc).
  - Usa ViSAR come baseline.
  — [arXiv 2610.21318](https://arxiv.org/abs/2610.21318)
- ViRGo, "Look Before You Zoom" (arXiv 2606.21968, giu 2026): routing adattivo tra retrieval a patch, retrieval attention-based e vista globale; ripiega sulla vista globale quando lo zoom non serve, riducendo il tempo di inferenza. — [arXiv 2606.21968](https://arxiv.org/abs/2606.21968)
- MMA-RAG (arXiv 2603.00511, feb/mar 2026): classificatore che, sulle rappresentazioni interne visive e testuali, decide se aggiungere evidenza visiva esterna. — [arXiv 2603.00511](https://arxiv.org/pdf/2603.00511)
- Utility-Oriented Visual Evidence Selection (arXiv 2605.13277, mag 2026): seleziona l'evidenza in base all'utilità per la generazione, non alla rilevanza. — [arXiv 2605.13277](https://arxiv.org/pdf/2605.13277)
- MV-VisRAG (arXiv 2611.27542, nov 2026): critica le rappresentazioni grossolane e il contesto a pagina intera, che nascondono l'evidenza locale e aggiungono ridondanza e costo; propone retrieval a livello di regione con multi-vector. — [arXiv 2611.27542](https://arxiv.org/pdf/2611.27542)
- Altri lavori 2026 visti solo per titolo o snippet:
  - Capability-Routed Visual Retrieval and Evidence Threading (arXiv 2609.13268)
  - TAEC, coordinazione dell'evidenza multi-step (arXiv 2609.37349)
  - Multimodal Graph RAG per documenti lunghi (arXiv 2606.28780)
  — [2609.13268](https://arxiv.org/pdf/2609.13268); [2609.37349](https://arxiv.org/pdf/2609.37349); [2606.28780](https://arxiv.org/html/2606.28780v1)
- Page-centric VDR (Zhang, Zuo, Sun; arXiv 2610.41360, 30 ott 2026).
  - Analizza 42 benchmark con 8 criteri. La valutazione è concentrata sul retrieval page-level a item indipendenti; i setting evidence-set e iterativi sono poco coperti. Query da bisogni reali e giudizi graduati sono rari.
  — [arXiv 2610.41360](https://arxiv.org/abs/2610.41360)

### Inferences
- L'euristica score-gap della tesi è una variante semplice delle "adaptive retrieval heuristics" che ViSAR usa come baseline. Posizionamento onesto: stesso obiettivo (meno pagine, meno latenza e costo), meno informazione (solo score query→pagina, senza interazioni pagina→pagina) e nessun bisogno di late-interaction, quindi compatibile con CLIP single-vector.
- Un'estensione economica ispirata a ViSAR è aggiungere un termine di ridondanza pagina-pagina (similarità coseno tra embedding CLIP delle pagine candidate) per non mandare al cloud pagine quasi duplicate. È un'inferenza, non testata.
- "Loud and Clear" suggerisce che, inviate poche pagine, conviene alzare la risoluzione (detail "high") e allegare il testo OCR o Docling delle regioni rilevanti. È coerente con il logging provider/model/detail già previsto.
- Utilità per la tesi:
  - ViSAR come lavoro correlato diretto e possibile baseline: codice disponibile, ma richiede ColPali/late-interaction.
  - Page-centric VDR per giustificare la valutazione con gold a livello di pagina/evidence-set e per ammettere i limiti dei benchmark.
  - MMA-RAG e ViRGo come riferimenti per il "quando usare la visione": la cascata della tesi è una forma di routing basata su regole o confidenza.

### Gaps
- VisRAG 2.0, M3DocRAG e VDocRAG non verificati in questa sessione. So da conoscenze pregresse che M3DocRAG (2024) e VDocRAG (CVPR 2025) esistono, ma non ho controllato aggiornamenti 2026.
- Nessun numero MMDocIR o MRAG-Bench 2026 raccolto.
- Non ho trovato paper che valutino esplicitamente l'adaptive-k a score-gap su embedding CLIP single-vector.

## Q3. Document parsing / OCR: aggiornamenti e idoneità locale (Docling, Granite-Docling, MinerU, Marker, olmOCR 2, PaddleOCR-VL, DeepSeek-OCR, Mistral OCR, Nemotron Parse)

### Takeaway
Docling resta molto attivo: v2.153.0 del 25 nov 2026 e progetto Graduated LF AI & Data dal 27 ago 2026. Integra sempre più VLM-OCR esterni come preset (Nemotron 3.5 Parse con MLX nativo, MiniCPM-OCR, LightOnOCR-3, surya 2.5). Granite-Docling è ancora il 258M di set 2025. Su OmniDocBench v1.6 i parser VLM compatti sono a 93–97 (PaddleOCR-VL-1.6 96.33, MinerU2.5-Pro 95.69): restare su Docling e attivare un VLM-OCR solo per le pagine difficili è una scelta difendibile.

### Cited Findings
- Docling releases, 3–25 nov 2026:
  - v2.146.0 (3 nov): preset Unlimited-OCR 2, LightOnOCR-3, parsing multi-pass Nemotron 3.5, artifact type "chunks".
  - v2.148.0 (5 nov): OCR surya v2.5.
  - v2.149.0 (8 nov): estrazione opt-in delle immagini PDF embedded, preset VLM MiniCPM-OCR.
  - v2.152.0 (23 nov): supporto MLX nativo per Nemotron 3.5 Parse.
  - v2.153.0 (25 nov): normalizzazione caratteri docling-parse esposta; TableFormer saltato per tabelle senza parole.
  — [GitHub docling releases](https://github.com/docling-project/docling/releases); [PyPI docling](https://pypi.org/project/docling/)
- Docling è diventato progetto Graduated di LF AI & Data il 27 ago 2026; esistono un Docling MCP server e Docling Skills. — [Docling blog](https://docling.ai/blog/)
- Granite-Docling-258M (IBM, 17 set 2025, Apache 2.0): VLM end-to-end. La roadmap prevede modelli da circa 512M e 900M, sempre sotto 1B, ma non ho trovato prove che siano usciti. — [HF model card](https://huggingface.co/ibm-granite/granite-docling-258M); [IBM announcement](https://www.ibm.com/new/announcements/granite-docling-end-to-end-document-conversion)
- Nemotron 3.5 Parse (NVIDIA, 20 ott 2026 secondo la model card; altre fonti danno date diverse).
  - Architettura: circa 631M, decoder in stile mBART a 10 layer, contesto 16.384 token. Restituisce testo, classi di layout e bounding box.
  - ParseBench (dati NVIDIA): 69.05 contro 67.43 di PaddleOCR-VL 1.6, 14.21 contro 3.09 pagine/s.
  - Licenza OpenMDW 1.1 (non Apache).
  — [build.nvidia.com model card](https://build.nvidia.com/nvidia/nemotron-3.5-parse/modelcard)
- PaddleOCR-VL:
  - 1.5 (arXiv 2601.21957, gen 2026): VLM da 0.9B.
  - 1.6 (arXiv 2606.03264, 2 giu 2026): 96.33% su OmniDocBench v1.6 (SOTA dichiarato).
  - Lingue e licenza non riportate nell'abstract.
  — [arXiv 2606.03264](https://arxiv.org/abs/2606.03264); [arXiv 2601.21957](https://arxiv.org/pdf/2601.21957)
- MinerU2.5-Pro (opendatalab, apr/mag 2026): architettura 1.2B invariata, OmniDocBench da 92.98 a 95.69 grazie al lavoro sui dati. Licenza gratuita fino a 20M$ di ricavi mensili, quindi non OSI. — [HF MinerU2.5-Pro-2604](https://huggingface.co/opendatalab/MinerU2.5-Pro-2604-1.2B); [arXiv 2604.04771](https://arxiv.org/abs/2604.04771)
- Marker v2 (Datalab, lug 2026), benchmark del vendor stesso:
  - Marker balanced 76.0 contro 72.7 di MinerU (backend pipeline); 2.9 contro 0.54 pagine/s.
  - I pesi richiedono una licenza a pagamento sopra i 5M$ di ricavi.
  — [MarkTechPost](https://www.marktechpost.com/2026/07/24/datalab-marker-v2-vs-mineru-docling-and-liteparse-benchmark-breakdown/)
- olmOCR 2 (AI2, arXiv 2510.19817, ott 2025): reward basati su unit test, 82.4 su olmOCR-Bench. Sullo stesso benchmark: PaddleOCR-VL 80.0, DeepSeek-OCR 75.7, MinerU 2.5.4 75.2. — [arXiv 2510.19817](https://arxiv.org/pdf/2510.19817)
- DeepSeek-OCR, "Contexts Optical Compression" (arXiv 2510.18234, ott 2025): con compressione testo/visione sotto 10× la precisione OCR è circa 97%. — [arXiv 2510.18234](https://arxiv.org/abs/2510.18234)
- DeepSeek-OCR 2, "Visual Causal Flow" (27–28 gen 2026, arXiv 2601.20552).
  - Encoder: DeepEncoder V2 sostituisce la componente CLIP con un encoder in stile LLM e "causal flow tokens" per l'ordine di lettura; 256–1120 token visivi; compressore da 80M con riduzione 16×.
  - +3.73% su OmniDocBench v1.5 rispetto a v1; pesi pubblici.
  — [arXiv 2601.20552](https://arxiv.org/pdf/2601.20552); [GitHub DeepSeek-OCR](https://github.com/deepseek-ai/DeepSeek-OCR)
- OmniDocBench v1.6, tabelle aggregate:
  - PaddleOCR-VL-1.6 circa 96.3, MinerU-2.5 93.04, DeepSeek-OCR 2 90.25.
  - Un roundup terzo riporta TeleOCR 96.91 e OvisOCR2 96.47.
  - olmOCR (v1, 7B) circa 85.74.
  - Versioni del benchmark diverse non sono confrontabili.
  — [OmniDocBench GitHub](https://github.com/opendatalab/OmniDocBench); [OvisOCR2 arXiv 2607.13639](https://arxiv.org/pdf/2607.13639); [Docsumo roundup](https://www.docsumo.com/blog/best-ocr-models)
- Mistral OCR: servizio hosted, citato come "Mistral OCR 4" in un risultato secondario. Non è locale. — fonte secondaria, da verificare: [usefulai](https://usefulai.com/models/document-ocr-parsing)
- dots.ocr: non verificato in questa sessione.

### Inferences
- Per la tesi (Mac, privacy, riproducibilità) Docling resta la scelta giusta come layer condiviso: licenza MIT, ora con governance LF e rilasci settimanali, ed è un orchestratore che può ospitare VLM-OCR come preset. Il "gate di qualità OCR per pagina" della tesi è concettualmente simile ai multi-pass e preset che Docling sta aggiungendo.
- Upgrade locale a basso costo: usare Nemotron 3.5 Parse via MLX (Docling ≥ 2.152) o Granite-Docling-258M solo sulle pagine bocciate dal gate, al posto di Tesseract/EasyOCR full-page. Da verificare prima: qualità sull'italiano e licenza OpenMDW per Nemotron.
- L'idea di "optical compression" di DeepSeek-OCR offre un argomento teorico per mandare immagini al VLM invece del testo: a parità di informazione costano meno token. "Loud and Clear" mostra però che troppo pochi token visivi peggiorano le risposte. Esiste quindi un trade-off token/risoluzione da discutere.
- Utilità per la tesi:
  - Tabella "parser 2026" con licenza, parametri e OmniDocBench, avvisando che le versioni del benchmark non sono confrontabili.
  - Citare il rilascio Docling più recente usato, fissando la versione per la riproducibilità.
  - Qualificare i numeri Marker e Nemotron come risultati dei vendor.

### Gaps
- Supporto all'italiano di PaddleOCR-VL-1.6, MinerU2.5-Pro, Nemotron 3.5 Parse e DeepSeek-OCR 2 non verificato. Granite-Docling dichiarava supporto sperimentale per alcune lingue non latine; l'italiano non è verificato.
- Mancano release notes di Docling di set–ott 2026, dettagli su dots.ocr e il benchmark ufficiale di Mistral OCR.
- Nessun benchmark Apple Silicon/MLX indipendente trovato.

## Q4. Argomenti costo/privacy per inviare solo le pagine selezionate al VLM cloud; RAG multimodale ibrido locale-cloud

### Takeaway
La letteratura 2026 descrive l'ibrido "retrieval locale → generazione cloud" e l'"escalation al cloud solo quando serve" come pattern standard. Avverte però che snippet, embedding o contesto che attraversano il confine allargano la superficie di attacco. Non ho trovato studi peer-reviewed con misure di costo per pagine visive: il beneficio quantitativo più solido resta quello di ViSAR (-58.9% di latenza con meno pagine).

### Cited Findings
- Survey sulla sicurezza e privacy nel RAG (arXiv 2606.25533, giu 2026): l'ibrido divide retrieval, costruzione del contesto e generazione tra locale e cloud. Pattern tipici:
  - pre-filtro edge;
  - retrieval locale e generazione cloud;
  - offloading dinamico in base a sensibilità, latenza o risorse.
  - Avverte che aumenta la complessità e che snippet, embedding e contesto parziale possono attraversare il confine.
  — [arXiv 2606.25533](https://arxiv.org/pdf/2606.25533)
- "As We May Search" (arXiv 2606.29652): design local-first con escalation al cloud solo quando serve e con consenso esplicito dell'utente. Visto solo uno snippet. — [arXiv 2606.29652](https://arxiv.org/pdf/2606.29652)
- "Ask Without Telling" (arXiv 2609.32642, set 2026): SLM locali che consultano LLM cloud senza rivelare l'intento del compito. Visto solo il titolo. — [arXiv 2609.32642](https://arxiv.org/pdf/2609.32642)
- RAG multimodale ibrido con SLM open-source per documenti scientifici (arXiv 2607.24799, lug 2026): sostiene che il RAG multimodale con VLM dipende spesso da API chiuse, con problemi di privacy, costo e latenza; propone SLM quantizzati con retrieval ibrido multi-stage. — [arXiv 2607.24799](https://arxiv.org/html/2607.24799v1)
- Le stime di costo e break-even trovate (circa 10K query/giorno) vengono da blog e non sono verificate; la tabella SitePoint usa valori segnaposto. — [SitePoint](https://www.sitepoint.com/hybrid-cloudlocal-llm-the-complete-architecture-guide-2026/); [shshell](https://shshell.com/blog/multimodal-rag-module-2-lesson-4-tradeoffs)

### Inferences
- La cascata della tesi (testo locale, poi preselezione CLIP locale, poi poche pagine al VLM cloud) è un'istanza del pattern "local retrieval → cloud generation" con offloading condizionale. Il contributo è rendere l'offloading minimo e verificabile: adaptive-k, focus sul file quando un token della query matcha il nome, log di provider/model/detail.
- Argomento quantitativo citabile: il costo di input del VLM cresce circa linearmente con il numero di pagine e i token visivi. Ridurre k riduce costo, latenza ed esposizione dei dati in proporzione (inferenza). ViSAR fornisce una misura empirica della latenza. "Loud and Clear" ricorda che risparmiare troppo sui token per pagina danneggia l'accuratezza: meglio poche pagine ad alta risoluzione che tante a bassa.
- Utilità per la tesi:
  - Citare la survey 2606.25533 per la tassonomia ibrida e i rischi; dichiarare che la chiave API è per richiesta e non viene persistita.
  - Tenere separati i risultati local-only e cloud-model, come già richiesto dalle linee guida del repo.

### Gaps
- Nessun paper 2026 con misure di costo in dollari per pagina su VLM OpenAI nel contesto RAG.
- Prezzi OpenAI correnti per immagine/detail non verificati in questa sessione.
- Nessuno studio trovato su minimizzazione dei dati o GDPR specifico per l'escalation visiva.

### Raccomandazione sintetica (inferenza dell'autore delle note)
1. Upgrade più economico e misurabile: sostituire CLIP ViT-B/32 con ColModernVBERT (250M, CPU-friendly, ViDoRe ~68.6) o ColSmol-256M, a parità di artifact di ingestion. Prima va eseguita una valutazione retrieval-level (Recall@k/nDCG su gold di pagina).
2. Fondere lo score visivo con lo score testuale Docling della stessa pagina, in linea con il +6.5% di immagine+OCR su ViDoRe V3.
3. Arricchire l'euristica score-gap con un termine di ridondanza pagina-pagina (ispirato a ViSAR) e citare ViSAR come lavoro correlato o baseline.
4. Al VLM cloud: poche pagine ma detail alto, più testo OCR/Docling delle regioni rilevanti (Loud and Clear).
5. Parsing: restare su Docling (versione fissata) e valutare Nemotron 3.5 Parse via MLX o Granite-Docling solo per le pagine bocciate dal gate OCR, dopo aver verificato italiano e licenza.
