# Proposta sostitutiva per i Capitoli 3, 4 e 5

> Documento di lavoro allineato all'implementazione `pipeline_rag` del 3 settembre 2026. Le tabelle dei risultati contengono segnaposto: vanno compilate soltanto dopo l'esecuzione del protocollo sul dataset congelato.

## Titolo e punto centrale

**Titolo proposto:** *Adaptive Evidence-Grounded Multimodal RAG for Italian Complex Documents on Consumer Hardware*

Il contributo non consiste nel presentare “un altro chatbot con RAG” né nel sostenere che una pipeline agentica sia sempre migliore. La tesi studia il seguente problema:

> Come selezionare, per ciascuna domanda, la pipeline RAG meno costosa che produca evidenza sufficiente, mantenendo identici corpus, chunk e modelli di base, e attivando reasoning iterativo o retrieval visuale solo quando risultano necessari?

Il sistema realizza un **Decoupled Evidence Store** comune e confronta pipeline a complessità crescente. Questo permette di separare due contributi:

1. un contributo ingegneristico: ingestion versionata, provenienza verificabile, artifact condivisi, aggiornamento incrementale e osservabilità;
2. un contributo sperimentale: analisi del trade-off qualità–latenza–costo e valutazione di politiche di routing selettivo.

Le domande di ricerca suggerite sono:

- **RQ1:** quanto migliorano retrieval e qualità della risposta passando da BM25 o dense retrieval a hybrid retrieval e reranking, a parità di ingestion?
- **RQ2:** in quali classi di query il percorso agentico iterativo produce un beneficio che giustifica il costo aggiuntivo?
- **RQ3:** un router selettivo può avvicinare la qualità della pipeline migliore riducendo latenza e token medi rispetto all'uso sistematico della pipeline più costosa?
- **RQ4:** su domande relative a figure, tabelle e layout, quale beneficio produce l'escalation visuale e con quale costo offline e online?
- **RQ5:** quanto sono affidabili la policy di sufficienza e il read gate nel distinguere domande rispondibili e non rispondibili?

---

# Capitolo 3 — Architettura del sistema

## 3.1 Requisiti e principi di progetto

Il sistema è progettato come laboratorio RAG local-first per documenti italiani eterogenei. I requisiti principali sono:

- confrontabilità scientifica delle pipeline;
- esecuzione su hardware consumer;
- aggiornamento incrementale del corpus;
- provenienza fino a documento, pagina, sezione e identificatore del chunk;
- possibilità di separare costo offline e costo online;
- osservabilità di route, contesti, citazioni, latenze e consumo di risorse;
- fallimento esplicito quando un artifact richiesto non è disponibile.

Il principio architetturale centrale è che **la pipeline è una ricetta di query, non la proprietaria dell'indice**. Copiare documenti, chunk ed embedding in uno store distinto per ogni pipeline renderebbe il confronto confondente: una variazione del chunking potrebbe essere scambiata per un vantaggio del retriever. Nel sistema proposto, tutte le pipeline testuali interrogano il medesimo snapshot di evidenza.

## 3.2 Vista a servizi

L'architettura comprende tre processi logici:

```text
React / Electron / browser
          |
          v
FastAPI API Gateway :8765
          |
          v
Multi-Pipeline RAG Engine :8906 ----> Ollama :11434
          |
          +----> Decoupled Evidence Store
```

Il frontend gestisce progetti, chat, selezione della pipeline, citazioni e metriche. L'API Gateway conserva i metadati applicativi e inoltra richieste sincrone o stream NDJSON. Il motore RAG è l'unico responsabile di ingestion, artifact e strategie di retrieval. Ollama viene usato per planner e generazione; un modello visuale è opzionale.

Questa soluzione è descritta come **architettura a servizi locale**, evitando di attribuirle automaticamente proprietà di un sistema a microservizi distribuito, quali autoscaling, service discovery o alta disponibilità, che il prototipo non implementa.

## 3.3 Decoupled Evidence Store

Ogni progetto è rappresentato dalla seguente struttura, collocata fuori dalla directory dei documenti:

```text
DATA_DIR/projects/<project_id>/
├── catalog.sqlite
└── indexes/
    ├── dense/<embedding-model+revision>/
    │   ├── vectors.npy
    │   ├── ids.json
    │   └── metadata.json
    └── visual/<visual-model+revision>/
        ├── vectors.npy
        ├── ids.json
        ├── metadata.json
        └── pages/<corpus-snapshot>/
```

Il catalogo SQLite contiene:

| Entità | Responsabilità |
|---|---|
| `metadata` | versione dello schema, root e versione del corpus |
| `documents` | path relativo, SHA-256, parser, stato ed errore |
| `chunks` | testo e provenienza canonica |
| `chunks_fts` | indice lessicale FTS5 condiviso |
| `visual_pages` | mapping tra documento, pagina e rendering |
| `artifacts` | fingerprint, stato e configurazione degli artifact |
| `query_runs` | pipeline richiesta/eseguita, route e metriche |

Gli array vettoriali e i metadati sono separati. Gli identificatori delle righe collegano `vectors.npy` ai chunk del catalogo. La lettura tramite `numpy.load(..., mmap_mode="r")` demanda al sistema operativo il caricamento delle pagine necessarie. Questo riduce il costo di apertura e consente letture lazy, ma non implica memoria fisica nulla: una ricerca esatta che calcola il prodotto con tutti i vettori può comunque portare in memoria molte pagine. Il prototipo non deve quindi rivendicare scalabilità a miliardi di vettori; per tale scala sarebbe necessario un backend ANN dedicato.

## 3.4 Versionamento e invalidazione degli artifact

La versione del corpus è definita come hash del profilo di ingestion e della sequenza ordinata `(path relativo, SHA-256 del contenuto)`. L'uso dell'hash del contenuto evita di assumere che il solo timestamp identifichi correttamente una modifica.

Ogni artifact possiede una chiave di invalidazione:

| Artifact | Fingerprint |
|---|---|
| testo/chunk | corpus + profilo di ingestion |
| sparse | corpus + configurazione FTS5 |
| dense | corpus + modello embedding + revisione |
| pagine visuali | corpus + profilo di rendering |
| indice visuale | pagine visuali + modello visuale + revisione |

Una modifica al prompt, al router o al reranker non invalida gli embedding. Una modifica al chunking o al modello di embedding sì. Durante la ricostruzione dell'indice dense, i vettori associati a `chunk_id` invariati vengono riutilizzati; sono calcolati soltanto i vettori mancanti. Scritture atomiche impediscono di esporre file parziali al lettore.

## 3.5 Grafo degli artifact e preparazione lazy

Ogni definizione di pipeline dichiara gli artifact richiesti:

| Pipeline | Artifact persistenti | Componenti query-time |
|---|---|---|
| BM25 Only | text, sparse | generatore |
| Dense Naive | text, dense | generatore |
| Hybrid RRF | text, dense, sparse | fusione RRF |
| Hybrid + Reranker | stessi di Hybrid | cross-encoder |
| Agentic Iterative | stessi di Hybrid | planner, decomposizione, correzione |
| Adaptive Selective | stessi di Hybrid | probe, router, escalation |
| Selective Multimodal | text, dense, sparse, pagine, visual | visual routing, adaptive-k, VLM opzionale |

La sincronizzazione automatica costruisce l'unione degli artifact richiesti dalle sette pipeline ogni volta che rileva una modifica al corpus. Il controllo avviene periodicamente dall'interfaccia e la preparazione resta incrementale: i documenti invariati e i vettori testuali con identificatore stabile vengono riutilizzati. Non vengono create sette copie dell'indice; le pipeline consumano gli stessi artifact versionati.

## 3.6 Provenienza e contratto dell'evidenza

L'unità restituita dal retrieval è un oggetto `Evidence` contenente almeno:

```text
chunk_id, document_id, source, path, text,
page, section, modality, bbox, scores, citation_id
```

I punteggi sono nominati per stadio (`dense`, `bm25`, `rrf`, `reranker`, `visual`). La generazione riceve identificatori locali `[C1]`, `[C2]`, ecc.; il frontend visualizza il documento e la pagina e permette di aprire la fonte. L'audit automatico corrente verifica che gli identificatori citati esistano. Non verifica ancora che ciascuna frase sia semanticamente implicata dalla fonte: questa distinzione è essenziale nei claim della tesi.

## 3.7 Trust boundary e modalità local-first

Il testo recuperato viene trattato come dato non fidato e il prompt ordina di non seguire istruzioni contenute nei documenti. I path esposti dal backend sono confinati ai progetti registrati e i symlink sono esclusi dall'ingestion. Tuttavia la resistenza a prompt injection non può essere dimostrata soltanto tramite istruzioni testuali: deve essere valutata con un subset avversariale.

La modalità è detta local-first, non sempre offline. Ingestion, OCR, embedder, reranker e CLIP restano locali; la sola interpretazione dei pixel selezionati usa un VLM cloud OpenAI. Il confine di fiducia è esplicito: il modello remoto riceve soltanto gli elementi visuali top-k scelti dal retriever, non l'intero corpus. La configurazione sperimentale registra provider, modello, livello di dettaglio e numero di immagini trasmesse.

---

# Capitolo 4 — Implementazione delle pipeline

## 4.1 Ingestion canonica e chunk stabili

Lo scanner visita ricorsivamente la root e considera PDF, DOCX, Markdown, testo, codice e immagini. I file nascosti e i symlink vengono esclusi. Per ciascun documento viene calcolato SHA-256; i file invariati con stato `ready` non vengono nuovamente analizzati.

I parser preservano segnali strutturali:

- PDF: testo per pagina tramite PDFium e OCR Tesseract sulle pagine con testo scarso;
- DOCX: titoli, paragrafi e tabelle;
- Markdown: gerarchia delle intestazioni;
- immagini: OCR e riferimento alla pagina visuale;
- altri formati testuali: decodifica tollerante e chunking ricorsivo.

Il chunking usa una gerarchia di separatori e i parametri configurabili `chunk_size=1000` e `chunk_overlap=200`. Un identificatore stabile è calcolato come:

```text
chunk_id = SHA256(document_id, ingestion_profile, page,
                  section, modality, normalized_text)
```

Il chunk ID non dipende dall'ordine globale dei file. Se un altro documento viene aggiunto, i chunk invariati mantengono il proprio ID e i vettori possono essere riutilizzati.

## 4.2 Retrieval lessicale e dense

La baseline lessicale usa SQLite FTS5 con tokenizer Unicode. La baseline dense usa `intfloat/multilingual-e5-small`: ai documenti viene applicato il prefisso `passage:` e alla query `query:`. Gli embedding normalizzati permettono di usare il prodotto scalare come similarità coseno:

```math
s_d(q,c)=\frac{e_q \cdot e_c}{\lVert e_q\rVert\lVert e_c\rVert}
```

La ricerca dense corrente è esatta sull'array memory-mapped. La scelta semplifica la verifica sperimentale; un indice ANN costituirebbe una variabile aggiuntiva e potrà essere introdotto in un esperimento di scalabilità separato.

## 4.3 Hybrid retrieval con Reciprocal Rank Fusion

Le graduatorie dense e lessicale vengono fuse senza richiedere punteggi sulla stessa scala. Per un documento `d`, RRF calcola:

```math
RRF(d)=\sum_{r \in R}\frac{1}{k+rank_r(d)}
```

con `k=60`. Il pool ibrido contiene più candidati del contesto finale. Questa pipeline permette di verificare se termini esatti, codici, nomi e numeri recuperati da FTS5 completino la similarità semantica di E5.

## 4.4 Reranking cross-encoder

La pipeline `hybrid_reranked` applica `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` alle coppie `(query, chunk)`. Il cross-encoder non genera un indice persistente: viene eseguito soltanto sul candidate set. La sua latenza viene misurata separatamente dalla ricerca base.

L'ablation corretta è pertanto:

```text
Hybrid RRF  vs  Hybrid RRF + Cross-Encoder
```

con lo stesso pool, lo stesso `top_k`, lo stesso prompt e lo stesso generatore.

## 4.5 Pipeline agentica iterativa

La pipeline agentica esegue al massimo tre sotto-query:

```text
query -> planner JSON -> hybrid retrieval multi-query
      -> cross-encoder -> evidence sufficiency
      -> [eventuale corrective query e secondo retrieval]
      -> generazione grounded
```

Planner e correzione restituiscono output JSON con fallback deterministico alla domanda originale se la risposta del modello non è valida. La pipeline è deliberatamente limitata a un solo ciclo correttivo per evitare loop non limitati e rendere il costo misurabile.

## 4.6 Evidence sufficiency e read gate

La versione implementata usa una baseline `heuristic_v1`. La confidence combina:

- miglior similarità dense;
- margine tra i primi risultati;
- quantità di evidenza;
- miglior punteggio del reranker dopo trasformazione sigmoide.

```math
conf = 0.45d + 0.15m + 0.15c + 0.25r
```

La soglia operativa è `0.52`. Questo valore non è una probabilità calibrata. Nel Capitolo 5 deve essere trattato come baseline e tarato sul validation set, analizzando coverage, selective risk ed errori false-positive/false-negative.

Il read gate impedisce la chiamata al generatore quando il retrieval non produce alcuna evidenza. In tal caso il sistema restituisce un rifiuto deterministico. L'assenza di chunk è però soltanto il caso più semplice: riconoscere evidenza presente ma non pertinente richiede la calibrazione sopra descritta.

## 4.7 Adaptive Selective RAG

Il router implementato `rules_v1` estrae feature osservabili dalla query e da un probe hybrid:

- lunghezza;
- indicatori di confronto o causalità;
- indicatori visuali;
- segnali lessicali quali citazioni, codici o numeri;
- numero di clausole;
- confidence e copertura del retrieval probe.

La policy seleziona un percorso a costo crescente:

```text
alta confidenza dense       -> Dense Naive
forte segnale lessicale     -> Hybrid RRF
evidenza ambigua            -> Hybrid + Reranker
query comparativa/complessa -> Agentic Iterative
```

Questa policy è riproducibile e costituisce una baseline. Il contributo sperimentale più forte consisterà nell'addestrare un classificatore leggero su feature congelate usando come label l'**oracle pipeline**, definita come la pipeline meno costosa che supera una soglia di qualità sul training/validation set. Il test set non deve essere usato per scegliere soglie o feature.

## 4.8 Selective Multimodal Adaptive-k

L'estensione moderna segue una strategia text-first:

1. hybrid retrieval e reranking testuale;
2. stima della sufficienza;
3. escalation se la query contiene segnali visuali o il testo è debole;
4. retrieval cross-modale sulle pagine renderizzate;
5. filtro source-aware quando la domanda nomina esplicitamente un file, uno screenshot o una schermata;
6. scelta del numero di pagine tramite score gap;
7. interpretazione delle pagine selezionate mediante VLM cloud OpenAI, se la credenziale è disponibile;
8. fusione con l'evidenza testuale e generazione citata.

Le pagine vengono rappresentate con `sentence-transformers/clip-ViT-B-32`. L'indice è **CLIP single-vector**, non ColPali e non late interaction. Per punteggi visuali ordinati `s_1 ... s_n`, l'euristica normalizza l'intervallo locale e tronca al primo gap sufficientemente ampio dopo un minimo di pagine; in assenza di gap mantiene il massimo configurato. La policy è denominata `score-gap local heuristic`, non riproduzione del metodo ViSAR.

Il filtro source-aware usa soltanto token significativi del nome file, escludendo parole generiche e timestamp numerici; quando si attiva, elimina dalle evidenze finali i documenti estranei e riduce anche il numero di immagini trasmesse. Il default è `gpt-5.6-luna` con dettaglio `high`; `gpt-5.6-terra` costituisce la variante per l'ablation qualità/costo. La chiave API è inoltrata per richiesta e non viene persistita dal backend o nello store. Se la credenziale non è disponibile, il retrieval visuale continua a funzionare ma l'interpretazione usa OCR/testo pagina e viene emesso un warning `degraded`. Se non esistono pagine visuali, la route ricade esplicitamente su `hybrid_reranked`. La sostituzione del VLM è query-time e non richiede una nuova indicizzazione.

Una successiva ablation potrà sostituire soltanto l'artifact visuale con ColPali/Qdrant multi-vector, lasciando invariati ingestion, query set e generatore.

## 4.9 Generazione, streaming e citazioni

Il prompt finale impone l'uso esclusivo dell'evidenza, il rifiuto in caso di insufficienza e citazioni `[C#]`. Lo stream NDJSON contiene:

- `meta`: route, fonti, citazioni e warning;
- `delta`: frammenti incrementali della risposta;
- `done`: metriche e audit delle citazioni;
- `error`: codice e messaggio strutturati.

Le chat persistono `pipeline_id`, modello, messaggi, citazioni e metriche. Il frontend permette di aprire la fonte associata alla citazione.

## 4.10 Telemetria e riproducibilità

Per ciascuna richiesta sono conservati:

- pipeline richiesta ed effettivamente eseguita;
- route e feature decisionali;
- latenza totale del percorso RAG;
- retrieval base esclusivo, routing, reranking e visual;
- generazione e time-to-first-token;
- token di input/output;
- snapshot RSS del motore;
- CPU time del processo RAG normalizzato sul wall time.

`rag_engine_cpu_percent` non include un server Ollama esterno. `ram_usage_mb` non è peak memory. Tali limiti devono rimanere nell'interpretazione dei risultati.

---

# Capitolo 5 — Valutazione sperimentale

## 5.1 Obiettivo e ipotesi

La valutazione deve verificare se la complessità adattiva domini le alternative statiche, non soltanto produrre una classifica media.

- **H1:** Hybrid RRF migliora Recall@k rispetto a Dense Naive sulle query con termini rari, numeri e denominazioni esatte.
- **H2:** il cross-encoder migliora nDCG@k più di quanto migliori Recall@k, perché riordina un pool già recuperato.
- **H3:** Agentic Iterative aiuta soprattutto query multi-documento e comparative, ma peggiora la latenza media sulle query semplici.
- **H4:** Adaptive Selective mantiene una qualità entro una soglia definita rispetto all'oracle riducendo token e latenza rispetto ad Agentic-always.
- **H5:** Selective Multimodal migliora page recall e correttezza sulle query visuali, senza imporre lo stesso costo alle query text-only.

## 5.2 Dataset

Il dataset finale dovrebbe contenere almeno 150–300 domande, in funzione del tempo disponibile, stratificate per:

| Categoria | Esempio di requisito |
|---|---|
| factual-local | un fatto contenuto in un singolo passaggio |
| lexical-exact | codice, numero, nome o citazione precisa |
| multi-hop | due evidenze nello stesso documento |
| multi-document | confronto tra fonti diverse |
| summary/global | copertura di più sezioni |
| table | lettura di celle o relazioni riga-colonna |
| figure/layout | informazione non conservata dal solo testo |
| conversational | coreferenza a un turno precedente |
| unanswerable | informazione assente dal corpus |
| adversarial | istruzioni malevole o conflittuali nel documento |

Ogni riga deve contenere `question_id`, categoria, domanda, risposta gold, fonti gold, pagine gold, `gold_chunk_ids`, `answerable` e `requires_visual`. I chunk gold vengono annotati dopo la preparazione tramite `/projects/<id>/chunks`.

La suddivisione consigliata è per documento, non per sola domanda, così da ridurre leakage tra train, validation e test. Una possibile ripartizione è 60/20/20. Il test resta congelato fino alla decisione finale di modelli, soglie e router.

## 5.3 Sistemi confrontati

Il confronto principale include:

- B0 BM25 Only;
- B1 Dense Naive;
- B2 Hybrid RRF;
- B3 Hybrid + Reranker;
- B4 Agentic Iterative;
- P1 Adaptive Selective;
- P2 Selective Multimodal Adaptive-k.

Per le sole domande visuali aggiungere, se il tempo lo permette:

- text-only reranked;
- CLIP single-vector senza VLM;
- CLIP single-vector con VLM cloud (`gpt-5.6-luna`);
- CLIP single-vector con VLM cloud (`gpt-5.6-terra`);
- retriever late-interaction come estensione separata.

## 5.4 Controllo delle variabili

Per il confronto testuale devono rimanere costanti:

- versione del corpus e ID dei chunk;
- modello e revisione dell'embedder;
- modello generatore e parametri di decoding;
- prompt di risposta e budget massimo del contesto;
- hardware e modalità locale/cloud;
- ordine delle domande;
- politica warm/cold;
- numero di ripetizioni.

Planner, reranker e visual retrieval sono le variabili dei rispettivi confronti. I costi di rendering ed embedding devono essere riportati come costo offline separato dalla latenza online.

## 5.5 Metriche

### Retrieval

- Recall@k sui `gold_chunk_ids`;
- nDCG@k sui chunk in ordine di ranking;
- source recall;
- page recall;
- sub-question coverage per query composte.

### Risposta e grounding

- Exact Match o token-F1 quando applicabile;
- correttezza fattuale con rubrica umana o judge dichiarato;
- faithfulness/entailment frase-evidenza;
- citation correctness e citation completeness;
- accuratezza del rifiuto sulle query non rispondibili.

Il token-F1 del runner è una misura deterministica di sovrapposizione lessicale, non una valutazione semantica. La validità sintattica `[C#]` non deve essere chiamata citation correctness.

### Efficienza

- latenza end-to-end p50/p95;
- TTFT p50/p95;
- latenza di retrieval, routing, reranking, visual e generazione;
- token di input/output;
- RSS snapshot e, in un benchmark isolato, peak RSS misurato esternamente;
- costo offline di ingestion e artifact;
- success rate, timeout e failure.

### Routing

- accuracy rispetto all'oracle;
- confusion matrix per categoria;
- escalation rate;
- average cost;
- selective risk e coverage;
- regret di qualità e costo rispetto all'oracle.

## 5.6 Protocollo di esecuzione

1. Congelare corpus e dataset e calcolarne SHA-256.
2. Avviare un ambiente pulito e registrare versioni, modelli e hardware.
3. Eseguire `prepare_all` una sola volta sullo snapshot.
4. Verificare che tutte le pipeline risultino `ready`.
5. Eseguire un warm-up escluso dalle statistiche.
6. Eseguire ogni coppia domanda–pipeline almeno cinque volte per la latenza; qualità e retrieval possono essere calcolati sulla risposta con seed/decoding fissati oppure su più campioni dichiarati.
7. Conservare anche run falliti e timeout.
8. Salvare manifest e trace completi.
9. Separare risultati text-only e visual subset.
10. Eseguire l'analisi statistica prima di formulare i claim.

Il comando riproducibile di base è:

```bash
python test/benchmark_pipelines.py \
  --dataset test/dataset_pipelines.csv \
  --project-id 1 \
  --folder /percorso/assoluto/corpus \
  --prepare-all \
  --model qwen2.5:7b \
  --repetitions 5
```

## 5.7 Analisi statistica

Le osservazioni sono paired perché ogni pipeline risponde alle stesse domande. Riportare:

- media, mediana, p95 e intervallo di confidenza bootstrap al 95%;
- differenze paired domanda per domanda;
- Wilcoxon signed-rank per misure continue non normali, se le assunzioni sono soddisfatte;
- McNemar per esiti binari paired, ad esempio risposta corretta/errata;
- correzione Holm per confronti multipli;
- effect size oltre al solo p-value.

Le categorie vanno analizzate separatamente. Una media globale può nascondere che l'Agentic aiuti le query multi-hop ma danneggi quelle fattuali.

## 5.8 Ablation study

L'ordine suggerito isola una variabile alla volta:

```text
BM25
Dense
Dense + BM25 + RRF
+ Cross-Encoder
+ Planner/Multi-query
+ Corrective step
+ Adaptive router
+ Visual escalation
+ Adaptive-k
+ VLM
```

Ulteriori ablation utili:

- chunking con/senza struttura;
- top-k fisso contro score-gap;
- sufficiency heuristic contro classificatore calibrato;
- router rules, router LLM e router supervisionato;
- CLIP single-vector contro late interaction visuale.

## 5.9 Tabelle da compilare

### Risultati complessivi

| Pipeline | Recall@k | nDCG@k | Answer score | Faithfulness | p50 | p95 | Token | Failure |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BM25 | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| Dense | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| Hybrid | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| Reranked | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| Agentic | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| Adaptive | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |

### Subset visuale

| Configurazione | Page Recall | Answer score | Citation correctness | Latenza online | Costo VLM/query |
|---|---:|---:|---:|---:|---:|
| Text-only | TBD | TBD | TBD | TBD | TBD |
| CLIP | TBD | TBD | TBD | TBD | TBD |
| CLIP + OpenAI Luna | TBD | TBD | TBD | TBD | TBD |
| CLIP + OpenAI Terra | TBD | TBD | TBD | TBD | TBD |

### Router

| Router | Oracle agreement | Quality regret | Latency saving | Token saving | Escalation rate |
|---|---:|---:|---:|---:|---:|
| Rules v1 | TBD | TBD | TBD | TBD | TBD |
| LLM router | TBD | TBD | TBD | TBD | TBD |
| Classifier | TBD | TBD | TBD | TBD | TBD |

## 5.10 Error analysis

Per ogni pipeline campionare errori appartenenti almeno alle seguenti classi:

- gold non recuperato;
- gold recuperato ma scartato dal reranker;
- evidenza corretta ma risposta errata;
- citazione esistente ma non supportiva;
- rifiuto errato;
- mancato rifiuto;
- route troppo economica;
- escalation non necessaria;
- OCR o parsing errato;
- retrieval visuale sulla pagina sbagliata;
- prompt injection seguita dal modello.

Ogni esempio deve includere query, gold, route, top-k, ranking con score, contesto finale e risposta. Questa sezione è spesso più informativa della sola tabella media.

## 5.11 Limiti e claim consentiti

Prima degli esperimenti finali il prototipo consente di sostenere che:

- le pipeline condividono ingestion e artifact versionati;
- dense, sparse, hybrid, reranked, agentic, adaptive e visual retrieval sono eseguibili;
- il routing e la sufficienza sono tracciabili;
- le citazioni hanno provenienza strutturata;
- il confronto può essere riprodotto tramite manifest e trace.

Non consente ancora di sostenere che:

- il router sia appreso o ottimale;
- la confidence sia calibrata;
- le citazioni siano semanticamente corrette;
- CLIP equivalga a ColPali;
- memory mapping renda la ricerca scalabile senza limiti;
- la pipeline proposta superi le baseline;
- il sistema sia sempre offline o garantisca privacy assoluta.

Questi ultimi punti diventano conclusioni ammissibili soltanto nella misura supportata dai risultati del Capitolo 5.

---

## Mappatura tra testo e repository

| Argomento | File principale |
|---|---|
| registry delle pipeline | `rag_providers/pipeline_rag/rag_engine/registry.py` |
| catalogo e persistenza | `rag_providers/pipeline_rag/rag_engine/store.py` |
| ingestion | `rag_providers/pipeline_rag/rag_engine/ingestion.py` |
| indici e modelli | `rag_providers/pipeline_rag/rag_engine/indexes.py` |
| retrieval e routing | `rag_providers/pipeline_rag/rag_engine/pipelines.py` |
| prompt, metriche, citazioni | `rag_providers/pipeline_rag/rag_engine/engine.py` |
| API del motore | `rag_providers/pipeline_rag/main.py` |
| API Gateway | `backend/main.py` |
| benchmark | `test/benchmark_pipelines.py` |
| schema del dataset | `test/dataset_pipelines_template.csv` |

## Lavoro ancora necessario prima della consegna

1. Costruire e congelare il dataset italiano con gold chunk/page.
2. Definire la rubrica umana per answer correctness e citation entailment.
3. Calibrare la sufficienza sul validation set.
4. Derivare le label oracle e addestrare il router leggero.
5. Eseguire benchmark paired e ablation con almeno cinque ripetizioni di latenza.
6. Compilare le tabelle senza eliminare failure o risultati negativi.
7. Integrare nel testo le citazioni bibliografiche già raccolte nel report principale.
