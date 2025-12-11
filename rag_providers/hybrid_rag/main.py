import os
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

# LangChain & Ollama Imports
from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings, ChatOllama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

# Importiamo l'indexer locale (assumiamo che indexer.py sia nella stessa cartella)
from indexer import ProjectIndexer, BASE_STORAGE_PATH

app = FastAPI(title="Hybrid RAG Engine (Dynamic Models & Multi-Project)")

# --- CONFIGURAZIONE COSTANTE (EMBEDDINGS) ---
# Usiamo SEMPRE embeddinggemma per i vettori.
# Deve essere lo stesso modello usato in indexer.py, altrimenti la ricerca fallisce.
EMBEDDING_MODEL_NAME = "embeddinggemma"
EMBEDDING_BASE_URL = "http://127.0.0.1:11434"

print(f"--- [Hybrid RAG] Init Embedder: {EMBEDDING_MODEL_NAME} ---")
embedding_model = OllamaEmbeddings(
    model=EMBEDDING_MODEL_NAME,
    base_url=EMBEDDING_BASE_URL
)

# --- MODELLI DATI (Pydantic) ---
# Questi modelli rispecchiano esattamente il JSON inviato da api.js

class IndexRequest(BaseModel):
    # Electron invia "folder_path" (anche per singoli file)
    folder_path: str
    project_id: str
    provider: Optional[str] = None # Campo extra inviato dal frontend, lo ignoriamo

class QueryRequest(BaseModel):
    # Electron invia "question"
    question: str
    project_id: str
    # Parametri opzionali per la configurazione dinamica
    model: Optional[str] = None    # Es. "qwen2.5:14b", "gemma2:9b"
    top_k: int = 4
    provider: Optional[str] = None # Ignorato

# --- ENDPOINT 1: INDICIZZAZIONE ---
@app.post("/index")
async def index_document(request: IndexRequest):
    # Log per debug
    target_file = request.folder_path
    print(f"\n📦 [INDEX] Progetto: {request.project_id} | File: {os.path.basename(target_file)}")
    
    try:
        # Istanziamo l'indexer specifico per questo progetto
        indexer = ProjectIndexer(request.project_id)
        
        # Avviamo il processo di indicizzazione (Docling + Chroma + EmbeddingGemma)
        success = indexer.index_file(target_file)
        
        if success:
            return {
                "status": "success", 
                "message": f"File {os.path.basename(target_file)} indicizzato correttamente."
            }
        else:
            raise HTTPException(status_code=500, detail="Il processo di indicizzazione non ha prodotto dati.")
            
    except Exception as e:
        print(f"❌ [ERROR] Indexing fallito: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# --- ENDPOINT 2: QUERY RAG DINAMICA ---
@app.post("/query")
async def query_project(request: QueryRequest):
    # Log per debug
    requested_model = request.model if request.model else "DEFAULT (qwen2.5:14b)"
    print(f"\n🔍 [QUERY] Progetto: {request.project_id} | Modello: {requested_model} | Q: {request.question}")
    
    project_db_path = os.path.join(BASE_STORAGE_PATH, request.project_id)
    
    # 1. Controllo Esistenza Indice
    if not os.path.exists(project_db_path):
        print("⚠️  Nessun indice trovato per questo progetto.")
        return {
            "answer": "Non ho trovato documenti indicizzati per questo progetto. Carica prima un file!",
            "sources": []
        }

    try:
        # 2. Connessione al Vector DB del Progetto
        vector_db = Chroma(
            persist_directory=project_db_path,
            embedding_function=embedding_model,
            collection_name=f"collection_{request.project_id}"
        )
        
        # 3. Retrieval (Recupero Documenti)
        # Cerchiamo i k chunk più simili alla domanda usando EmbeddingGemma
        docs = vector_db.similarity_search(request.question, k=request.top_k)
        
        if not docs:
            return {"answer": "Non ho trovato informazioni pertinenti nei documenti caricati.", "sources": []}
        
        # 4. Preparazione Contesto
        # Formattiamo i chunk recuperati per il prompt
        context_text = "\n\n".join([
            f"--- FONTE: {os.path.basename(d.metadata.get('source', 'Sconosciuto'))} ---\n{d.page_content}" 
            for d in docs
        ])
        # Estraiamo la lista univoca delle fonti per citarle
        sources = list(set([os.path.basename(d.metadata.get("source", "unknown")) for d in docs]))
        
        # 5. Configurazione Dinamica LLM
        # Se il frontend non specifica un modello, usiamo un fallback potente
        target_model_name = request.model if request.model else "qwen2.5:14b"
        
        print(f"--> Istanziazione LLM: {target_model_name}")
        llm_dynamic = ChatOllama(
            model=target_model_name,
            temperature=0.3, # Bassa temperatura per risposte più fedeli ai documenti
            base_url="http://127.0.0.1:11434"
        )
        
        # 6. Costruzione Prompt & Chain
        prompt_template = """Sei un assistente esperto per la ricerca documentale.
        Rispondi alla domanda dell'utente basandoti ESCLUSIVAMENTE sul contesto fornito qui sotto.
        Se l'informazione non è presente nel contesto, dillo chiaramente.
        
        CONTESTO TROVATO:
        {context}
        
        DOMANDA UTENTE:
        {question}
        
        RISPOSTA (in italiano formale):"""
        
        prompt = ChatPromptTemplate.from_template(prompt_template)
        chain = prompt | llm_dynamic | StrOutputParser()
        
        # 7. Generazione Risposta
        answer = chain.invoke({"context": context_text, "question": request.question})
        
        return {
            "answer": answer,
            "sources": sources,
            "project_context": request.project_id,
            "model_used": target_model_name
        }

    except Exception as e:
        print(f"❌ [ERROR] Query fallita: {str(e)}")
        return {
            "answer": "Si è verificato un errore tecnico durante la generazione della risposta.",
            "error": str(e)
        }

if __name__ == "__main__":
    # Assicuriamoci che la cartella di storage esista
    os.makedirs(BASE_STORAGE_PATH, exist_ok=True)
    # Avvio server sulla porta 8910
    uvicorn.run(app, host="0.0.0.0", port=8910)