## 🚀 Panoramica del Sistema basato su agente
**Agent RAG** è un provider RAG avanzato progettato per supportare l'ingestione multimodale (testo + immagini) e l'indicizzazione intelligente. A differenza dei sistemi RAG tradizionali, utilizza un approccio **ibrido** che combina OCR, Vision Models (VLM) e Parsing Strutturale per massimizzare la comprensione dei documenti.

Il sistema implementa una logica di **persistenza incrementale**, garantendo che solo i file nuovi o modificati vengano processati, riducendo drasticamente i tempi di aggiornamento del Knowledge Base.

---

## 📂 Formati Supportati & Pipeline di Ingestione

Il sistema riconosce e instrada automaticamente i file verso la pipeline di elaborazione più adatta:

### 1. 📄 Documenti Complessi (Layout-Aware)
**Estensioni:** `.pdf`
* **Tecnologia:** `Docling` (IBM) + `HuggingFace Transformers`
* **Logica:** Analizza il layout visivo del documento. Distingue titoli, colonne, tabelle e didascalie. Converte il tutto in un Markdown strutturato che preserva la semantica del documento originale.

### 2. 🖼️ Immagini e Scansioni (Pipeline Ibrida)
**Estensioni:** `.png`, `.jpg`, `.jpeg`, `.bmp`, `.dng` (RAW)
* **Tecnologia:** `Tesseract` (OCR) + `BLIP` (Vision Language Model)
* **Logica:**
    1.  **OCR Layer:** Estrae tutto il testo leggibile (es. scansioni di fatture, documenti fotografati).
    2.  **Semantic Layer:** Genera una descrizione testuale della scena (es. *"Un grafico a torta che mostra l'incremento del 20%"*).
    3.  **Fusione:** Indicizza l'unione di Testo OCR + Descrizione Visiva.

### 3. 📝 Documenti Office
**Estensioni:** `.docx`
* **Tecnologia:** `python-docx`
* **Logica:** Estrazione sequenziale dei paragrafi e delle tabelle testuali.

### 4. 💻 Testo Puro & Codice
**Estensioni:** `.txt`, `.md`, `.json`, `.py`, `.js`
* **Logica:** Lettura diretta UTF-8 e chunking ottimizzato per il codice.

---

## 🧠 Architettura di Storage (Decoupled Storage)

I dati indicizzati non risiedono in RAM volatile, ma vengono salvati nella cartella nascosta `.agent_rag_store/` all'interno di ogni progetto.

| File | Descrizione | Formato |
| :--- | :--- | :--- |
| **`manifest.json`** | Registro di stato. Mappa ogni file al suo timestamp di ultima modifica per il calcolo incrementale. | JSON |
| **`chunks.json`** | "Conoscenza Esplicita". Contiene il testo estratto, le didascalie e i metadati (source, page number). | JSON |
| **`embeddings.npy`** | "Memoria Semantica". Matrice numerica ottimizzata contenente i vettori calcolati da `BAAI/bge-small-en-v1.5`. | Binary (NumPy) |

---

## 🛠️ Roadmap & Future Improvements (Tesi)

Funzionalità pianificate per evolvere il sistema dallo stato attuale a un'architettura enterprise-grade:

### 1. 🥇 Reranking (Precision Boost)
* **Problema:** La ricerca vettoriale (Cosine Similarity) recupera chunk simili ma non sempre rilevanti.
* **Soluzione:** Integrare un **Cross-Encoder** (es. `ms-marco-MiniLM`) per riordinare i top-20 risultati.

### 2. 🔗 Citazioni Interattive
* **Obiettivo:** Rendere le fonti cliccabili nel Frontend.
* **Implementazione:** Il backend restituisce già la lista sources.
Cosa aggiungere: Nel frontend, quando l'LLM risponde, mostra le fonti come badge cliccabili.
Funzionalità: Cliccando su "Fattura_2024.pdf", il frontend apre quel file nel FileViewer scorrendo direttamente alla pagina o al chunk citato.

### 3. 📊 Advanced Table Parsing
* **Obiettivo:** Migliorare le risposte su dati tabellari complessi (bilanci, listini).
* **Implementazione:** Docling estrae le tabelle, ma spesso l'LLM fa fatica a leggerle se sono complesse.
Cosa aggiungere: Una logica che individua le tabelle nel Markdown di Docling e le converte in formato CSV o HTML semantico prima di indicizzarle, oppure crea un indice separato solo per le tabelle per query analitiche (es. "Qual è la somma totale nella colonna X?").

### 4. 🎙️ Audio RAG
* **Obiettivo:** Indicizzare riunioni e lezioni.
* **Implementazione:** Integrazione di **Whisper** (OpenAI) per trascrivere file `.mp3` e `.wav` in testo ricercabile.

### 5. 🕸️ Graph RAG (Knowledge Graph)
* **Obiettivo:** Rispondere a domande sulle relazioni tra entità (es. *"Come è collegata l'azienda X al progetto Y?"*).
* **Implementazione:** Per domande che richiedono ragionamento su entità connesse (es. "Come sono collegati l'azienda X e il progetto Y nei documenti?").
Cosa aggiungere: Oltre al database vettoriale, estrarre entità (Persone, Luoghi, Organizzazioni) e relazioni per costruire un grafo (usando librerie come NetworkX o database come Neo4j).
Valore Tesi: Dimostra la capacità di superare i limiti del RAG vettoriale classico.

### 6. 📈 Automated Evaluation (RAGAS)
* **Obiettivo:** Validazione scientifica per la tesi.
* **Implementazione:** Creare un dataset di test (Domanda -> Risposta Ideale) e usare metriche automatiche per misurare *Context Precision* e *Answer Relevancy*.

---------

📑 PROPOSTA di Struttura dei Capitoli

---------

Capitolo 1: Introduzione e Scenario
Il problema: I limiti degli LLM "congelati" (allucinazioni, conoscenze non aggiornate) e i limiti dei RAG tradizionali (cecità alle immagini, incapacità di capire l'intento complesso).

L'obiettivo: Creare un sistema che non sia solo un motore di ricerca semantico, ma un Agente capace di decidere come cercare (testo vs immagini) e come rispondere, girando interamente in locale (Privacy & Cost-Efficiency).

Capitolo 2: Stato dell'Arte (Background Teorico)
RAG (Retrieval-Augmented Generation): Spiegazione teorica (Chunking, Embedding, Vector Search).

Multimodalità: Come le macchine "vedono" i documenti.

Differenza tra OCR puro (Tesseract) e Document Understanding (Docling/LayoutLM).

Vision Language Models (BLIP) per il captioning.

Agentic AI: L'evoluzione da "Chain" (sequenza fissa) a "Router" (decisione dinamica basata su LLM).

Capitolo 3: Architettura del Sistema (Il cuore della tesi)
Qui descrivi l'architettura "a microservizi" (Frontend React, Middleware FastAPI, RAG Provider).

Decoupled Storage Pattern: Spiega perché abbiamo separato i vettori (embeddings.npy) dai metadati (chunks.json).

Motivazione: Efficienza nel caricamento in RAM e modularità.

Persistenza Incrementale: Analizza l'algoritmo del manifest.json.

Teoria: Come evitare di ricalcolare vettori costosi per file che non sono cambiati (Hashing o Timestamp comparison).

Agentic Router: Il diagramma di flusso logico.

Input Utente -> LLM Decision -> Selezione Pipeline (Visual vs Text vs Reasoning).

Capitolo 4: Implementazione Tecnica (Deep Dive)
Entra nel dettaglio delle sfide risolte.

Ingestion Pipeline Ibrida:

Come gestiamo i PDF complessi con Docling (preservazione struttura).

Come gestiamo le immagini con BLIP + Tesseract (fusione semantica visiva + testuale).

Token Optimization: L'analisi che abbiamo fatto sui 1000-2000 token. Strategie di chunking (RecursiveCharacterTextSplitter) e selezione Top-K dinamica.

Gestione del Contesto: Come il sistema mantiene la memoria della conversazione (history) per risolvere le coreferenze (es. "chi è lui?").

Capitolo 5: Testing e Benchmarking (I tuoi dati!)
Qui usi le metriche che abbiamo appena implementato. È la parte che piace ai professori.

Analisi della Latenza:

Grafico a torta o barre: Routing (Reasoning) vs Retrieval (I/O) vs Generation (Compute).

Commento: "Il costo dell'intelligenza": quanto tempo "perde" l'agente per decidere la strategia (la barra arancione)?

Consumo Risorse: Analisi RAM/CPU durante l'ingestion vs query.

Token Economy: Input vs Output token ratio.

Capitolo 6: Sviluppi Futuri e Conclusioni
Cosa manca? (Reranking, GraphRAG, Audio ingestion).

Riflessione finale sull'equilibrio tra precisione (modelli grandi) e velocità (modelli quantizzati) in ambiente locale.

💡 Punti Chiave da "Vendere" durante la discussione
Non è un semplice Wrapper: Non hai solo chiamato le API di OpenAI. Hai costruito un motore di ingestion personalizzato che gira in locale.

L'Agente "Ragiona": Sottolinea molto il Router. Il fatto che il sistema capisca se deve "guardare" un'immagine o "leggere" un testo è un salto di qualità rispetto ai RAG standard.

Osservabilità: Mostra gli screenshot della dashboard metriche. Dimostra che hai il controllo ingegneristico su ciò che accade sotto il cofano (non è una "black box").

Efficienza: Il sistema di aggiornamento incrementale (che non re-indicizza tutto ogni volta) è una feature "Enterprise" molto apprezzata.