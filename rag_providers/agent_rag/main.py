from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
from dotenv import load_dotenv
import os, time, shutil, json, traceback, requests
import numpy as np
import psutil # <--- Monitoraggio Risorse
from duckduckgo_search import DDGS # <--- Nuova libreria per ricerche web

# --- LIBRERIE RAG & PARSING ---
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from PIL import Image
import pytesseract
import docx
import torch # <--- Monitoraggio GPU

# Docling (Parsing avanzato PDF)
from docling.document_converter import DocumentConverter, PdfFormatOption

# Docling aggiunta implementazione per immagini nei PDF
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
    """Gestisce chiamate a LM Studio o Ollama restituendo testo e metriche token"""
    try:
        base = LMSTUDIO if "ewyuqwu" in model else OLLAMA #gpt-oss tolo da if "..." inserisco "ewyuqwu"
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
            "input_tokens": data.get("prompt_eval_count", 0), # Token letti (Input)
            "output_tokens": data.get("eval_count", 0)        # Token generati (Output)
        }
    except Exception as e:
        print(f"[LLM ERROR] {e}")
        return {"text": f"[Errore LLM: {e}]", "input_tokens": 0, "output_tokens": 0}

def process_pdf_docling(file_path: Path):
    try:
        result = doc_converter.convert(file_path)
        return result.document.export_to_markdown()
    except Exception as e:
        print(f"⚠️ Errore Docling su {file_path.name}: {e}")
        return ""
    

def process_pdf_docling_with_images(file_path: Path):
    # 1. Configura le opzioni della Pipeline
    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = True
    pipeline_options.do_table_structure = True 
    pipeline_options.generate_picture_images = True  

    # 2. Crea il converter
    doc_converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
        }
    )

    # 3. Converti
    result = doc_converter.convert(file_path)
    
    # 4. Export del testo base
    full_text = result.document.export_to_markdown()

    # 5. Iterazione immagini
    extracted_captions = []
    
    for element, level in result.document.iterate_items():
        if element.label == "picture" or element.label == "figure":
            
            # --- FIX QUI SOTTO ---
            # element.image è un ImageRef. Dobbiamo accedere alla proprietà .pil_image
            image_ref = getattr(element, "image", None)
            image_pil = getattr(image_ref, "pil_image", None) if image_ref else None
            
            if image_pil:
                try:
                    if blip_model and blip_processor:
                        # Ora image_pil è un vero oggetto PIL Image
                        inputs = blip_processor(image_pil, return_tensors="pt")
                        out = blip_model.generate(**inputs, max_new_tokens=50)
                        caption = blip_processor.decode(out[0], skip_special_tokens=True)
                        
                        print(f"   [Vision] Immagine analizzata: '{caption}'") # Debug utile
                        extracted_captions.append(f"\n> [IMMAGINE RILEVATA: {caption}]\n")
                except Exception as e:
                    print(f"Errore captioning immagine PDF: {e}")
    
    return full_text + "\n".join(extracted_captions)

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
# HELPER WEB SEARCH
# ------------------------------------------------------------
def search_web(query: str, max_results=4):
    """Cerca su internet usando DuckDuckGo (No API Key required)"""
    print(f"   [Web] 🌍 Ricerca online: '{query}'...")
    try:
        # Usa DDGS per cercare testo
        # Nota: DDGS().text(...) è il metodo corretto per le versioni recenti
        results = DDGS().text(query, max_results=max_results)
        
        if not results:
            return ""
        
        formatted = []
        for r in results:
            formatted.append(f"--- 🌍 WEB: {r['title']} ---\n{r['body']}\nURL: {r['href']}")
        
        return "\n\n".join(formatted)
    except Exception as e:
        print(f"   [Web] ⚠️ Errore ricerca: {e}")
        return ""

# ------------------------------------------------------------
# INDEXING ENDPOINT (INCREMENTALE + BENCHMARK)
# ------------------------------------------------------------
# ... (imports e helper functions rimangono uguali, cambia solo l'endpoint index_folder) ...

@app.post("/index")
async def index_folder(payload: IndexIn):
    t_start_total = time.time()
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

    for fname in old_manifest:
        if fname not in disk_files: to_delete.append(fname)

    for fname, mtime in disk_files.items():
        if fname not in old_manifest: to_process.append(fname)
        elif mtime > old_manifest[fname]:
            to_delete.append(fname)
            to_process.append(fname)

    # Se non c'è nulla da fare
    if not to_process and not to_delete and payload.project_id in memory_cache:
        return {"ok": True, "msg": "Up to date", "processed": 0}

    # Pulizia (Veloce, trascurabile nel benchmark)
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

    # --- ⏱️ FASE 1: INGESTION (Parsing, OCR, Chunking) ---
    t_ingest_start = time.time()
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200, separators=["\n\n", "\n", ". ", " ", ""])
    new_chunks_data = []

    for fname in to_process:
        print(f"   [Ingest] {fname}...")
        file_path = root / fname
        content = ""
        file_type = "unknown"
        meta_extra = {}
        ext = file_path.suffix.lower()

        if ext == ".pdf":
            #content = process_pdf_docling(file_path) # Indiciz. con Docling standard
            content = process_pdf_docling_with_images(file_path) # Indiciz. con Docling + Immagini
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
    
    t_ingest_end = time.time() # Fine Ingestion

    # --- ⏱️ FASE 2: INDEXING (Embedding calculation) ---
    t_index_start = time.time()
    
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
    
    t_index_end = time.time() # Fine Indexing

    # Report di Debug (Logica invariata)
    debug_report = {"project_id": payload.project_id, "files": []}
    for c in current_chunks:
        if c["meta"]["type"] in ["image", "pdf"]:
            debug_report["files"].append({
                "file": c["meta"]["source"], 
                "preview": c["text"][:100]
            })
    current_script_dir = Path(__file__).parent.resolve()
    with open(current_script_dir / f"_debug_report_project_{payload.project_id}.json", "w", encoding="utf-8") as f:
        json.dump(debug_report, f, indent=2)

    metrics_end = get_system_metrics()

    return {
        "ok": True, 
        "processed": len(to_process), 
        "total_chunks": len(current_chunks),
        "benchmark": {
            "ingestion_sec": round(t_ingest_end - t_ingest_start, 4), # Tempo CPU/OCR
            "indexing_sec": round(t_index_end - t_index_start, 4),    # Tempo GPU/Vector
            "total_sec": round(time.time() - t_start_total, 4),
            "ram_peak_mb": max(metrics_start["ram_used_mb"], metrics_end["ram_used_mb"]),
            "cpu_percent": metrics_end["cpu_percent"]
        }
    }

# ------------------------------------------------------------
# ROUTER AGENTICO (LLM-Based)
# ------------------------------------------------------------
def agentic_router(question: str, has_images: bool, has_pdf: bool, model: str):
    """
    Decide strategia E Top-K basandosi SOLO sulla domanda e sulla disponibilità dei media.
    NON legge i documenti.
    """
    
    # Descrizione minimale per l'LLM: deve solo capire l'intento
    prompt = f"""
    SEI UN ROUTER DI RICERCA. IL TUO COMPITO È CONFIGURARE I PARAMETRI DI RICERCA.
    
    DATI DISPONIBILI NEL DB:
    - Immagini presenti: {"SÌ" if has_images else "NO"}
    - Documenti testo/PDF presenti: {"SÌ" if has_pdf else "NO"}
    
    ANALIZZA LA DOMANDA UTENTE: "{question}"
    
    DECIDI:
    1. PIPELINE:
       - "web_search": SE la domanda riguarda eventi recenti, meteo, ultime notizie, prezzi attuali, età attuali, o argomenti generali che probabilmente NON sono nei documenti locali.
       - "visual_search": SE l'utente chiede esplicitamente di descrivere/guardare un'immagine E ci sono immagini.
       - "text_search": Per domande puntuali/semplici (es. "Chi è X?", a meno che non richieda anche altre informazioni per cui è richiesta una web_search).
       - "reasoning_search": Per domande vaghe, riassunti ampi o analisi complesse.

    2. TOP_K (Quanto leggere?):
       - 8-10: Domanda semplice.
       - 15-25: Domanda complessa/riassuntiva.

    FORMATO RISPOSTA (Pipeline | K):
    Esempio: text_search | 20
    """
    
    default_pipeline = "text_search"
    default_k = 15

    try:
        # Chiamata LLM leggera (input token minimi: solo la domanda)
        res = call_llm(prompt, model)
        decision_text = res["text"].strip()
        
        parts = decision_text.split("|")
        raw_pipeline = parts[0].strip().lower() # Usiamo una var temporanea
        
        # --- LOGICA DI ASSEGNAZIONE CORRETTA ---
        if "web" in raw_pipeline:
            pipeline = "web_search"
        elif "visual" in raw_pipeline and has_images:
            pipeline = "visual_search"
        elif "reasoning" in raw_pipeline:
            pipeline = "reasoning_search"
        else:
            # Fallback su text_search per tutto il resto (o se visual ma senza immagini)
            pipeline = "text_search"

        # 2. Parsing Top-K
        if len(parts) > 1:
            k_val = int(''.join(filter(str.isdigit, parts[1])))
            k_val = max(1, min(k_val, 25)) # Clamp tra 1 e 25
        else:
            k_val = 15 if pipeline == "reasoning_search" else 5

        return pipeline, k_val

    except Exception as e:
        print(f"[Router Error] {e}")
        return default_pipeline, default_k

# ------------------------------------------------------------
# QUERY ENDPOINT (versione A)
# ------------------------------------------------------------

# @app.post("/query")
# async def query(q: QueryIn):
#     t_start = time.time()
    
#     project = memory_cache.get(q.project_id)
#     if not project: raise HTTPException(400, "Progetto non caricato. Esegui /index.")

#     chunks = project["chunks"]
#     embeddings = project["embeddings"]
#     if not chunks or embeddings is None or len(embeddings) == 0:
#          return {"answer": "Progetto vuoto.", "citations": []}
    
#     # --- 1. PREPARAZIONE METADATI (Velocissimo) ---
#     # Controlliamo solo SE esistono immagini o pdf, senza leggere il testo
#     has_images = any(c["meta"]["type"] == "image" for c in chunks)
#     has_pdf = any(c["meta"]["type"] == "pdf" for c in chunks)

#     # 1. Routing Agentico
#     t_router_start = time.time()
#     pipeline, dynamic_k = agentic_router(q.question, has_images, has_pdf, q.model or "qwen2.5:7b")
#     t_router_end = time.time()
    
#     print(f"[Agent] 🧠 Decisione: {pipeline} con Top-K={dynamic_k}")

#     # 2. Retrieval
#     t_retrieval_start = time.time()
#     retrieved_context = []
#     sources = set()
    
#     top_k = dynamic_k
    
#     if pipeline == "visual_search":
#         # Per le immagini, usiamo un K leggermente ridotto se il modello ha esagerato,
#         # perché le descrizioni immagini sono lunghe.
#         visual_k = min(dynamic_k, 5) 
        
#         img_indices = [i for i, c in enumerate(chunks) if c["meta"]["type"] == "image"]
#         if img_indices:
#             img_embeds = embeddings[img_indices]
#             q_emb = embedder.encode([q.question], convert_to_numpy=True)
#             local_scores = np.dot(img_embeds, q_emb.T).flatten()
#             top_local = np.argsort(local_scores)[::-1][:visual_k]
#             for li in top_local:
#                 real_idx = img_indices[li]
#                 c = chunks[real_idx]
#                 retrieved_context.append(f"--- FOTO: {c['meta']['source']} ---\n{c['text']}")
#                 sources.add(c['meta']['source'])
#     else:
#         q_emb = embedder.encode([q.question], convert_to_numpy=True)
#         scores = np.dot(embeddings, q_emb.T).flatten()
#         top_indices = np.argsort(scores)[::-1][:top_k]
#         for idx in top_indices:
#             if scores[idx] < 0.22: continue
#             c = chunks[idx]
#             retrieved_context.append(f"--- Doc: {c['meta']['source']} ---\n{c['text']}")
#             sources.add(c['meta']['source'])

#     t_retrieval_end = time.time()
#     context_str = "\n\n".join(retrieved_context)

#     # 3. Costruzione Storico
#     chat_history_str = ""
#     if q.history:
#         for msg in q.history[-4:]:
#             role = "UTENTE" if msg.get("role") == "user" else "ASSISTENTE"
#             content = msg.get("content", "").replace("\n", " ")
#             chat_history_str += f"{role}: {content}\n"

#     # 4. Generazione Risposta
#     system_prompt = f"""
# Sei un assistente intelligente.
# ⚠️ REGOLA SUPREMA: RISPONDI SEMPRE E SOLO IN ITALIANO. ⚠️

# MODALITÀ: {pipeline.upper()}

# ISTRUZIONI:
# 1. Basati sul CONTESTO fornito.
# 2. Considera lo STORICO per capire i riferimenti.
# 3. Se non trovi la risposta, dillo onestamente.
# 4. Assicurati di non usare caratteri cinesi.
# 5. Usa markdown per formattare la risposta.
# 6. CONTROLLA ALLA FINE DOPO AVER RISPOSTO DI NON USARE CARATTERI CINESI O ALTRI CARATTERI STRANI!! (Importante)

# 📘 CONTESTO RECUPERATO:
# {context_str}

# 💬 STORICO:
# {chat_history_str}

# ❓ DOMANDA:
# {q.question}

# ✍️ RISPOSTA (ITALIANO):
# """
    
#     t_gen_start = time.time()
    
#     # CHIAMATA LLM CON ESTRAZIONE TOKEN
#     llm_result = call_llm(system_prompt, q.model or "qwen2.5:7b")
#     answer = llm_result["text"]
#     input_tokens = llm_result["input_tokens"]
#     output_tokens = llm_result["output_tokens"]
    
#     t_gen_end = time.time()

#     t_total_end = time.time()
#     metrics = get_system_metrics()

#     return {
#         "answer": answer,
#         "pipeline": pipeline,
#         "sources": list(sources),
#         "debug_info": {"retrieved": len(retrieved_context)},
#         "benchmark": {
#             "total_latency_sec": round(t_total_end - t_start, 4),
#             "routing_latency_sec": round(t_router_end - t_router_start, 4),
#             "retrieval_latency_sec": round(t_retrieval_end - t_retrieval_start, 4),
#             "generation_latency_sec": round(t_gen_end - t_gen_start, 4),
#             "ram_usage_mb": metrics["ram_used_mb"],
#             "cpu_percent": metrics["cpu_percent"],
#             # 👇 NUOVI DATI TOKEN
#             "input_tokens": input_tokens,
#             "output_tokens": output_tokens
#         }
#     }

# ------------------------------------------------------------
# QUERY ENDPOINT (versione B)
# ------------------------------------------------------------
@app.post("/query")
async def query(q: QueryIn):
    t_start = time.time()
    
    project = memory_cache.get(q.project_id)
    if not project: raise HTTPException(400, "Progetto non caricato. Esegui /index.")

    chunks = project["chunks"]
    embeddings = project["embeddings"]
    
    # Pre-check rapido
    has_images = any(c["meta"]["type"] == "image" for c in chunks)
    has_pdf = any(c["meta"]["type"] == "pdf" for c in chunks)

    # 1. Routing Agentico
    t_router_start = time.time()
    pipeline, dynamic_k = agentic_router(q.question, has_images, has_pdf, q.model or "qwen2.5:7b")
    t_router_end = time.time()
    
    print(f"[Agent] 🧠 Decisione: {pipeline} con Top-K={dynamic_k}")

    # 2. Retrieval (Web + Locale)
    t_retrieval_start = time.time()
    retrieved_context = []
    sources = set()
    
    # --- LOGICA WEB SEARCH ---
    if pipeline == "web_search":
        # A. Cerca su Internet
        web_content = search_web(q.question, max_results=4)
        if web_content:
            retrieved_context.append(f"=== 🌍 RISULTATI WEB ===\n{web_content}\n======================\n")
            sources.add("DuckDuckGo Web")
        
        # B. Cerca COMUNQUE nei documenti locali (Hybrid Context)
        # Utile se la domanda è "Confronta il mio PDF con le news online"
        q_emb = embedder.encode([q.question], convert_to_numpy=True)
        scores = np.dot(embeddings, q_emb.T).flatten()
        top_indices = np.argsort(scores)[::-1][:4] # Prendiamo 4 chunk locali di supporto
        for idx in top_indices:
            if scores[idx] < 0.10: continue # Filtro rumore
            c = chunks[idx]
            retrieved_context.append(f"--- Doc Locale: {c['meta']['source']} ---\n{c['text']}")
            sources.add(c['meta']['source'])
            
    # --- LOGICA VISUAL SEARCH ---
    elif pipeline == "visual_search":
        visual_k = min(dynamic_k, 5) 
        img_indices = [i for i, c in enumerate(chunks) if c["meta"]["type"] == "image"]
        if img_indices:
            img_embeds = embeddings[img_indices]
            q_emb = embedder.encode([q.question], convert_to_numpy=True)
            local_scores = np.dot(img_embeds, q_emb.T).flatten()
            top_local = np.argsort(local_scores)[::-1][:visual_k]
            for li in top_local:
                real_idx = img_indices[li]
                c = chunks[real_idx]
                retrieved_context.append(f"--- FOTO: {c['meta']['source']} ---\n{c['text']}")
                sources.add(c['meta']['source'])

    # --- LOGICA STANDARD (TEXT/REASONING) ---
    else:
        q_emb = embedder.encode([q.question], convert_to_numpy=True)
        scores = np.dot(embeddings, q_emb.T).flatten()
        top_indices = np.argsort(scores)[::-1][:dynamic_k]
        for idx in top_indices:
            if scores[idx] < 0.22: continue
            c = chunks[idx]
            retrieved_context.append(f"--- Doc: {c['meta']['source']} ---\n{c['text']}")
            sources.add(c['meta']['source'])

    t_retrieval_end = time.time()
    
    if not retrieved_context:
        context_str = "Nessun dato rilevante trovato nei documenti o sul web."
    else:
        context_str = "\n\n".join(retrieved_context)

    # 3. Costruzione Storico
    chat_history_str = ""
    if q.history:
        for msg in q.history[-4:]:
            role = "UTENTE" if msg.get("role") == "user" else "ASSISTENTE"
            content = msg.get("content", "").replace("\n", " ")
            chat_history_str += f"{role}: {content}\n"

    # 4. Generazione Risposta
    system_prompt = f"""
Sei un assistente intelligente ibrido (Web + Documenti).
⚠️ RISPONDI SEMPRE IN ITALIANO.
⚠️ NON USARE CARATTERI CINESI.

MODALITÀ ATTIVA: {pipeline.upper()}

ISTRUZIONI:
1. Usa le informazioni WEB per fatti recenti o generali.
2. Usa i DOCUMENTI LOCALI per dettagli specifici interni.
3. Se le fonti Web e Locali sono in conflitto, evidenzia la differenza.
4. Cita le fonti (es. "Secondo il web...", "Secondo il documento...").

📘 CONTESTO IBRIDO:
{context_str}

💬 STORICO CHAT:
{chat_history_str}

❓ DOMANDA:
{q.question}

✍️ RISPOSTA (ITALIANO):
"""
    
    t_gen_start = time.time()
    llm_result = call_llm(system_prompt, q.model or "qwen2.5:7b")
    
    t_gen_end = time.time()
    t_total_end = time.time()
    metrics = get_system_metrics()

    return {
        "answer": llm_result["text"],
        "pipeline": pipeline,
        "sources": list(sources),
        "debug_info": {"retrieved_chunks": len(retrieved_context)},
        "benchmark": {
            "total_latency_sec": round(t_total_end - t_start, 4),
            "routing_latency_sec": round(t_router_end - t_router_start, 4),
            "retrieval_latency_sec": round(t_retrieval_end - t_retrieval_start, 4),
            "generation_latency_sec": round(t_gen_end - t_gen_start, 4),
            "ram_usage_mb": metrics["ram_used_mb"],
            "cpu_percent": metrics["cpu_percent"],
            "input_tokens": llm_result.get("input_tokens", 0),
            "output_tokens": llm_result.get("output_tokens", 0)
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