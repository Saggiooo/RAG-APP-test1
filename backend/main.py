"""
RAG Desktop Backend — Orchestratore v0.5
========================================
Gateway tra frontend e provider RAG. Responsabilità:
  - CRUD progetti e chat persistenti
  - File explorer sicuro (path confinati alle cartelle dei progetti)
  - Bridge verso il motore RAG multi-pipeline (prepare, query, streaming)
  - Lista modelli disponibili su Ollama

Configurazione via env:
  DATA_DIR            dove salvare projects.json / chats / index_state (default: cartella dello script)
  ALLOWED_ORIGINS     origins CORS separate da virgola (default: dev locale + Electron)
  OLLAMA_BASE_URL     per la lista modelli (default: http://127.0.0.1:11434)
  RAG_ENGINE_URL       URL del motore multi-pipeline (default: http://127.0.0.1:8906)
"""

from fastapi import FastAPI, Query, HTTPException, Body, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from typing import List, Dict, Any
from pathlib import Path
import json
import os
import re
import mimetypes
import base64
import time
import uuid, datetime
import requests
from concurrent.futures import ThreadPoolExecutor

app = FastAPI(title="RAG Desktop Backend", version="0.5.0")

# ------------------------------------------------------------
# CORS: configurabile, default = dev locale + Electron (origin "null")
# ------------------------------------------------------------
_default_origins = (
    "http://localhost:5173,http://127.0.0.1:5173,"   # vite dev
    "http://localhost:8080,http://127.0.0.1:8080,"   # frontend docker (nginx), porta di default
    "http://localhost:8081,http://127.0.0.1:8081,"   # frontend docker, porta di fallback se 8080 occupata
    "null"                                            # electron in produzione (file://)
)
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", _default_origins).split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).parent)).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "projects.json"
CHATS_DIR = DATA_DIR / "chats"
INDEX_STATE_PATH = DATA_DIR / "index_state.json"
SETTINGS_PATH = DATA_DIR / "settings.json"

if not DB_PATH.exists(): DB_PATH.write_text("[]", encoding="utf-8")
if not CHATS_DIR.exists(): CHATS_DIR.mkdir(parents=True, exist_ok=True)
if not INDEX_STATE_PATH.exists(): INDEX_STATE_PATH.write_text("{}", encoding="utf-8")
if not SETTINGS_PATH.exists(): SETTINGS_PATH.write_text("{}", encoding="utf-8")

OLLAMA = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")

# Radice dei documenti (deployment Docker): se impostata, il frontend può
# elencare le cartelle disponibili senza dialog nativo (browser mode)
DOCUMENTS_ROOT = os.getenv("DOCUMENTS_ROOT", "")
DOCUMENTS_DISPLAY_ROOT = os.getenv("DOCUMENTS_DISPLAY_ROOT", "").strip()


def display_path(path: Path) -> str:
    """Traduce il mount Docker nel percorso che l'utente vede sul computer."""
    if not DOCUMENTS_ROOT or not DOCUMENTS_DISPLAY_ROOT:
        return str(path)
    try:
        relative = path.resolve().relative_to(Path(DOCUMENTS_ROOT).resolve())
    except ValueError:
        return str(path)
    return str(Path(DOCUMENTS_DISPLAY_ROOT).expanduser() / relative)

# ------------------------------------------------------------
# MODELLI DATI
# ------------------------------------------------------------
class Project(BaseModel):
    id: int
    name: str = Field(..., min_length=1)
    folder_path: str

class ProjectIn(BaseModel):
    name: str = Field(..., min_length=1)
    folder_path: str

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
        json.dumps([p.model_dump() for p in projects], ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

def next_id(projects: List[Project]) -> int:
    return (max((p.id for p in projects), default=0) + 1)

def normalize_folder(p: str) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(p))).resolve()

def ensure_path_in_projects(p: Path) -> Path:
    """SICUREZZA: consente l'accesso solo a path DENTRO le cartelle dei progetti registrati.
    Blocca path traversal e accessi arbitrari al filesystem via API."""
    p = p.resolve()
    for proj in load_projects():
        folder = normalize_folder(proj.folder_path)
        try:
            p.relative_to(folder)
            return p
        except ValueError:
            continue
    raise HTTPException(status_code=403, detail="Accesso negato: il percorso non appartiene a nessun progetto.")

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
# FILE EXPLORER (confinato alle cartelle progetto)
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
    """Albero ricorsivo, ignora nascosti e store RAG."""
    root_stat = root.stat()
    node = {
        "name": root.name,
        "path": str(root),
        "display_path": display_path(root),
        "type": "dir" if root.is_dir() else "file",
        "size": root_stat.st_size if root.is_file() else None,
        "mtime_ns": root_stat.st_mtime_ns,
        "children": []
    }
    if root.is_dir():
        try:
            for entry in sorted(root.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
                if entry.name.startswith(".") or entry.name in ("__pycache__", ".agent_rag_store", ".naive_rag_store"):
                    continue
                if entry.is_dir():
                    node["children"].append(build_tree(entry))
                else:
                    entry_stat = entry.stat()
                    node["children"].append({
                        "name": entry.name,
                        "path": str(entry.resolve()),
                        "display_path": display_path(entry),
                        "type": "file",
                        "size": entry_stat.st_size,
                        "mtime_ns": entry_stat.st_mtime_ns,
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
    p = ensure_path_in_projects(Path(path))
    # vieta la cancellazione della radice di un progetto
    for proj in load_projects():
        if p == normalize_folder(proj.folder_path):
            raise HTTPException(status_code=403, detail="Non puoi eliminare la cartella radice del progetto.")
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
                    except Exception: pass
                p.rmdir()
            else:
                p.rmdir()
        return {"ok": True}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Impossibile eliminare: {e}")

@app.get("/file")
def get_file(path: str = Query(..., description="Percorso del file da leggere (dentro un progetto)")):
    p = ensure_path_in_projects(Path(path))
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
    p = ensure_path_in_projects(Path(path))
    if not p.exists() or not p.is_file():
        raise HTTPException(status_code=404, detail="File non trovato.")
    ext = p.suffix.lower()
    if ext not in PREVIEWABLE_B64:
        raise HTTPException(status_code=400, detail="Preview base64 non supportata per questo tipo.")
    mime, _ = mimetypes.guess_type(str(p))
    if not mime:
        mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".pdf": "application/pdf"}.get(ext, "application/octet-stream")
    data = base64.b64encode(p.read_bytes()).decode("ascii")
    return {"mime": mime, "data": data}

# ------------------------------------------------------------
# BROWSE CARTELLE DOCUMENTI (per il modal "Nuovo progetto" in browser mode)
# ------------------------------------------------------------
@app.get("/browse/documents")
def browse_documents():
    """Elenca SOLO le sottocartelle dirette di DOCUMENTS_ROOT (path fisso da env,
    nessun input utente: niente traversal possibile)."""
    if not DOCUMENTS_ROOT:
        return {"available": False, "root": None, "folders": []}
    root = Path(DOCUMENTS_ROOT).resolve()
    if not root.exists() or not root.is_dir():
        return {"available": False, "root": str(root), "folders": []}
    folders = sorted(
        str(p) for p in root.iterdir()
        if p.is_dir() and not p.name.startswith(".")
    )
    return {"available": True, "root": str(root), "folders": folders}

# ------------------------------------------------------------
# UPLOAD CARTELLA (browser mode: Finder -> upload in DOCUMENTS_ROOT)
# ------------------------------------------------------------
@app.post("/upload/folder")
async def upload_folder(folder_name: str = Form(...), files: list[UploadFile] = File(...)):
    """Riceve i file selezionati dal Finder nel browser e li salva in
    DOCUMENTS_ROOT/<nome-cartella>. Solo basename dei file (niente traversal)."""
    if not DOCUMENTS_ROOT:
        raise HTTPException(400, "Upload non disponibile: DOCUMENTS_ROOT non configurata.")
    safe_name = re.sub(r"[^\w\- ]", "_", folder_name).strip() or "progetto"
    dest = Path(DOCUMENTS_ROOT).resolve() / safe_name
    dest.mkdir(parents=True, exist_ok=True)
    saved = 0
    for f in files:
        fname = Path(f.filename or "").name  # scarta qualunque componente di path
        if not fname or fname.startswith("."):
            continue
        (dest / fname).write_bytes(await f.read())
        saved += 1
    if saved == 0:
        raise HTTPException(400, "Nessun file valido nella cartella selezionata.")
    return {"ok": True, "folder_path": str(dest), "saved": saved}

# ------------------------------------------------------------
# MODELLI OLLAMA DISPONIBILI (per il selettore del frontend)
# ------------------------------------------------------------
def inspect_ollama_model(model_entry: Dict[str, Any]) -> Dict[str, Any]:
    """Verifica che un tag Ollama sia ancora disponibile e generativo.

    ``/api/tags`` conserva anche link cloud ritirati e modelli destinati ai soli
    embedding. ``/api/show`` valida invece il riferimento cloud senza avviare
    una generazione e dichiara le capability effettive del modello.
    """
    name = str(model_entry.get("name") or model_entry.get("model") or "").strip()
    source = "cloud" if (
        model_entry.get("remote_host")
        or model_entry.get("remote_model")
        or name.endswith("-cloud")
    ) else "local"
    result: Dict[str, Any] = {
        "name": name,
        "source": source,
        "available": False,
        "capabilities": [],
    }
    if not name:
        result["reason"] = "invalid_name"
        return result

    try:
        response = requests.post(
            f"{OLLAMA}/api/show",
            json={"model": name},
            timeout=5,
        )
        if response.status_code == 410:
            result["reason"] = "retired"
            return result
        response.raise_for_status()
        show_data = response.json()
        capabilities = show_data.get("capabilities") or model_entry.get("capabilities") or []
        result["capabilities"] = capabilities
        if "completion" not in capabilities:
            result["reason"] = "non_generative"
            return result

        details = show_data.get("details") or model_entry.get("details") or {}
        result.update({
            "available": True,
            "family": details.get("family"),
            "parameter_size": details.get("parameter_size"),
        })
        return result
    except (requests.RequestException, ValueError):
        result["reason"] = "unavailable"
        return result


@app.get("/models")
def list_models():
    try:
        r = requests.get(f"{OLLAMA}/api/tags", timeout=5)
        r.raise_for_status()
        entries = r.json().get("models", [])
        if entries:
            with ThreadPoolExecutor(max_workers=min(8, len(entries))) as executor:
                inspected = list(executor.map(inspect_ollama_model, entries))
        else:
            inspected = []

        available = sorted(
            (model for model in inspected if model["available"]),
            key=lambda model: (model["source"] != "local", model["name"].lower()),
        )
        excluded = sorted(
            (model for model in inspected if not model["available"]),
            key=lambda model: model["name"].lower(),
        )
        return {
            "models": [model["name"] for model in available],
            "model_details": available,
            "excluded_models": excluded,
            "ollama_online": True,
        }
    except Exception:
        return {
            "models": [],
            "model_details": [],
            "excluded_models": [],
            "ollama_online": False,
        }

# ------------------------------------------------------------
# RAG MULTI-PIPELINE ENGINE BRIDGE
# ------------------------------------------------------------
RAG_ENGINE = os.getenv("RAG_ENGINE_URL", "http://127.0.0.1:8906").rstrip("/")

def _engine_json(method: str, path: str, **kwargs):
    try:
        response = requests.request(method, f"{RAG_ENGINE}{path}", **kwargs)
        response.raise_for_status()
        return response.json()
    except requests.HTTPError as exc:
        detail = exc.response.text[:2000] if exc.response is not None else str(exc)
        status = exc.response.status_code if exc.response is not None else 502
        raise HTTPException(status_code=status, detail=f"Errore RAG engine: {detail}") from exc
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"RAG engine offline: {exc}") from exc

@app.get("/rag/pipelines")
def rag_pipelines(project_id: int | None = None):
    params = {"project_id": project_id} if project_id is not None else None
    return _engine_json("GET", "/pipelines", params=params, timeout=5)

@app.get("/rag/providers")
def rag_providers():
    """Compatibilità con frontend/client precedenti: ora esiste un solo engine."""
    try:
        info = _engine_json("GET", "/status", timeout=2)
        return {"pipeline_rag": {"url": RAG_ENGINE, "online": True, "info": info}}
    except HTTPException:
        return {"pipeline_rag": {"url": RAG_ENGINE, "online": False, "info": None}}

# ------------------------------------------------------------
# IMPOSTAZIONI LOCALI (DATA_DIR/settings.json)
# Sistema di prova: la chiave OpenAI viene salvata in chiaro sul disco della
# macchina che esegue il backend, così sopravvive al riavvio dell'app, del
# browser e del container (il volume backend-data è persistente).
# ------------------------------------------------------------
def load_settings() -> dict:
    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_settings(data: dict) -> None:
    SETTINGS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(SETTINGS_PATH, 0o600)
    except OSError:
        pass


def stored_openai_key() -> str:
    """Chiave salvata in locale; usata come fallback se la richiesta non la porta."""
    return str(load_settings().get("openai_api_key") or "").strip()


class OpenAIKeyIn(BaseModel):
    key: str = Field(default="", max_length=512)


@app.get("/settings/openai-key")
def get_openai_key():
    key = stored_openai_key()
    return {"configured": bool(key), "key": key}


@app.put("/settings/openai-key")
def put_openai_key(body: OpenAIKeyIn):
    settings = load_settings()
    key = body.key.strip()
    if key:
        settings["openai_api_key"] = key
    else:
        settings.pop("openai_api_key", None)
    save_settings(settings)
    return {"configured": bool(key)}


@app.delete("/settings/openai-key")
def delete_openai_key():
    settings = load_settings()
    settings.pop("openai_api_key", None)
    save_settings(settings)
    return {"configured": False}


class RAGIndexIn(BaseModel):
    pipeline_id: str | None = None
    provider: str | None = None  # legacy: interpretato come pipeline_id
    project_id: int
    folder_path: str
    prepare_all: bool = False

    def selected_pipeline(self) -> str:
        return self.pipeline_id or self.provider or "dense_naive"

@app.post("/rag/index")
def rag_index(body: RAGIndexIn):
    payload = {
        "project_id": body.project_id,
        "folder_path": body.folder_path,
        "pipeline_id": body.selected_pipeline(),
        "prepare_all": body.prepare_all,
    }
    return _engine_json("POST", "/prepare", json=payload, timeout=1800)

class RAGQuery(BaseModel):
    pipeline_id: str | None = None
    provider: str | None = None  # legacy
    project_id: int
    question: str
    model: str | None = None
    openai_api_key: str | None = Field(default=None, max_length=512)
    top_k: int | None = 4
    max_citations: int | None = 3
    history: List[Dict[str, Any]] = Field(default_factory=list)

    def selected_pipeline(self) -> str:
        return self.pipeline_id or self.provider or "dense_naive"

    def engine_payload(self) -> dict:
        return {
            "pipeline_id": self.selected_pipeline(),
            "project_id": self.project_id,
            "question": self.question,
            "model": self.model,
            "openai_api_key": (self.openai_api_key or "").strip() or stored_openai_key() or None,
            "top_k": self.top_k or 4,
            "history": self.history,
        }

@app.post("/rag/query")
def rag_query(q: RAGQuery):
    return _engine_json("POST", "/query", json=q.engine_payload(), timeout=600)

@app.post("/rag/query/stream")
def rag_query_stream(q: RAGQuery):
    """Proxy NDJSON trasparente verso il motore multi-pipeline."""
    payload = q.engine_payload()

    def relay():
        try:
            r = requests.post(f"{RAG_ENGINE}/query/stream", json=payload, stream=True, timeout=600)
            r.raise_for_status()
            for line in r.iter_lines():
                if line:
                    yield line.decode("utf-8") + "\n"
        except Exception as e:
            yield json.dumps({
                "type": "error",
                "code": "RAG_ENGINE_UNAVAILABLE",
                "message": str(e),
                "retryable": False,
            }, ensure_ascii=False) + "\n"

    return StreamingResponse(relay(), media_type="application/x-ndjson")

# ------------------------------------------------------------
# STATO INDICIZZAZIONE AUTOMATICA
# ------------------------------------------------------------
class EnsureIndexIn(BaseModel):
    pipeline_id: str | None = None
    provider: str | None = None
    project_id: int
    prepare_all: bool = True

    def selected_pipeline(self) -> str:
        return self.pipeline_id or self.provider or "dense_naive"

@app.post("/rag/ensure_index")
def ensure_index(body: EnsureIndexIn):
    projects = load_projects()
    proj = next((x for x in projects if x.id == body.project_id), None)
    if not proj: raise HTTPException(status_code=404, detail="Progetto non trovato.")
    folder = normalize_folder(proj.folder_path)
    if not folder.exists(): raise HTTPException(status_code=400, detail="Cartella non valida.")
    result = _engine_json(
        "POST",
        "/prepare",
        json={
            "project_id": body.project_id,
            "folder_path": str(folder),
            "pipeline_id": body.selected_pipeline(),
            "prepare_all": body.prepare_all,
        },
        timeout=1800,
    )
    changed = bool(
        result.get("processed")
        or result.get("removed")
        or any(
            isinstance(meta, dict) and meta.get("rebuilt")
            for meta in result.get("artifacts", {}).values()
        )
    )
    return {"reindexed": changed, "status": result}

@app.get("/rag/projects/{project_id}/artifacts")
def rag_artifacts(project_id: int):
    return _engine_json("GET", f"/projects/{project_id}/artifacts", timeout=5)

@app.get("/rag/projects/{project_id}/chunks")
def rag_chunks(
    project_id: int,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
    include_text: bool = True,
):
    return _engine_json(
        "GET",
        f"/projects/{project_id}/chunks",
        params={"offset": offset, "limit": limit, "include_text": include_text},
        timeout=10,
    )

@app.get("/rag/projects/{project_id}/documents")
def rag_documents(project_id: int):
    return _engine_json("GET", f"/projects/{project_id}/documents", timeout=10)

@app.get("/rag/projects/{project_id}/documents/{document_id}/structure")
def rag_document_structure(project_id: int, document_id: str):
    return _engine_json(
        "GET",
        f"/projects/{project_id}/documents/{document_id}/structure",
        timeout=30,
    )

@app.get("/rag/projects/{project_id}/visual-elements/{visual_id}/image")
def rag_visual_element_image(project_id: int, visual_id: str):
    """Proxy binario dei crop Docling e delle preview pagina."""
    try:
        upstream = requests.get(
            f"{RAG_ENGINE}/projects/{project_id}/visual-elements/{visual_id}/image",
            timeout=30,
        )
        upstream.raise_for_status()
        return Response(
            content=upstream.content,
            media_type=upstream.headers.get("content-type", "image/jpeg"),
        )
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else 502
        raise HTTPException(status_code=status, detail="Artifact visuale non disponibile") from exc
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

# ------------------------------------------------------------
# CHAT PERSISTENTI
# ------------------------------------------------------------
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
    pipeline_id: str | None = None
    provider: str | None = None  # legacy
    messages: list[ChatMessage] = Field(default_factory=list)

    def selected_pipeline(self) -> str | None:
        return self.pipeline_id or self.provider

class ChatUpdateIn(BaseModel):
    title: str | None = None
    model: str | None = None
    pipeline_id: str | None = None
    provider: str | None = None
    messages: list[ChatMessage] | None = None

    def selected_pipeline(self) -> str | None:
        return self.pipeline_id or self.provider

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
                    "pipeline_id": j.get("pipeline_id") or j.get("provider"),
                    "provider": j.get("pipeline_id") or j.get("provider"),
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
        "pipeline_id": body.selected_pipeline(),
        "provider": body.selected_pipeline(),
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
        "messages": [m.model_dump() for m in body.messages]
    }
    _write_chat(obj)
    return {"id": cid}

@app.put("/chats/{cid}")
def update_chat(cid: str, body: ChatUpdateIn):
    obj = _read_chat(cid)
    if body.title is not None: obj["title"] = body.title.strip() or obj["title"]
    if body.model is not None: obj["model"] = body.model
    selected_pipeline = body.selected_pipeline()
    if selected_pipeline is not None:
        obj["pipeline_id"] = selected_pipeline
        obj["provider"] = selected_pipeline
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
