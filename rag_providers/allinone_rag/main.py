from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
import os, time, traceback, subprocess
from dotenv import load_dotenv
import requests

# ------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------
load_dotenv()
OLLAMA = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
DEFAULT_MODEL = os.getenv("DEFAULT_LLM", "qwen2.5:7b")

app = FastAPI(title="RAG Provider - AllInOne", version="1.0.0")
rag_instances = {}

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

# ------------------------------------------------------------
# FUNZIONI DI SUPPORTO
# ------------------------------------------------------------
def ollama_generate(prompt: str, model: str = DEFAULT_MODEL) -> str:
    """Chiama Ollama per generare testo con il modello indicato."""
    try:
        r = requests.post(
            f"{OLLAMA}/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=300,
        )
        r.raise_for_status()
        return r.json().get("response", "").strip()
    except Exception as e:
        print(f"[AllInOne] ❌ Errore LLM: {e}")
        return f"[LLM error: {e}]"

# ------------------------------------------------------------
# STATUS
# ------------------------------------------------------------
@app.get("/status")
def status():
    """Verifica connessione con Ollama."""
    try:
        r = requests.get(f"{OLLAMA}/api/tags", timeout=2)
        online = r.ok
    except Exception:
        online = False
    return {"engine": "allinone_rag", "ollama_online": online}

# ------------------------------------------------------------
# INDEX
# ------------------------------------------------------------
@app.post("/index")
async def index_folder(payload: IndexIn):
    root = Path(payload.folder_path).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise HTTPException(status_code=400, detail=f"Cartella non valida: {root}")

    print(f"\n[AllInOne_RAG] 🚀 Indicizzazione progetto {payload.project_id}")
    print(f"[AllInOne_RAG] Cartella: {root}")

    docs = []
    supported_ext = {".pdf", ".docx", ".pptx", ".txt", ".png", ".jpg", ".jpeg", ".mp3", ".wav", ".m4a"}

    # Lazy imports per i parser speciali
    try:
        from docling.document_converter import DocumentConverter
        from docling.datamodel.pipeline_options import PipelineOptions
        DOC_AVAILABLE = True
    except Exception as e:
        print(f"[AllInOne_RAG] ⚠️ Docling non disponibile: {e}")
        DOC_AVAILABLE = False

    for file in root.glob("*"):
        if not file.is_file() or file.suffix.lower() not in supported_ext:
            continue

        suffix = file.suffix.lower()
        try:
            # ---- 1️⃣ TESTO e PDF via DOCLING ----
            if suffix in {".pdf", ".docx", ".pptx"} and DOC_AVAILABLE:
                converter = DocumentConverter(PipelineOptions())
                result = converter.convert(file)
                content = ""
                if hasattr(result, "document") and result.document:
                    doc = result.document
                    content = doc.export_to_markdown()[:2000]
                elif hasattr(result, "text") and result.text:
                    content = result.text[:2000]
                docs.append({"file": file.name, "content": content})
                print(f"[AllInOne_RAG] ✅ Estratto testo da {file.name} ({len(content)} chars)")

            # ---- 2️⃣ TXT ----
            elif suffix == ".txt":
                content = file.read_text(encoding="utf-8", errors="ignore")[:4000]
                docs.append({"file": file.name, "content": content})
                print(f"[AllInOne_RAG] ✅ Letto file di testo {file.name}")

            # ---- 3️⃣ IMMAGINI -> Qwen2-VL ----
            elif suffix in {".png", ".jpg", ".jpeg"}:
                print(f"[AllInOne_RAG] 🖼️ Analizzo immagine {file.name} con qwen3-vl:235b-cloud")
                prompt = (
                    "Descrivi dettagliatamente questa immagine in italiano, "
                    "spiegando cosa contiene e che contesto potrebbe avere."
                )
                image_prompt = {"model": "qwen3-vl:235b-cloud", "prompt": prompt, "images": [str(file)], "stream": False}
                try:
                    r = requests.post(f"{OLLAMA}/api/generate", json=image_prompt, timeout=180)
                    desc = r.json().get("response", "").strip()
                except Exception as e:
                    desc = f"[Errore OCR immagine: {e}]"
                docs.append({"file": file.name, "content": desc})
                print(f"[AllInOne_RAG] ✅ Descritta immagine {file.name}")

            # ---- 4️⃣ AUDIO -> Whisper ----
            elif suffix in {".mp3", ".wav", ".m4a"}:
                print(f"[AllInOne_RAG] 🎙️ Trascrivo audio {file.name} con Whisper")
                try:
                    result = subprocess.run(
                        ["whisper", str(file), "--model", "base", "--language", "it", "--output_format", "txt"],
                        capture_output=True, text=True
                    )
                    transcript = result.stdout or result.stderr
                    docs.append({"file": file.name, "content": transcript[:4000]})
                    print(f"[AllInOne_RAG] ✅ Trascritto audio {file.name}")
                except Exception as e:
                    print(f"[AllInOne_RAG] ⚠️ Errore trascrizione {file.name}: {e}")

        except Exception as e:
            print(f"[AllInOne_RAG] ⚠️ Errore analizzando {file.name}: {e}")

    if not docs:
        raise HTTPException(status_code=400, detail="Nessun file valido trovato o convertito.")

    rag_instances[payload.project_id] = docs
    print(f"[AllInOne_RAG] ✅ Indicizzazione completata ({len(docs)} file).")
    return {"ok": True, "indexed_files": len(docs), "documents": docs}

# ------------------------------------------------------------
# QUERY
# ------------------------------------------------------------
@app.post("/query")
async def query(q: QueryIn):
    docs = rag_instances.get(q.project_id)
    if not docs:
        raise HTTPException(status_code=400, detail="Nessun progetto indicizzato. Esegui prima /index.")

    model = q.model or DEFAULT_MODEL
    text_blocks = [d["content"] for d in docs if d.get("content")]

    context = "\n\n".join(text_blocks)[:16000]
    full_prompt = f"Contesto:\n{context}\n\nDomanda: {q.question}\nRispondi in modo accurato e sintetico."

    print(f"[AllInOne_RAG] 🤖 Query ricevuta con modello: {model}")
    answer = ollama_generate(full_prompt, model=model)

    return {"answer": answer, "timestamp": time.time(), "model": model}

# ------------------------------------------------------------
# CORS
# ------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
