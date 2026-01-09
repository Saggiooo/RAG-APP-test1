from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
from dotenv import load_dotenv
import os, time, shutil, json, traceback, requests
import numpy as np
import psutil 

# --- LIBRERIE RAG & PARSING ---
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from PIL import Image
import pytesseract
import docx
import torch 

# Docling
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions, TableStructureOptions

# Vision Models
from transformers import BlipProcessor, BlipForConditionalGeneration

# ------------------------------------------------------------
# CONFIGURAZIONE
# ------------------------------------------------------------
load_dotenv()
OLLAMA = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
LMSTUDIO = os.getenv("LMSTUDIO_BASE_URL", "http://127.0.0.1:1234")

# Titolo modificato per chiarezza
app = FastAPI(title="RAG Provider - Naive Baseline", version="1.0.0")

memory_cache = {}

# --- MONITORAGGIO RISORSE ---
def get_system_metrics():
    process = psutil.Process(os.getpid())
    mem_info = process.memory_info()
    metrics = {
        "cpu_percent": psutil.cpu_percent(interval=None),
        "ram_used_mb": round(mem_info.rss / 1024 / 1024, 2),
        "gpu_info": "Not Available"
    }
    if torch.backends.mps.is_available():
        metrics["gpu_info"] = "MPS (Apple Silicon) Active"
    elif torch.cuda.is_available():
        metrics["gpu_info"] = {
            "allocated_mb": round(torch.cuda.memory_allocated() / 1024 / 1024, 2),
            "reserved_mb": round(torch.cuda.memory_reserved() / 1024 / 1024, 2)
        }
    return metrics

# Inizializzazione Modelli
print("[Init Naive] Caricamento modelli...")
embedder = SentenceTransformer("BAAI/bge-small-en-v1.5")
doc_converter = DocumentConverter()

try:
    blip_processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
    blip_model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")
except Exception as e:
    blip_model = None
    print(f"[Init] ⚠️ BLIP non caricato: {e}")

# ------------------------------------------------------------
# INPUT MODELS
# ------------------------------------------------------------
class IndexIn(BaseModel):
    project_id: int
    folder_path: str

class QueryIn(BaseModel):
    project_id: int
    question: str
    model: str | None = "qwen2.5:7b"
    history: list[dict] = []

# ------------------------------------------------------------
# STORAGE (Usiamo una cartella diversa per isolare il test)
# ------------------------------------------------------------
STORE_DIR_NAME = ".naive_rag_store" 

def get_store_paths(root_path: Path):
    store_dir = root_path / STORE_DIR_NAME
    store_dir.mkdir(exist_ok=True)
    return {
        "manifest": store_dir / "manifest.json",
        "chunks": store_dir / "chunks.json",
        "embeddings": store_dir / "embeddings.npy"
    }

def load_project_data(root_path: Path):
    paths = get_store_paths(root_path)
    if not (paths["manifest"].exists() and paths["chunks"].exists() and paths["embeddings"].exists()):
        return {"manifest": {}, "chunks": [], "embeddings": None}
    try:
        with open(paths["manifest"], "r", encoding="utf-8") as f: manifest = json.load(f)
        with open(paths["chunks"], "r", encoding="utf-8") as f: chunks = json.load(f)
        embeddings = np.load(paths["embeddings"])
        return {"manifest": manifest, "chunks": chunks, "embeddings": embeddings}
    except Exception:
        return {"manifest": {}, "chunks": [], "embeddings": None}

def save_project_data(root_path: Path, manifest, chunks, embeddings):
    paths = get_store_paths(root_path)
    with open(paths["manifest"], "w", encoding="utf-8") as f: json.dump(manifest, f, indent=2)
    with open(paths["chunks"], "w", encoding="utf-8") as f: json.dump(chunks, f, indent=2, ensure_ascii=False)
    if embeddings is not None and len(embeddings) > 0: np.save(paths["embeddings"], embeddings)
    else: np.save(paths["embeddings"], np.array([]))

# ------------------------------------------------------------
# HELPER PARSING (Identici all'Agent per equità di dati)
# ------------------------------------------------------------
def call_llm(prompt: str, model: str):
    try:
        base = LMSTUDIO if "ewyuqwu" in model else OLLAMA
        url = f"{base}/api/generate"
        r = requests.post(
            url,
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=180,
        )
        r.raise_for_status()
        data = r.json()
        return {
            "text": data.get("response", "").strip(),
            "input_tokens": data.get("prompt_eval_count", 0),
            "output_tokens": data.get("eval_count", 0)
        }
    except Exception as e:
        return {"text": f"[Errore LLM: {e}]", "input_tokens": 0, "output_tokens": 0}

def process_pdf_docling_with_images(file_path: Path):
    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = True
    pipeline_options.do_table_structure = True 
    pipeline_options.generate_picture_images = True  
    
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)}
    )
    result = converter.convert(file_path)
    full_text = result.document.export_to_markdown()

    extracted_captions = []
    for element, _ in result.document.iterate_items():
        if element.label in ["picture", "figure"]:
            image_ref = getattr(element, "image", None)
            image_pil = getattr(image_ref, "pil_image", None) if image_ref else None
            if image_pil and blip_model:
                try:
                    inputs = blip_processor(image_pil, return_tensors="pt")
                    out = blip_model.generate(**inputs, max_new_tokens=50)
                    caption = blip_processor.decode(out[0], skip_special_tokens=True)
                    extracted_captions.append(f"\n> [IMMAGINE: {caption}]\n")
                except Exception: pass
    return full_text + "\n".join(extracted_captions)

def process_image_hybrid(file_path: Path):
    ocr_text = ""
    caption = ""
    try:
        raw_image = Image.open(file_path).convert("RGB")
        ocr_text = pytesseract.image_to_string(raw_image, lang='ita+eng')
        if blip_model:
            inputs = blip_processor(raw_image, return_tensors="pt")
            out = blip_model.generate(**inputs, max_new_tokens=80)
            caption = blip_processor.decode(out[0], skip_special_tokens=True)
    except Exception: pass
    return f"Image: {file_path.name}\nDesc: {caption}\nOCR: {ocr_text}", caption

# ------------------------------------------------------------
# INDEXING (Identico all'Agent, ma salva in .naive_rag_store)
# ------------------------------------------------------------
@app.post("/index")
async def index_folder(payload: IndexIn):
    t_start_total = time.time()
    metrics_start = get_system_metrics()
    root = Path(payload.folder_path).expanduser().resolve()
    
    data = load_project_data(root)
    old_manifest = data["manifest"]
    current_chunks = data["chunks"]
    current_embeddings = data["embeddings"]

    disk_files = {f.name: f.stat().st_mtime for f in root.glob("*") 
                  if f.is_file() and not f.name.startswith(".") and f.name != STORE_DIR_NAME}

    to_process = []
    to_delete = []

    for fname in old_manifest:
        if fname not in disk_files: to_delete.append(fname)
    for fname, mtime in disk_files.items():
        if fname not in old_manifest: to_process.append(fname)
        elif mtime > old_manifest[fname]:
            to_delete.append(fname); to_process.append(fname)

    if not to_process and not to_delete:
        # Load in cache anyway
        memory_cache[payload.project_id] = {"chunks": current_chunks, "embeddings": current_embeddings}
        return {"ok": True, "msg": "Up to date"}

    # Clean delete
    if to_delete:
        indices_to_keep = [i for i, c in enumerate(current_chunks) if c["meta"]["source"] not in to_delete]
        current_chunks = [current_chunks[i] for i in indices_to_keep]
        if current_embeddings is not None and len(current_embeddings) > 0:
            current_embeddings = current_embeddings[indices_to_keep]
        for fname in to_delete: del old_manifest[fname]

    # Ingestion
    t_ingest_start = time.time()
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    new_chunks_data = []

    for fname in to_process:
        file_path = root / fname
        content = ""
        file_type = "unknown"
        ext = file_path.suffix.lower()

        if ext == ".pdf":
            content = process_pdf_docling_with_images(file_path)
            file_type = "pdf"
        elif ext in [".png", ".jpg", ".jpeg"]:
            content, cap = process_image_hybrid(file_path)
            file_type = "image"
        elif ext == ".txt":
            content = file_path.read_text(encoding="utf-8", errors="ignore")
            file_type = "text"
        
        if content.strip():
            chunks = [content] if file_type == "image" else splitter.split_text(content)
            for i, txt in enumerate(chunks):
                new_chunks_data.append({"text": txt, "meta": {"source": fname, "type": file_type}})
        old_manifest[fname] = disk_files[fname]

    t_ingest_end = time.time()

    # Embedding
    t_index_start = time.time()
    if new_chunks_data:
        texts = [c["text"] for c in new_chunks_data]
        new_embeds = embedder.encode(texts, convert_to_numpy=True)
        current_chunks.extend(new_chunks_data)
        if current_embeddings is not None and len(current_embeddings) > 0:
            current_embeddings = np.vstack([current_embeddings, new_embeds])
        else:
            current_embeddings = new_embeds
    t_index_end = time.time()

    save_project_data(root, old_manifest, current_chunks, current_embeddings)
    memory_cache[payload.project_id] = {"chunks": current_chunks, "embeddings": current_embeddings}
    
    return {
        "ok": True,
        "benchmark": {
            "ingestion_sec": round(t_ingest_end - t_ingest_start, 4),
            "indexing_sec": round(t_index_end - t_index_start, 4)
        }
    }

# ------------------------------------------------------------
# QUERY ENDPOINT (NAIVE: FISSO E SENZA AGENTE)
# ------------------------------------------------------------
@app.post("/query")
async def query(q: QueryIn):
    t_start = time.time()
    
    project = memory_cache.get(q.project_id)
    if not project: 
        # Tenta caricamento al volo se non in cache
        # (Semplificato per il naive)
        raise HTTPException(400, "Progetto non caricato. Esegui /index su Naive.")

    chunks = project["chunks"]
    embeddings = project["embeddings"]
    
    # --- PARAMETRI FISSI (NAIVE) ---
    pipeline = "text_search" # Stringa fissa, non tuple
    fixed_k = 15              # Intero fisso (Top-K statico)
    
    print(f"[Naive Baseline]: Pipeline={pipeline}, Top-K={fixed_k}")

    # 2. Retrieval Standard (Solo similarità, cieco al tipo)
    t_retrieval_start = time.time()
    
    q_emb = embedder.encode([q.question], convert_to_numpy=True)
    scores = np.dot(embeddings, q_emb.T).flatten()
    
    # Prendiamo i top-K fissi senza logiche complesse
    top_indices = np.argsort(scores)[::-1][:fixed_k]
    
    retrieved_context = []
    sources = set()
    
    for idx in top_indices:
        # Nessun filtro di soglia intelligente (0.22) nel Naive, prendiamo tutto
        c = chunks[idx]
        retrieved_context.append(f"--- Doc: {c['meta']['source']} ---\n{c['text']}")
        sources.add(c['meta']['source'])

    t_retrieval_end = time.time()
    context_str = "\n\n".join(retrieved_context) if retrieved_context else "Nessun dato."

    # 3. Storico (Naive ne tiene conto? Facciamo di sì per equità di prompt)
    chat_history_str = ""
    if q.history:
        for msg in q.history[-4:]:
            role = "UTENTE" if msg.get("role") == "user" else "ASSISTENTE"
            content = msg.get("content", "").replace("\n", " ")
            chat_history_str += f"{role}: {content}\n"

    # 4. Generazione
    system_prompt = f"""
Sei un assistente. Rispondi usando il contesto.

CONTESTO:
{context_str}

STORICO:
{chat_history_str}

DOMANDA:
{q.question}
"""
    
    t_gen_start = time.time()
    llm_result = call_llm(system_prompt, q.model or "qwen2.5:7b")
    t_gen_end = time.time()
    
    metrics = get_system_metrics()

    return {
        "answer": llm_result["text"],
        "pipeline": pipeline,
        "sources": list(sources),
        "debug_info": {"retrieved_chunks": len(retrieved_context)},
        "benchmark": {
            "total_latency_sec": round(time.time() - t_start, 4),
            "routing_latency_sec": 0, # ZERO per definizione
            "retrieval_latency_sec": round(t_retrieval_end - t_retrieval_start, 4),
            "generation_latency_sec": round(t_gen_end - t_gen_start, 4),
            "ram_usage_mb": metrics["ram_used_mb"],
            "cpu_percent": metrics["cpu_percent"],
            "input_tokens": llm_result.get("input_tokens", 0),
            "output_tokens": llm_result.get("output_tokens", 0)
        }
    }

@app.get("/status")
def status():
    return {"status": "ok (naive)", "indexed": list(memory_cache.keys())}

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)