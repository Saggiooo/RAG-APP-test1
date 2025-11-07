from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pathlib import Path
import os, requests, time
from dotenv import load_dotenv
from indexer import ChromaIndexer

# ------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------
load_dotenv()

OLLAMA = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
EMBED_MODEL = os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
CHROMA_DIR = os.getenv("CHROMA_DIR", ".chroma")

app = FastAPI(title="RAG Provider - Chroma+Ollama", version="0.2.0")
indexer = ChromaIndexer(CHROMA_DIR, EMBED_MODEL)

# ------------------------------------------------------------
# MODELLI
# ------------------------------------------------------------
class IndexIn(BaseModel):
    project_id: int
    folder_path: str

class QueryIn(BaseModel):
    provider: str | None = None  # compatibilità con proxy
    project_id: int
    question: str
    model: str | None = None     # 👈 AGGIUNTO campo modello
    top_k: int | None = 4
    max_citations: int | None = 3

# ------------------------------------------------------------
# STATUS
# ------------------------------------------------------------
@app.get("/status")
def status():
    """Ritorna lo stato del provider e se Ollama è online."""
    try:
        r = requests.get(f"{OLLAMA}/api/tags", timeout=1.5)
        online = r.ok
    except Exception:
        online = False
    return {
        "engine": "chroma+ollama",
        "embed_model": EMBED_MODEL,
        "ollama": {"base": OLLAMA, "online": online}
    }

# ------------------------------------------------------------
# INDEX
# ------------------------------------------------------------
@app.post("/index")
def index_folder(payload: IndexIn):
    """Indicizza ricorsivamente tutti i file testuali nella cartella."""
    root = Path(payload.folder_path).expanduser()
    if not root.exists() or not root.is_dir():
        raise HTTPException(status_code=400, detail=f"Cartella non valida: {root}")
    n = indexer.index_folder(payload.project_id, str(root))
    return {"ok": True, "chunks": n, "project_id": payload.project_id}

# ------------------------------------------------------------
# LLM CALL
# ------------------------------------------------------------
def call_ollama(prompt: str, model: str = "qwen2.5:7b") -> str:
    """Chiama Ollama con un prompt e ritorna la risposta del modello."""
    print(f"[DEBUG] → Sto chiamando il modello: {model}")  # 👈 aggiungi questo log
    try:
        r = requests.post(
            f"{OLLAMA}/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=120,
        )
        r.raise_for_status()
        data = r.json()
        return data.get("response", "").strip()
    except Exception as e:
        print(f"[ERROR] → {e}")
        return f"[LLM error: {e}]"


# ------------------------------------------------------------
# QUERY
# ------------------------------------------------------------
@app.post("/query")
def query(payload: QueryIn):
    """
    Recupera i chunk più rilevanti e interroga Ollama con un prompt contestuale.
    Mostra solo i file effettivamente inclusi nel CONTEXT (dedup + max_citations).
    """
    top_k = payload.top_k or 4
    max_cit = payload.max_citations or 3

    # 1️⃣ Retrieve
    hits = indexer.retrieve(payload.project_id, payload.question, top_k)
    if not hits:
        return {"answer": "Nessun documento rilevante trovato.", "citations": []}

    # 2️⃣ Costruisci il context
    context_parts = []
    used_files = []
    for h in hits:
        f = h["meta"]["file"]
        if f not in used_files:
            used_files.append(f)
        context_parts.append(f"---\nFile: {f}\n{h['text']}\n")
    context = "\n".join(context_parts)

    # 3️⃣ Prompt chiaro e “strettamente contestuale”
    prompt = f"""Sei un assistente esperto.
Rispondi alla domanda basandoti SOLO sul CONTEXT fornito qui sotto.
Se la risposta non è nel context, rispondi "Non presente nei documenti."

CONTEXT:
{context}

DOMANDA: {payload.question}
"""

    # 4️⃣ Chiama LLM con modello scelto
    model_name = payload.model or "qwen2.5:7b"   # 👈 fallback se non viene passato
    answer = call_ollama(prompt, model=model_name)

    # 5️⃣ Dedup + limit citazioni
    citations = []
    seen = set()
    for h in hits:
        f = h["meta"]["file"]
        if f in seen:
            continue
        seen.add(f)
        citations.append({"file": f, "score": h.get("distance", None)})
        if len(citations) >= max_cit:
            break

    # 6️⃣ Ritorna risultato
    return {
        "answer": answer,
        "model_used": model_name,   # 👈 utile per debug frontend
        "citations": citations,
        "used_files": used_files[:max_cit],
        "context_chars": len(context),
        "timestamp": time.time(),
    }

# ------------------------------------------------------------
# DEBUG
# ------------------------------------------------------------
@app.get("/debug/stats")
def debug_stats(project_id: int):
    """Mostra quanti documenti sono indicizzati per un progetto."""
    col = indexer.client.get_or_create_collection(indexer._collection_name(project_id))
    try:
        count = col.count()
    except Exception:
        data = col.get(include=["documents"])
        count = len(data.get("ids", []))
    return {"project_id": project_id, "count": count}
