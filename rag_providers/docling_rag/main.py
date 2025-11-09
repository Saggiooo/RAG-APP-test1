from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
from dotenv import load_dotenv
import os, time, traceback, requests

# ------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------
load_dotenv()
OLLAMA = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")

app = FastAPI(title="RAG Provider - Docling_RAG", version="1.0.0")
docling_instances = {}  # cache per progetti

# ------------------------------------------------------------
# MODELLI INPUT
# ------------------------------------------------------------
class IndexIn(BaseModel):
    project_id: int
    folder_path: str

class QueryIn(BaseModel):
    project_id: int
    question: str
    model: str | None = "qwen2.5:7b"  # default

# ------------------------------------------------------------
# FUNZIONE LLM (Ollama)
# ------------------------------------------------------------
def ollama_generate(prompt: str, model: str):
    try:
        r = requests.post(
            f"{OLLAMA}/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=180,
        )
        r.raise_for_status()
        return r.json().get("response", "").strip()
    except Exception as e:
        print(f"[LLM ERROR] {e}")
        return f"[Errore LLM: {e}]"

# ------------------------------------------------------------
# STATUS
# ------------------------------------------------------------
@app.get("/status")
def status():
    try:
        r = requests.get(f"{OLLAMA}/api/tags", timeout=1.5)
        online = r.ok
    except Exception:
        online = False
    return {"engine": "docling_rag", "ollama_online": online}

# ------------------------------------------------------------
# INDEX (usa Docling per parsing/OCR)
# ------------------------------------------------------------
@app.post("/index")
async def index_folder(payload: IndexIn):
    from docling.document_converter import DocumentConverter

    root = Path(payload.folder_path).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise HTTPException(status_code=400, detail=f"Cartella non valida: {root}")

    print(f"\n[Docling_RAG] 🚀 Indicizzazione progetto {payload.project_id}")
    print(f"[Docling_RAG] Cartella: {root}")

    try:
        # tenta pipeline OCR, fallback su default
        try:
            converter = DocumentConverter(pipeline_name="ocr-tesseract")
            print("[Docling_RAG] ✅ Pipeline OCR Tesseract attivata.")
        except Exception:
            converter = DocumentConverter()
            print("[Docling_RAG] ⚠️ Pipeline OCR non disponibile, uso default parser.")

        docs = []
        supported_ext = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".docx", ".pptx", ".txt"}

        for file in root.glob("*"):
            if not file.is_file() or file.suffix.lower() not in supported_ext:
                continue

            print(f"[Docling_RAG] Elaboro: {file.name}")
            try:
                if file.suffix.lower() == ".txt":
                    text = file.read_text(encoding="utf-8", errors="ignore")
                else:
                    result = converter.convert(file)
                    if hasattr(result, "document") and result.document:
                        doc = result.document
                        text = doc.export_to_markdown()
                    elif hasattr(result, "text") and result.text:
                        text = result.text
                    else:
                        text = ""
                if text:
                    docs.append({"file": file.name, "content": text})
            except Exception as e:
                print(f"[Docling_RAG] ⚠️ Errore su {file.name}: {e}")

        docling_instances[payload.project_id] = docs
        print(f"[Docling_RAG] ✅ Indicizzazione completata ({len(docs)} file).")
        return {"ok": True, "indexed_files": len(docs)}
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Errore durante indicizzazione: {e}")

# ------------------------------------------------------------
# QUERY → costruiamo prompt e mandiamo a Ollama
# ------------------------------------------------------------
@app.post("/query")
async def query(q: QueryIn):
    docs = docling_instances.get(q.project_id)
    if not docs:
        raise HTTPException(status_code=400, detail="Nessun progetto indicizzato. Esegui prima /index.")

    # Concateno contesto (limito per non esplodere prompt)
    context = "\n\n".join([d["content"][:1500] for d in docs])
    prompt = f"""
Rispondi in italiano alla domanda seguente basandoti SOLO sul contesto fornito.
Se non trovi la risposta, dì chiaramente che non è presente nel documento.

📘 CONTENUTO:
{context}

❓ DOMANDA:
{q.question}

✍️ RISPOSTA:
"""

    print(f"\n[Docling_RAG] ❓ Query: {q.question}")
    answer = ollama_generate(prompt, q.model or "qwen2.5:7b")

    return {
        "answer": answer,
        "citations": [{"file": d["file"]} for d in docs],
        "timestamp": time.time(),
    }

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


@app.get("/debug/{project_id}")
def debug_docs(project_id: int):
    docs = docling_instances.get(project_id, [])
    if not docs:
        return {"msg": "Nessun documento caricato"}
    return {"documents": docs}
