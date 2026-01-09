# 🧠 RAG Studio (Agentic & Hybrid)
> **Versione:** Alpha 0.3.0 | **Status:** Tesi Sperimentale

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/backend-FastAPI-green)
![React](https://img.shields.io/badge/frontend-React%20%2B%20Vite-blue)
![AI](https://img.shields.io/badge/AI-Ollama%20%2B%20LangChain-orange)

**RAG Studio** è un sistema di **Retrieval-Augmented Generation (RAG)** di nuova generazione che supera i limiti dei sistemi classici. Invece di una semplice ricerca vettoriale, utilizza un **Router Agentico** che comprende l'intento dell'utente e decide dinamicamente se consultare documenti locali, cercare sul web o analizzare immagini.

Il tutto gira **100% in locale** per garantire la massima privacy sui dati.

---

## ✨ Caratteristiche Principali

### 🤖 Intelligenza Agentica
- **Smart Router:** Un piccolo LLM analizza la tua domanda prima di agire.
- **Strategie Dinamiche:** Decide autonomamente se usare `Web Search`, `Visual Search` (immagini), o `Text Search` (documenti).
- **Adaptive Top-K:** Regola la quantità di contesto letto in base alla complessità della domanda.

### 🌐 Hybrid Search (Web + Local)
- Integrazione con **DuckDuckGo Search** (senza API Key).
- Capacità di rispondere a domande su eventi recenti (es. "Prezzo Bitcoin oggi") o confrontare i tuoi PDF con dati dal vivo.

### 👁️ Multimodalità & Parsing Avanzato
- Supporto nativo per **PDF, DOCX, CSV, MD**.
- **OCR Integrato:** Legge testo dentro le immagini (PNG, JPG) usando Tesseract.
- **Vision:** Descrive il contenuto delle immagini per renderle ricercabili.

### 🎨 UI/UX Moderna
- Interfaccia Desktop-like (React + TailwindCSS).
- **Temi Personalizzabili:** Blue Ocean, Midnight Pro (OLED), Cyber Punk, Forest.
- Gestione File con icone vettoriali e anteprima albero.
- Citazione delle fonti precisa (distinzione tra 📄 File Locale e 🌍 Web).

---

## 🛠️ Architettura

Il sistema è composto da due blocchi principali:

1.  **Backend (Python/FastAPI):** Gestisce l'ingestion dei file, il chunking, gli embedding (BAAI/bge-small), il routing e la comunicazione con Ollama.
2.  **Frontend (React/Electron-ready):** Interfaccia utente reattiva per caricare file, gestire chat e visualizzare metriche in tempo reale.

---

## 🚀 Installazione

### Prerequisiti
Assicurati di avere installato:
- **Python 3.10+**
- **Node.js 18+**
- **Ollama** (in esecuzione con il modello `qwen2.5:7b` o simili).
- **Tesseract OCR** (Opzionale, per leggere testo nelle immagini).

### 1. Setup Backend
```bash
cd rag_providers/agent_rag

# Crea ambiente virtuale
python -m venv .venv
source .venv/bin/activate  # Su Windows: .venv\Scripts\activate

# Installa dipendenze
pip install -r requirements.txt
# Assicurati di avere: fastapi, uvicorn, sentence-transformers, docling, duckduckgo-search, ...

# Avvia il server API
uvicorn main:app --port 8906 --reload

#NUOVO TERMINALE:

cd app/renderer

# Installa pacchetti Node
npm install

# Avvia interfaccia
npm run dev