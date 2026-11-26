# 

[**Introduzione	2**](#introduzione)

[**Capitolo 1\. Stato dell'Arte e Tecnologie Abilitanti	5**](#capitolo-1.-stato-dell'arte-e-tecnologie-abilitanti)

[1.1 L'evoluzione dei modelli: Dai Transformer ai GPT	5](#1.1-l'evoluzione-dei-modelli:-dai-transformer-ai-gpt)

[1.2 Open Source vs Closed Source	6](#1.2-open-source-vs-closed-source)

[1.3 Retrieval-Augmented Generation (RAG): Principi teorici	7](#1.3-retrieval-augmented-generation-\(rag\):-principi-teorici)

[1.4 I limiti del RAG "Naive": Perdita di contesto e cecità alla struttura	8](#1.4-i-limiti-del-rag-"naive":-perdita-di-contesto-e-cecità-alla-struttura)

[**Capitolo 2: Tecnologie Abilitanti: Document Understanding e Agentic AI	9**](#capitolo-2:-tecnologie-abilitanti:-document-understanding-e-agentic-ai)

[2.1 Oltre il testo piatto: Document Understanding e Layout Analysis	10](#2.1-oltre-il-testo-piatto:-document-understanding-e-layout-analysis)

[2.1.1 I limiti dell'OCR Tradizionale (Tesseract)	10](#2.1.1-i-limiti-dell'ocr-tradizionale-\(tesseract\))

[2.1.2 La svolta del Document Understanding (Docling)	11](#2.1.2-la-svolta-del-document-understanding-\(docling\))

[2.2 Multimodalità e Vision Language Models	11](#2.2-multimodalità-e-vision-language-models)

[2.3 Dai vettori ai concetti: Embeddings e ricerca semantica	12](#2.3-dai-vettori-ai-concetti:-embeddings-e-ricerca-semantica)

[2.3.1 Il modello BAAI/bge	13](#2.3.1-il-modello-baai/bge)

[2.4 Agentic AI: Evoluzione da Chain statiche a Router Semantici	13](#2.4-agentic-ai:-evoluzione-da-chain-statiche-a-router-semantici)

[2.4.1 I limiti delle Chain Statiche	13](#2.4.1-i-limiti-delle-chain-statiche)

[2.4.2 Il Router Semantico Dinamico	14](#2.4.2-il-router-semantico-dinamico)

[**Capitolo 3: Architettura del sistema	15**](#capitolo-3:-architettura-del-sistema)

[3.1 Architettura a Microservizi	15](#3.1-architettura-a-microservizi)

[3.2 Il Pattern "Decoupled Storage"	16](#3.2-il-pattern-"decoupled-storage")

[3.2.1 “embeddings.npy”: Efficienza nel caricamento (Memory Mapping)	17](#3.2.1-“embeddings.npy”:-efficienza-nel-caricamento-\(memory-mapping\))

[3.2.2 “chunks.json”: Modularità dei Metadati	17](#3.2.2-“chunks.json”:-modularità-dei-metadati)

[3.2.3 Analisi comparativa: Monolithic vs Decoupled	18](#3.2.3-analisi-comparativa:-monolithic-vs-decoupled)

[3.3 Persistenza Incrementale e Manifest	18](#3.3-persistenza-incrementale-e-manifest)

[3.4 Agentic Router: Il Flusso Logico	19](#3.4-agentic-router:-il-flusso-logico)

[3.4.1 Diagramma di Flusso Decisionale	20](#3.4.1-diagramma-di-flusso-decisionale)

[**Capitolo 4: Implementazione tecnica	20**](#capitolo-4:-implementazione-tecnica)

[4.1 Ingestion Pipeline Ibrida: Orchestrazione di Docling e modelli visivi	21](#4.1-ingestion-pipeline-ibrida:-orchestrazione-di-docling-e-modelli-visivi)

[4.1.1 Configurazione della Pipeline Docling per PDF Complessi	22](#4.1.1-configurazione-della-pipeline-docling-per-pdf-complessi)

[4.1.2 Il Modulo di Visione Ibrido: BLIP \+ Tesseract	22](#4.1.2-il-modulo-di-visione-ibrido:-blip-+-tesseract)

[4.2 Strategie di Chunking e Token Optimization	23](#4.2-strategie-di-chunking-e-token-optimization)

[4.2.1 Chunking Semantico Ricorsivo	24](#4.2.1-chunking-semantico-ricorsivo)

[4.2.2 Ottimizzazione Dinamica della Finestra di Contesto (Top-K)	25](#4.2.2-ottimizzazione-dinamica-della-finestra-di-contesto-\(top-k\))

[4.3 Gestione del contesto: Memoria conversazionale	26](#4.3-gestione-del-contesto:-memoria-conversazionale)

[4.3.1 Struttura Dati dello Storico (History)	26](#4.3.1-struttura-dati-dello-storico-\(history\))

[4.3.2 Risoluzione delle Coreferenze nel System Prompt	27](#4.3.2-risoluzione-delle-coreferenze-nel-system-prompt)

[4.4 Integrazione dei RAG provider locali	28](#4.4-integrazione-dei-rag-provider-locali)

[**Conclusioni	30**](#conclusioni)

[**Riferimenti Bibliografici	30**](#riferimenti-bibliografici)

# **Introduzione** {#introduzione}

L'ultimo decennio è stato caratterizzato da una crescita esponenziale nella produzione di dati digitali, un fenomeno che ha trasformato radicalmente il modo in cui le informazioni vengono archiviate, elaborate e recuperate. In questo scenario, l'avvento dell'Intelligenza Artificiale Generativa, in particolare, dei Large Language Model (LLM), ha segnato un punto di svolta tecnologico paragonabile alla nascita del World Wide Web. Questi modelli, addestrati su vastissime porzioni di conoscenza pubblica, hanno dimostrato capacità sorprendenti nella comprensione e generazione del linguaggio naturale, promettendo di rivoluzionare l'interazione uomo-macchina.

Tuttavia, l'integrazione di questi potenti strumenti in contesti professionali e industriali ha fatto emergere limiti strutturali significativi. In primo luogo, la conoscenza di un LLM è intrinsecamente statica, limitata alla data del suo ultimo addestramento (knowledge cutoff), rendendolo inadeguato a rispondere a quesiti su eventi recenti o dati in rapida evoluzione. In secondo luogo questi modelli soffrono del fenomeno delle "allucinazioni": in assenza di informazioni certe, tendono a generare risposte plausibili ma fattualmente errate, minando la fiducia necessaria per l'utilizzo in ambiti decisionali critici. Infine, l'uso di modelli proprietari in cloud solleva gravi preoccupazioni riguardo alla privacy dei dati e alla sovranità delle informazioni, specialmente quando si tratta di processare documenti sensibili o coperti da segreto industriale.

Per mitigare tali problematiche è emerso il paradigma della Retrieval-Augmented Generation (RAG), una tecnica che arricchisce il prompt inviato al modello con informazioni recuperate dinamicamente da una base di conoscenza esterna e verificata. Sebbene il RAG rappresenti un netto passo avanti, le implementazioni tradizionali ("Naive RAG") si dimostrano spesso insufficienti di fronte alla complessità dei documenti reali. La maggior parte del patrimonio informativo aziendale, infatti, non risiede in semplice testo piano, ma è incapsulata in formati complessi come i PDF, ricchi di strutture come tabelle, grafici e immagini che i sistemi di recupero convenzionali ignorano o interpretano erroneamente. Inoltre, un sistema RAG classico opera in modo rigido e deterministico, esegue sempre la stessa sequenza di ricerca indipendentemente dalla natura della domanda, sprecando risorse computazionali per quesiti semplici o fallendo nel rispondere a richieste che necessitano di ragionamento complesso o analisi visiva.

L'obiettivo di questa tesi è superare tali limitazioni attraverso la progettazione e lo sviluppo di un'architettura Agentica e Multimodale, capace di operare interamente in locale su hardware consumer. Il sistema proposto non si limita a funzionare come un motore di ricerca semantico passivo, ma agisce come un Agente autonomo in grado di analizzare l'intento dell'utente e decidere dinamicamente la strategia di risoluzione più adeguata ("Routing Semantico").

L'architettura è stata progettata per affrontare tre sfide principali:

1. Profonda comprensione documentale: Superare i limiti dell'OCR tradizionale integrando modelli di visione artificiale (Vision Language Models) e parser strutturali avanzati, permettendo al sistema di "vedere" e interpretare correttamente tabelle e immagini all'interno dei documenti.  
     
2. Efficienza in ambienti a risorse limitate: Implementare pattern di archiviazione disaccoppiata (Decoupled Storage) che separano la gestione dei vettori semantici dai metadati, ottimizzando l'uso della memoria RAM e garantendo la persistenza incrementale della conoscenza senza la necessità di costosi ricalcoli.  
     
3. Privacy e sovranità dei dati: Garantire che l'intero ciclo di vita del dato, dall'ingestione alla generazione della risposta,  avvenga all'interno dell'infrastruttura locale, eliminando la dipendenza da API esterne e riducendo, di conseguenza, i costi operativi.

Il lavoro svolto dimostra come l'adozione di un approccio ibrido, che combina la ricerca testuale con l'analisi visiva e il ragionamento agentico, permetta di ottenere un sistema robusto e flessibile, capace di adattare il proprio consumo di risorse alla complessità del compito richiesto.

La tesi è organizzata come segue:

Il Capitolo 1 analizza lo stato dell'arte, ripercorrendo l'evoluzione dei Large Language Model dai primi Transformer alle moderne architetture generative, discutendo la dicotomia tra modelli Open Source e Closed Source e introducendo i fondamenti teorici del paradigma RAG.

Il Capitolo 2 approfondisce le tecnologie abilitanti necessarie per superare i limiti dei sistemi attuali, con particolare focus sulle tecniche di Document Understanding, sull'uso di modelli multimodali per l'analisi delle immagini e sull'evoluzione verso l'Agentic AI.

Il Capitolo 3 descrive l'architettura del sistema proposto, dettagliando le scelte progettuali relative alla modularità dei microservizi, al pattern di storage disaccoppiato e alla logica decisionale del Router Agentico.

Il Capitolo 4 illustra l'implementazione tecnica della pipeline di ingestione ibrida e delle strategie di ottimizzazione dei token, evidenziando le soluzioni adottate per la gestione della memoria conversazionale e la preservazione della struttura dei documenti.

Il Capitolo 5 presenta la fase di sperimentazione e benchmarking, confrontando le prestazioni del sistema su diverse configurazioni hardware (architetture a memoria unificata e discrete) e analizzando i trade-off tra latenza, consumo di risorse e accuratezza delle risposte.

Infine, le Conclusioni riassumono i risultati ottenuti e delineano possibili sviluppi futuri per l'estensione delle capacità del sistema.

# **Capitolo 1\. Stato dell'Arte e Tecnologie Abilitanti** {#capitolo-1.-stato-dell'arte-e-tecnologie-abilitanti}

L'intelligenza artificiale ha subito una trasformazione radicale nell'ultimo decennio, passando da sistemi basati su regole e reti neurali specifiche per task limitati, a modelli fondazionali generalisti capaci di comprendere e generare linguaggio naturale con una flessibilità senza precedenti. Questo capitolo analizza l'evoluzione tecnologica che ha portato all'attuale panorama dei Large Language Model (LLM), discute le implicazioni della dicotomia tra modelli proprietari e open-source in ambito aziendale, e introduce i principi teorici della Retrieval-Augmented Generation (RAG), evidenziandone i limiti nelle implementazioni convenzionali.

## **1.1 L'evoluzione dei modelli: Dai Transformer ai GPT** {#1.1-l'evoluzione-dei-modelli:-dai-transformer-ai-gpt}

La pietra miliare che ha segnato l'inizio dell'era moderna del Natural Language Processing (NLP) è la pubblicazione, nel 2017, del paper *"Attention is All You Need"* da parte dei ricercatori di Google \[Vas17\]. Prima di questo lavoro, l'elaborazione del linguaggio era dominata da architetture sequenziali come le *Recurrent Neural Networks* (RNN) e le *Long Short-Term Memory* (LSTM), che processavano le parole una dopo l'altra. Questo approccio presentava un collo di bottiglia intrinseco: la difficoltà nel mantenere la memoria delle relazioni a lungo termine all'interno di un testo e l'impossibilità di parallelizzare efficacemente il calcolo durante l'addestramento.

L'architettura Transformer introdotta da Vaswani et al. ha superato questi limiti introducendo il meccanismo di *Self-Attention*, che permette al modello di "pesare" la rilevanza di ogni parola rispetto a tutte le altre in una frase simultaneamente, indipendentemente dalla loro distanza posizionale. Questa parallelizzazione ha reso possibile l'addestramento su dataset di dimensioni prima inimmaginabili.

Da questa innovazione sono nate due famiglie principali di modelli:

1. **Encoder-only (es. BERT):** Specializzati nella comprensione e classificazione del testo.  
2. **Decoder-only (es. GPT \- Generative Pre-trained Transformer):** Progettati per la generazione sequenziale di testo.

La serie GPT, sviluppata da OpenAI, ha dimostrato che aumentando la scala dei parametri e la quantità di dati (scaling laws), emergono capacità di ragionamento e generalizzazione *zero-shot*, ovvero la capacità di svolgere compiti per i quali il modello non è stato esplicitamente addestrato. Tuttavia, nonostante le capacità linguistiche, questi modelli rimangono vincolati alla conoscenza statica acquisita durante il pre-addestramento, soffrendo di obsolescenza dei dati e tendenza alle allucinazioni.

## **1.2 Open Source vs Closed Source** {#1.2-open-source-vs-closed-source}

Fino al 2022, lo stato dell'arte era dominato da modelli *Closed Source* accessibili solo via API (es. GPT-3.5, GPT-4, Claude), gestiti da grandi aziende tecnologiche. Sebbene offrano prestazioni eccellenti, l'uso di questi modelli in contesti *Enterprise* solleva criticità significative:

* **Privacy e Sovranità dei Dati:** L'invio di documenti sensibili o coperti da segreto industriale a server terzi rappresenta un rischio inaccettabile per settori regolamentati (finanziario, sanitario, legale).  
* **Costi Operativi:** Il modello di pricing basato sul consumo di token (pay-per-use) rende difficile la previsione dei costi su larga scala.  
* **Latenza e Dipendenza:** La necessità di una connessione internet costante e la dipendenza da infrastrutture esterne introducono latenze di rete e rischi di disservizio.

In risposta a queste limitazioni, si è assistito a una rapida ascesa di modelli *Open Weights* (spesso definiti impropriamente open-source) come la famiglia **Llama** di Meta \[Tou23\] e **Qwen** di Alibaba. Questi modelli, pur avendo un numero di parametri inferiore rispetto alle controparti closed (tipicamente 7B, 14B o 70B parametri contro le centinaia di miliardi dei modelli proprietari), hanno raggiunto prestazioni comparabili in molti task di ragionamento e codifica.

L'aspetto cruciale per questa tesi è che tali modelli possono essere eseguiti interamente in locale (*on-premise*) su hardware consumer di fascia alta (es. GPU NVIDIA RTX o Apple Silicon), grazie a tecniche di quantizzazione che riducono la precisione dei pesi (da 16-bit a 4-bit o 8-bit) con una perdita di performance trascurabile. Questo abilita la creazione di agenti intelligenti che operano in ambienti isolati (*air-gapped*), garantendo la totale riservatezza dei dati processati.

## **1.3 Retrieval-Augmented Generation (RAG): Principi teorici** {#1.3-retrieval-augmented-generation-(rag):-principi-teorici}

Per colmare il divario tra le capacità linguistiche degli LLM e la necessità di accedere a conoscenze specifiche e aggiornate, Lewis et al. hanno introdotto nel 2020 il paradigma della Retrieval-Augmented Generation (RAG) \[Lew20\].  
Il principio fondamentale del RAG è separare la "memoria parametrica" (ciò che il modello sa perché lo ha imparato durante l'addestramento) dalla "memoria non parametrica" (una base di conoscenza esterna, come un indice vettoriale di documenti aziendali).

Il funzionamento teorico di un sistema RAG si articola in due fasi:

1. Retrieval (Recupero): Data una query dell'utente q, il sistema utilizza un Retriever per cercare in un database vasto un insieme di documenti o frammenti di testo Z che siano semanticamente rilevanti per q. Questa ricerca avviene tipicamente tramite Dense Vector Search, dove query e documenti vengono convertiti in vettori numerici (embeddings) in uno spazio latente ad alta dimensionalità; la rilevanza è calcolata tramite metriche di similarità (es. similarità coseno).  
2. Generation (Generazione): I documenti recuperati Z vengono concatenati alla query originale q per formare un prompt arricchito. Un Generator (l'LLM) prende in input questo contesto e genera una risposta  y condizionata dalle informazioni fattuali presenti in Z.  
   

Matematicamente, la probabilità di generare la risposta corretta viene massimizzata sfruttando le informazioni latenti nei documenti recuperati:

P(y|x)   ≈ z TopK(x)P(y|x, z)P(z|x)

Questo approccio trasforma l'LLM da un "motore di memorizzazione" a un "motore di ragionamento", riducendo drasticamente le allucinazioni poiché il modello è vincolato a rispondere basandosi sul contesto fornito.

## **1.4 I limiti del RAG "Naive": Perdita di contesto e cecità alla struttura** {#1.4-i-limiti-del-rag-"naive":-perdita-di-contesto-e-cecità-alla-struttura}

Nonostante i vantaggi teorici, l'implementazione base del RAG, spesso definita "Naive RAG", presenta limitazioni severe quando applicata a documenti complessi del mondo reale. Il flusso standard prevede la segmentazione (*chunking*) dei documenti in blocchi di testo di lunghezza fissa (es. 500 token) con una sovrapposizione parziale (*overlap*), seguita dalla loro indicizzazione.

Le criticità principali di questo approccio sono:

* **Perdita di Contesto Semantico:** Il chunking meccanico spezza arbitrariamente il discorso. Un'informazione cruciale potrebbe essere divisa tra due chunk, o separata dalla sua premessa logica, rendendo difficile per il modello ricostruire il significato originale.  
* **Cecità alla Struttura (Structure Blindness):** I documenti aziendali (PDF, report, manuali) non sono testo piatto, ma contengono strutture gerarchiche (titoli, sottotitoli) e spaziali (tabelle, colonne multiple). Un parser di testo semplice "appiattisce" queste strutture, leggendo, ad esempio, una tabella riga per riga come se fosse una frase continua. Questo distrugge le relazioni tra celle e intestazioni, rendendo impossibile per l'LLM rispondere correttamente a domande che richiedono la lettura verticale o incrociata di dati tabellari \[IBM24\].  
* **Retrieval Semantico Limitato:** La ricerca vettoriale basata sulla similarità ("Cosine Similarity") eccelle nel trovare parole chiave o concetti affini, ma fatica nel recuperare informazioni basate su query complesse che richiedono un ragionamento multi-hop o la comprensione di grafici e immagini, elementi che vengono tipicamente scartati o mal interpretati dai sistemi di ingestione tradizionali.

Questi limiti rendono necessario evolvere dal RAG "Naive" verso architetture **Agentiche e Multimodali**, capaci di interpretare la struttura visiva del documento e di adattare dinamicamente la strategia di ricerca, come verrà discusso nei capitoli successivi.

# **Capitolo 2: Tecnologie Abilitanti: Document Understanding e Agentic AI** {#capitolo-2:-tecnologie-abilitanti:-document-understanding-e-agentic-ai}

La realizzazione di un sistema di *Retrieval-Augmented Generation* (RAG) capace di operare efficacemente su dati aziendali complessi richiede il superamento delle tecnologie di elaborazione del testo tradizionali. Un semplice indice di ricerca testuale non è sufficiente per comprendere la semantica profonda di documenti che integrano layout sofisticati, dati tabellari e contenuti visivi. Questo capitolo esplora le tecnologie abilitanti che permettono di trasformare dati non strutturati in conoscenza azionabile, analizzando il passaggio dall'OCR classico al *Document Understanding* semantico, l'integrazione della multimodalità tramite *Vision Language Models* e l'evoluzione delle architetture di controllo da catene statiche a router agentici dinamici.

## **2.1 Oltre il testo piatto: Document Understanding e Layout Analysis** {#2.1-oltre-il-testo-piatto:-document-understanding-e-layout-analysis}

La prima e più critica sfida in un sistema RAG è la fase di *Ingestion*, ovvero il processo di estrazione delle informazioni dai documenti sorgente. Nel contesto aziendale, il formato predominante è il Portable Document Format (PDF), un formato nato per garantire la fedeltà visiva di stampa piuttosto che l'integrità logica dei dati. Un file PDF, nella sua essenza, è un insieme di istruzioni di posizionamento vettoriale (coordinate X, Y) di caratteri e oggetti grafici su una pagina, privo di informazioni intrinseche sulla struttura semantica come paragrafi, colonne o celle di una tabella.

### **2.1.1 I limiti dell'OCR Tradizionale (Tesseract)** {#2.1.1-i-limiti-dell'ocr-tradizionale-(tesseract)}

L'approccio storico all'estrazione di testo da documenti scansionati o "appiattiti" è l'uso dell'*Optical Character Recognition* (OCR). Motori open-source storici come **Tesseract** (originariamente sviluppato da HP e poi mantenuto da Google) operano riconoscendo pattern di pixel che corrispondono a glifi alfanumerici. Sebbene Tesseract, specialmente nelle versioni recenti basate su reti LSTM (*Long Short-Term Memory*), offra un'ottima accuratezza nel riconoscimento dei singoli caratteri, soffre di una grave limitazione architetturale: la "cecità al layout".

Tesseract tende a elaborare la pagina come un flusso continuo di testo, leggendo da sinistra a destra e dall'alto verso il basso. Di fronte a un documento impaginato su due colonne, un motore OCR semplice potrebbe leggere la prima riga della colonna sinistra e concatenarla immediatamente alla prima riga della colonna destra, distruggendo la coerenza sintattica della frase. Ancora più critico è il trattamento delle tabelle: l'OCR tradizionale estrae il contenuto delle celle come sequenze di testo disgiunte, perdendo completamente le relazioni riga-colonna che conferiscono significato al dato. In un sistema RAG, questo si traduce in *chunk* di testo incomprensibili, che portano l'LLM a generare risposte errate o allucinate.

### **2.1.2 La svolta del Document Understanding (Docling)** {#2.1.2-la-svolta-del-document-understanding-(docling)}

Per risolvere queste problematiche è emersa la disciplina del *Document Understanding* e della *Layout Analysis*. A differenza dell'OCR puro, questi sistemi non si limitano a leggere i caratteri, ma utilizzano modelli di visione artificiale per segmentare la pagina in regioni semantiche (titoli, paragrafi, figure, tabelle, piè di pagina) prima di estrarne il contenuto.

Nel progetto oggetto di questa tesi, è stata adottata la tecnologia **Docling**, sviluppata da IBM Research \[IBM24\]. Docling rappresenta lo stato dell'arte nella conversione documentale programmabile. A differenza di approcci basati solo su regole euristiche, Docling impiega modelli di *Object Detection* addestrati su vasti dataset di documenti scientifici e tecnici per identificare con precisione i confini delle strutture complesse.

Il vantaggio cruciale di Docling risiede nella sua capacità di ricostruire la gerarchia logica del documento. Quando elabora una tabella, non ne estrae solo il testo, ma ne preserva la struttura serializzandola in formati leggibili dalla macchina (come Markdown o HTML). Questo permette al sistema RAG di "capire" che un determinato valore numerico appartiene alla colonna "Fatturato 2023" e alla riga "Reparto IT", mantenendo intatto il contesto semantico durante la fase di indicizzazione. Inoltre, la capacità di distinguere i titoli dai paragrafi consente strategie di *chunking* più intelligenti, che rispettano i confini naturali del discorso invece di tagliare le frasi a metà.

## **2.2 Multimodalità e Vision Language Models** {#2.2-multimodalità-e-vision-language-models}

I documenti reali sono intrinsecamente multimodali: veicolano informazioni non solo attraverso il testo, ma anche tramite immagini, grafici, infografiche e diagrammi. Un sistema RAG puramente testuale è cieco a questa vasta porzione di conoscenza. Se un manuale tecnico contiene la foto di un componente con un'etichetta di avvertimento, o se un report finanziario presenta il trend di crescita solo tramite un istogramma, un LLM testuale non avrà accesso a tali informazioni. Per colmare questo divario, è necessario integrare nel sistema dei **Vision Language Models (VLM)**. I VLM sono reti neurali progettate per colmare il divario semantico tra la modalità visiva (pixel) e quella testuale (token).

Per l'architettura proposta, la scelta è ricaduta su **BLIP** (*Bootstrapping Language-Image Pre-training*) \[Li22\]. BLIP è un modello che ha introdotto un nuovo paradigma nell'apprendimento unificato visione-linguaggio, superando le prestazioni dei modelli precedenti grazie a una strategia di addestramento che utilizza dati sintetici filtrati per migliorare la qualità delle didascalie.

Il funzionamento di BLIP in una pipeline RAG si articola nel compito di *Image Captioning*: il modello riceve in input l'immagine estratta dal documento PDF e genera una descrizione testuale densa e semanticamente ricca del suo contenuto. Architetturalmente, BLIP utilizza un *Image Encoder* (tipicamente un Vision Transformer \- ViT) per trasformare l'immagine in una rappresentazione vettoriale astratta, e un *Text Decoder* che traduce tali vettori in linguaggio naturale.

L'integrazione di BLIP permette di trasformare il contenuto visivo in testo indicizzabile. Ad esempio, di fronte all'immagine di un grafico a torta, BLIP può generare una descrizione come: *"Grafico a torta che mostra la distribuzione delle vendite, con il settore tecnologico che occupa il 45% del totale"*. Questa stringa di testo viene poi trattata come un normale paragrafo, divisa in chunk e vettorializzata. In questo modo, quando l'utente pone una domanda relativa al grafico, il sistema può recuperare la descrizione generata da BLIP e fornirla all'LLM per la risposta finale, realizzando una forma efficace di RAG Multimodale.

## **2.3 Dai vettori ai concetti: Embeddings e ricerca semantica** {#2.3-dai-vettori-ai-concetti:-embeddings-e-ricerca-semantica}

Una volta estratto e strutturato il contenuto (testuale e visivo convertito), il sistema deve essere in grado di ricercarlo in base al significato e non alla semplice corrispondenza di parole chiave. Qui entrano in gioco i modelli di **Embedding**.

Un *embedding* è una rappresentazione matematica di un concetto sotto forma di un vettore numerico (una lista di numeri in virgola mobile) in uno spazio multidimensionale. L'idea alla base è che frasi con significati simili debbano trovarsi vicine in questo spazio geometrico, mentre concetti dissimili debbano trovarsi distanti.

### **2.3.1 Il modello BAAI/bge** {#2.3.1-il-modello-baai/bge}

La scelta del modello di embedding è determinante per la qualità del recupero (*Retrieval*). Nel progetto è stato selezionato il modello **BAAI/bge-small-en-v1.5** (sviluppato dalla Beijing Academy of Artificial Intelligence). La scelta di questo specifico modello è motivata dalle sue prestazioni eccellenti nel benchmark MTEB (*Massive Text Embedding Benchmark*), dove ha dimostrato di superare modelli ben più grandi e computazionalmente onerosi.

Il modello BGE è addestrato con tecniche di *contrastive learning*, che insegnano alla rete a minimizzare la distanza tra una query e il documento pertinente, massimizzando al contempo la distanza dai documenti non pertinenti. Quando l'utente formula una domanda come *"Quali sono i rischi legati all'inflazione?"*, il modello la converte in un vettore. Il sistema calcola poi la similarità (solitamente la *Cosine Similarity*) tra questo vettore e i miliardi di vettori pre-calcolati dei documenti aziendali. Questo approccio, definito "Ricerca Semantica", permette di trovare passaggi rilevanti anche se non contengono la parola esatta "inflazione", ma termini correlati come "aumento dei prezzi" o "svalutazione monetaria", superando i limiti della ricerca a parole chiave (*keyword search*).

## **2.4 Agentic AI: Evoluzione da Chain statiche a Router Semantici** {#2.4-agentic-ai:-evoluzione-da-chain-statiche-a-router-semantici}

L'innovazione finale che distingue il sistema proposto dai RAG tradizionali è l'adozione di un approccio **Agentico**. Nelle prime implementazioni di applicazioni basate su LLM (spesso realizzate con framework come LangChain), si utilizzava il concetto di **Chain** (Catena): una sequenza rigida e predeterminata di azioni. Un esempio tipico di Chain è: *Ricevi Input \-\> Cerca nel Database \-\> Passa all'LLM \-\> Rispondi*.

### **2.4.1 I limiti delle Chain Statiche** {#2.4.1-i-limiti-delle-chain-statiche}

Questo approccio deterministico è fragile. Se l'utente pone una domanda che non richiede la consultazione dei documenti (es. "Ciao, come stai?"), la Chain eseguirà comunque una ricerca inutile nel database, sprecando tempo e risorse. Se l'utente chiede di analizzare un'immagine, una Chain puramente testuale fallirà. La Chain non ha capacità decisionale; è un binario fisso.

### **2.4.2 Il Router Semantico Dinamico** {#2.4.2-il-router-semantico-dinamico}

L'**Agentic AI** introduce il concetto di autonomia decisionale. Nel sistema proposto, il cuore dell'architettura non è più una sequenza fissa, ma un **Router Semantico** basato su LLM. Il Router agisce come un "cervello" preliminare che analizza l'intento dell'utente prima di agire. Ricevuta una domanda, l'Agente valuta il contesto e decide dinamicamente quale *pipeline* attivare:

* **Web Search:** Se la domanda riguarda eventi recenti non presenti nel database locale.  
* **Visual Search:** Se la richiesta implica la descrizione o l'analisi di un'immagine.  
* **Text Search:** Per interrogazioni standard sui documenti.  
* **Reasoning Search:** Per compiti complessi che richiedono un'analisi approfondita e multi-step.

Inoltre, l'Agente non decide solo *cosa* fare, ma *come* farlo. Un aspetto innovativo implementato in questa tesi è la determinazione dinamica dei parametri di ricerca, come il **Top-K** (il numero di frammenti di documento da recuperare). Per una domanda fattuale semplice ("Chi è il CEO?"), l'Agente può decidere di recuperare solo 3 chunk (k=3) per massimizzare la velocità. Per una richiesta di riassunto globale ("Sintetizza l'andamento annuale"), l'Agente può autonomamente espandere la finestra di contesto a 20 chunk (k=20), accettando una latenza maggiore in cambio di una risposta più esaustiva. Questa transizione da esecuzione statica a decisione dinamica rappresenta il vero salto di qualità verso sistemi di Intelligenza Artificiale adattivi ed efficienti.

# **Capitolo 3: Architettura del sistema** {#capitolo-3:-architettura-del-sistema}

> **Nota di revisione:** il testo dei Capitoli 3 e 4 sottostante descrive il prototipo legacy basato su `agent_rag`, BLIP e manifest a timestamp e non è più allineato al sistema corrente. Non va usato nella versione finale. La sostituzione proposta, coerente con il codice `pipeline_rag` e comprensiva del nuovo Capitolo 5 sperimentale, è in [`CAPITOLI_3_4_5_PROPOSTA.md`](CAPITOLI_3_4_5_PROPOSTA.md).

La progettazione di un sistema di *Retrieval-Augmented Generation* (RAG) destinato all'esecuzione locale su hardware consumer impone vincoli architetturali severi che differiscono sostanzialmente dalle soluzioni cloud-native. Mentre in un ambiente server la scalabilità orizzontale e la disponibilità di RAM sono spesso date per scontate, in un contesto *edge* o desktop le risorse sono finite e condivise con altre applicazioni.

Questo capitolo descrive l'architettura a microservizi adottata, focalizzandosi sul pattern proprietario di **Decoupled Storage** sviluppato per ottimizzare l'accesso alla memoria e sulla logica decisionale del **Router Agentico**. L'obiettivo è dimostrare come scelte ingegneristiche mirate possano abbattere i costi computazionali (Compute) spostando il carico su operazioni di I/O efficienti, rendendo possibile l'esecuzione di pipeline multimodali complesse senza saturare la macchina ospite.

## **3.1 Architettura a Microservizi** {#3.1-architettura-a-microservizi}

Per garantire modularità, manutenibilità e isolamento dei processi, il sistema è stato decomposto seguendo un'architettura a microservizi leggera. Questo approccio, teorizzato da Richards e Ford come essenziale per l'evolutività del software \[Ric20\], permette di aggiornare o sostituire singoli componenti (es. il motore RAG o l'interfaccia utente) senza compromettere l'integrità dell'intero sistema.

L'architettura si articola su tre livelli logici:

1. **Frontend (Presentation Layer):** Realizzato in **React**, gestisce lo stato dell'applicazione e l'interazione utente. La scelta di separare nettamente il frontend dalla logica di business permette un rendering reattivo e fluido. Come visibile nel componente App.jsx, il frontend agisce come un client agnostico che interroga le API sottostanti, gestendo la visualizzazione di chat, alberi di file e metriche in tempo reale.  
2. **Middleware / Orchestrator:** Implementato con **FastAPI** (backend/main.py), questo livello funge da *API Gateway*. Non esegue calcoli pesanti, ma orchestra le richieste, gestisce la persistenza dei progetti (projects.json) e instrada le query verso i provider RAG specifici. Questa separazione è cruciale: se il motore di inferenza (LLM) blocca il thread di elaborazione, l'API Gateway rimane responsivo per operazioni di controllo o gestione file.  
3. **RAG Provider (Computation Layer):** Il cuore algoritmico del sistema (es. `agent_rag`). Questo servizio incapsula la logica di ingestion, il caricamento dei modelli (es. SentenceTransformer, BLIP) e la pipeline di retrieval. Operando come un servizio indipendente, può scalare o essere sostituito (ad esempio passando da un provider locale a uno remoto) mantenendo inalterata l'interfaccia di comunicazione con l'Orchestrator.

## **3.2 Il Pattern "Decoupled Storage"** {#3.2-il-pattern-"decoupled-storage"}

La sfida principale nell'implementazione di sistemi RAG locali è la gestione della memoria volatile (RAM). I database vettoriali tradizionali (come ChromaDB o Faiss in-memory) tendono a caricare l'intero indice e i metadati associati in RAM all'avvio. Con dataset di grandi dimensioni (migliaia di pagine PDF), questo approccio porta rapidamente a *Out-Of-Memory (OOM) errors* o a un eccessivo swapping su disco, degradando le prestazioni.

Per risolvere questo problema, è stato progettato e implementato un pattern architetturale definito **Decoupled Storage** (Archiviazione Disaccoppiata). Il principio fondante è la separazione fisica e logica tra la rappresentazione vettoriale (necessaria per il calcolo) e la conoscenza esplicita (necessaria per la generazione).

Come evidenziato nel codice sorgente del provider agent\_rag, i dati non risiedono in un unico blob monolitico, ma sono distribuiti su tre strutture file distinte all'interno della cartella nascosta `.`agent\_rag\_store:

### **3.2.1 “embeddings.npy”: Efficienza nel caricamento (Memory Mapping)** {#3.2.1-“embeddings.npy”:-efficienza-nel-caricamento-(memory-mapping)}

I vettori semantici sono matrici numeriche dense (float32). Invece di salvarli in formati serializzati testuali (come JSON o CSV) che richiedono un costoso parsing CPU-bound e un'allocazione dinamica della memoria, il sistema utilizza il formato binario nativo di NumPy (.npy).  
L'innovazione risiede nell'uso del Memory Mapping (mmap). Questa tecnica consente al sistema operativo di mappare il file direttamente nello spazio di indirizzamento virtuale del processo, senza caricarlo fisicamente in RAM finché non viene effettuato un accesso.

* Vantaggio I/O: Il caricamento iniziale è istantaneo (O(1)), indipendentemente dalla dimensione del dataset.  
* Vantaggio RAM: La memoria viene occupata solo per le pagine di memoria contenenti i vettori effettivamente consultati durante il prodotto scalare, permettendo di gestire indici più grandi della RAM fisica disponibile.

### **3.2.2 “chunks.json”: Modularità dei Metadati** {#3.2.2-“chunks.json”:-modularità-dei-metadati}

Il contenuto testuale, le didascalie delle immagini e i riferimenti alla pagina sorgente costituiscono la "Conoscenza Esplicita". Questi dati non servono durante la fase di ricerca vettoriale (che opera solo su numeri), ma solo nella fase finale di costruzione del prompt.  
Separando questi dati in chunks.json, manteniamo la matrice di calcolo snella. Il file JSON viene letto e parsato solo se necessario, o caricato in una struttura dati ottimizzata (hash map) che punta agli indici della matrice NumPy. Questa separazione impedisce che il testo dei documenti (che può occupare gigabyte) "inugini" la cache della CPU destinata alle operazioni matematiche.

### **3.2.3 Analisi comparativa: Monolithic vs Decoupled** {#3.2.3-analisi-comparativa:-monolithic-vs-decoupled}

In un approccio monolitico (es. lista di oggetti Python con attributo .embedding), la struttura dati ha un overhead di memoria significativo (fino a 10x rispetto al dato grezzo). Con il pattern Decoupled Storage, l'overhead è prossimo allo zero.

Memorydecoupled  N D4 bytes 

Dove N è il numero di chunk e D la dimensione del vettore (es. 384 o 768). Questo garantisce la massima densità informativa per byte di RAM utilizzato.

## **3.3 Persistenza Incrementale e Manifest** {#3.3-persistenza-incrementale-e-manifest}

Un altro collo di bottiglia nei sistemi RAG è il costo computazionale dell'embedding. Generare vettori tramite modelli Transformer (come BERT o BGE) è un'operazione intensiva. Ricalcolare l'intero indice ogni volta che l'utente aggiunge un file è inefficace.  
Il sistema implementa un algoritmo di Persistenza Incrementale basato su un registro di stato, il manifest.json.  
L'algoritmo, implementato nella funzione index\_folder del backend, opera secondo la logica seguente:

1. **Scansione Disco O(N):** Il sistema scansiona la directory del progetto per ottenere la lista dei file correnti e i loro timestamp di ultima modifica Tmtime.  
2. **Confronto Manifest (O(1) lookup):** Per ogni file, confronta il Tmtime attuale con quello registrato nel manifest.json.  
   * Se il file non esiste nel manifesto allora si tratta di un nuovo file da inserire.  
   * Se Tcurrent \> Tmanifest  allora il file è stato modificato: Marca i vecchi chunk per la cancellazione e aggiungi il file alla coda di elaborazione.  
   * Se  Tcurrent \= Tmanifest  allora il file non è stato modificato, quindi non è richiesta nessuna operazione di embedding.  
3. **Clean-up Selettivo:** I chunk appartenenti a file rimossi o modificati vengono eliminati dall'indice vettoriale e dai metadati, prevenendo la crescita indefinita del database ("zombie chunks").  
   

Da un punto di vista computazionale, si passa da un costo che cresce linearmente con la grandezza dell'archivio, a un costo proporzionale solo alle modifiche recenti, rendendo il sistema scalabile anche su macchine con risorse limitate.

Il codice della funzione “index\_folder” è il seguente:

    \# 1\. Caricamento dello stato precedente (Manifesto)  
    root \= Path(payload.folder\_path).resolve()  
    data \= load\_project\_data(root)  
    old\_manifest \= data\["manifest"\] \# Dizionario {filename: timestamp}  
    \# 2\. Scansione dello stato attuale su disco  
    disk\_files \= {}   
    for f in root.glob("\*"):  
        if f.is\_file() and not f.name.startswith("."):  
            disk\_files\[f.name\] \= f.stat().st\_mtime  
    to\_process \= \[\]  \# Coda di ingestione (Nuovi o Modificati)  
    to\_delete \= \[\]   \# Coda di rimozione (Cancellati o Obsoleti)  
    \# 3\. Identificazione file cancellati  
    for fname in old\_manifest:  
        if fname not in disk\_files:   
            to\_delete.append(fname)  
    \# 4\. Identificazione file nuovi o modificati (Confronto Timestamp)  
    for fname, mtime in disk\_files.items():  
        if fname not in old\_manifest:  
            to\_process.append(fname)      \# Caso: Nuovo File  
        elif mtime \> old\_manifest\[fname\]:  
            to\_delete.append(fname)       \# Rimuovi vecchio  
            to\_process.append(fname)      \# Aggiungi nuovo  
    \# 5\. Uscita anticipata se non ci sono modifiche (Efficienza)  
    if not to\_process and not to\_delete:  
        return {"status": "Up to date", "processed": 0}  
\# (Segue logica di rimozione chunk obsoleti e calcolo nuovi embedding)

## **3.4 Agentic Router: Il Flusso Logico** {#3.4-agentic-router:-il-flusso-logico}

Superando il concetto di catena statica, il sistema integra un Agentic Router che agisce come decisore in tempo reale. Questo componente, definito nella funzione agentic\_router, non esegue la ricerca, ma configura la strategia di ricerca.

### **3.4.1 Diagramma di Flusso Decisionale** {#3.4.1-diagramma-di-flusso-decisionale}

Il processo decisionale segue questi step:

1. Analisi dell'Input: L'Agente riceve la query utente Q e una "situational awareness" sui dati disponibili (flag has\_images, has\_pdf).  
2. Classification Prompting: Un LLM leggero (es. Qwen 2.5 o Llama 3 8B) viene interrogato con un System Prompt specifico per classificare l'intento. L'LLM deve restituire una tupla strutturata: (Pipeline, Top\_K).  
3. Branching della Pipeline:  
   * Visual Search: Se l'intento è visivo (es. "Descrivi il grafico a pag 3") E sono presenti immagini (has\_images=True), il router attiva la ricerca sui vettori generati da BLIP.  
   * Web Search: Se la query richiede dati in tempo reale (es. "Notizie di oggi"), il router bypassa il database locale e attiva il modulo search\_web (DuckDuckGo).  
   * Text Search: Default per query informative puntuali.  
   * Reasoning Search: Per query complesse, il router aumenta il parametro Top\_K (es. da 5 a 20\) per fornire all'LLM un contesto ampio su cui ragionare.

Questo meccanismo di routing ottimizza il trade-off tra latenza e accuratezza: evita di sprecare token e tempo di calcolo su pipeline complesse quando non necessarie, e al contempo garantisce che le capacità multimodali vengano attivate solo quando il contesto lo richiede effettivamente.

# **Capitolo 4: Implementazione tecnica** {#capitolo-4:-implementazione-tecnica}

Mentre il capitolo precedente ha delineato l'architettura logica e i pattern di progettazione del sistema, questo capitolo scende nel dettaglio dell'implementazione software, analizzando le soluzioni algoritmiche adottate per trasformare i requisiti teorici in codice funzionante. L'obiettivo primario dell'ingegnerizzazione è stato tradurre i concetti di "Multimodalità" e "Agentività" in moduli Python efficienti, capaci di operare su hardware consumer (Apple Silicon o GPU NVIDIA della serie RTX) mantenendo latenze accettabili per l'interazione in tempo reale.

Lo stack tecnologico si basa su **Python 3.10+**, scelto per il suo vasto ecosistema nel campo del Deep Learning. Il middleware di orchestrazione è stato realizzato con **FastAPI**, un framework asincrono moderno che garantisce alte prestazioni nell'I/O. Per l'accelerazione dei calcoli vettoriali e l'inferenza dei modelli neurali (LLM e VLM), il sistema sfrutta **PyTorch**, configurato per utilizzare i backend di accelerazione specifici dell'hardware disponibile (CUDA per NVIDIA o MPS \- Metal Performance Shaders \- per macOS), come evidenziato nelle routine di monitoraggio delle risorse implementate nel provider agentico. Nelle sezioni seguenti verranno dissezionati i componenti critici del sistema: la pipeline di ingestione ibrida per l'elaborazione dei documenti, le strategie di ottimizzazione dei token per la gestione della finestra di contesto e le logiche di mantenimento della memoria conversazionale.

## **4.1 Ingestion Pipeline Ibrida: Orchestrazione di Docling e modelli visivi** {#4.1-ingestion-pipeline-ibrida:-orchestrazione-di-docling-e-modelli-visivi}

La qualità di un sistema RAG dipende strettamente dalla qualità dei dati in ingresso ("Garbage In, Garbage Out"). In un contesto aziendale, dove l'informazione è spesso intrappolata in formati non strutturati come PDF scansionati o report ricchi di grafici, una semplice estrazione del testo è insufficiente. Per questo motivo, è stata sviluppata una pipeline di ingestione ibrida che combina l'analisi strutturale dei documenti con la visione artificiale semantica.

L'implementazione risiede nel modulo principale del *RAG Provider* (agent\_rag/main.py), dove la funzione index\_folder agisce come dispatcher, instradando i file verso parser specifici in base alla loro estensione e contenuto.

### **4.1.1 Configurazione della Pipeline Docling per PDF Complessi** {#4.1.1-configurazione-della-pipeline-docling-per-pdf-complessi}

Per la gestione dei file PDF, che rappresentano la maggioranza dei documenti tecnici, il sistema integra la libreria **Docling**. A differenza delle librerie tradizionali (come *PyPDF2* o *pdfminer*) che estraggono stream di testo disordinati, Docling utilizza modelli di *Object Detection* per identificare la struttura logica della pagina.

L'implementazione specifica, definita nella funzione process\_pdf\_docling\_with\_images, configura la pipeline con opzioni aggressive per garantire la massima fedeltà strutturale. Come mostrato nel seguente frammento di codice, vengono attivati esplicitamente i moduli OCR e di analisi tabellare:

pipeline\_options \= PdfPipelineOptions()  
pipeline\_options.do\_ocr \= True     \# Forza OCR su pagine scansionate  
pipeline\_options.do\_table\_structure \= True  \# Attiva il riconoscimento delle celle  
pipeline\_options.generate\_picture\_images \= True \# Estrae i crop delle immagini

Questa configurazione è cruciale per risolvere il problema della "Structure Blindness" discusso nel Capitolo 1\. Attivando do\_table\_structure, Docling non appiattisce le tabelle, ma ne comprende le righe e le colonne, permettendo di serializzare l'output in formato Markdown strutturato. In questo modo, una tabella finanziaria viene rappresentata testualmente mantenendo le relazioni spaziali, consentendo all'LLM in fase di generazione di leggere correttamente i valori incrociati.

### **4.1.2 Il Modulo di Visione Ibrido: BLIP \+ Tesseract** {#4.1.2-il-modulo-di-visione-ibrido:-blip-+-tesseract}

La gestione delle immagini rappresenta una delle sfide implementative più complesse. Un sistema multimodale efficace deve catturare due livelli di informazione da un'immagine:

1. **Livello Semantico (High-Level):** Cosa rappresenta l'immagine? (es. "Un grafico a torta delle vendite").  
2. **Livello Testuale (Low-Level):** C'è del testo scritto nell'immagine? (es. le etichette degli assi o i numeri percentuali).

Per ottenere questo risultato, è stata implementata la funzione process\_image\_hybrid, che orchestra l'esecuzione sequenziale di due modelli distinti: **BLIP** per il captioning e **Tesseract** per l'OCR.

Il codice carica inizialmente il processore e il modello BLIP (Salesforce/blip-image-captioning-base) utilizzando la libreria *Transformers* di Hugging Face. Durante l'elaborazione di un file immagine (o di un *crop* estratto da un PDF), l'immagine viene prima passata a Tesseract (pytesseract.image\_to\_string) per estrarre tutto il testo leggibile ("data extraction"). Successivamente, la stessa immagine viene processata da BLIP per generare una descrizione in linguaggio naturale ("semantic description").

I due output vengono infine fusi in un unico blocco di testo strutturato, che funge da *proxy* testuale per l'immagine nel database vettoriale:

return f"Image Filename: {file\_path.name}\\nVisual Description: {caption}\\nText in Image (OCR): {ocr\_text}"

Questa strategia di fusione ("Hybrid Fusion") garantisce che l'immagine sia recuperabile sia tramite query visive (es. "Cerca il grafico delle vendite") grazie alla caption di BLIP, sia tramite query puntuali sui dati (es. "Quanto è il valore del Q3?") grazie al testo estratto dall'OCR.

## **4.2 Strategie di Chunking e Token Optimization** {#4.2-strategie-di-chunking-e-token-optimization}

Una volta estratto il contenuto grezzo dai documenti, il sistema deve affrontare la sfida di suddividerlo in unità discrete (*chunks*) adatte all'indicizzazione vettoriale. Questa fase è critica: chunk troppo brevi frammentano i concetti rendendoli incomprensibili, mentre chunk troppo lunghi diluiscono la densità semantica e consumano rapidamente la *Context Window* limitata dell'LLM (che, sui modelli locali quantizzati come Qwen o Llama 3, si attesta tipicamente tra i 4k e gli 8k token).

In questa sezione si analizzano le due strategie implementate per ottimizzare l'economia dei token ("Token Economy"): il chunking ricorsivo per la segmentazione statica e la selezione dinamica del *Top-K* per il recupero adattivo.

### **4.2.1 Chunking Semantico Ricorsivo** {#4.2.1-chunking-semantico-ricorsivo}

I primi esperimenti di RAG utilizzavano spesso uno *splitting* basato su un numero fisso di caratteri (es. ogni 500 caratteri), un approccio "Naive" che rischia di troncare le frasi a metà o separare un soggetto dal suo verbo. Per preservare l'integrità sintattica e logica del testo, nel modulo agent\_rag è stato adottato il **RecursiveCharacterTextSplitter**, componente della libreria LangChain.

L'implementazione, visibile nella funzione index\_folder, configura lo splitter con una gerarchia di separatori:

\# Configurazione dello splitter in rag\_providers/agent\_rag/main.py  
splitter \= RecursiveCharacterTextSplitter(  
    chunk\_size=1000,  
    chunk\_overlap=200,  
    separators=\["\\n\\n", "\\n", ". ", " ", ""\]  
)

L'algoritmo opera tentativamente: prova prima a dividere il testo sui doppi ritorni a capo (\\n\\n), che solitamente indicano la fine di un paragrafo. Se il chunk risultante è ancora troppo grande (\>1000 caratteri), prova con i ritorni a capo singoli (\\n), poi con i punti di fine frase (. ) e infine con gli spazi.  
I parametri scelti rispondono a precise necessità ingegneristiche:

* Chunk Size (1000 caratteri): Selezionato empiricamente per contenere circa 200-250 token, una dimensione sufficiente a esprimere un concetto compiuto ma abbastanza piccola da permettere al Retriever di recuperare passaggi specifici con alta precisione.  
* Chunk Overlap (200 caratteri): Una sovrapposizione del 20% garantisce che le informazioni situate ai bordi del taglio non vadano perse. Questo "sliding window" è fondamentale per mantenere il contesto delle coreferenze locali (es. quando un pronome in un chunk si riferisce a un nome nel chunk precedente).

Questa strategia garantisce che i vettori generati dal modello di embedding (BAAI/bge-small-en-v1.5) rappresentino unità di significato coerenti, migliorando drasticamente la Retrieval Precision rispetto al taglio statico.

## **4.2.2 Ottimizzazione Dinamica della Finestra di Contesto (Top-K)** {#4.2.2-ottimizzazione-dinamica-della-finestra-di-contesto-(top-k)}

La seconda leva di ottimizzazione non riguarda come i dati vengono salvati, ma quanto dato viene recuperato. Nei sistemi RAG tradizionali, il parametro K (numero di documenti recuperati per query) è statico (solitamente K=4 o K=5). Questo approccio è inefficiente: K=5 potrebbe essere insufficiente per una domanda complessa che richiede una sintesi di più documenti, ma eccessivo per una domanda puntuale, sprecando risorse computazionali (tempo di lettura dell'LLM) e rischiando di confondere il modello con informazioni irrilevanti ("Context Noise").  
Il sistema proposto introduce un meccanismo di Dynamic Top-K Selection controllato dal Router Agentico. Come implementato nella funzione agentic\_router, il valore di K viene modulato in base alla classificazione semantica della query:

1. Modalità Precision (Text Search): Per query fattuali dirette (es. "Qual è il massimale della polizza?"), il Router imposta un K basso (tipicamente 3-5). L'obiettivo è minimizzare il Time-to-First-Token (TTFT) riducendo la quantità di testo che l'LLM deve processare nel prompt.  
2. Modalità Recall (Reasoning Search): Per query che richiedono sintesi o ragionamento ampio (es. "Confronta le performance di tutti i dipartimenti"), il Router eleva K fino a 20 o 25\.

\# Logica decisionale estratta da agent\_rag/main.py  
if "reasoning" in raw\_pipeline:  
    pipeline \= "reasoning\_search"  
    k\_val \= 15  \# Espansione del contesto per ragionamento complesso  
else:  
    pipeline \= "text\_search"  
    k\_val \= 5   \# Contesto ristretto per velocità e precisione

Questa modulazione dinamica ha un impatto diretto sulla Token Economy. Considerando che il costo computazionale dell'attenzione nei Transformer scala quadraticamente con la lunghezza della sequenza (O(N2)), ridurre il contesto per le query semplici libera risorse preziose (VRAM e cicli GPU), permettendo al sistema di girare fluidamente anche su hardware con memoria limitata, come evidenziato dai benchmark discussi nel Capitolo 5\.

## **4.3 Gestione del contesto: Memoria conversazionale** {#4.3-gestione-del-contesto:-memoria-conversazionale}

Un sistema RAG efficace deve superare la natura "stateless" (senza stato) tipica delle chiamate API REST. L'interazione naturale con un assistente intelligente non avviene per query isolate, ma attraverso un flusso conversazionale in cui ogni battuta dipende dalle precedenti. Senza una gestione esplicita della memoria, il sistema fallirebbe nel risolvere riferimenti anaforici comuni (es. l'utente chiede *"Chi è Dante?"* e successivamente *"Quando è nato?"*; senza memoria, la seconda domanda è incomprensibile per la macchina).

In questa sezione viene descritta l'architettura di persistenza delle sessioni e la strategia di *Prompt Engineering* adottata per la risoluzione delle coreferenze.

### **4.3.1 Struttura Dati dello Storico (History)** {#4.3.1-struttura-dati-dello-storico-(history)}

La persistenza delle conversazioni è gestita dal livello middleware (backend/main.py), che agisce come "custode dello stato". Ogni sessione di chat è identificata univocamente da un UUID e salvata su file system in formato JSON all'interno della directory chats/.

Analizzando i file di salvataggio, la struttura dati segue uno schema rigoroso validato tramite modelli Pydantic:

{  
  "id": "8cba980c...",  
  "project\_id": 1,  
  "title": "Analisi Costituzione",  
  "model": "qwen2.5:7b",  
  "created\_at": "2024-10-27T10:00:00",  
  "messages": \[  
    {  
      "role": "user",  
      "content": "Quali sono i principi fondamentali?"  
    },  
    {  
      "role": "assistant",  
      "content": "I principi fondamentali sono descritti nei primi 12 articoli...",  
      "citations": \["Articolo 1.pdf", "Articolo 3.pdf"\]  
    }  
  \]  
}

Quando il frontend invia una nuova domanda, non trasmette solo l'ultima stringa di testo, ma l'intero contesto della sessione corrente (o una finestra scorrevole degli ultimi N messaggi) incapsulato nell'oggetto RAGQuery definito in backend/main.py. Questo design disaccoppia il frontend dalla logica di business: il client visualizza lo stato, ma è il backend a orchestrarlo e a fornirlo al RAG Provider per l'elaborazione.

### **4.3.2 Risoluzione delle Coreferenze nel System Prompt** {#4.3.2-risoluzione-delle-coreferenze-nel-system-prompt}

La sfida ingegneristica principale nella gestione del contesto è permettere all'LLM di comprendere a cosa si riferisce l'utente quando usa pronomi dimostrativi o riferimenti impliciti, senza dover implementare complessi moduli NLP di Coreference Resolution esterni.  
La soluzione adottata sfrutta le capacità di "In-Context Learning" dei Large Language Models moderni. Invece di riscrivere la query utente (tecnica nota come Query Rewriting, che però introduce latenza e rischio di alterazione semantica), il sistema inietta lo storico direttamente nel System Prompt.  
Nel modulo rag\_providers/agent\_rag/main.py, la funzione di generazione della risposta costruisce il prompt finale assemblando dinamicamente tre blocchi informativi:

1. Istruzioni di Ruolo: Definiscono il comportamento dell'agente e la lingua di risposta.  
2. Contesto Documentale (Z): I chunk recuperati dal database vettoriale.  
3. Storico Conversazionale (H): Gli ultimi 4 scambi di battute.

Ecco l'implementazione specifica che serializza lo storico in formato testuale prima dell'iniezione:

\# 3\. Costruzione Storico  
chat\_history\_str \= ""  
if q.history:  
    \# Finestra scorrevole sugli ultimi 4 messaggi per evitare overflow del contesto  
    for msg in q.history\[-4:\]:  
        role \= "UTENTE" if msg.get("role") \== "user" else "ASSISTENTE"  
        content \= msg.get("content", "").replace("\\n", " ")  
        chat\_history\_str \+= f"{role}: {content}\\n"

\# Iniezione nel Prompt  
system\_prompt \= f"""  
...  
STORICO CHAT:  
{chat\_history\_str}

DOMANDA CORRENTE:  
{q.question}  
...  
"""

Questa strategia permette all'LLM di "vedere" la conversazione come un copione. Se l'utente chiede "Approfondisci il secondo punto", il modello può risalire visivamente nel blocco “storico chat” per identificare cosa fosse il "secondo punto" nella risposta precedente dell'assistente.  
Limitare la finestra agli ultimi 4 messaggi è una scelta progettuale di Token Optimization: bilancia la necessità di mantenere il filo del discorso con il vincolo rigido della Context Window (es. 4096 token), evitando che una chat molto lunga eroda lo spazio riservato ai documenti recuperati.

## **4.4 Integrazione dei RAG provider locali** {#4.4-integrazione-dei-rag-provider-locali}

L'ultimo tassello dell'implementazione tecnica riguarda l'orchestrazione dei microservizi e la standardizzazione della comunicazione tra il livello di presentazione e i motori di calcolo. In un'architettura distribuita localmente, dove diversi algoritmi di RAG (es. chroma\_ollama, agent\_rag, docling\_rag) possono coesistere o essere scambiati a runtime, è fondamentale disaccoppiare la logica di chiamata dalle specificità del singolo provider.

Il modulo backend/main.py agisce come *API Gateway* centrale, implementando un contratto di interfaccia rigido basato sulla libreria **Pydantic**. Indipendentemente dalla complessità sottostante (che si tratti di una ricerca vettoriale semplice o di un routing agentico multimodale), ogni provider deve aderire ai modelli di input standardizzati IndexIn e RAGQuery. Questa astrazione permette al Frontend di ignorare i dettagli implementativi: la rotta /rag/query funge da proxy trasparente che instrada le richieste verso il servizio attivo, gestendo centralmente timeout estesi (necessari per l'inferenza su CPU) ed eccezioni critiche come i blocchi per esaurimento memoria (*OOM*).

Contestualmente alla gestione delle richieste, il sistema integra un meccanismo avanzato di **Telemetria** per validare il requisito di efficienza su hardware consumer. Poiché l'applicazione è progettata per operare in ambienti a risorse limitate, il provider agent\_rag non si limita a restituire la risposta testuale, ma calcola e allega un payload diagnostico (benchmark) a ogni interazione. Sfruttando le librerie psutil e le API native di PyTorch, il sistema scatta un'istantanea dello stato hardware (RAM allocata, VRAM occupata, percentuale CPU) prima e dopo la generazione. Questo approccio di *self-monitoring* trasforma l'applicazione da una "scatola nera" a un sistema osservabile, permettendo di correlare empiricamente la complessità della pipeline scelta dall'Agente (es. Visual Search vs Text Search) con il reale costo energetico e computazionale richiesto per l'esecuzione.

Estratto di codice del modello agent\_rag pre  il monitoraggio delle risorse:  
def get\_system\_metrics():  
    """Cattura snapshot delle risorse per benchmark e telemetria."""  
    process \= psutil.Process(os.getpid())  
    mem\_info \= process.memory\_info()  
      
    metrics \= {  
        "cpu\_percent": psutil.cpu\_percent(interval=None),  
        "ram\_used\_mb": round(mem\_info.rss / 1024 / 1024, 2),  
        "gpu\_info": "Not Available"  
    }

    \# Rilevamento dinamico dell'acceleratore (CUDA per NVIDIA, MPS per Apple Silicon)  
   if torch.cuda.is\_available():  
    metrics\["gpu\_info"\] \= {  
    "allocated\_mb": round(torch.cuda.memory\_allocated() / 1024\*\*2, 2),  
    "reserved\_mb": round(torch.cuda.memory\_reserved() / 1024\*\*2, 2\)  
        }  
    elif torch.backends.mps.is\_available():  
        metrics\["gpu\_info"\] \= "MPS (Apple Silicon) Active"  
    return metrics

# **Conclusioni** {#conclusioni}

# 

# 

# 

# 

# 

# **Riferimenti Bibliografici** {#riferimenti-bibliografici}

**\[Vas17\]** A. Vaswani et al., *"Attention Is All You Need"*, Advances in Neural Information Processing Systems, 2017\.  
**\[Lew20\]** P. Lewis et al., *"Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks"*, NeurIPS, 2020\.  
**\[Tou23\]** H. Touvron et al., *"Llama 2: Open Foundation and Fine-Tuned Chat Models"*, Meta AI, 2023\.  
**\[IBM24\]** IBM Research, *"Docling: Document Understanding & Conversion"*, 2024\.  
**\[Li22\]** J. Li et al., *"BLIP: Bootstrapping Language-Image Pre-training for Unified Vision-Language Understanding and Generation"*, International Conference on Machine Learning (ICML), 2022\.  
**\[Ric20\]** M. Richards, N. Ford, *"Fundamentals of Software Architecture: An Engineering Approach"*, O'Reilly Media, 2020\. (Per microservizi e modularità).  
**\[Kle17\]** M. Kleppmann, *"Designing Data-Intensive Applications"*, O'Reilly Media, 2017\. (Per i concetti di storage engine e indici).  
**\[Hen17\]** J. L. Hennessy, D. A. Patterson, *"Computer Architecture: A Quantitative Approach"*, Morgan Kaufmann, 2017\. (Per la gerarchia di memoria e l'efficienza dei dati).
