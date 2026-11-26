"""
Naive RAG Provider — v2.0 (Baseline per confronto sperimentale)
===============================================================
Baseline volutamente "naive": nessun planner, nessun BM25, nessun reranker,
top-k fisso, sola similarità coseno. L'ingestion è identica ad Agent RAG
(stesso parser, stesso embedder) così il confronto misura SOLO la pipeline
di retrieval/reasoning, a parità di dati.

Fix rispetto alla v1:
  - embedder multilingue configurabile (default: intfloat/multilingual-e5-small)
  - embedding normalizzati (dot product == cosine similarity)
  - lazy-load dello store da disco: sopravvive ai riavvii
  - endpoint sincroni (niente blocking dell'event loop)
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
from dotenv import load_dotenv
import os, io, base64, time, json, requests
import numpy as np
import psutil

from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from PIL import Image
import pytesseract
import docx
import torch

from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions

# ------------------------------------------------------------
# CONFIGURAZIONE
# ------------------------------------------------------------
load_dotenv()
OLLAMA = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
DEFAULT_LLM = os.getenv("DEFAULT_LLM", "qwen2.5:7b")
EMBED_MODEL = os.getenv("EMBED_MODEL", "intfloat/multilingual-e5-small")
VISION_MODEL = os.getenv("VISION_MODEL", "")
DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).parent)).resolve()
FIXED_TOP_K = int(os.getenv("NAIVE_TOP_K", "15"))

app = FastAPI(title="RAG Provider - Naive Baseline", version="2.0.0")
memory_cache: dict = {}

def get_system_metrics():
    process = psutil.Process(os.getpid())
    mem_info = process.memory_info()
    metrics = {
        "cpu_percent": psutil.cpu_percent(interval=None),
        "ram_used_mb": round(mem_info.rss / 1024 / 1024, 2),
        "gpu_info": "Not Available",
    }
    if torch.backends.mps.is_available():
        metrics["gpu_info"] = "MPS (Apple Silicon) Active"
    elif torch.cuda.is_available():
        metrics["gpu_info"] = {
            "allocated_mb": round(torch.cuda.memory_allocated() / 1024 / 1024, 2),
            "reserved_mb": round(torch.cuda.memory_reserved() / 1024 / 1024, 2),
        }
    return metrics

# ------------------------------------------------------------
# MODELLI
# ------------------------------------------------------------
print(f"[Init Naive] Embedder: {EMBED_MODEL}")
embedder = SentenceTransformer(EMBED_MODEL)
IS_E5 = "e5" in EMBED_MODEL.lower()

blip_processor, blip_model = None, None
if not VISION_MODEL:
    try:
        from transformers import BlipProcessor, BlipForConditionalGeneration
        blip_processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
        blip_model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")
    except Exception as e:
        print(f"[Init Naive] ⚠️ BLIP non caricato: {e}")

def embed_queries(texts):
    if IS_E5:
        texts = [f"query: {t}" for t in texts]
    return embedder.encode(texts, convert_to_numpy=True, normalize_embeddings=True)

def embed_passages(texts):
    if IS_E5:
        texts = [f"passage: {t}" for t in texts]
    return embedder.encode(texts, convert_to_numpy=True, normalize_embeddings=True)

# ------------------------------------------------------------
# INPUT MODELS
# ------------------------------------------------------------
class IndexIn(BaseModel):
    project_id: int
    folder_path: str

class QueryIn(BaseModel):
    project_id: int
    question: str
    model: str | None = None
    history: list[dict] = []

# ------------------------------------------------------------
# STORAGE + REGISTRY (lazy-load, come Agent RAG)
# ------------------------------------------------------------
STORE_DIR_NAME = ".naive_rag_store"
REGISTRY_PATH = DATA_DIR / "projects_registry.json"

def _load_registry() -> dict:
    try:
        return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _save_registry(reg: dict):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    REGISTRY_PATH.write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")

def get_store_paths(root_path: Path):
    store_dir = root_path / STORE_DIR_NAME
    store_dir.mkdir(exist_ok=True)
    return {
        "meta": store_dir / "store_meta.json",
        "manifest": store_dir / "manifest.json",
        "chunks": store_dir / "chunks.json",
        "embeddings": store_dir / "embeddings.npy",
    }

def load_project_data(root_path: Path):
    paths = get_store_paths(root_path)
    empty = {"manifest": {}, "chunks": [], "embeddings": None}
    if not (paths["manifest"].exists() and paths["chunks"].exists() and paths["embeddings"].exists()):
        return empty
    try:
        meta = json.loads(paths["meta"].read_text(encoding="utf-8")) if paths["meta"].exists() else {}
        if meta.get("embed_model") != EMBED_MODEL:
            print("[Storage Naive] Embedder cambiato: re-index completo.")
            return empty
        manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
        chunks = json.loads(paths["chunks"].read_text(encoding="utf-8"))
        embeddings = np.load(paths["embeddings"])
        return {"manifest": manifest, "chunks": chunks, "embeddings": embeddings}
    except Exception:
        return empty

def save_project_data(root_path: Path, manifest, chunks, embeddings):
    paths = get_store_paths(root_path)
    paths["meta"].write_text(json.dumps({"embed_model": EMBED_MODEL}), encoding="utf-8")
    paths["manifest"].write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    paths["chunks"].write_text(json.dumps(chunks, indent=2, ensure_ascii=False), encoding="utf-8")
    np.save(paths["embeddings"], embeddings if embeddings is not None and len(embeddings) > 0 else np.array([]))

def cache_project(pid: int, root: Path, chunks, embeddings):
    memory_cache[pid] = {"chunks": chunks, "embeddings": embeddings, "root": str(root)}
    reg = _load_registry()
    reg[str(pid)] = str(root)
    _save_registry(reg)

def get_project(pid: int):
    if pid in memory_cache:
        return memory_cache[pid]
    root_str = _load_registry().get(str(pid))
    if not root_str or not Path(root_str).exists():
        return None
    data = load_project_data(Path(root_str))
    if not data["chunks"]:
        return None
    cache_project(pid, Path(root_str), data["chunks"], data["embeddings"])
    return memory_cache[pid]

# ------------------------------------------------------------
# LLM + VISION (ingestion identica ad Agent per equità)
# ------------------------------------------------------------
def call_llm(prompt: str, model: str):
    try:
        r = requests.post(
            f"{OLLAMA}/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=300,
        )
        r.raise_for_status()
        data = r.json()
        return {
            "text": data.get("response", "").strip(),
            "input_tokens": data.get("prompt_eval_count", 0),
            "output_tokens": data.get("eval_count", 0),
        }
    except Exception as e:
        return {"text": f"[Errore LLM: {e}]", "input_tokens": 0, "output_tokens": 0}

def caption_image(pil_image: Image.Image) -> str:
    if VISION_MODEL:
        try:
            buf = io.BytesIO()
            pil_image.convert("RGB").save(buf, format="JPEG", quality=85)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            r = requests.post(
                f"{OLLAMA}/api/generate",
                json={
                    "model": VISION_MODEL,
                    "prompt": "Descrivi questa immagine in italiano in modo dettagliato e fattuale. Massimo 100 parole.",
                    "images": [b64],
                    "stream": False,
                },
                timeout=180,
            )
            r.raise_for_status()
            return r.json().get("response", "").strip()
        except Exception as e:
            print(f"   [Vision Naive] ⚠️ VLM fallito: {e}")
    if blip_model is not None:
        try:
            inputs = blip_processor(pil_image.convert("RGB"), return_tensors="pt")
            out = blip_model.generate(**inputs, max_new_tokens=80)
            return blip_processor.decode(out[0], skip_special_tokens=True)
        except Exception:
            pass
    return ""

def process_pdf_docling_with_images(file_path: Path) -> str:
    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = True
    pipeline_options.do_table_structure = True
    pipeline_options.generate_picture_images = True
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)}
    )
    result = converter.convert(file_path)
    full_text = result.document.export_to_markdown()
    captions = []
    for element, _ in result.document.iterate_items():
        if getattr(element, "label", None) in ("picture", "figure"):
            image_ref = getattr(element, "image", None)
            image_pil = getattr(image_ref, "pil_image", None) if image_ref else None
            if image_pil:
                cap = caption_image(image_pil)
                if cap:
                    captions.append(f"\n> [IMMAGINE: {cap}]\n")
    return full_text + "\n".join(captions)

def process_image_hybrid(file_path: Path):
    ocr_text, caption = "", ""
    try:
        raw_image = Image.open(file_path).convert("RGB")
        try:
            ocr_text = pytesseract.image_to_string(raw_image, lang="ita+eng")
        except Exception:
            pass
        caption = caption_image(raw_image)
    except Exception:
        pass
    return f"Image: {file_path.name}\nDesc: {caption}\nOCR: {ocr_text}", caption

def process_docx(file_path: Path) -> str:
    try:
        doc = docx.Document(file_path)
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except Exception:
        return ""

# ------------------------------------------------------------
# INDEXING
# ------------------------------------------------------------
@app.post("/index")
def index_folder(payload: IndexIn):
    t_start_total = time.time()
    root = Path(payload.folder_path).expanduser().resolve()
    if not root.exists():
        raise HTTPException(400, "Cartella non valida")

    data = load_project_data(root)
    old_manifest = data["manifest"]
    current_chunks = data["chunks"]
    current_embeddings = data["embeddings"]

    disk_files = {
        f.name: f.stat().st_mtime
        for f in root.glob("*")
        if f.is_file() and not f.name.startswith(".") and f.name != STORE_DIR_NAME
    }

    to_process, to_delete = [], []
    for fname in old_manifest:
        if fname not in disk_files:
            to_delete.append(fname)
    for fname, mtime in disk_files.items():
        if fname not in old_manifest:
            to_process.append(fname)
        elif mtime > old_manifest[fname]:
            to_delete.append(fname)
            to_process.append(fname)

    if not to_process and not to_delete:
        cache_project(payload.project_id, root, current_chunks, current_embeddings)
        return {"ok": True, "msg": "Up to date", "processed": 0, "total_chunks": len(current_chunks)}

    if to_delete:
        keep = [i for i, c in enumerate(current_chunks) if c["meta"]["source"] not in to_delete]
        current_chunks = [current_chunks[i] for i in keep]
        current_embeddings = (
            current_embeddings[keep]
            if current_embeddings is not None and len(current_embeddings) > 0
            else np.array([])
        )
        for fname in to_delete:
            old_manifest.pop(fname, None)

    t_ingest_start = time.time()
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    new_chunks_data = []

    for fname in to_process:
        file_path = root / fname
        ext = file_path.suffix.lower()
        content, file_type = "", "unknown"

        if ext == ".pdf":
            content = process_pdf_docling_with_images(file_path)
            file_type = "pdf"
        elif ext in (".png", ".jpg", ".jpeg", ".bmp", ".dng"):
            content, _cap = process_image_hybrid(file_path)
            file_type = "image"
        elif ext == ".docx":
            content = process_docx(file_path)
            file_type = "docx"
        elif ext in (".txt", ".md", ".json", ".js", ".py"):
            try:
                content = file_path.read_text(encoding="utf-8", errors="ignore")
                file_type = "text"
            except Exception:
                pass

        if content.strip():
            pieces = [content] if file_type == "image" else splitter.split_text(content)
            for i, txt in enumerate(pieces):
                new_chunks_data.append({"text": txt, "meta": {"source": fname, "type": file_type, "chunk_id": i}})
        old_manifest[fname] = disk_files[fname]

    t_ingest_end = time.time()

    t_index_start = time.time()
    if new_chunks_data:
        new_embeds = embed_passages([c["text"] for c in new_chunks_data])
        current_chunks = current_chunks + new_chunks_data
        current_embeddings = (
            np.vstack([current_embeddings, new_embeds])
            if current_embeddings is not None and len(current_embeddings) > 0
            else new_embeds
        )
    t_index_end = time.time()

    save_project_data(root, old_manifest, current_chunks, current_embeddings)
    cache_project(payload.project_id, root, current_chunks, current_embeddings)

    return {
        "ok": True,
        "processed": len(to_process),
        "total_chunks": len(current_chunks),
        "benchmark": {
            "ingestion_sec": round(t_ingest_end - t_ingest_start, 4),
            "indexing_sec": round(t_index_end - t_index_start, 4),
            "total_sec": round(time.time() - t_start_total, 4),
        },
    }

# ------------------------------------------------------------
# QUERY (naive: cosine + top-k fisso, nessun agente)
# ------------------------------------------------------------
@app.post("/query")
def query(q: QueryIn):
    t_start = time.time()
    model = q.model or DEFAULT_LLM

    project = get_project(q.project_id)
    if not project:
        raise HTTPException(400, "Progetto non caricato. Esegui /index su Naive.")

    chunks = project["chunks"]
    embeddings = project["embeddings"]
    if not chunks or embeddings is None or len(embeddings) == 0:
        return {"answer": "Progetto vuoto.", "sources": [], "contexts": []}

    t_retrieval_start = time.time()
    q_emb = embed_queries([q.question])[0]
    scores = embeddings @ q_emb  # embedding normalizzati => cosine
    top_indices = np.argsort(scores)[::-1][:FIXED_TOP_K]

    retrieved, sources = [], set()
    for idx in top_indices:
        c = chunks[idx]
        retrieved.append(c)
        sources.add(c["meta"]["source"])
    t_retrieval_end = time.time()

    context_str = "\n\n".join(
        f"--- Doc: {c['meta']['source']} ---\n{c['text']}" for c in retrieved
    ) or "Nessun dato."

    history_str = ""
    for msg in (q.history or [])[-4:]:
        role = "UTENTE" if msg.get("role") == "user" else "ASSISTENTE"
        history_str += f"{role}: {str(msg.get('content', '')).replace(chr(10), ' ')}\n"

    system_prompt = f"""Sei un assistente. Rispondi in italiano usando il contesto.

CONTESTO:
{context_str}

STORICO:
{history_str}

DOMANDA:
{q.question}
"""

    t_gen_start = time.time()
    llm_result = call_llm(system_prompt, model)
    t_gen_end = time.time()

    metrics = get_system_metrics()
    return {
        "answer": llm_result["text"],
        "pipeline": "text_search",
        "sources": sorted(sources),
        "contexts": [c["text"][:2000] for c in retrieved],
        "debug_info": {"retrieved_chunks": len(retrieved)},
        "benchmark": {
            "total_latency_sec": round(time.time() - t_start, 4),
            "routing_latency_sec": 0,  # zero per definizione: nessun agente
            "retrieval_latency_sec": round(t_retrieval_end - t_retrieval_start, 4),
            "generation_latency_sec": round(t_gen_end - t_gen_start, 4),
            "ram_usage_mb": metrics["ram_used_mb"],
            "cpu_percent": metrics["cpu_percent"],
            "input_tokens": llm_result.get("input_tokens", 0),
            "output_tokens": llm_result.get("output_tokens", 0),
        },
    }

@app.get("/status")
def status():
    return {
        "status": "ok (naive)",
        "version": "2.0.0",
        "embed_model": EMBED_MODEL,
        "indexed": list(memory_cache.keys()),
        "telemetry": get_system_metrics(),
    }

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # servizio interno: raggiungibile solo dal backend orchestratore
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
