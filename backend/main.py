from fastapi import FastAPI, Query, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Dict, Any
from pathlib import Path
import json
import os
import mimetypes
import base64
import time
import uuid, datetime
import requests

app = FastAPI(title="RAG Desktop Backend", version="0.4.2")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = Path(__file__).parent
DB_PATH = DATA_DIR / "projects.json"
CHATS_DIR = DATA_DIR / "chats"
INDEX_STATE_PATH = DATA_DIR / "index_state.json"

# Assicuriamo esistenza cartelle/file
if not DB_PATH.exists(): DB_PATH.write_text("[]", encoding="utf-8")
if not CHATS_DIR.exists(): CHATS_DIR.mkdir(parents=True, exist_ok=True)
if not INDEX_STATE_PATH.exists(): INDEX_STATE_PATH.write_text("{}", encoding="utf-8")

# ------------------------------------------------------------
# CONFIGURAZIONE MODELLI
# ------------------------------------------------------------
class Project(BaseModel):
    id: int
    name: str = Field(..., min_length=1)
    folder_path: str

class ProjectIn(BaseModel):
    name: str = Field(..., min_length=1)
    folder_path: str

class ChatIn(BaseModel):
    project_id: int
    model: str
    prompt: str

TEXT_EXTS = {
    ".txt", ".md", ".csv", ".json", ".py", ".js", ".ts",
    ".tsx", ".jsx", ".log", ".ini", ".yaml", ".yml", ".html", ".css"
}
PREVIEWABLE_B64 = {".png", ".jpg", ".jpeg", ".pdf"}

# ------------------------------------------------------------
# GESTIONE PROGETTI
# ------------------------------------------------------------
def load_projects() -> List[Project]:
    try:
        raw = json.loads(DB_PATH.read_text(encoding="utf-8"))
        return [Project(**p) for p in raw]
    except Exception:
        return []

def save_projects(projects: List[Project]) -> None:
    DB_PATH.write_text(
        json.dumps([p.dict() for p in projects], ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

def next_id(projects: List[Project]) -> int:
    return (max((p.id for p in projects), default=0) + 1)

def normalize_folder(p: str) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(p))).resolve()

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/projects", response_model=List[Project])
def list_projects():
    return load_projects()

@app.post("/projects", response_model=Project)
def create_project(p: ProjectIn):
    projects = load_projects()
    folder = normalize_folder(p.folder_path)
    if not folder.exists() or not folder.is_dir():
        raise HTTPException(status_code=400, detail="La cartella indicata non esiste o non è una directory.")
    new_proj = Project(id=next_id(projects), name=p.name.strip(), folder_path=str(folder))
    projects.append(new_proj)
    save_projects(projects)
    return new_proj

# ------------------------------------------------------------
# GESTIONE FILE E ALBERO
# ------------------------------------------------------------
@app.get("/projects/{pid}/files")
def list_files(pid: int):
    projects = load_projects()
    proj = next((x for x in projects if x.id == pid), None)
    if not proj:
        raise HTTPException(status_code=404, detail="Progetto non trovato.")
    folder = normalize_folder(proj.folder_path)
    if not folder.exists() or not folder.is_dir():
        return {"files": []}
    files: List[str] = []
    for entry in folder.iterdir():
        try:
            if entry.is_file() and not entry.name.startswith("."):
                files.append(str(entry))
        except Exception:
            continue
    return {"files": files}

def build_tree(root: Path) -> Dict[str, Any]:
    """Crea albero ricorsivo ignorando nascosti"""
    node = {
        "name": root.name,
        "path": str(root),
        "type": "dir" if root.is_dir() else "file",
        "size": root.stat().st_size if root.is_file() else None,
        "children": []
    }
    if root.is_dir():
        try:
            for entry in sorted(root.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
                if entry.name.startswith(".") or entry.name == "__pycache__" or entry.name == ".agent_rag_store":
                    continue
                if entry.is_dir():
                    node["children"].append(build_tree(entry))
                else:
                    node["children"].append({
                        "name": entry.name,
                        "path": str(entry.resolve()),
                        "type": "file",
                        "size": entry.stat().st_size,
                        "children": None
                    })
        except Exception:
            pass
    return node

@app.get("/projects/{pid}/tree")
def get_tree(pid: int):
    projects = load_projects()
    proj = next((x for x in projects if x.id == pid), None)
    if not proj:
        raise HTTPException(status_code=404, detail="Progetto non trovato.")
    root = normalize_folder(proj.folder_path)
    if not root.exists() or not root.is_dir():
        raise HTTPException(status_code=400, detail="Cartella del progetto non valida.")
    return build_tree(root)

@app.delete("/file")
def delete_path(path: str = Query(...), recursive: bool = Query(False)):
    p = Path(path).resolve()
    if not p.exists():
        raise HTTPException(status_code=404, detail="Percorso inesistente.")
    try:
        if p.is_file():
            p.unlink()
        else:
            if recursive:
                for sub in sorted(p.rglob("*"), reverse=True):
                    try:
                        if sub.is_file(): sub.unlink()
                        else: sub.rmdir()
                    except: pass
                p.rmdir()
            else:
                p.rmdir()
        return {"ok": True}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Impossibile eliminare: {e}")

@app.get("/file")
def get_file(path: str = Query(..., description="Percorso assoluto del file da leggere")):
    p = Path(path).resolve()
    if not p.exists() or not p.is_file():
        return {"content": "[File non trovato]"}
    try:
        if p.suffix.lower() in TEXT_EXTS and p.stat().st_size <= 2 * 1024 * 1024:
            return {"content": p.read_text(encoding="utf-8", errors="ignore")}
        else:
            return {"content": "[Anteprima testuale non disponibile. Usa 'Apri con…']"}
    except Exception:
        return {"content": "[Errore lettura file]"}

@app.get("/file/b64")
def get_file_b64(path: str = Query(...)):
    p = Path(path).resolve()
    if not p.exists() or not p.is_file():
        raise HTTPException(status_code=404, detail="File non trovato.")
    ext = p.suffix.lower()
    if ext not in PREVIEWABLE_B64:
        raise HTTPException(status_code=400, detail="Preview base64 non supportata per questo tipo.")
    mime, _ = mimetypes.guess_type(str(p))
    if not mime:
        if ext in {".jpg", ".jpeg"}: mime = "image/jpeg"
        elif ext == ".png": mime = "image/png"
        elif ext == ".pdf": mime = "application/pdf"
        else: mime = "application/octet-stream"
    data = base64.b64encode(p.read_bytes()).decode("ascii")
    return {"mime": mime, "data": data}

@app.post("/chat")
def chat(body: ChatIn):
    return {
        "answer": "Risposta Mock",
        "citations": []
    }

# ------------------------------------------------------------
# RAG PROVIDERS BRIDGE
# ------------------------------------------------------------
RAG_PROVIDERS = {
    #"chroma_ollama": os.getenv("RAG_PROVIDER_CHROMA_OLLAMA", "http://127.0.0.1:8901"),
    #"rag_anything":  os.getenv("RAG_PROVIDER_RANYTHING", "http://127.0.0.1:8902"),
    #"lightrag":      os.getenv("RAG_PROVIDER_LIGHTRAG",      "http://127.0.0.1:8903"),
    #"docling_rag":   os.getenv("RAG_PROVIDER_DOCLING",      "http://127.0.0.1:8904"),
   #"allinone_rag":  os.getenv("RAG_PROVIDER_ALLINONE",      "http://127.0.0.1:8905"),
    "agent_rag":     os.getenv("RAG_PROVIDER_AGENT",      "http://127.0.0.1:8906"),
    #"hybrid_rag":    os.getenv("RAG_PROVIDER_HYBRID", "http://127.0.0.1:8910"),
    "naive_rag":    os.getenv("RAG_PROVIDER_NAIVE", "http://127.0.0.1:8907"),
}

@app.get("/rag/providers")
def rag_providers():
    out = {}
    for name, base in RAG_PROVIDERS.items():
        try:
            r = requests.get(f"{base}/status", timeout=1.5)
            out[name] = {"url": base, "online": r.ok, "info": r.json() if r.ok else None}
        except Exception:
            out[name] = {"url": base, "online": False, "info": None}
    return out

class RAGIndexIn(BaseModel):
    provider: str
    project_id: int
    folder_path: str

@app.post("/rag/index")
def rag_index(body: RAGIndexIn):
    base = RAG_PROVIDERS.get(body.provider)
    if not base:
        raise HTTPException(status_code=400, detail="Provider sconosciuto")
    try:
        r = requests.post(f"{base}/index", json=body.model_dump(), timeout=600)
        return r.json()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Provider offline o errore: {e}")

# ============================================================
# MODIFICA CRITICA QUI SOTTO (Fix 422 Error)
# ============================================================
class RAGQuery(BaseModel):
    provider: str
    project_id: int
    question: str
    model: str | None = None
    top_k: int | None = 4
    max_citations: int | None = 3
    # Prima era Dict[str, str], ora è Dict[str, Any] per accettare liste nei messaggi
    history: List[Dict[str, Any]] = [] 

@app.post("/rag/query")
def rag_query(q: RAGQuery):
    base = RAG_PROVIDERS.get(q.provider)
    if not base:
        raise HTTPException(status_code=400, detail="Provider sconosciuto")

    payload = q.model_dump()
    if not payload.get("model"):
        payload["model"] = "qwen2.5:7b"

    try:
        # Ora payload include history correttamente tipizzata
        r = requests.post(f"{base}/query", json=payload, timeout=120)
        return r.json()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Provider offline o errore: {e}")

# ------------------------------------------------------------
# RAG AUTOMATIC INDEXING STATE
# ------------------------------------------------------------

INDEX_STATE_PATH = DATA_DIR / "index_state.json"
if not INDEX_STATE_PATH.exists():
    INDEX_STATE_PATH.write_text("{}", encoding="utf-8")

def load_index_state():
    try: return json.loads(INDEX_STATE_PATH.read_text(encoding="utf-8"))
    except Exception: return {}

def save_index_state(state: dict):
    INDEX_STATE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

@app.post("/rag/ensure_index")
def ensure_index(provider: str = Body(...), project_id: int = Body(...)):
    projects = load_projects()
    proj = next((x for x in projects if x.id == project_id), None)
    if not proj: raise HTTPException(status_code=404, detail="Progetto non trovato.")
    folder = normalize_folder(proj.folder_path)
    if not folder.exists(): raise HTTPException(status_code=400, detail="Cartella non valida.")
    
    state = load_index_state()
    prov_state = state.get(provider, {})
    last_ts = prov_state.get(str(project_id))
    
    latest_change = max((p.stat().st_mtime for p in folder.rglob('*') if p.is_file() and not p.name.startswith('.')), default=0)
    
    # Provider Intelligenti (gestione interna persistenza)
    SMART_PROVIDERS = ["agent_rag"]
    force_update = (provider in SMART_PROVIDERS)
    files_changed = (not last_ts or latest_change > float(last_ts))

    if force_update or files_changed:
        try:
            base = RAG_PROVIDERS.get(provider)
            if not base: raise HTTPException(status_code=400, detail="Provider sconosciuto.")
            r = requests.post(f"{base}/index", json={
                "provider": provider,
                "project_id": project_id,
                "folder_path": str(folder)
            }, timeout=600)
            if r.ok:
                prov_state[str(project_id)] = str(time.time())
                state[provider] = prov_state
                save_index_state(state)
            return {"reindexed": True, "status": r.json()}
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Errore indicizzazione: {e}")
    else:
        return {"reindexed": False, "status": "Up to date"}

# ------------------------------------------------------------
# CHAT PERSISTENTI
# ------------------------------------------------------------
CHATS_DIR = DATA_DIR / "chats"
CHATS_DIR.mkdir(exist_ok=True)

def _now_iso():
    return datetime.datetime.now().isoformat(timespec="seconds")

class ChatMessage(BaseModel):
    role: str
    content: str
    citations: list | None = None
    metrics: Dict[str, Any] | None = None

class ChatCreateIn(BaseModel):
    project_id: int
    title: str
    model: str | None = None
    provider: str | None = None
    messages: list[ChatMessage] = []

class ChatUpdateIn(BaseModel):
    title: str | None = None
    model: str | None = None
    provider: str | None = None
    messages: list[ChatMessage] | None = None

def _chat_path(cid: str) -> Path:
    return CHATS_DIR / f"{cid}.json"

def _read_chat(cid: str) -> dict:
    p = _chat_path(cid)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Chat non trovata")
    return json.loads(p.read_text(encoding="utf-8"))

def _write_chat(obj: dict):
    p = _chat_path(obj["id"])
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")

@app.get("/projects/{pid}/chats")
def list_chats(pid: int):
    out = []
    for f in CHATS_DIR.glob("*.json"):
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
            if j.get("project_id") == pid:
                out.append({
                    "id": j["id"],
                    "title": j["title"],
                    "model": j.get("model"),
                    "provider": j.get("provider"),
                    "created_at": j.get("created_at"),
                    "updated_at": j.get("updated_at"),
                    "messages_count": len(j.get("messages", []))
                })
        except Exception: continue
    out.sort(key=lambda x: x.get("updated_at") or "", reverse=True)
    return out

@app.get("/chats/{cid}")
def get_chat(cid: str):
    return _read_chat(cid)

@app.post("/chats")
def create_chat(body: ChatCreateIn):
    projects = load_projects()
    if not any(p.id == body.project_id for p in projects):
        raise HTTPException(status_code=404, detail="Progetto non trovato")

    cid = uuid.uuid4().hex
    obj = {
        "id": cid,
        "project_id": body.project_id,
        "title": body.title.strip() or "Senza titolo",
        "model": body.model,
        "provider": body.provider,
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
        "messages": [m.model_dump() for m in body.messages]
    }
    _write_chat(obj)
    return {"id": cid}

@app.post("/chats/save_legacy")
def save_chat_legacy(data: Dict[str, Any]):
    from datetime import datetime
    fname = f"chat_{data.get('project_id', 'x')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    payload = {
        "title": data.get("title", "Senza titolo"),
        "project_id": data.get("project_id"),
        "rag_provider": data.get("rag_provider"),
        "model": data.get("model"),
        "messages": data.get("messages", []),
        "created_at": datetime.now().isoformat()
    }
    with open(CHATS_DIR / fname, "w", encoding="utf-8") as f:
        import json
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return {"ok": True, "file": fname}

@app.put("/chats/{cid}")
def update_chat(cid: str, body: ChatUpdateIn):
    obj = _read_chat(cid)
    if body.title is not None: obj["title"] = body.title.strip() or obj["title"]
    if body.model is not None: obj["model"] = body.model
    if body.provider is not None: obj["provider"] = body.provider
    if body.messages is not None: obj["messages"] = [m.model_dump() for m in body.messages]
    obj["updated_at"] = _now_iso()
    _write_chat(obj)
    return {"ok": True}

@app.delete("/chats/{cid}")
def delete_chat(cid: str):
    p = _chat_path(cid)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Chat non trovata")
    p.unlink()
    return {"ok": True}