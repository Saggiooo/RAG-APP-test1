from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pathlib import Path
import os, time, traceback, inspect, requests, asyncio
from dotenv import load_dotenv
from raganything import RAGAnything
from sentence_transformers import SentenceTransformer
from fastapi.middleware.cors import CORSMiddleware

# =========================
# CONFIG & APP
# =========================
load_dotenv()
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

OLLAMA = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
EMBED_MODEL = os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

app = FastAPI(title="RAG Provider - RAGAnything (FAST)", version="0.9.0")
rag_instances: dict[int, RAGAnything] = {}

RAG_STORAGE_DIR = Path("./rag_storage").resolve()
RAG_STORAGE_DIR.mkdir(exist_ok=True)

# =========================
# ASYNC HELPERS
# =========================
async def _maybe_await(fn, *args, **kwargs):
    """Esegue fn sia che sia sync che async."""
    if inspect.iscoroutinefunction(fn):
        return await fn(*args, **kwargs)
    res = fn(*args, **kwargs)
    if inspect.isawaitable(res):
        return await res
    return res

# =========================
# ASYNC LLM (OLLAMA)
# =========================
class AsyncOllamaLLM:
    """
    Wrapper asincrono per Ollama compatibile con RAGAnything/LightRAG.
    Usa requests in thread per non bloccare l'event loop.
    """
    def __init__(self, default_model: str = "qwen2.5:7b"):
        self.default_model = default_model
        # Attributi che alcune versioni usano per caching/hashing
        self.func = self.__call__
        self.__name__ = "AsyncOllamaLLM"

    async def __call__(self, prompt: str, model: str | None = None, **kwargs) -> str:
        use_model = model or self.default_model

        # Evita kwargs che creano problemi di hashing/caching
        safe_kwargs = {k: v for k, v in kwargs.items() if k not in ("hashing_kv", "func")}

        def _call():
            try:
                r = requests.post(
                    f"{OLLAMA}/api/generate",
                    json={"model": use_model, "prompt": prompt, "stream": False, **safe_kwargs},
                    timeout=120,
                )
                r.raise_for_status()
                return (r.json().get("response") or "").strip()
            except Exception as e:
                return f"[LLM error: {e}]"

        return await asyncio.to_thread(_call)

# =========================
# ASYNC EMBEDDER (ST)
# =========================
class AsyncSTEmbedder:
    """
    Wrapper asincrono per SentenceTransformer.
    - espone .embedding_dim
    - __call__ async → list[list[float]]
    """
    def __init__(self, model: SentenceTransformer):
        self.model = model
        self.embedding_dim = model.get_sentence_embedding_dimension()
        # Attributi per compatibilità con cache
        self.func = self.__call__
        self.__name__ = "AsyncSTEmbedder"

    async def __call__(self, texts):
        if isinstance(texts, str):
            texts = [texts]

        def _encode():
            # normalize_embeddings=True spesso migliora la stabilità
            vecs = self.model.encode(texts, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
            try:
                return vecs.tolist()
            except Exception:
                return vecs

        return await asyncio.to_thread(_encode)

# =========================
# MODELLI INPUT
# =========================
class IndexIn(BaseModel):
    project_id: int
    folder_path: str

class QueryIn(BaseModel):
    project_id: int
    question: str
    top_k: int | None = 4
    max_citations: int | None = 3

# =========================
# STATUS
# =========================
@app.get("/status")
def status():
    try:
        r = requests.get(f"{OLLAMA}/api/tags", timeout=1.5)
        online = r.ok
    except Exception:
        online = False
    return {
        "engine": "rag_anything",
        "ollama_online": online,
        "projects": list(rag_instances.keys())
    }

# =========================
# INDEX
# =========================
@app.post("/index")
async def index_folder(payload: IndexIn):
    """
    Indicizza i file della cartella per il progetto dato.
    Modalità FAST: parser generico testuale (no MinerU).
    """
    root = Path(payload.folder_path).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise HTTPException(status_code=400, detail=f"Cartella non valida: {root}")

    print(f"\n[RAGAnything] 🚀 Indicizzazione progetto {payload.project_id}")
    print(f"[RAGAnything] Cartella: {root}")

    try:
        # Embedder + LLM
        base_embedder = SentenceTransformer(EMBED_MODEL)
        embedder = AsyncSTEmbedder(base_embedder)
        llm_wrapper = AsyncOllamaLLM()

        # Istanza RAG
        rag = RAGAnything(
            llm_model_func=llm_wrapper,  # async
            embedding_func=embedder,     # async + embedding_dim
        )

        # Forza FAST MODE: niente MinerU, solo testo
        working_dir = (RAG_STORAGE_DIR / f"project_{payload.project_id}").resolve()
        working_dir.mkdir(parents=True, exist_ok=True)
        rag.update_config(
            working_dir=str(working_dir),
            parser="generic",
            parse_method="text",
            multimodal_config={"image": True, "table": False, "equation": False}, # attivo o disattivo immagini
        )

        # Filtra file indicizzabili ed evita nascosti
        ALLOWED_EXT = {".txt", ".md", ".pdf", ".csv"}
        files = [
            f for f in root.glob("**/*")
            if f.is_file()
            and f.suffix.lower() in ALLOWED_EXT
            and not any(p.name.startswith('.') for p in f.parents)
        ]
        if not files:
            raise HTTPException(status_code=400, detail="Nessun file valido trovato (.txt/.md/.pdf/.csv).")

        print(f"[RAGAnything] File trovati: {[f.name for f in files]}")

        # Parsing + init LightRAG
        await _maybe_await(rag.process_folder_complete, str(root))
        await _maybe_await(rag._ensure_lightrag_initialized)

        rag_instances[payload.project_id] = rag

        print(f"[RAGAnything] ✅ Indicizzazione completata ({len(files)} file).")
        return {"ok": True, "indexed_files": len(files), "project_id": payload.project_id}

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Errore durante indicizzazione: {e}")

# =========================
# QUERY
# =========================
@app.post("/query")
async def query(q: QueryIn):
    """
    Esegue una query sul progetto specificato usando l'istanza RAG indicizzata.
    Usa aquery(top_k=...) e normalizza l'output.
    """
    rag = rag_instances.get(q.project_id)
    if not rag:
        raise HTTPException(status_code=400, detail="Nessun indice caricato per questo progetto. Esegui prima /index.")

    try:
        print(f"\n[RAGAnything] ❓ Domanda: {q.question}")

        # Assicura LightRAG inizializzato
        await _maybe_await(rag._ensure_lightrag_initialized)

        # Preferisci metodo async ufficiale
        top_k = q.top_k or 4
        res = await rag.aquery(q.question, top_k=top_k)

        # Normalizza risultato
        answer: str
        citations = []
        if isinstance(res, dict):
            answer = (res.get("answer") or "").strip()
            citations_raw = res.get("citations") or []
            seen = set()
            for c in citations_raw:
                f = c.get("file") if isinstance(c, dict) else str(c)
                if f and f not in seen:
                    seen.add(f)
                    citations.append({"file": f})
        else:
            answer = (str(res) if res is not None else "").strip()

        if not answer:
            return {
                "answer": "Nessuna risposta trovata nei documenti indicizzati.",
                "citations": [],
                "context_used": 0,
                "timestamp": time.time(),
            }

        return {
            "answer": answer,
            "citations": citations,
            "context_used": len(citations),
            "timestamp": time.time(),
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Errore query: {e}")

# =========================
# CORS
# =========================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
