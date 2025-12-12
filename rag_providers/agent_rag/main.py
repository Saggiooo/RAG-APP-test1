from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
from dotenv import load_dotenv
import os, time, shutil, json, traceback, requests
import numpy as np
import psutil # <--- Monitoraggio Risorse

# --- LIBRERIE RAG & PARSING ---
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from PIL import Image
import pytesseract
import docx
import torch # <--- Monitoraggio GPU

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

app = FastAPI(title="RAG Provider - Agent_RAG (Thesis Ultimate Edition)", version="3.3.0")

# Cache in-memory
memory_cache = {}

# --- BENCHMARK HELPER ---
def get_system_metrics():
    """Restituisce snapshot di CPU, RAM e GPU per la tesi."""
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

# Inizializzazione Modelli Globali
print("[Init] Caricamento modelli di embedding e parsing...")
st_load = time.time()
embedder = SentenceTransformer("BAAI/bge-small-en-v1.5")
doc_converter = DocumentConverter() # Docling

try:
    blip_processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
    blip_model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")
    print(f"[Init] Modelli caricati in {round(time.time() - st_load, 2)}s")
except Exception as e:
    blip_model = None
    print(f"[Init] ⚠️ BLIP non caricato (modalità solo OCR): {e}")

# ------------------------------------------------------------
# MODELLI INPUT
# ------------------------------------------------------------
class IndexIn(BaseModel):
    project_id: int
    folder_path: str

class QueryIn(BaseModel):
    project_id: int
    question: str
    model: str | None = "qwen2.5:7b" # Default Ollama per stabilità
    history: list[dict] = []         # Storico Chat

# ------------------------------------------------------------
# STORAGE MANAGER (Gestione Persistenza)
# ------------------------------------------------------------
STORE_DIR_NAME = ".agent_rag_store"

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
    except Exception as e:
        print(f"[Storage] Errore caricamento: {e}. Reset.")
        return {"manifest": {}, "chunks": [], "embeddings": None}

def save_project_data(root_path: Path, manifest, chunks, embeddings):
    paths = get_store_paths(root_path)
    with open(paths["manifest"], "w", encoding="utf-8") as f: json.dump(manifest, f, indent=2)
    with open(paths["chunks"], "w", encoding="utf-8") as f: json.dump(chunks, f, indent=2, ensure_ascii=False)
    if embeddings is not None and len(embeddings) > 0: np.save(paths["embeddings"], embeddings)
    else: np.save(paths["embeddings"], np.array([]))

# ------------------------------------------------------------
# HELPER: Parsing e Ingestion
# ------------------------------------------------------------
def call_llm(prompt: str, model: str):
    """Gestisce chiamate a LM Studio o Ollama"""
    try:
        # Se il modello contiene 'gpt-oss', usa LM Studio, altrimenti Ollama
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

def process_pdf_docling(file_path: Path):
    try:
        result = doc_converter.convert(file_path)
        return result.document.export_to_markdown()
    except Exception as e:
        print(f"⚠️ Errore Docling su {file_path.name}: {e}")
        return ""

def process_docx(file_path: Path):
    try:
        doc = docx.Document(file_path)
        return "\n".join([para.text for para in doc.paragraphs])
    except Exception as e: return ""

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
    except Exception as e: pass
    
    return f"Image Filename: {file_path.name}\nVisual Description: {caption}\nText in Image (OCR): {ocr_text}", caption

# ------------------------------------------------------------
# INDEXING ENDPOINT (INCREMENTALE + BENCHMARK)
# ------------------------------------------------------------
@app.post("/index")
async def index_folder(payload: IndexIn):
    t_start = time.time()
    metrics_start = get_system_metrics()

    root = Path(payload.folder_path).expanduser().resolve()
    if not root.exists(): raise HTTPException(400, "Cartella non valida")

    print(f"\n[Index] 🚀 Avvio indicizzazione incrementale...")
    
    data = load_project_data(root)
    old_manifest = data["manifest"]
    current_chunks = data["chunks"]
    current_embeddings = data["embeddings"]

    disk_files = {} 
    for f in root.glob("*"):
        if f.is_file() and not f.name.startswith(".") and f.name != STORE_DIR_NAME:
            disk_files[f.name] = f.stat().st_mtime

    to_process = []
    to_delete = []

    # Calcolo Differenze
    for fname in old_manifest:
        if fname not in disk_files: to_delete.append(fname)

    for fname, mtime in disk_files.items():
        if fname not in old_manifest: to_process.append(fname)
        elif mtime > old_manifest[fname]:
            to_delete.append(fname)
            to_process.append(fname)

    if not to_process and not to_delete and payload.project_id in memory_cache:
        t_end = time.time()
        return {
            "ok": True, 
            "msg": "Up to date", 
            "benchmark": {
                "duration_sec": round(t_end - t_start, 4),
                "ram_usage_mb": metrics_start["ram_used_mb"]
            }
        }

    # Pulizia
    if to_delete:
        print(f"   [Clean] Rimozione {len(to_delete)} file obsoleti...")
        indices_to_keep = [i for i, c in enumerate(current_chunks) if c["meta"]["source"] not in to_delete]
        current_chunks = [current_chunks[i] for i in indices_to_keep]
        if current_embeddings is not None and len(current_embeddings) > 0:
            current_embeddings = current_embeddings[indices_to_keep]
        else:
            current_embeddings = np.array([])
        for fname in to_delete:
            if fname in old_manifest: del old_manifest[fname]

    # Ingestion
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200, separators=["\n\n", "\n", ". ", " ", ""])
    new_chunks_data = []

    for fname in to_process:
        print(f"   [Process] {fname}...")
        file_path = root / fname
        content = ""
        file_type = "unknown"
        meta_extra = {}
        ext = file_path.suffix.lower()

        if ext == ".pdf":
            content = process_pdf_docling(file_path)
            file_type = "pdf"
        elif ext in [".png", ".jpg", ".jpeg", ".bmp", ".dng"]:
            content, caption = process_image_hybrid(file_path)
            file_type = "image"
            meta_extra["caption"] = caption
        elif ext == ".docx":
            content = process_docx(file_path)
            file_type = "docx"
        elif ext in [".txt", ".md", ".json", ".js", ".py"]:
            try:
                content = file_path.read_text(encoding="utf-8", errors="ignore")
                file_type = "text"
            except: pass

        if content.strip():
            if file_type == "image": chunks = [content]
            else: chunks = splitter.split_text(content)
            
            for i, txt in enumerate(chunks):
                new_chunks_data.append({
                    "text": txt,
                    "meta": {"source": fname, "type": file_type, "chunk_id": i, **meta_extra}
                })
        old_manifest[fname] = disk_files[fname]

    # Embedding
    if new_chunks_data:
        print(f"   [Embed] Calcolo vettori per {len(new_chunks_data)} nuovi chunk...")
        texts = [c["text"] for c in new_chunks_data]
        new_embeds = embedder.encode(texts, convert_to_numpy=True)
        current_chunks.extend(new_chunks_data)
        if current_embeddings is not None and len(current_embeddings) > 0:
            current_embeddings = np.vstack([current_embeddings, new_embeds])
        else:
            current_embeddings = new_embeds

    save_project_data(root, old_manifest, current_chunks, current_embeddings)
    
    memory_cache[payload.project_id] = {
        "manifest": old_manifest,
        "chunks": current_chunks,
        "embeddings": current_embeddings,
        "root": str(root)
    }

    # Debug Report per Tesi
    debug_report = {"project_id": payload.project_id, "files": []}
    for c in current_chunks:
        if c["meta"]["type"] in ["image", "pdf"]:
            debug_report["files"].append({
                "file": c["meta"]["source"], 
                "caption": c["meta"].get("caption", "N/A"),
                "preview": c["text"][:100]
            })
    
    current_script_dir = Path(__file__).parent.resolve()
    report_path = current_script_dir / f"_debug_report_project_{payload.project_id}.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(debug_report, f, indent=2)

    t_end = time.time()
    metrics_end = get_system_metrics()

    return {
        "ok": True, 
        "processed": len(to_process), 
        "total_chunks": len(current_chunks),
        "debug_file": str(report_path),
        "benchmark": {
            "duration_sec": round(t_end - t_start, 4),
            "ram_start_mb": metrics_start["ram_used_mb"],
            "ram_end_mb": metrics_end["ram_used_mb"],
            "files_processed_per_sec": round(len(to_process) / (t_end - t_start + 0.001), 2)
        }
    }

# ------------------------------------------------------------
# ROUTER AGENTICO (LLM-Based)
# ------------------------------------------------------------
def agentic_router(question: str, project_data: dict, model: str):
    """
    Decide la strategia usando l'LLM e i metadati.
    """
    has_images = any(c["meta"]["type"] == "image" for c in project_data["chunks"])
    has_pdf = any(c["meta"]["type"] == "pdf" for c in project_data["chunks"])
    
    tools_desc = """
    DECIDI STRUMENTO:
    - "visual_search": SE domanda chiede di guardare/descrivere immagini e ci sono immagini.
    - "text_search": SE domanda è su documenti, fatti, riassunti.
    - "reasoning_search": SE domanda è filosofica, vaga o richiede ragionamento complesso.
    """
    
    context = f"Immagini nel DB: {has_images}. PDF nel DB: {has_pdf}."
    prompt = f"{tools_desc}\n{context}\nQUERY: '{question}'\nRISPONDI SOLO COL NOME DEL TOOL."
    
    try:
        # Usiamo un modello veloce se possibile, altrimenti quello passato
        decision = call_llm(prompt, model).lower().strip()
        if "visual" in decision and has_images: return "visual_search"
        if "reasoning" in decision: return "reasoning_search"
    except: pass
    
    return "text_search" # Default

# ------------------------------------------------------------
# QUERY ENDPOINT (ULTIMATE EDITION)
# ------------------------------------------------------------
@app.post("/query")
async def query(q: QueryIn):
    t_start = time.time()
    
    project = memory_cache.get(q.project_id)
    if not project: raise HTTPException(400, "Progetto non caricato. Esegui /index.")

    chunks = project["chunks"]
    embeddings = project["embeddings"]
    if not chunks or embeddings is None or len(embeddings) == 0:
         return {"answer": "Progetto vuoto.", "citations": []}

    # 1. Routing Agentico
    pipeline = agentic_router(q.question, project, q.model or "qwen2.5:7b")
    print(f"[Agent] 🧠 Pipeline: {pipeline}")

    # 2. Retrieval
    t_retrieval_start = time.time()
    retrieved_context = []
    sources = set()
    
    # Setup Ricerca
    top_k = 8 if pipeline == "reasoning_search" else 5
    
    if pipeline == "visual_search":
        # Filtra solo immagini per la ricerca
        img_indices = [i for i, c in enumerate(chunks) if c["meta"]["type"] == "image"]
        if img_indices:
            img_embeds = embeddings[img_indices]
            q_emb = embedder.encode([q.question], convert_to_numpy=True)
            local_scores = np.dot(img_embeds, q_emb.T).flatten()
            top_local = np.argsort(local_scores)[::-1][:3]
            for li in top_local:
                real_idx = img_indices[li]
                c = chunks[real_idx]
                retrieved_context.append(f"--- FOTO: {c['meta']['source']} ---\n{c['text']}")
                sources.add(c['meta']['source'])
    else:
        # Ricerca standard (testo/pdf)
        q_emb = embedder.encode([q.question], convert_to_numpy=True)
        scores = np.dot(embeddings, q_emb.T).flatten()
        top_indices = np.argsort(scores)[::-1][:top_k]
        
        for idx in top_indices:
            if scores[idx] < 0.22: continue # Soglia tollerante
            c = chunks[idx]
            retrieved_context.append(f"--- Doc: {c['meta']['source']} ---\n{c['text']}")
            sources.add(c['meta']['source'])
            
    t_retrieval_end = time.time()
    context_str = "\n\n".join(retrieved_context)

    # 3. Costruzione Storico
    chat_history_str = ""
    if q.history:
        for msg in q.history[-4:]: # Ultimi 4 scambi
            role = "UTENTE" if msg.get("role") == "user" else "ASSISTENTE"
            content = msg.get("content", "").replace("\n", " ")
            chat_history_str += f"{role}: {content}\n"

    # 4. Generazione Risposta (System Prompt "Thesis-Grade")
    system_prompt = f"""
Sei un assistente intelligente.
⚠️ REGOLA SUPREMA: RISPONDI SEMPRE E SOLO IN ITALIANO. ⚠️

MODALITÀ: {pipeline.upper()}

⚠️ DIRETTIVE CRITICHE PER IL MODELLO:
1. Rispondi ESCLUSIVAMENTE in ITALIANO. Non usare MAI caratteri cinesi, testo in inglese o altre lingue.
2. NON includere premesse tecniche o meta-commenti sulla lingua (es. "La lingua è impostata su..."). Fornisci direttamente la risposta finale.
3. Se devi citare termini tecnici inglesi, fallo tra parentesi, ma la frase deve essere in italiano.
4. Dopo aver elaborato la risposta controlla che non ci siano caratteri cinesi o non italiani. Se li trovi, correggili in italiano.

ISTRUZIONI OPERATIVE:
- Usa il CONTESTO fornito per i fatti.
- Usa lo STORICO per capire i pronomi e i riferimenti (es. "chi è lui?").
- Se l'informazione manca, dillo chiaramente in italiano.

📘 CONTESTO RECUPERATO:
{context_str}

💬 STORICO:
{chat_history_str}

❓ DOMANDA:
{q.question}

✍️ RISPOSTA (ITALIANO):
"""
    
    t_gen_start = time.time()
    answer = call_llm(system_prompt, q.model or "qwen2.5:7b")
    t_gen_end = time.time()

    t_total_end = time.time()
    metrics = get_system_metrics()

    return {
        "answer": answer,
        "pipeline": pipeline,
        "sources": list(sources),
        "debug_info": {"retrieved": len(retrieved_context)},
        "benchmark": {
            "total_latency_sec": round(t_total_end - t_start, 4),
            "retrieval_latency_sec": round(t_retrieval_end - t_retrieval_start, 4),
            "generation_latency_sec": round(t_gen_end - t_gen_start, 4),
            "ram_usage_mb": metrics["ram_used_mb"],
            "cpu_percent": metrics["cpu_percent"]
        }
    }

# ------------------------------------------------------------
# STATUS
# ------------------------------------------------------------
@app.get("/status")
def status():
    return {
        "status": "ok", 
        "indexed_projects": list(memory_cache.keys()),
        "telemetry": get_system_metrics()
    }

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)