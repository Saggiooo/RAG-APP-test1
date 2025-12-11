from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
from dotenv import load_dotenv
import os, time, traceback, requests, json
import numpy as np

# --- LIBRERIE RAG & PARSING ---
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from PIL import Image
import pytesseract
import docx

# Docling (Parsing avanzato PDF)
from docling.document_converter import DocumentConverter

# Vision Models
from transformers import BlipProcessor, BlipForConditionalGeneration

# ------------------------------------------------------------
# CONFIGURAZIONE
# ------------------------------------------------------------
load_dotenv()
OLLAMA = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
LMSTUDIO = os.getenv("LMSTUDIO_BASE_URL", "http://127.0.0.1:1234")

app = FastAPI(title="RAG Provider - Agent_RAG (Thesis Edition)", version="2.0.0")

# Cache in-memory per i progetti
# Struttura: { project_id: { "chunks": [], "embeddings": np.array, "metas": [], "root": str } }
agent_instances = {}

# Inizializzazione Modelli Globali (Lazy Loading consigliato per tesi, qui eager per semplicità)
print("[Init] Caricamento modelli di embedding e parsing...")
embedder = SentenceTransformer("BAAI/bge-small-en-v1.5")
doc_converter = DocumentConverter() # Docling

try:
    blip_processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
    blip_model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")
    print("[Init] Modello BLIP caricato.")
except Exception as e:
    blip_model = None
    print(f"[Init] ⚠️ BLIP non caricato: {e}")

# ------------------------------------------------------------
# MODELLI INPUT
# ------------------------------------------------------------
class IndexIn(BaseModel):
    project_id: int
    folder_path: str

class QueryIn(BaseModel):
    project_id: int
    question: str
    model: str | None = "gpt-oss-20b"

# ------------------------------------------------------------
# HELPER: Gestione LLM
# ------------------------------------------------------------
def call_llm(prompt: str, model: str):
    """Gestisce chiamate a LM Studio o Ollama"""
    try:
        base = LMSTUDIO if "gpt-oss" in model else OLLAMA
        url = f"{base}/api/generate"
        r = requests.post(
            url,
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=180,
        )
        r.raise_for_status()
        return r.json().get("response", "").strip()
    except Exception as e:
        print(f"[LLM ERROR] {e}")
        return f"[Errore LLM: {e}]"

# ------------------------------------------------------------
# HELPER: Parsing e Ingestion
# ------------------------------------------------------------
def process_pdf_docling(file_path: Path):
    """Usa Docling per convertire PDF mantenendo la struttura in Markdown"""
    try:
        print(f"   ...Docling processing: {file_path.name}")
        result = doc_converter.convert(file_path)
        # Esporta in markdown che preserva titoli e tabelle
        return result.document.export_to_markdown()
    except Exception as e:
        print(f"⚠️ Errore Docling su {file_path.name}: {e}")
        return ""

def process_docx(file_path: Path):
    try:
        doc = docx.Document(file_path)
        return "\n".join([para.text for para in doc.paragraphs])
    except Exception as e:
        print(f"⚠️ Errore Docx su {file_path.name}: {e}")
        return ""

def process_image_hybrid(file_path: Path):
    """Estrae testo (OCR) E genera descrizione (BLIP)"""
    ocr_text = ""
    caption = ""
    
    try:
        raw_image = Image.open(file_path).convert("RGB")
        
        # 1. OCR (Tesseract)
        ocr_text = pytesseract.image_to_string(raw_image, lang='ita+eng')
        
        # 2. Captioning (BLIP)
        if blip_model:
            inputs = blip_processor(raw_image, return_tensors="pt")
            out = blip_model.generate(**inputs, max_new_tokens=80)
            caption = blip_processor.decode(out[0], skip_special_tokens=True)
            
    except Exception as e:
        print(f"⚠️ Errore elaborazione immagine {file_path.name}: {e}")

    # Combina i risultati per l'indicizzazione
    full_content = f"Image Filename: {file_path.name}\nVisual Description: {caption}\nText in Image (OCR): {ocr_text}"
    return full_content, caption

# ------------------------------------------------------------
# INDEXING ENDPOINT
# ------------------------------------------------------------
@app.post("/index")
async def index_folder(payload: IndexIn):
    root = Path(payload.folder_path).expanduser().resolve()
    if not root.exists():
        raise HTTPException(status_code=400, detail="Cartella non valida")

    print(f"\n[Index] 🚀 Avvio indicizzazione progetto {payload.project_id}")
    
    # 1. Setup Chunking
    # Usiamo chunk size più piccoli per RAG preciso, con overlap
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        separators=["\n\n", "\n", ". ", " ", ""]
    )

    all_chunks = []
    all_metas = []
    
    # 2. Iterazione File
    for file in root.glob("*"):
        if file.name.startswith("."): continue
        
        content = ""
        file_type = "unknown"
        meta_extra = {}

        # A) PDF -> Docling
        if file.suffix.lower() == ".pdf":
            content = process_pdf_docling(file)
            file_type = "pdf"

        # B) Immagini -> OCR + BLIP
        elif file.suffix.lower() in [".png", ".jpg", ".jpeg", ".bmp"]:
            content, caption = process_image_hybrid(file)
            file_type = "image"
            meta_extra["caption"] = caption

        # C) Word -> python-docx
        elif file.suffix.lower() == ".docx":
            content = process_docx(file)
            file_type = "docx"

        # D) Testo semplice / Markdown
        elif file.suffix.lower() in [".txt", ".md", ".json", ".js", ".py"]:
            try:
                content = file.read_text(encoding="utf-8", errors="ignore")
                file_type = "text"
            except: pass

        # 3. Chunking e Creazione Dataset
        if content.strip():
            # Se è un'immagine con poco testo, la teniamo intera, altrimenti splittiamo
            if file_type == "image":
                chunks = [content] 
            else:
                chunks = splitter.split_text(content)
            
            for i, chunk in enumerate(chunks):
                all_chunks.append(chunk)
                all_metas.append({
                    "source": file.name,
                    "type": file_type,
                    "chunk_id": i,
                    **meta_extra
                })

    if not all_chunks:
        return {"ok": False, "msg": "Nessun contenuto estraibile trovato."}

    # 4. Calcolo Embeddings (Vector Store in-memory)
    print(f"[Index] 🧠 Calcolo embeddings per {len(all_chunks)} chunks...")
    embeddings = embedder.encode(all_chunks, convert_to_numpy=True)

    # Salvataggio in memoria
    agent_instances[payload.project_id] = {
        "root": str(root),
        "chunks": all_chunks,
        "metas": all_metas,
        "embeddings": embeddings
    }
    
    print(f"[Index] ✅ Completato. {len(all_chunks)} chunks indicizzati.")
    return {"ok": True, "chunks_count": len(all_chunks)}

# ------------------------------------------------------------
# ROUTER INTELLIGENTE (Semplificato)
# ------------------------------------------------------------
def agentic_router(question: str, project_data: dict):
    # Analisi semplice: se ci sono immagini nel progetto e la domanda chiede "guarda" o "descrivi"
    has_images = any(m["type"] == "image" for m in project_data["metas"])
    q_lower = question.lower()
    
    if has_images and any(w in q_lower for w in ["immagine", "foto", "vedo", "colore", "descrivi"]):
        return "hybrid_search" # Cerca sia nel testo che nelle descrizioni immagini
    
    return "text_rag"

# ------------------------------------------------------------
# QUERY ENDPOINT
# ------------------------------------------------------------
@app.post("/query")
async def query(q: QueryIn):
    project = agent_instances.get(q.project_id)
    if not project:
        raise HTTPException(status_code=400, detail="Progetto non indicizzato.")

    # 1. Routing
    pipeline = agentic_router(q.question, project)
    
    # 2. Retrieval (Vector Search con Cosine Similarity)
    # Codifica domanda
    query_emb = embedder.encode([q.question], convert_to_numpy=True)
    
    # Calcolo similarità (Dot product su vettori normalizzati = Cosine Similarity)
    # Nota: sentence-transformers genera vettori normalizzati di default
    scores = np.dot(project["embeddings"], query_emb.T).flatten()
    
    # Top-K retrieval (es. prendiamo i migliori 5 chunks)
    k = 5
    top_k_indices = np.argsort(scores)[::-1][:k]
    
    retrieved_context = []
    sources = set()
    
    for idx in top_k_indices:
        chunk_text = project["chunks"][idx]
        meta = project["metas"][idx]
        score = scores[idx]
        
        # Filtro soglia minima di rilevanza
        if score < 0.25: continue
        
        retrieved_context.append(f"--- Documento: {meta['source']} (Tipo: {meta['type']}) ---\n{chunk_text}")
        sources.add(meta["source"])

    context_str = "\n\n".join(retrieved_context)

    # 3. Generation
    system_prompt = f"""
Sei un assistente esperto. Rispondi alla domanda usando SOLO il contesto fornito.
Se il contesto include descrizioni di immagini (OCR o Caption), usale per rispondere a domande visive.
Se la risposta non è nel contesto, dillo chiaramente.

📘 CONTESTO RECUPERATO:
{context_str}

❓ DOMANDA UTENTE:
{q.question}
"""
    
    print(f"[Query] Pipeline: {pipeline} | Retrieved Chunks: {len(retrieved_context)}")
    answer = call_llm(system_prompt, q.model or "gpt-oss-20b")

    return {
        "answer": answer,
        "pipeline": pipeline,
        "sources": list(sources),
        "retrieved_count": len(retrieved_context)
    }

# ------------------------------------------------------------
# STATUS & CORS
# ------------------------------------------------------------
@app.get("/status")
def status():
    return {"status": "ok", "indexed_projects": list(agent_instances.keys())}

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)