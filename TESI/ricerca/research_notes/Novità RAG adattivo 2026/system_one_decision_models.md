# "System One" / typed decision models (Sep–Nov 2026) e loro uso in una tesi su RAG adattivo

Note di ricerca verificate il 2026-11-26. Le affermazioni dei vendor sono etichettate **[vendor]**; gli elementi incerti **[incerto]**. Le pagine arXiv sono state lette solo a livello di abstract (salvo dove indicato), quindi i dettagli interni dei paper non sono verificati.

## 1. Cosa sono Jev, Laya, Microsoft-Decision-1 e Clef (verifica su fonti primarie)

### Takeaway
La categoria esiste ed è documentata da fonti primarie: Jev (TypeSafe, 15 set 2026), Cloudflare Clef/Clef-flash (open-weight, 1 ott 2026), Microsoft-Decision-1 (ottobre 2026, hosted) e Laya (open-source, self-hosted). Tutti restituiscono probabilità su opzioni tipizzate in un solo forward pass, senza generazione di testo. Quasi tutti i numeri su velocità, costo e calibrazione sono dichiarati dai vendor. Il brief iniziale contiene alcune discrepanze su prezzo e date (vedi sotto).

### Cited Findings
**Jev (TypeSafe AI)**
- Il post di lancio ha byline 15 settembre 2026 (i metadati della pagina riportano 16 nov 2026, probabilmente un aggiornamento). Jev viene descritto come il primo "System One Model", con una "nuova architettura, un nuovo sampler e un nuovo algoritmo di training" (RLCD) e nessun dettaglio tecnico. — [TypeSafe blog](https://typesafe.ai/blog/introducing-system-one-models-and-jev)
- **[vendor]** Latenza end-to-end di 70–500 ms ("40x–200x" più veloce degli LLM frontier). La homepage dichiara 0.114 s e $0.000081 per task, contro 8.566 s e $0.013880 per gli LLM ("193.6x faster, 444.6x cheaper"), su eval di workflow costruite dal team stesso. — [typesafe.ai](https://typesafe.ai); [blog](https://typesafe.ai/blog/introducing-system-one-models-and-jev)
- **Prezzo: discrepanza.** La fonte primaria indica $42 per miliardo di token di input, cioè **$0.042/M**, con output gratuito. Il valore $0.084/M arriva solo dal sito community jevai.net. — [typesafe.ai](https://typesafe.ai); [Vercel AI Gateway](https://vercel.com/ai-gateway/models/typesafe-ai/jev.md); contraddetto da [jevai.net](https://jevai.net/)
- TypeSafe stesso scrive che non può dimostrare che il prezzo non sia sussidiato. — [blog](https://typesafe.ai/blog/introducing-system-one-models-and-jev)
- La claim "0% hallucination / type errors" è una **garanzia di schema, non una misura**. Il blog lo ammette apertamente ("Our number is not empirical. Schema matching is guaranteed…"). — [blog](https://typesafe.ai/blog/introducing-system-one-models-and-jev)
- Primitive documentate: **Choice** (restituisce choice, probabilities, confidence), **Score** (posizione su una rubrica, con probabilities e confidence), **Noul** ("Is this statement true?", valore 0–1, senza campo confidence), **Box** (bounding box su immagine, con confidence). Un'unica richiesta contiene uno "state" (testo, JSON o immagini) e N domande valutate in parallelo e indipendentemente. — [docs.typesafe.ai](https://docs.typesafe.ai/introduction)
- Vercel AI Gateway elenca `typesafe-ai/jev` (tipo "evaluation"): contesto di 32.000 token, 0 token di output, $0.042/M input, uso tramite `experimental_decide` del pacchetto `ai`. Non specifica lingue, retention o latenza. — [Vercel](https://vercel.com/ai-gateway/models/typesafe-ai/jev.md)
- Il sito community (non affiliato) riporta per la versione 1.14 miglioramenti multilingue, input immagine sperimentale, Box (che richiede 1.14) e un long context sperimentale da 262k token. Espone anche un endpoint `POST /v1/decide` con `input` + `schema`. **[incerto]** Non ho trovato una conferma primaria della data 14 ott 2026 né dell'endpoint esatto. — [jevai.net](https://jevai.net/)
- **Italiano:** nessuna fonte primaria (sito, docs, Vercel) dichiara le lingue supportate. Lo studio indipendente di Deußer et al. osserva un degrado su lingue a basse risorse, senza risultati specifici per l'italiano. — [docs](https://docs.typesafe.ai/introduction); [arXiv 2609.37647](https://arxiv.org/abs/2609.37647)
- Privacy e data retention: non indicate nelle pagine lette. Esistono link a Privacy Policy e Terms, ma il contenuto non è stato letto. — [typesafe.ai](https://typesafe.ai)
- Accesso solo hosted, in "early access", senza pesi pubblici. — [typesafe.ai](https://typesafe.ai); [TheNewStack](https://thenewstack.io/typesafe-jev-system-one/)

**Cloudflare Clef**
- Annunciato il **1 ottobre 2026**, non il 6 ottobre come nel brief. Clef e Clef-flash sono su Workers AI, con pesi open **Apache-2.0** su Hugging Face (`Cloudflare/clef`, `Cloudflare/clef-flash`) e dichiarati "fully Jev-API compatible". — [Cloudflare blog](https://blog.cloudflare.com/clef-decision-models/); [changelog](https://developers.cloudflare.com/changelog/post/2026-10-01-clef-workers-ai/)
- Architettura: backbone congelato (Qwen3.8-27B per Clef, Qwen3.5-9B per Clef-flash) con una routing head ottimizzata congiuntamente e adapter low-rank r=256. È un passaggio di sola prefill che valuta in parallelo le scelte valide dello schema, quindi non autoregressivo. Contesto di 64k token, con vision encoder. — [Cloudflare blog](https://blog.cloudflare.com/clef-decision-models/)
- Calibrazione: cross-entropy con label smoothing più una loss di Brier, con RLCD come ottimizzazione secondaria. **Nessun valore di ECE pubblicato.** È la descrizione più concreta di "RLCD" trovata in una fonte primaria. — [Cloudflare blog](https://blog.cloudflare.com/clef-decision-models/)
- **[vendor]** BANKING77 macro-F1: Clef 94.20 contro Jev 79.74. CLINC150+OOS: 97.43 contro 89.27. Jev è avanti su When2Call (80.97 contro 72.37) e BRIGHT (47.52 contro 45.91). Latenze mediane: Clef 209 ms, Clef-flash 38.8 ms, Jev 524 ms, Laya 5.8 ms ("con perdita di qualità"). — [Cloudflare blog](https://blog.cloudflare.com/clef-decision-models/)
- Un changelog successivo introduce Clef-omni (audio e video) e un'ottimizzazione di serving fino a 2x. — [Workers AI changelog](https://developers.cloudflare.com/changelog/product/workers-ai/)

**Microsoft-Decision-1**
- **Data incerta.** Le fonti oscillano tra 9 e 13 ottobre 2026: CryptoBriefing indica il 9 ottobre, InfoWorld un articolo del 13 ottobre. Nessuna fonte trovata indica il 15 ottobre del brief. — [InfoWorld](https://www.infoworld.com/article/4234290/microsoft-separates-decision-making-from-generative-ai-with-a-new-model.html); [CryptoBriefing](https://cryptobriefing.com/microsoft-launches-decision-1-ai-model/)
- È un post-training di Qwen3.5-9B, distribuito su Microsoft Foundry e OpenRouter al prezzo di $0.042/M input con output gratuito. **[vendor]** Dichiara la migliore accuratezza su 36 benchmark (circa 150.000 domande) e una velocità circa 35x superiore a "GPT-6 Sol". Le docs avvertirebbero che i risultati cambiano con la formulazione della domanda. Non risulta chiaro se i pesi siano aperti. — [InfoWorld](https://www.infoworld.com/article/4234290/microsoft-separates-decision-making-from-generative-ai-with-a-new-model.html)
- Comunicato primario Microsoft non letto direttamente: le informazioni vengono da stampa secondaria. **[incerto]**

**Laya (NandhaKishorM/laya)**
- Motore di decisione "System 1" non autoregressivo, con server `laya-serve` che espone `POST /v1/systemone` e `/v1/systemone/batch` (al massimo 64 state). Il wire format è "designed to match" l'API Jev. — [GitHub Laya](https://github.com/NandhaKishorM/laya)
- Licenza: il core è Apache-2.0. Però i componenti di continuous learning (`Learner`, `Escalator`, `vllm_teacher`, pacchetto `vegaml-learn`) sono sotto **PolyForm Noncommercial 1.0.0**. — [GitHub Laya](https://github.com/NandhaKishorM/laya)
- È associato un preprint, Preprints.org DOI 10.20944/preprints202611.0781.v1 (novembre 2026), non peer-reviewed e non letto. — [GitHub Laya](https://github.com/NandhaKishorM/laya)

### Inferences
- Il "tipo" di modello è sostanzialmente un **LLM/encoder congelato con una readout head di classificazione su opzioni**, addestrata con loss proper (CE + Brier). È un'idea vecchia (classificatori su encoder, reward model) con una nuova confezione API: lo schema JSON di domande tipizzate.
- La compatibilità di API tra Jev, Clef e Laya riduce il lock-in a livello di client. Il lock-in resta però sul comportamento del modello, quindi su soglie e calibrazione.

### Gaps
- Comunicato Microsoft originale e model card Foundry: non letti.
- Release notes di Jev 1.14 su fonte primaria (docs.typesafe.ai/llms.txt): non lette.
- Lingue supportate da Jev e Decision-1, policy di retention di TypeSafe: non trovate.

## 2. RLCD e metodi pubblicati per decision head calibrate non autoregressive

### Takeaway
Non esiste un paper metodologico pubblico su RLCD. TypeSafe lo descrive solo a parole, Cloudflare lo cita come ottimizzazione secondaria sopra CE+Brier, e una survey lo "analizza". Il nucleo tecnico riproducibile (readout head su backbone congelato, loss proper, temperature scaling, conformal prediction) è invece ben coperto dalla letteratura accademica, ed è questo che una tesi dovrebbe citare e usare.

### Cited Findings
- TypeSafe: RLCD ottimizza "epistemically honest probabilities", senza dettagli di training né tech report. — [TypeSafe blog](https://typesafe.ai/blog/introducing-system-one-models-and-jev)
- Cloudflare: label-smoothed CE + Brier loss, con RLCD come secondario. — [Cloudflare blog](https://blog.cloudflare.com/clef-decision-models/)
- Roitman, "The Hitchhiker's Guide to System 1 Models" (arXiv 2610.33775, 24 ott 2026): propone una tassonomia in cinque famiglie (classificatori encoder, reward model, decision engine non autoregressivi, modelli contrastivi, modelli di estrazione) e tratta scoring rule proper, cascade System 1 + System 2, RLCD, violazioni IIA, bias di scala ordinale e ricalibrazione few-shot sotto shift. Dichiara oltre 70 riproduzioni open-source e 190 riferimenti. Letto solo l'abstract. — [arXiv 2610.33775](https://arxiv.org/abs/2610.33775)
- Rastogi, "Small Heads, Strong Decisions" (arXiv 2611.15592, 11 nov 2026) confronta cinque readout head sotto un unico protocollo (Qwen3-0.6B, 15 sorgenti inglesi). Tutte arrivano a 81.3–82.0% in-domain. Una cosine head da 0.5M parametri pareggia la head joint-schema da 27M "adattata da Clef" a metà del tempo di inferenza. Leggere tutte le domande in un unico prompt dà la stessa accuratezza con inferenza 1.6x più veloce. Passare a Qwen3-4B aggiunge +4 punti in-domain e +11 su sorgenti held-out. Checkpoint base, instruct e thinking pareggiano. L'abstract non riporta risultati di calibrazione. Limiti: solo inglese, un seed, una sola famiglia di modelli. — [arXiv 2611.15592](https://arxiv.org/abs/2611.15592)
- Letteratura di fondo (da conoscenza pregressa, URL non riletti in questa sessione):
  - Guo et al. 2017, temperature scaling ed ECE. — [arXiv 1706.04599](https://arxiv.org/abs/1706.04599)
  - Kadavath et al. 2022, P(True) e calibrazione degli LLM. — [arXiv 2207.05221](https://arxiv.org/abs/2207.05221)
  - Zhao et al. 2021, "Calibrate before use". — [arXiv 2102.09690](https://arxiv.org/abs/2102.09690)
  - Angelopoulos & Bates, conformal prediction. — [arXiv 2107.07511](https://arxiv.org/abs/2107.07511)

### Inferences
- Per la tesi, "RLCD" va citato solo come **claim proprietario non documentato**. La parte replicabile è la combinazione backbone + head + loss proper + ricalibrazione post-hoc (temperature, isotonica) + risk control (conformal o abstain).
- Il risultato di Rastogi ("investire nel backbone, head minimale") giustifica una baseline locale molto semplice: una logistic o cosine head sugli embedding/hidden state di un modello già presente via Ollama o sentence-transformers.

### Gaps
- Testo completo della survey di Roitman (lista dei modelli e descrizione dettagliata di RLCD): non letto.
- Preprint di Laya: non letto.

## 3. Laya in locale su Apple Silicon: dimensioni, multilingua, caveat

### Takeaway
Sì, Laya gira localmente su Apple Silicon (backend MPS, CPU, con path ONNX disponibile). I checkpoint sono piccoli (322–421M parametri). Però **zero-shot è sotto la baseline di maggioranza**: va trattato come base da specializzare con alcune centinaia di esempi etichettati, non come giudice pronto all'uso.

### Cited Findings
- Hardware supportato: CUDA, Apple MPS, Intel XPU, CPU, più un extra `laya[onnx]` con batch API. I Mac Intel richiedono versioni pinnate. — [GitHub Laya](https://github.com/NandhaKishorM/laya)
- Checkpoint:
  - `convaiinnovations/laya`: inglese, circa 421M parametri, ModernBERT-large.
  - `laya-multilingual`: oltre 100 lingue, circa 322M parametri, mmBERT-base, fino a 8192 token.
  - `laya-typed-decisions`: circa 421M parametri.
  - Il motore "Vega" usa un reader LLM congelato da 0.8B (default) a 4B/27B.
  
  — [GitHub Laya](https://github.com/NandhaKishorM/laya)
- Latenze su MPS (dal README): 8 ticket passano da 2624 ms uno alla volta a 723 ms in batch. Single-question su GPU T4: circa 33–40 ms. Su CPU a 28 thread, una chiamata da 4 domande richiede 453 ms. Il README non riporta numeri di latenza per ONNX. — [GitHub Laya](https://github.com/NandhaKishorM/laya)
- **Caveat di accuratezza:** sul benchmark typed-decisions la baseline di maggioranza vale 0.461 e il random 0.318, mentre i checkpoint base ottengono 0.362 (laya) e 0.352 (multilingual), cioè **sotto la maggioranza**. Il fine-tuning sullo split di training porta a 0.766. Il README stesso dice che Laya è "a fast base to specialise, not a zero-shot decision engine". — [GitHub Laya](https://github.com/NandhaKishorM/laya)
- Multilingua (MASSIVE intent, 51 lingue, random = 0.05): laya-multilingual ottiene 0.657 in inglese e 0.451 sulle altre 13 lingue, con macro-media di 0.401. **L'italiano non è riportato separatamente.** — [GitHub Laya](https://github.com/NandhaKishorM/laya)
- Calibrazione, numeri dichiarati dall'autore del repo: temperature refit per tipo di domanda porta l'ECE da 0.466 a 0.081 (laya) e da 0.314 a 0.106 (multilingual). Su typed-decisions, ECE di Jev 1.13 = 0.246 contro Laya 0.081. Disponibili anche conformal set (alpha 0.10), una soglia di abstain al 10% di rischio e un flag OOD `unbound`, che però scatta sul 71% delle righe normali di banking77 e quindi non è usabile da solo. Il README raccomanda di decidere con `route` e non con la confidence grezza, e indica che servono "qualche centinaio" di esempi per un route affidabile. — [GitHub Laya](https://github.com/NandhaKishorM/laya)
- Jev resta avanti su label set ad alta cardinalità (Banking77: 0.870 contro 0.425). — [GitHub Laya](https://github.com/NandhaKishorM/laya)
- Le statistiche del repo lette dalla pagina (36k stelle, 2.991 commit) non sono state verificate e sembrano alte per un progetto così recente. **[incerto]** — [GitHub Laya](https://github.com/NandhaKishorM/laya)

### Inferences
- Per un corpus in italiano, l'unico checkpoint candidato è `laya-multilingual`, ma va validato su dati propri. Con circa 0.45 su intent non inglesi, zero-shot non è affidabile.
- Clef-flash (9B, Apache-2.0) potrebbe in teoria girare in locale, ma con backbone da 9B e head custom serve un runtime non standard (non Ollama). Fattibilità su Mac non verificata. **[incerto]**

### Gaps
- Nessun benchmark su italiano, su grounding/NLI o su sufficienza dell'evidenza RAG per Laya o Jev.
- Latenza ONNX su CPU M-series: non pubblicata.

## 4. Fit per i punti decisionali della tesi (a)–(d) e disegno sperimentale minimo

### Takeaway
Il contributo più difendibile non è "usare Jev" ma **confrontare un gate locale calibrato** (logistic o cosine head, eventualmente Laya fine-tunato) con euristiche e, come condizione cloud separata, con Jev/Clef. Si misurano ECE, AUROC, latenza, costo e un'utility di escalation, sullo stesso artefatto di chunk. Jev hosted viola il vincolo local-first per (a)–(c) a runtime. È accettabile solo come condizione sperimentale esplicita o come giudice offline (d), con dati pubblici o sintetici.

### Cited Findings
- Lo studio indipendente su Jev 1.13 zero-shot (37 dataset) riporta: 95–99% su IMDB, SST-2, HellaSwag e ARC; Jev batte Qwen3.8-27B su 27 dataset su 37 (nessuna differenza fuori dagli intervalli bootstrap) e Gemma-4-E4B su tutti; 346.009 richieste per meno di 10 USD. Lo stesso studio descrive le probabilità come "ben calibrate", senza un ECE nell'abstract, ma **richiede soglie tarate** per le decisioni binarie (UNFAIR-ToS micro-F1 da 0.50 a 0.75). Segnala degrado su lingue a basse risorse, label rumorose e **giudizi basati su rubrica**. — [arXiv 2609.37647](https://arxiv.org/abs/2609.37647)
- "Type-Safe Is Not Error-Free" (arXiv 2609.26758): Jev e due modelli open seguono il **nome** dell'opzione e non la sua definizione. Con nomi yes/no, riassegnando le definizioni l'AUC media scende da 93.8% a 23.2%, sotto il caso. I flip sono fino a +70.4 punti rispetto al controllo 0/1, e i nomi random-string riducono il problema. — [arXiv 2609.26758](https://arxiv.org/abs/2609.26758)
- Analisti su Decision-1: senza reasoning le decisioni sono difficili da spiegare. Raccomandano calibration testing, controllo della formulazione delle domande e delle soglie, audit log, e di misurare il costo per workflow completato "including fallbacks and mistakes". Avvertono che "a precise-looking probability can give an uncertain decision more authority than it deserves". — [InfoWorld](https://www.infoworld.com/article/4234290/microsoft-separates-decision-making-from-generative-ai-with-a-new-model.html)
- Lavori RAG direttamente comparabili (da conoscenza pregressa, URL non riletti):
  - Adaptive-RAG (Jeong et al. 2024): classificatore T5 di complessità che instrada verso no/single/multi-step retrieval. — [arXiv 2403.14403](https://arxiv.org/abs/2403.14403)
  - CRAG (Yan et al. 2024): retrieval evaluator leggero con azioni correct/ambiguous/incorrect. — [arXiv 2401.15884](https://arxiv.org/abs/2401.15884)
  - Self-RAG (Asai et al. 2023): reflection token. — [arXiv 2310.11511](https://arxiv.org/abs/2310.11511)
  - MiniCheck (Tang et al. 2024): fact-checking del grounding con modelli piccoli. — [arXiv 2404.10774](https://arxiv.org/abs/2404.10774)

### Inferences — valutazione per punto decisionale
**(a) Gate di sufficienza / stop-or-escalate** (il punto più adatto in astratto)
- Pro: è esattamente un Noul ("le evidenze recuperate bastano a rispondere a Q?"). L'output è una probabilità soglia-abile, e la latenza dichiarata è bassa.
- Rischi: Jev manda in cloud query e chunk privati a ogni step, contro il vincolo local-first. I suoi vantaggi di costo spariscono rispetto a un gate locale a costo marginale zero. Il bias nome/definizione impone di testare la formulazione. Va considerato lo shift di dominio sull'italiano. La calibrazione su questo task è ignota.
- Alternativa locale: logistic regression su feature di retrieval (top-1/top-k score, margine, entropia, overlap lessicale, accordo BM25/dense, score del reranker) oppure Laya-multilingual fine-tunato.

**(b) Query routing verso una pipeline** (Choice)
- Pro: è un caso d'uso nativo. Clef e Jev sono forti su intent e routing (BANKING77, CLINC, dati vendor).
- Rischi: le etichette di routing sono specifiche del sistema e quindi richiedono comunque esempi. Mandare in cloud ogni query anche solo per il routing è un trasferimento dati sistematico. Il cold start di Laya è sotto la baseline di maggioranza.
- Giudizio: **baseline locale prima**, sul modello di Adaptive-RAG. Jev/Clef solo come confronto.

**(c) Controllo di grounding/citazioni risposta vs chunk** (Noul per claim)
- Pro: "Is this claim grounded in the source?" è l'esempio canonico.
- Rischi: gli autori dello studio indipendente segnalano degrado su giudizi a rubrica e label fini. Le fonti lette non riportano benchmark NLI o di grounding pubblicati, in italiano. Il check avviene dopo la generazione, quindi invia anche la risposta in cloud.
- Giudizio: confrontare con un NLI/MiniCheck locale. Usare Jev solo come condizione "cloud" separata.

**(d) LLM-as-judge economico per la valutazione** (offline)
- Pro: è il punto con miglior fit rispetto ai vincoli, perché è offline, a basso costo (meno di 10 USD per 346k richieste nello studio indipendente) e si può applicare a dataset pubblici o sintetici.
- Rischi: non è RAGAS ufficiale e va etichettato come metrica custom (regola di AGENTS.md). La riproducibilità dipende dalla versione del modello (vanno salvate model revision e timestamp). Il risultato 500/500 di LangChain non è verificato. È necessario misurare l'accordo con annotazione umana (Cohen's kappa) su un subset.

**Disegno sperimentale minimo (gate di sufficienza)**
1. Dataset: le query di validazione esistenti, con gold a livello di chunk ID stabili (`/projects/<id>/chunks`). Per ogni (query, stadio di escalation) si annota l'etichetta binaria "evidenza sufficiente", definita dal fatto che il gold chunk è nel top-k oppure che un giudice umano la dichiara tale. Lo split deve essere train/val/test per query.
2. Condizioni, a parità di artefatto di chunk, cambiando una variabile alla volta:
   - H0 euristica a soglia fissa sullo score del reranker o dense.
   - L1 logistic regression locale su feature di retrieval.
   - L2 Laya-multilingual fine-tunato (locale, MPS).
   - C1 Jev Noul zero-shot e C2 Clef, come condizioni **cloud** riportate separatamente, con prompt e formulazione del nome fissati e testati anche con nomi neutri (per via del bias nome/definizione).
3. Metriche:
   - AUROC e AUPRC.
   - ECE con binning dichiarato e Brier score, prima e dopo temperature scaling sul val.
   - Curva rischio-copertura (selective prediction).
   - Latenza p50/p95 misurata localmente (rete inclusa per le condizioni cloud).
   - Costo per query.
   - Utility end-to-end: frazione di query che si fermano presto × accuratezza della risposta, più il numero medio di stadi e di chiamate cloud evitate.
4. Logging: versione del modello, richiesta e risposta grezza, hash del corpus e del dataset, soglie. Per Jev vanno registrati i dati inviati in cloud.
5. Ordine: valutazione a livello di retrieval prima dell'end-to-end (regola di AGENTS.md).

### Inferences — Utilità per la tesi
- **Utile come framing**: la categoria "System One" offre un nome e una letteratura recente (Roitman; Rastogi; Deußer et al.) al componente "gate calibrato" dell'escalation progressiva. Il gate diventa una decision head tipizzata con probabilità calibrate in una cascade System 1 → System 2.
- **Utile come baseline/condizione cloud**: Jev o Clef possono essere una condizione sperimentale esplicita, misurata e separata dai risultati local-only. Non vanno integrati nel path di prodotto.
- **Argomento a favore del local-first**: Rastogi mostra che conta il backbone e non la head. Una head piccola su un modello locale è quindi una scelta difendibile.
- **Avvertenze da citare**: lo 0% di hallucination è una proprietà di schema e non di correttezza. Le decisioni seguono il nome dell'opzione e non la definizione. Le soglie binarie vanno tarate. La "calibrazione" va misurata e non presa dal vendor.
- **Non fare**: usare il risultato 500/500 di LangChain o i numeri ECE del README di Laya come evidenza senza replicarli; presentare RLCD come metodo noto.
- **Da evitare per i dati privati**: Jev, Decision-1 e Clef hosted su documenti utente, se non con consenso esplicito e logging. È coerente con la regola "cloud esplicito, misurato e minimo".

### Gaps
- Non esiste un'evaluation pubblica di questi modelli su sufficienza dell'evidenza RAG o grounding in italiano: va prodotta dalla tesi stessa.
- L'ECE di Jev su task di grounding o NLI è sconosciuto.

## 5. Commentario critico e indipendente sul trend "System One"

### Takeaway
Il commento critico si concentra su quattro punti: numeri autoriportati, "type-safe ≠ corretto", opacità architetturale e modello closed. Gli studi indipendenti mostrano Jev competitivo con LLM open di fascia media zero-shot, ma non superiore ai modelli frontier su tutti i task. Nelle ricerche fatte non sono emersi thread HN o Reddit rilevanti.

### Cited Findings
- Il benchmark interno di TypeSafe (4 workflow) dà secondo la stampa: Jev 67.8%, pari a GPT-5.6 Terra e sotto GPT-5.6 Sol (74.1%) e Claude Opus 5 (73.1%), a circa 1/200 del costo. Un test di terze parti su 200 item yes/no dà risultati misti (escalation supporto: GPT-5.4-mini 84.5% contro Jev 69.5%). Da riassunto di stampa, fonte esatta non isolata. **[incerto]** — [TheNewStack](https://thenewstack.io/typesafe-jev-system-one/); [DataCamp](https://www.datacamp.com/blog/system-one-models-jev)
- DataCamp colloca Jev circa al livello di LLM frontier di fascia media in accuratezza, ma 1–2 ordini di grandezza migliore in costo e latenza. — [DataCamp](https://www.datacamp.com/blog/system-one-models-jev)
- Lo stesso TypeSafe ammette che le eval di workflow sono costruite internamente, che le misure di velocità sono state fatte da un laptop sulla West Coast e che il prezzo potrebbe essere sussidiato. — [TypeSafe blog](https://typesafe.ai/blog/introducing-system-one-models-and-jev)
- Critica accademica sulla dipendenza dal nome dell'opzione. — [arXiv 2609.26758](https://arxiv.org/abs/2609.26758)
- Forrester e Kanerika su Decision-1: explainability, governance delle soglie, costo per workflow completato. — [InfoWorld](https://www.infoworld.com/article/4234290/microsoft-separates-decision-making-from-generative-ai-with-a-new-model.html)
- Competizione: Cloudflare posiziona Clef come alternativa open e più veloce di Jev, ma con benchmark propri. — [Cloudflare blog](https://blog.cloudflare.com/clef-decision-models/); [eWEEK](https://www.eweek.com/news/cloudflare-clef-ai-decision-models-agent-workflows/)

### Inferences
- In due mesi il trend è passato da un singolo prodotto closed a tre o quattro offerte, con API compatibili e almeno due open-weight (Clef, Laya). Questo suggerisce che il valore stia nell'interfaccia tipizzata e nelle head calibrate più che in un'innovazione proprietaria.

### Gaps
- Nessuna discussione HN o Reddit trovata con le query usate. Potrebbe esistere ma non essere stata indicizzata.
- I post LinkedIn critici non sono stati letti singolarmente.
