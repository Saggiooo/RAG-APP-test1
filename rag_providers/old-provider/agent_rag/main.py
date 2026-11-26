"""
Agent RAG Provider — v4.0 "Thesis Edition"
==========================================
Pipeline RAG agentica con:
  - Embedding multilingue normalizzato (default: intfloat/multilingual-e5-small)
  - Retrieval ibrido: Dense (cosine) + BM25, fusi con Reciprocal Rank Fusion
  - Reranking con Cross-Encoder multilingue
  - Planner agentico con structured output JSON (query decomposition + top-k adattivo)
  - Loop di self-check: se il contesto è insufficiente, riformula la query e riprova
  - Chunking structure-aware (Markdown header) sui documenti Docling
  - Captioning immagini via VLM Ollama (fallback BLIP)
  - Web search via DDGS (DuckDuckGo)
  - Risposte in streaming NDJSON (/query/stream)
  - Persistenza incrementale su disco + lazy-load (sopravvive ai riavvii)
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from pathlib import Path
from dotenv import load_dotenv
import os, re, time, json, base64, io, requests
import numpy as np
import psutil

from langchain_text_splitters import RecursiveCharacterTextSplitter, MarkdownHeaderTextSplitter
from sentence_transformers import SentenceTransformer, CrossEncoder
from rank_bm25 import BM25Okapi
from PIL import Image
import pytesseract
import docx
import torch

from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions

try:
    from ddgs import DDGS  # nuovo nome del pacchetto duckduckgo-search
except ImportError:
    from duckduckgo_search import DDGS  # fallback per ambienti vecchi

# ------------------------------------------------------------
# CONFIGURAZIONE (tutta via variabili d'ambiente)
# ------------------------------------------------------------
load_dotenv()
OLLAMA = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
DEFAULT_LLM = os.getenv("DEFAULT_LLM", "qwen2.5:7b")
EMBED_MODEL = os.getenv("EMBED_MODEL", "intfloat/multilingual-e5-small")
RERANKER_MODEL = os.getenv("RERANKER_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")
RERANK_ENABLED = os.getenv("RERANK_ENABLED", "1") == "1"
RERANK_CANDIDATES = int(os.getenv("RERANK_CANDIDATES", "24"))
VISION_MODEL = os.getenv("VISION_MODEL", "")          # es. "qwen2.5vl:7b" — vuoto = BLIP locale
AGENT_SELF_CHECK = os.getenv("AGENT_SELF_CHECK", "1") == "1"
DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).parent)).resolve()
STORE_VERSION = "4.0"

app = FastAPI(title="RAG Provider - Agent RAG", version="4.0.0")

# Cache in-memory per progetto: {pid: {chunks, embeddings, bm25, root, manifest}}
memory_cache: dict = {}

# ------------------------------------------------------------
# METRICHE DI SISTEMA (per benchmark tesi)
# ------------------------------------------------------------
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
# MODELLI (caricati una volta all'avvio)
# ------------------------------------------------------------
print(f"[Init] Embedder: {EMBED_MODEL}")
st_load = time.time()
embedder = SentenceTransformer(EMBED_MODEL)
IS_E5 = "e5" in EMBED_MODEL.lower()  # i modelli E5 richiedono i prefissi query:/passage:

reranker = None
if RERANK_ENABLED:
    try:
        print(f"[Init] Reranker: {RERANKER_MODEL}")
        reranker = CrossEncoder(RERANKER_MODEL)
    except Exception as e:
        print(f"[Init] ⚠️ Reranker non caricato (rerank disattivato): {e}")

blip_processor, blip_model = None, None
if not VISION_MODEL:
    # BLIP solo come fallback locale quando non c'è un VLM Ollama configurato
    try:
        from transformers import BlipProcessor, BlipForConditionalGeneration
        blip_processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
        blip_model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")
    except Exception as e:
        print(f"[Init] ⚠️ BLIP non caricato (captioning disattivato): {e}")

print(f"[Init] Modelli pronti in {round(time.time() - st_load, 2)}s")

def embed_queries(texts: list[str]) -> np.ndarray:
    if IS_E5:
        texts = [f"query: {t}" for t in texts]
    return embedder.encode(texts, convert_to_numpy=True, normalize_embeddings=True)

def embed_passages(texts: list[str]) -> np.ndarray:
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
# STORAGE + REGISTRY (persistenza e lazy-load)
# ------------------------------------------------------------
STORE_DIR_NAME = ".agent_rag_store"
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
    """Carica lo store da disco. Se il modello di embedding è cambiato, invalida tutto."""
    paths = get_store_paths(root_path)
    empty = {"manifest": {}, "chunks": [], "embeddings": None}
    if not (paths["manifest"].exists() and paths["chunks"].exists() and paths["embeddings"].exists()):
        return empty
    try:
        meta = json.loads(paths["meta"].read_text(encoding="utf-8")) if paths["meta"].exists() else {}
        if meta.get("embed_model") != EMBED_MODEL:
            print(f"[Storage] Embedder cambiato ({meta.get('embed_model')} -> {EMBED_MODEL}): re-index completo.")
            return empty
        manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
        chunks = json.loads(paths["chunks"].read_text(encoding="utf-8"))
        embeddings = np.load(paths["embeddings"])
        return {"manifest": manifest, "chunks": chunks, "embeddings": embeddings}
    except Exception as e:
        print(f"[Storage] Errore caricamento: {e}. Reset.")
        return empty

def save_project_data(root_path: Path, manifest, chunks, embeddings):
    paths = get_store_paths(root_path)
    paths["meta"].write_text(json.dumps({"embed_model": EMBED_MODEL, "version": STORE_VERSION}), encoding="utf-8")
    paths["manifest"].write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    paths["chunks"].write_text(json.dumps(chunks, indent=2, ensure_ascii=False), encoding="utf-8")
    np.save(paths["embeddings"], embeddings if embeddings is not None and len(embeddings) > 0 else np.array([]))

def _tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())

def build_bm25(chunks: list[dict]) -> BM25Okapi | None:
    if not chunks:
        return None
    return BM25Okapi([_tokenize(c["text"]) for c in chunks])

def cache_project(pid: int, root: Path, manifest, chunks, embeddings):
    memory_cache[pid] = {
        "manifest": manifest,
        "chunks": chunks,
        "embeddings": embeddings,
        "bm25": build_bm25(chunks),
        "root": str(root),
    }
    reg = _load_registry()
    reg[str(pid)] = str(root)
    _save_registry(reg)

def get_project(pid: int) -> dict | None:
    """Cache in-memory con lazy-load da disco: il provider sopravvive ai riavvii."""
    if pid in memory_cache:
        return memory_cache[pid]
    root_str = _load_registry().get(str(pid))
    if not root_str:
        return None
    root = Path(root_str)
    if not root.exists():
        return None
    data = load_project_data(root)
    if not data["chunks"]:
        return None
    cache_project(pid, root, data["manifest"], data["chunks"], data["embeddings"])
    print(f"[Storage] Progetto {pid} ricaricato da disco ({len(data['chunks'])} chunk).")
    return memory_cache[pid]

# ------------------------------------------------------------
# LLM (Ollama) — testo, JSON strutturato e streaming
# ------------------------------------------------------------
def call_llm(prompt: str, model: str, json_format: bool = False, timeout: int = 300):
    """Chiamata sincrona a Ollama. json_format=True forza structured output JSON."""
    try:
        payload = {"model": model, "prompt": prompt, "stream": False}
        if json_format:
            payload["format"] = "json"
        r = requests.post(f"{OLLAMA}/api/generate", json=payload, timeout=timeout)
        r.raise_for_status()
        data = r.json()
        return {
            "text": data.get("response", "").strip(),
            "input_tokens": data.get("prompt_eval_count", 0),
            "output_tokens": data.get("eval_count", 0),
        }
    except Exception as e:
        print(f"[LLM ERROR] {e}")
        return {"text": f"[Errore LLM: {e}]", "input_tokens": 0, "output_tokens": 0}

def stream_llm(prompt: str, model: str, timeout: int = 300):
    """Generatore: yield dei token man mano che Ollama li produce.
    L'ultimo elemento è un dict con i token count."""
    payload = {"model": model, "prompt": prompt, "stream": True}
    with requests.post(f"{OLLAMA}/api/generate", json=payload, stream=True, timeout=timeout) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if not line:
                continue
            data = json.loads(line)
            if data.get("response"):
                yield {"delta": data["response"]}
            if data.get("done"):
                yield {
                    "done": True,
                    "input_tokens": data.get("prompt_eval_count", 0),
                    "output_tokens": data.get("eval_count", 0),
                }

# ------------------------------------------------------------
# CAPTIONING IMMAGINI: VLM Ollama -> fallback BLIP -> vuoto
# ------------------------------------------------------------
def caption_with_ollama_vlm(pil_image: Image.Image) -> str:
    buf = io.BytesIO()
    pil_image.convert("RGB").save(buf, format="JPEG", quality=85)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    r = requests.post(
        f"{OLLAMA}/api/generate",
        json={
            "model": VISION_MODEL,
            "prompt": "Descrivi questa immagine in italiano in modo dettagliato e fattuale "
                      "(oggetti, testo visibile, grafici e relativi valori). Massimo 100 parole.",
            "images": [b64],
            "stream": False,
        },
        timeout=180,
    )
    r.raise_for_status()
    return r.json().get("response", "").strip()

def caption_with_blip(pil_image: Image.Image) -> str:
    inputs = blip_processor(pil_image.convert("RGB"), return_tensors="pt")
    out = blip_model.generate(**inputs, max_new_tokens=80)
    return blip_processor.decode(out[0], skip_special_tokens=True)

def caption_image(pil_image: Image.Image) -> str:
    if VISION_MODEL:
        try:
            return caption_with_ollama_vlm(pil_image)
        except Exception as e:
            print(f"   [Vision] ⚠️ VLM '{VISION_MODEL}' fallito: {e}")
    if blip_model is not None:
        try:
            return caption_with_blip(pil_image)
        except Exception as e:
            print(f"   [Vision] ⚠️ BLIP fallito: {e}")
    return ""

# ------------------------------------------------------------
# PARSING DOCUMENTI
# ------------------------------------------------------------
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
                    print(f"   [Vision] Immagine PDF: '{cap[:60]}...'")
                    captions.append(f"\n> [IMMAGINE NEL DOCUMENTO: {cap}]\n")
    return full_text + "\n".join(captions)

def process_docx(file_path: Path) -> str:
    try:
        doc = docx.Document(file_path)
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:  # anche le tabelle, riga per riga
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells]
                if any(cells):
                    parts.append(" | ".join(cells))
        return "\n".join(parts)
    except Exception as e:
        print(f"⚠️ Errore DOCX {file_path.name}: {e}")
        return ""

def process_image_hybrid(file_path: Path):
    ocr_text, caption = "", ""
    try:
        raw_image = Image.open(file_path).convert("RGB")
        try:
            ocr_text = pytesseract.image_to_string(raw_image, lang="ita+eng")
        except Exception as e:
            print(f"   [OCR] ⚠️ Tesseract fallito: {e}")
        caption = caption_image(raw_image)
    except Exception as e:
        print(f"⚠️ Errore immagine {file_path.name}: {e}")
    text = f"Image Filename: {file_path.name}\nVisual Description: {caption}\nText in Image (OCR): {ocr_text}"
    return text, caption

# ------------------------------------------------------------
# CHUNKING STRUCTURE-AWARE
# ------------------------------------------------------------
MD_HEADERS = [("#", "h1"), ("##", "h2"), ("###", "h3")]

def split_markdown_aware(content: str, splitter: RecursiveCharacterTextSplitter):
    """Divide prima per header Markdown (preservando la struttura del documento),
    poi per dimensione. Ritorna (testo, sezione) per ogni chunk."""
    out = []
    try:
        md_splitter = MarkdownHeaderTextSplitter(headers_to_split_on=MD_HEADERS, strip_headers=False)
        sections = md_splitter.split_text(content)
    except Exception:
        sections = []
    if not sections:
        return [(t, "") for t in splitter.split_text(content)]
    for sec in sections:
        breadcrumb = " > ".join(v for k, v in sec.metadata.items() if v)
        for piece in splitter.split_text(sec.page_content):
            out.append((piece, breadcrumb))
    return out

# ------------------------------------------------------------
# WEB SEARCH (DDGS)
# ------------------------------------------------------------
def search_web(query: str, max_results=4):
    print(f"   [Web] 🌍 Ricerca online: '{query}'...")
    try:
        results = DDGS().text(query, max_results=max_results)
        if not results:
            return "", []
        formatted, urls = [], []
        for r in results:
            formatted.append(f"--- 🌍 WEB: {r.get('title','')} ---\n{r.get('body','')}\nURL: {r.get('href','')}")
            urls.append(r.get("href", ""))
        return "\n\n".join(formatted), urls
    except Exception as e:
        print(f"   [Web] ⚠️ Errore ricerca: {e}")
        return "", []

# ------------------------------------------------------------
# INDEXING ENDPOINT (incrementale + benchmark)
# ------------------------------------------------------------
@app.post("/index")
def index_folder(payload: IndexIn):
    t_start_total = time.time()
    metrics_start = get_system_metrics()

    root = Path(payload.folder_path).expanduser().resolve()
    if not root.exists():
        raise HTTPException(400, "Cartella non valida")

    print(f"\n[Index] 🚀 Indicizzazione incrementale di {root}...")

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
        if payload.project_id not in memory_cache:
            cache_project(payload.project_id, root, old_manifest, current_chunks, current_embeddings)
        return {"ok": True, "msg": "Up to date", "processed": 0, "total_chunks": len(current_chunks)}

    if to_delete:
        print(f"   [Clean] Rimozione {len(to_delete)} file obsoleti...")
        keep = [i for i, c in enumerate(current_chunks) if c["meta"]["source"] not in to_delete]
        current_chunks = [current_chunks[i] for i in keep]
        current_embeddings = (
            current_embeddings[keep]
            if current_embeddings is not None and len(current_embeddings) > 0
            else np.array([])
        )
        for fname in to_delete:
            old_manifest.pop(fname, None)

    # --- FASE 1: INGESTION (parsing, OCR, vision, chunking) ---
    t_ingest_start = time.time()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000, chunk_overlap=200, separators=["\n\n", "\n", ". ", " ", ""]
    )
    new_chunks_data = []

    for fname in to_process:
        print(f"   [Ingest] {fname}...")
        file_path = root / fname
        ext = file_path.suffix.lower()
        content, file_type, meta_extra = "", "unknown", {}

        if ext == ".pdf":
            content = process_pdf_docling_with_images(file_path)
            file_type = "pdf"
        elif ext in (".png", ".jpg", ".jpeg", ".bmp", ".dng"):
            content, caption = process_image_hybrid(file_path)
            file_type = "image"
            meta_extra["caption"] = caption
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
            if file_type == "image":
                pieces = [(content, "")]
            elif file_type in ("pdf",) or ext == ".md":
                pieces = split_markdown_aware(content, splitter)  # struttura Docling/Markdown
            else:
                pieces = [(t, "") for t in splitter.split_text(content)]

            for i, (txt, section) in enumerate(pieces):
                meta = {"source": fname, "type": file_type, "chunk_id": i, **meta_extra}
                if section:
                    meta["section"] = section
                new_chunks_data.append({"text": txt, "meta": meta})
        old_manifest[fname] = disk_files[fname]

    t_ingest_end = time.time()

    # --- FASE 2: INDEXING (embedding normalizzati) ---
    t_index_start = time.time()
    if new_chunks_data:
        print(f"   [Embed] Vettori per {len(new_chunks_data)} nuovi chunk...")
        new_embeds = embed_passages([c["text"] for c in new_chunks_data])
        current_chunks = current_chunks + new_chunks_data
        current_embeddings = (
            np.vstack([current_embeddings, new_embeds])
            if current_embeddings is not None and len(current_embeddings) > 0
            else new_embeds
        )

    save_project_data(root, old_manifest, current_chunks, current_embeddings)
    cache_project(payload.project_id, root, old_manifest, current_chunks, current_embeddings)
    t_index_end = time.time()

    metrics_end = get_system_metrics()
    return {
        "ok": True,
        "processed": len(to_process),
        "total_chunks": len(current_chunks),
        "benchmark": {
            "ingestion_sec": round(t_ingest_end - t_ingest_start, 4),
            "indexing_sec": round(t_index_end - t_index_start, 4),
            "total_sec": round(time.time() - t_start_total, 4),
            "ram_peak_mb": max(metrics_start["ram_used_mb"], metrics_end["ram_used_mb"]),
            "cpu_percent": metrics_end["cpu_percent"],
        },
    }

# ------------------------------------------------------------
# RETRIEVAL IBRIDO: Dense + BM25 -> RRF -> Cross-Encoder
# ------------------------------------------------------------
RRF_K = 60  # costante standard della formula Reciprocal Rank Fusion

def hybrid_retrieve(project: dict, queries: list[str], top_k: int, pool_size: int | None = None):
    """Per ogni query: ranking dense (cosine) + ranking BM25, fusi con RRF.
    I punteggi RRF di query multiple si sommano (multi-query fusion).
    Ritorna indici dei chunk candidati ordinati per punteggio fuso."""
    chunks = project["chunks"]
    embeddings = project["embeddings"]
    bm25 = project["bm25"]
    if not chunks or embeddings is None or len(embeddings) == 0:
        return []

    pool = pool_size or max(RERANK_CANDIDATES, top_k * 2)
    fused: dict[int, float] = {}

    q_embs = embed_queries(queries)
    for qi, query in enumerate(queries):
        # ranking denso (embedding normalizzati => dot == cosine)
        dense_scores = embeddings @ q_embs[qi]
        dense_rank = np.argsort(dense_scores)[::-1][:pool]
        for rank, idx in enumerate(dense_rank):
            fused[int(idx)] = fused.get(int(idx), 0.0) + 1.0 / (RRF_K + rank + 1)
        # ranking lessicale BM25
        if bm25 is not None:
            bm_scores = bm25.get_scores(_tokenize(query))
            bm_rank = np.argsort(bm_scores)[::-1][:pool]
            for rank, idx in enumerate(bm_rank):
                if bm_scores[idx] <= 0:
                    continue
                fused[int(idx)] = fused.get(int(idx), 0.0) + 1.0 / (RRF_K + rank + 1)

    return [idx for idx, _ in sorted(fused.items(), key=lambda x: x[1], reverse=True)[:pool]]

def rerank(question: str, chunks: list[dict], candidate_idx: list[int], top_k: int):
    """Riordina i candidati con il Cross-Encoder. Ritorna (indici, durata)."""
    if not candidate_idx:
        return [], 0.0
    if reranker is None:
        return candidate_idx[:top_k], 0.0
    t0 = time.time()
    pairs = [(question, chunks[i]["text"]) for i in candidate_idx]
    scores = reranker.predict(pairs)
    order = np.argsort(scores)[::-1]
    kept = [candidate_idx[i] for i in order[:top_k] if scores[i] > -5.0]  # scarta solo il rumore estremo
    return kept, round(time.time() - t0, 4)

# ------------------------------------------------------------
# PLANNER AGENTICO (structured output JSON)
# ------------------------------------------------------------
def agentic_planner(question: str, has_images: bool, has_pdf: bool, model: str):
    """Un LLM decide pipeline, top-k e scompone la domanda in sotto-query.
    Output JSON vincolato via Ollama format=json."""
    prompt = f"""Sei il planner di un sistema RAG. Analizza la domanda e rispondi SOLO con un oggetto JSON.

DATI DISPONIBILI NEL DATABASE LOCALE:
- Immagini: {"sì" if has_images else "no"}
- Documenti testo/PDF: {"sì" if has_pdf else "no"}

DOMANDA UTENTE: "{question}"

Campi del JSON:
- "pipeline": una tra:
  "web_search"    -> eventi recenti, notizie, prezzi attuali, meteo, informazioni quasi certamente NON nei documenti locali
  "visual_search" -> l'utente chiede di descrivere/analizzare un'immagine (solo se ci sono immagini)
  "text_search"   -> domanda puntuale sui documenti locali
  "reasoning_search" -> domanda ampia, riassunto, confronto o analisi complessa sui documenti
- "top_k": intero 5-25 (5-10 domanda semplice, 15-25 domanda ampia/riassuntiva)
- "sub_queries": array di 1-3 stringhe. Se la domanda è composita, scomponila in sotto-domande
  autonome e specifiche; altrimenti array con la sola domanda riformulata per la ricerca.

Esempio: {{"pipeline": "text_search", "top_k": 8, "sub_queries": ["fatturato 2023 di ACME"]}}
JSON:"""

    default = {"pipeline": "text_search", "top_k": 15, "sub_queries": [question]}
    res = call_llm(prompt, model, json_format=True, timeout=120)
    try:
        plan = json.loads(res["text"])
        pipeline = str(plan.get("pipeline", "text_search")).lower().strip()
        if pipeline not in ("web_search", "visual_search", "text_search", "reasoning_search"):
            pipeline = "text_search"
        if pipeline == "visual_search" and not has_images:
            pipeline = "text_search"
        top_k = max(1, min(int(plan.get("top_k", 15)), 25))
        sub_queries = [str(s).strip() for s in plan.get("sub_queries", []) if str(s).strip()][:3]
        if not sub_queries:
            sub_queries = [question]
        return {"pipeline": pipeline, "top_k": top_k, "sub_queries": sub_queries}
    except Exception as e:
        print(f"[Planner] ⚠️ JSON non valido ({e}), uso default.")
        return default

def context_sufficiency_check(question: str, selected: list[dict], model: str):
    """Self-check agentico: il contesto basta? Se no, propone una query raffinata."""
    preview = "\n".join(f"- [{c['meta']['source']}] {c['text'][:200]}" for c in selected[:10])
    prompt = f"""Sei il modulo di verifica di un sistema RAG. Rispondi SOLO con JSON.

DOMANDA: "{question}"

ESTRATTI RECUPERATI:
{preview}

Il contesto contiene le informazioni per rispondere in modo completo?
JSON: {{"sufficient": true/false, "refined_query": "se insufficiente, una query di ricerca alternativa più specifica, altrimenti stringa vuota"}}"""
    res = call_llm(prompt, model, json_format=True, timeout=90)
    try:
        data = json.loads(res["text"])
        return bool(data.get("sufficient", True)), str(data.get("refined_query", "")).strip()
    except Exception:
        return True, ""

# ------------------------------------------------------------
# CORE: preparazione contesto (condivisa da /query e /query/stream)
# ------------------------------------------------------------
def prepare_context(q: QueryIn, model: str):
    """Esegue planning + retrieval agentico. Ritorna dict con contesto e telemetria."""
    project = get_project(q.project_id)
    if not project:
        raise HTTPException(400, "Progetto non caricato. Esegui /index.")

    chunks = project["chunks"]
    has_images = any(c["meta"]["type"] == "image" for c in chunks)
    has_pdf = any(c["meta"]["type"] in ("pdf", "docx", "text") for c in chunks)

    # 1) Planning agentico
    t0 = time.time()
    plan = agentic_planner(q.question, has_images, has_pdf, model)
    t_planning = round(time.time() - t0, 4)
    pipeline, top_k, sub_queries = plan["pipeline"], plan["top_k"], plan["sub_queries"]
    print(f"[Agent] 🧠 pipeline={pipeline} k={top_k} sub_queries={sub_queries}")

    # 2) Retrieval
    t1 = time.time()
    retrieved, sources = [], set()
    rerank_sec, iterations = 0.0, 1

    if pipeline == "web_search":
        web_content, urls = search_web(q.question, max_results=4)
        if web_content:
            retrieved.append({"text": web_content, "meta": {"source": "DuckDuckGo Web", "type": "web"}})
            sources.add("DuckDuckGo Web")
        # supporto locale (hybrid context: confronta documenti con il web)
        idx = hybrid_retrieve(project, sub_queries, top_k=4)
        kept, rerank_sec = rerank(q.question, chunks, idx, 4)
        for i in kept:
            retrieved.append(chunks[i])
            sources.add(chunks[i]["meta"]["source"])

    elif pipeline == "visual_search":
        visual_k = min(top_k, 5)
        img_idx = [i for i, c in enumerate(chunks) if c["meta"]["type"] == "image"]
        if img_idx:
            img_embeds = project["embeddings"][img_idx]
            q_emb = embed_queries([q.question])[0]
            order = np.argsort(img_embeds @ q_emb)[::-1][:visual_k]
            for li in order:
                c = chunks[img_idx[li]]
                retrieved.append(c)
                sources.add(c["meta"]["source"])

    else:  # text_search / reasoning_search
        idx = hybrid_retrieve(project, sub_queries, top_k)
        kept, rerank_sec = rerank(q.question, chunks, idx, top_k)
        selected = [chunks[i] for i in kept]

        # 3) Self-check: se il contesto sembra insufficiente, un secondo giro mirato
        if AGENT_SELF_CHECK and selected:
            sufficient, refined = context_sufficiency_check(q.question, selected, model)
            if not sufficient and refined:
                print(f"[Agent] 🔄 Contesto insufficiente, retry con: '{refined}'")
                iterations = 2
                idx2 = hybrid_retrieve(project, [refined], top_k)
                merged = list(dict.fromkeys(kept + idx2))  # unione senza duplicati
                kept, extra_sec = rerank(q.question, chunks, merged, top_k)
                rerank_sec = round(rerank_sec + extra_sec, 4)
                selected = [chunks[i] for i in kept]

        for c in selected:
            retrieved.append(c)
            sources.add(c["meta"]["source"])

    t_retrieval = round(time.time() - t1, 4)

    # 4) Contesto formattato per il prompt
    blocks = []
    for c in retrieved:
        src = c["meta"]["source"]
        section = c["meta"].get("section")
        header = f"--- Fonte: {src}" + (f" | Sezione: {section}" if section else "") + " ---"
        blocks.append(f"{header}\n{c['text']}")
    context_str = "\n\n".join(blocks) if blocks else "Nessun dato rilevante trovato nei documenti o sul web."

    history_str = ""
    for msg in (q.history or [])[-4:]:
        role = "UTENTE" if msg.get("role") == "user" else "ASSISTENTE"
        history_str += f"{role}: {str(msg.get('content', '')).replace(chr(10), ' ')}\n"

    system_prompt = f"""Sei un assistente RAG ibrido (documenti locali + web). Rispondi in ITALIANO.

MODALITÀ ATTIVA: {pipeline.upper()}

ISTRUZIONI:
1. Basa la risposta SOLO sul contesto fornito; se l'informazione non c'è, dillo onestamente.
2. Cita le fonti per nome quando le usi (es. "Secondo Fattura_2024.pdf...", "Secondo il web...").
3. Se fonti web e locali sono in conflitto, evidenzia la differenza.
4. Usa Markdown per strutturare la risposta.

📘 CONTESTO:
{context_str}

💬 STORICO CHAT:
{history_str}

❓ DOMANDA:
{q.question}

✍️ RISPOSTA (ITALIANO):"""

    return {
        "prompt": system_prompt,
        "pipeline": pipeline,
        "sources": sorted(sources),
        "contexts": [c["text"][:2000] for c in retrieved],  # per la valutazione RAGAS-style
        "sub_queries": sub_queries,
        "iterations": iterations,
        "timing": {
            "routing_latency_sec": t_planning,
            "retrieval_latency_sec": t_retrieval,
            "rerank_latency_sec": rerank_sec,
        },
        "retrieved_count": len(retrieved),
    }

# ------------------------------------------------------------
# QUERY ENDPOINT (sincrono, retrocompatibile)
# ------------------------------------------------------------
@app.post("/query")
def query(q: QueryIn):
    t_start = time.time()
    model = q.model or DEFAULT_LLM
    ctx = prepare_context(q, model)

    t_gen_start = time.time()
    llm_result = call_llm(ctx["prompt"], model)
    t_gen = round(time.time() - t_gen_start, 4)

    metrics = get_system_metrics()
    return {
        "answer": llm_result["text"],
        "pipeline": ctx["pipeline"],
        "sources": ctx["sources"],
        "contexts": ctx["contexts"],
        "debug_info": {
            "retrieved_chunks": ctx["retrieved_count"],
            "sub_queries": ctx["sub_queries"],
            "agent_iterations": ctx["iterations"],
        },
        "benchmark": {
            "total_latency_sec": round(time.time() - t_start, 4),
            **ctx["timing"],
            "generation_latency_sec": t_gen,
            "ram_usage_mb": metrics["ram_used_mb"],
            "cpu_percent": metrics["cpu_percent"],
            "input_tokens": llm_result.get("input_tokens", 0),
            "output_tokens": llm_result.get("output_tokens", 0),
        },
    }

# ------------------------------------------------------------
# QUERY STREAMING ENDPOINT (NDJSON)
# ------------------------------------------------------------
@app.post("/query/stream")
def query_stream(q: QueryIn):
    """Risposta in streaming NDJSON:
    {"type":"meta", ...}  -> pipeline, fonti (subito, prima della generazione)
    {"type":"delta","text":...} -> token incrementali
    {"type":"done","benchmark":{...}} -> metriche finali"""
    t_start = time.time()
    model = q.model or DEFAULT_LLM
    ctx = prepare_context(q, model)  # eventuali HTTPException partono prima dello stream

    def event_generator():
        yield json.dumps({
            "type": "meta",
            "pipeline": ctx["pipeline"],
            "sources": ctx["sources"],
            "sub_queries": ctx["sub_queries"],
        }, ensure_ascii=False) + "\n"

        t_gen_start = time.time()
        in_tok, out_tok = 0, 0
        try:
            for ev in stream_llm(ctx["prompt"], model):
                if "delta" in ev:
                    yield json.dumps({"type": "delta", "text": ev["delta"]}, ensure_ascii=False) + "\n"
                elif ev.get("done"):
                    in_tok, out_tok = ev["input_tokens"], ev["output_tokens"]
        except Exception as e:
            yield json.dumps({"type": "delta", "text": f"\n[Errore LLM: {e}]"}, ensure_ascii=False) + "\n"

        metrics = get_system_metrics()
        yield json.dumps({
            "type": "done",
            "benchmark": {
                "total_latency_sec": round(time.time() - t_start, 4),
                **ctx["timing"],
                "generation_latency_sec": round(time.time() - t_gen_start, 4),
                "ram_usage_mb": metrics["ram_used_mb"],
                "cpu_percent": metrics["cpu_percent"],
                "input_tokens": in_tok,
                "output_tokens": out_tok,
            },
        }, ensure_ascii=False) + "\n"

    return StreamingResponse(event_generator(), media_type="application/x-ndjson")

# ------------------------------------------------------------
# STATUS
# ------------------------------------------------------------
@app.get("/status")
def status():
    return {
        "status": "ok",
        "version": "4.0.0",
        "embed_model": EMBED_MODEL,
        "reranker": RERANKER_MODEL if reranker else None,
        "vision": VISION_MODEL or ("BLIP" if blip_model else None),
        "indexed_projects": list(memory_cache.keys()),
        "registered_projects": list(_load_registry().keys()),
        "features": ["hybrid_bm25_dense", "rrf", "rerank", "agentic_planner", "self_check", "streaming", "web_search"],
        "telemetry": get_system_metrics(),
    }

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # servizio interno: raggiungibile solo dal backend orchestratore
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
