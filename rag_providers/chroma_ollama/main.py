from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pathlib import Path
import os, requests
from dotenv import load_dotenv
from indexer import ChromaIndexer

load_dotenv()

OLLAMA = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
EMBED_MODEL = os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
CHROMA_DIR = os.getenv("CHROMA_DIR", ".chroma")

app = FastAPI(title="RAG Provider - Chroma+Ollama", version="0.1.0")
indexer = ChromaIndexer(CHROMA_DIR, EMBED_MODEL)

class IndexIn(BaseModel):
    project_id: int
    folder_path: str

class QueryIn(BaseModel):
    provider: str | None = None  # ignorato; per compat con proxy
    project_id: int
    question: str
    top_k: int | None = 4

@app.get("/status")
def status():
    try:
        r = requests.get(f"{OLLAMA}/api/tags", timeout=1.5)
        online = r.ok
    except Exception:
        online = False
    return {"engine": "chroma+ollama", "embed_model": EMBED_MODEL, "ollama": {"base": OLLAMA, "online": online}}

@app.post("/index")
def index_folder(payload: IndexIn):
    root = Path(payload.folder_path).expanduser()
    if not root.exists() or not root.is_dir():
        raise HTTPException(status_code=400, detail="Cartella non valida")
    n = indexer.index_folder(payload.project_id, str(root))
    return {"ok": True, "chunks": n}

def call_ollama(prompt: str, model: str = "qwen2.5:7b") -> str:
    try:
        r = requests.post(f"{OLLAMA}/api/generate", json={"model": model, "prompt": prompt, "stream": False}, timeout=120)
        r.raise_for_status()
        data = r.json()
        return data.get("response", "")
    except Exception as e:
        return f"[LLM error: {e}]"

@app.post("/query")
def query(payload: QueryIn):
    hits = indexer.retrieve(payload.project_id, payload.question, payload.top_k or 4)
    context = ""
    for h in hits:
        context += f"\n---\nFile: {h['meta']['file']}\n{h['text']}\n"
    prompt = f"""You are a helpful assistant. Answer the user's question using ONLY the following context.

Context:
{context}

Question: {payload.question}

If the answer is not in the context, say you don't know.
"""
    answer = call_ollama(prompt)
    citations = [{"file": h["meta"]["file"], "score": h["distance"]} for h in hits]
    return {"answer": answer, "citations": citations}
