from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
from dotenv import load_dotenv
import os, time, shutil, json, traceback, requests
import numpy as np

# --- LIBRERIE RAG & PARSING ---
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from PIL import Image
import pytesseract
import docx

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

app = FastAPI(title="RAG Provider - Agent_RAG (Thesis Edition + Persistent)", version="3.0.0")

# Cache in-memory per velocizzare le query (specchio dei dati su disco)
memory_cache = {}

# Inizializzazione Modelli Globali
print("[Init] Caricamento modelli di embedding e parsing...")
embedder = SentenceTransformer("BAAI/bge-small-en-v1.5")
doc_converter = DocumentConverter() # Docling

try:
    blip_processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
    blip_model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")
    print("[Init] Modello BLIP caricato.")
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
    model: str | None = "gpt-oss-20b"

# ------------------------------------------------------------
# STORAGE MANAGER (Gestione Persistenza)
# ------------------------------------------------------------
STORE_DIR_NAME = ".agent_rag_store"

def get_store_paths(root_path: Path):
    """Restituisce i percorsi dei file di storage per un progetto."""
    store_dir = root_path / STORE_DIR_NAME
    store_dir.mkdir(exist_ok=True)
    return {
        "manifest": store_dir / "manifest.json", # Mappa {filename: timestamp}
        "chunks": store_dir / "chunks.json",     # Lista dei chunk e metadati
        "embeddings": store_dir / "embeddings.npy" # Matrice numpy
    }

def load_project_data(root_path: Path):
    """Carica i dati dal disco se esistono."""
    paths = get_store_paths(root_path)
    
    # Se manca qualcosa, ritorna vuoto
    if not (paths["manifest"].exists() and paths["chunks"].exists() and paths["embeddings"].exists()):
        return {"manifest": {}, "chunks": [], "embeddings": None}

    try:
        with open(paths["manifest"], "r", encoding="utf-8") as f:
            manifest = json.load(f)
        with open(paths["chunks"], "r", encoding="utf-8") as f:
            chunks = json.load(f)
        embeddings = np.load(paths["embeddings"])
        return {"manifest": manifest, "chunks": chunks, "embeddings": embeddings}
    except Exception as e:
        print(f"[Storage] Errore caricamento dati (file corrotti?): {e}. Si riparte da zero.")
        return {"manifest": {}, "chunks": [], "embeddings": None}

def save_project_data(root_path: Path, manifest, chunks, embeddings):
    """Salva i dati su disco."""
    paths = get_store_paths(root_path)
    
    with open(paths["manifest"], "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    with open(paths["chunks"], "w", encoding="utf-8") as f:
        json.dump(chunks, f, indent=2, ensure_ascii=False)
    
    if embeddings is not None and len(embeddings) > 0:
        np.save(paths["embeddings"], embeddings)
    else:
        np.save(paths["embeddings"], np.array([]))

# ------------------------------------------------------------
# HELPER: Parsing e Ingestion
# ------------------------------------------------------------
def call_llm(prompt: str, model: str):
    """Gestisce chiamate a LM Studio o Ollama"""
    try:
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
    """Usa Docling per convertire PDF mantenendo la struttura in Markdown"""
    try:
        print(f"   ...Docling processing: {file_path.name}")
        result = doc_converter.convert(file_path)
        return result.document.export_to_markdown()
    except Exception as e:
        print(f"⚠️ Errore Docling su {file_path.name}: {e}")
        return ""

def process_docx(file_path: Path):
    try:
        doc = docx.Document(file_path)
        return "\n".join([para.text for para in doc.paragraphs])
    except Exception as e:
        print(f"⚠️ Errore Docx su {file_path.name}: {e}")
        return ""

def process_image_hybrid(file_path: Path):
    """Estrae testo (OCR) E genera descrizione (BLIP)"""
    ocr_text = ""
    caption = ""
    try:
        raw_image = Image.open(file_path).convert("RGB")
        # 1. OCR
        ocr_text = pytesseract.image_to_string(raw_image, lang='ita+eng')
        # 2. Captioning
        if blip_model:
            inputs = blip_processor(raw_image, return_tensors="pt")
            out = blip_model.generate(**inputs, max_new_tokens=80)
            caption = blip_processor.decode(out[0], skip_special_tokens=True)
    except Exception as e:
        print(f"⚠️ Errore elaborazione immagine {file_path.name}: {e}")

    full_content = f"Image Filename: {file_path.name}\nVisual Description: {caption}\nText in Image (OCR): {ocr_text}"
    return full_content, caption

# ------------------------------------------------------------
# INDEXING ENDPOINT (INCREMENTALE)
# ------------------------------------------------------------
@app.post("/index")
async def index_folder(payload: IndexIn):
    root = Path(payload.folder_path).expanduser().resolve()
    if not root.exists():
        raise HTTPException(status_code=400, detail="Cartella non valida")

    print(f"\n[Index] 🚀 Avvio indicizzazione incrementale progetto {payload.project_id}")
    
    # 1. Carica stato precedente (da disco)
    data = load_project_data(root)
    old_manifest = data["manifest"]
    current_chunks = data["chunks"]
    current_embeddings = data["embeddings"]

    # 2. Scansione file attuali su disco
    disk_files = {} 
    for f in root.glob("*"):
        # Ignora file nascosti e la cartella dello store
        if f.is_file() and not f.name.startswith(".") and f.name != STORE_DIR_NAME:
            disk_files[f.name] = f.stat().st_mtime

    # 3. Calcolo Differenze
    to_process = []  # Nuovi o modificati
    to_delete = []   # Rimossi o modificati (da pulire prima di riaggiungere)

    # A. Cerca file cancellati (nel manifesto ma non su disco)
    for fname in old_manifest:
        if fname not in disk_files:
            to_delete.append(fname)

    # B. Cerca file nuovi o modificati
    for fname, mtime in disk_files.items():
        if fname not in old_manifest:
            print(f"   [New] Rilevato nuovo file: {fname}")
            to_process.append(fname)
        elif mtime > old_manifest[fname]:
            print(f"   [Mod] Rilevato file modificato: {fname}")
            to_delete.append(fname) # Segna vecchia versione per rimozione
            to_process.append(fname) # Segna per ri-processamento
        else:
            pass # File invariato, lo saltiamo

    # Se non c'è nulla da fare e abbiamo già i dati in memoria, usciamo
    if not to_process and not to_delete and payload.project_id in memory_cache:
        print("[Index] ✅ Indice aggiornato. Nessuna modifica.")
        return {"ok": True, "msg": "Up to date", "processed": 0}

    # 4. Pulizia Vecchi Dati
    if to_delete:
        print(f"   [Clean] Rimozione dati per {len(to_delete)} file obsoleti...")
        # Filtriamo mantenendo solo i chunk la cui source NON è in to_delete
        indices_to_keep = [i for i, c in enumerate(current_chunks) if c["meta"]["source"] not in to_delete]
        
        # Aggiorna lista chunk
        current_chunks = [current_chunks[i] for i in indices_to_keep]
        
        # Aggiorna numpy embeddings
        if current_embeddings is not None and len(current_embeddings) > 0:
            current_embeddings = current_embeddings[indices_to_keep]
        else:
            current_embeddings = np.array([])
        
        # Aggiorna manifesto
        for fname in to_delete:
            if fname in old_manifest:
                del old_manifest[fname]

    # 5. Elaborazione Nuovi File (Ingestion Pipeline)
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200, separators=["\n\n", "\n", ". ", " ", ""])
    new_chunks_data = []

    for fname in to_process:
        file_path = root / fname
        content = ""
        file_type = "unknown"
        meta_extra = {}

        # Logica Multimodale
        ext = file_path.suffix.lower()
        if ext == ".pdf":
            content = process_pdf_docling(file_path)
            file_type = "pdf"
        elif ext in [".png", ".jpg", ".jpeg", ".bmp", ".dng"]: # DNG incluso!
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

        # Chunking
        if content.strip():
            if file_type == "image":
                chunks = [content]
            else:
                chunks = splitter.split_text(content)
            
            for i, txt in enumerate(chunks):
                new_chunks_data.append({
                    "text": txt,
                    "meta": {"source": fname, "type": file_type, "chunk_id": i, **meta_extra}
                })
        
        # Aggiorna manifesto con nuovo timestamp
        old_manifest[fname] = disk_files[fname]

    # 6. Calcolo Embeddings per i NUOVI chunk
    if new_chunks_data:
        print(f"   [Embed] Calcolo vettori per {len(new_chunks_data)} nuovi chunk...")
        texts = [c["text"] for c in new_chunks_data]
        new_embeds = embedder.encode(texts, convert_to_numpy=True)
        
        # Merge con esistenti
        current_chunks.extend(new_chunks_data)
        
        if current_embeddings is not None and len(current_embeddings) > 0:
            current_embeddings = np.vstack([current_embeddings, new_embeds])
        else:
            current_embeddings = new_embeds

    # 7. Salvataggio Persistente e Aggiornamento Cache
    save_project_data(root, old_manifest, current_chunks, current_embeddings)
    
    memory_cache[payload.project_id] = {
        "manifest": old_manifest,
        "chunks": current_chunks,
        "embeddings": current_embeddings,
        "root": str(root)
    }

    # ==========================================
    # MODIFICA PER TESI: Salvataggio Log Debug
    # ==========================================
    # Rigeneriamo il report basandoci sullo stato TOTALE dell'indice (vecchi + nuovi)
    debug_report = {
        "project_id": payload.project_id,
        "total_chunks": len(current_chunks),
        "files_analysis": []
    }

    # Usiamo i metadati salvati nei chunk per ricostruire il report
    for c in current_chunks:
        meta = c["meta"]
        text = c["text"]
        
        if meta["type"] == "image":
            debug_report["files_analysis"].append({
                "filename": meta["source"],
                "type": "image",
                "blip_caption": meta.get("caption", "N/A"),
                "full_combined_text": text 
            })
        elif meta["type"] == "pdf":
             # Evitiamo di intasare il log con migliaia di chunk pdf, mettiamo solo header se non presente
             # O una preview. Qui metto una preview semplice.
             debug_report["files_analysis"].append({
                "filename": meta["source"],
                "type": "pdf",
                "chunk_preview": text[:100] + "..." 
            })

    current_script_dir = Path(__file__).parent.resolve()
    report_filename = f"_debug_report_project_{payload.project_id}.json"
    report_path = current_script_dir / report_filename
    
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(debug_report, f, indent=2, ensure_ascii=False)
    
    print(f"[Index] 📝 Report di debug aggiornato in: {report_path}")
    # ==========================================

    return {"ok": True, "processed": len(to_process), "total_chunks": len(current_chunks), "debug_file": str(report_path)}

# ------------------------------------------------------------
# ROUTER AGENTICO (LLM-Based)
# ------------------------------------------------------------
def agentic_router(question: str, project_data: dict, model: str):
    """
    Chiede all'LLM quale strategia usare basandosi sui metadati disponibili.
    """
    # 1. Analisi contestuale (cosa abbiamo nel DB?)
    has_images = any(c["meta"]["type"] == "image" for c in project_data["chunks"])
    has_pdf = any(c["meta"]["type"] == "pdf" for c in project_data["chunks"])
    
    # 2. Prompt di Decisione per l'Agente
    tools_desc = """
    Seleziona la pipeline migliore per rispondere alla domanda utente.
    
    SCELTE DISPONIBILI:
    - "visual_search": OBBLIGATORIO se l'utente chiede dettagli visivi, descrizioni di scene, colori o oggetti, ma SOLO se ci sono immagini disponibili.
    - "text_search": Per domande su documenti, leggi, concetti, riassunti o dati specifici nel testo.
    - "reasoning_search": Se la domanda è vaga, filosofica o richiede un ragionamento complesso su più documenti.
    """
    
    context_info = f"""
    DATI DISPONIBILI NEL PROGETTO:
    - Immagini presenti: {"SÌ" if has_images else "NO"}
    - Documenti PDF/Testo presenti: {"SÌ" if has_pdf else "NO"}
    """

    prompt = f"""
    {tools_desc}
    
    {context_info}
    
    DOMANDA UTENTE: "{question}"
    
    RISPONDI SOLO ED ESCLUSIVAMENTE CON IL NOME DELLA PIPELINE (es. text_search). NIENT'ALTRO.
    """
    
    # Chiamiamo un modello piccolo e veloce per il routing (es. qwen o gpt-4o-mini se disponibile, qui usiamo quello passato)
    # Nota: per il routing l'ideale è un modello veloce. Se 'model' è pesante, rallenta.
    decision = call_llm(prompt, model)
    
    # Pulizia output (nel caso l'LLM sia chiacchierone)
    decision = decision.lower().strip().replace('"', '').replace("'", "")
    
    # Fallback di sicurezza
    if "visual" in decision and has_images: return "visual_search"
    if "reasoning" in decision: return "reasoning_search"
    return "text_search" # Default solido

# ------------------------------------------------------------
# QUERY ENDPOINT (Aggiornato per supportare le nuove pipeline)
# ------------------------------------------------------------
@app.post("/query")
async def query(q: QueryIn):
    # 1. Recupero Dati
    project = memory_cache.get(q.project_id)
    if not project:
        raise HTTPException(status_code=400, detail="Progetto non caricato. Esegui /index.")

    chunks = project["chunks"]
    embeddings = project["embeddings"]
    if not chunks or embeddings is None or len(embeddings) == 0:
         return {"answer": "Il progetto è vuoto.", "citations": []}

    # 2. Agente Decisore (Routing)
    # Usiamo lo stesso modello della chat per decidere, o uno fisso leggero se preferisci
    pipeline = agentic_router(q.question, project, q.model or "gpt-oss-20b")
    print(f"[Agent] 🧠 Decisione Router: {pipeline}")

    # 3. Esecuzione Pipeline
    retrieved_context = []
    sources = set()
    
    # --- PIPELINE A: RICERCA TESTUALE / IBRIDA STANDARD ---
    if pipeline == "text_search" or pipeline == "reasoning_search":
        query_emb = embedder.encode([q.question], convert_to_numpy=True)
        scores = np.dot(embeddings, query_emb.T).flatten()
        top_k = 5 if pipeline == "text_search" else 8 # Più contesto per reasoning
        
        top_indices = np.argsort(scores)[::-1][:top_k]
        
        for idx in top_indices:
            if scores[idx] < 0.25: continue
            c = chunks[idx]
            meta = c["meta"]
            # Formattiamo il contesto
            snippet = f"--- Doc: {meta['source']} ({meta['type']}) ---\n{c['text']}"
            retrieved_context.append(snippet)
            sources.add(meta["source"])

    # --- PIPELINE B: RICERCA VISIVA PURA (Focus su descrizioni immagini) ---
    elif pipeline == "visual_search":
        # Filtriamo solo i chunk che sono immagini per la ricerca
        img_indices = [i for i, c in enumerate(chunks) if c["meta"]["type"] == "image"]
        
        if not img_indices:
            # Fallback se non ci sono immagini
            return {"answer": "Non ho trovato immagini in questo progetto.", "pipeline": pipeline}

        # Ricerca vettoriale limitata alle immagini
        img_embeddings = embeddings[img_indices]
        query_emb = embedder.encode([q.question], convert_to_numpy=True)
        
        # Similarità locale
        scores = np.dot(img_embeddings, query_emb.T).flatten()
        top_k_local = np.argsort(scores)[::-1][:3]
        
        for local_idx in top_k_local:
            real_idx = img_indices[local_idx] # Mappiamo all'indice globale
            c = chunks[real_idx]
            retrieved_context.append(f"--- FOTO: {c['meta']['source']} ---\nDESCRIZIONE: {c['meta'].get('caption', '')}\nTESTO RILEVATO: {c['text']}")
            sources.add(c['meta']['source'])

    context_str = "\n\n".join(retrieved_context)

    # 4. Generazione Risposta
    system_prompt = f"""
Sei un assistente intelligente. 
MODALITÀ OPERATIVA: {pipeline.upper()}

Usa il contesto fornito per rispondere alla domanda dell'utente.
{ "Se ti viene chiesto di analizzare immagini, basati sulle descrizioni fornite." if pipeline == "visual_search" else "" }

📘 CONTESTO:
{context_str}

❓ DOMANDA:
{q.question}
"""
    
    answer = call_llm(system_prompt, q.model or "gpt-oss-20b")

    return {
        "answer": answer,
        "pipeline": pipeline,
        "sources": list(sources),
        "debug_info": {"retrieved": len(retrieved_context)}
    }
# ------------------------------------------------------------
# STATUS & CORS
# ------------------------------------------------------------
@app.get("/status")
def status():
    return {"status": "ok", "indexed_projects": list(memory_cache.keys())}

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)