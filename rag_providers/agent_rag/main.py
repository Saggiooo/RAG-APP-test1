from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
from dotenv import load_dotenv
import os, time, traceback, requests, shutil, json

# ------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------
load_dotenv()
OLLAMA = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
LMSTUDIO = os.getenv("LMSTUDIO_BASE_URL", "http://127.0.0.1:1234")  # esempio

app = FastAPI(title="RAG Provider - Agent_RAG", version="1.0.0")

# memory cache
agent_instances = {}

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
# HELPER: chiamate LLM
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

# ------------------------------------------------------------
# HELPER: router intelligente
# ------------------------------------------------------------
def decide_pipeline(question: str, indexed_data: dict):
    q = question.lower()

    # se il progetto contiene immagini, decidiamo se serve Vision o semantico
    has_images = any(f["type"] == "image" for f in indexed_data.get("files", []))

    if has_images:
        if any(w in q for w in ["conta", "leggi", "testo", "cosa c'è scritto", "quante persone", "chi c'è"]):
            return "vision_direct"
        return "image_semantic"

    # se query include concetti di tempo o aggiornamento
    if any(w in q for w in ["oggi", "attuale", "adesso", "prezzo", "ora", "ultimo"]):
        return "websearch"

    # se query breve o vaga
    if len(q.split()) < 5 or "?" not in q:
        return "multiquery"

    return "text_base"

# ------------------------------------------------------------
# INDEX: indicizza testi + immagini
# ------------------------------------------------------------
@app.post("/index")
async def index_folder(payload: IndexIn):
    from sentence_transformers import SentenceTransformer
    from chromadb import Client
    import chromadb.utils.embedding_functions as ef
    from PIL import Image
    import numpy as np

    root = Path(payload.folder_path).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise HTTPException(status_code=400, detail=f"Cartella non valida: {root}")

    print(f"\n[Agent_RAG] 🚀 Indicizzazione progetto {payload.project_id}")
    print(f"[Agent_RAG] Cartella: {root}")

    text_model = SentenceTransformer("BAAI/bge-small-en-v1.5")
    try:
        from open_clip import create_model_and_transforms, get_tokenizer
        clip_model, _, preprocess = create_model_and_transforms("ViT-B-32", pretrained="openai")
    except Exception as e:
        clip_model, preprocess = None, None
        print("[Agent_RAG] ⚠️ CLIP non disponibile, indicizzazione solo testuale.")

    docs = []
    files_meta = []

    for file in root.glob("*"):
        if not file.is_file() or file.name.startswith("."):
            continue
        ext = file.suffix.lower()
        if ext in [".txt", ".md", ".pdf", ".docx"]:
            text = file.read_text(encoding="utf-8", errors="ignore")
            docs.append(text)
            files_meta.append({"file": file.name, "type": "text", "content": text[:1000]})
        elif ext in [".png", ".jpg", ".jpeg"] and clip_model:
            try:
                from transformers import BlipProcessor, BlipForConditionalGeneration
                from PIL import Image

                processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
                blip_model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")

                raw_image = Image.open(file).convert("RGB")
                inputs = processor(raw_image, return_tensors="pt")
                out = blip_model.generate(**inputs, max_new_tokens=80, repetition_penalty=1.2, temperature=0.7)
                caption = processor.decode(out[0], skip_special_tokens=True)

                files_meta.append({"file": file.name, "type": "image", "caption": caption})
                print(f"[Agent_RAG] 🖼️ Caption generata: {caption}")

            except Exception as e:
                print(f"[Agent_RAG] ⚠️ Caption BLIP fallita su {file.name}: {e}")


    agent_instances[payload.project_id] = {"root": str(root), "files": files_meta, "docs": docs}
    print(f"[Agent_RAG] ✅ Indicizzazione completata ({len(files_meta)} file).")
    return {"ok": True, "indexed_files": len(files_meta)}

# ------------------------------------------------------------
# QUERY: routing intelligente
# ------------------------------------------------------------
@app.post("/query")
async def query(q: QueryIn):
    project = agent_instances.get(q.project_id)
    if not project:
        raise HTTPException(status_code=400, detail="Nessun progetto indicizzato. Esegui prima /index.")

    pipeline = decide_pipeline(q.question, project)
    print(f"\n[Agent_RAG] 🧠 Query: {q.question}")
    print(f"[Agent_RAG] 🔍 Pipeline scelta: {pipeline}")

    answer = ""
    context = ""

    try:
        if pipeline == "text_base":
            # testo classico
            context = "\n\n".join(project["docs"][:3])
            prompt = f"""
Rispondi in italiano alla domanda seguente basandoti SOLO sul contesto fornito.
Se non trovi la risposta, dì che non è presente nel documento.

📘 CONTENUTO:
{context}

❓ DOMANDA:
{q.question}

✍️ RISPOSTA:
"""
            answer = call_llm(prompt, q.model)

        elif pipeline == "image_semantic":
            from torch.nn.functional import cosine_similarity
            import torch
            from PIL import Image

            print("[Agent_RAG] 🖼️ Image semantic pipeline attiva.")

            # 1️⃣ Carica modello CLIP (solo encoding, niente caption)
            try:
                from open_clip import create_model_and_transforms, get_tokenizer
                clip_model, _, preprocess = create_model_and_transforms("ViT-B-32", pretrained="openai")
                clip_model.eval()
                tokenizer = get_tokenizer("ViT-B-32")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"CLIP non disponibile per il retrieval semantico: {e}")

            # 2️⃣ Calcola embedding della query testuale
            with torch.no_grad():
                text_features = clip_model.encode_text(tokenizer([q.question]))
                text_features /= text_features.norm(dim=-1, keepdim=True)

            # 3️⃣ Calcola embedding per ogni immagine indicizzata
            similarities = []
            for f in project["files"]:
                if f["type"] != "image":
                    continue
                img_path = Path(project["root"]) / f["file"]
                try:
                    image = preprocess(Image.open(img_path)).unsqueeze(0)
                    with torch.no_grad():
                        img_features = clip_model.encode_image(image)
                        img_features /= img_features.norm(dim=-1, keepdim=True)
                        sim = cosine_similarity(text_features, img_features)
                        similarities.append((float(sim.item()), f["file"]))
                except Exception as e:
                    print(f"[Agent_RAG] ⚠️ Errore su {f['file']}: {e}")

            if not similarities:
                raise HTTPException(status_code=400, detail="Nessuna immagine indicizzata o leggibile.")

            # 4️⃣ Seleziona l'immagine più simile
            best_sim, best_file = max(similarities, key=lambda x: x[0])
            print(f"[Agent_RAG] 📷 Miglior match: {best_file} (similarità {best_sim:.3f})")

            # 5️⃣ Recupera eventuale caption salvata durante l'indicizzazione
            caption = next((f.get("caption") for f in project["files"] if f["file"] == best_file), None)

            # 6️⃣ Prompt intelligente per LLM
            prompt = f"""
Hai accesso a un set di immagini. 
La più pertinente alla domanda è '{best_file}' (similarità {best_sim:.2f}).

Descrizione dell'immagine: "{caption or 'Nessuna descrizione disponibile.'}"

Domanda: "{q.question}"

Rispondi in italiano in base alla descrizione, senza inventare dettagli non coerenti e prima traducendo in italiano la descrizione per rispondere correttamente (non scrivere la traduzione nella risposta ma scrivi solo la risposta).
"""

            answer = call_llm(prompt, q.model)



        elif pipeline == "vision_direct":
            print(f"[Agent_RAG] 🎥 Vision pipeline attiva per modello {q.model or 'qwen2-vl:7b'}")

            # Trova l'immagine più pertinente (prima immagine indicizzata o la più recente)
            img_file = next((f["file"] for f in project["files"] if f["type"] == "image"), None)
            if not img_file:
                raise HTTPException(status_code=400, detail="Nessuna immagine trovata per l'analisi visiva.")

            img_path = Path(project["root"]) / img_file

            # Se il modello non è specificato, fallback su qwen2-vl:7b
            model_name = q.model or "qwen2-vl:7b"

            # Prompt chiaro e conciso
            prompt = f"Osserva attentamente l'immagine allegata e rispondi in italiano alla domanda: {q.question}"

            try:
                # Invia immagine al modello Vision (via Ollama o OpenRouter se configurato)
                print(f"[Agent_RAG] 🧠 Invio immagine a modello vision: {model_name}")
                import base64

                # leggi immagine e convertila in base64
                with open(img_path, "rb") as f:
                    img_b64 = base64.b64encode(f.read()).decode("utf-8")

                r = requests.post(
                    f"{OLLAMA}/api/generate",
                    json={
                        "model": model_name,
                        "prompt": prompt,
                        "stream": False,
                        "images": [img_b64],
                    },
                    timeout=240,
                )

                r.raise_for_status()
                answer = r.json().get("response", "").strip() or "[Nessuna risposta generata]"
            except Exception as e:
                traceback.print_exc()
                answer = f"[Errore Vision Model: {e}]"

            print(f"[Agent_RAG] 📷 Vision risposta: {answer[:120]}...")


        elif pipeline == "multiquery":
            sub_prompts = [f"Riformula la domanda '{q.question}' in modo diverso n.{i}" for i in range(1, 4)]
            expansions = [call_llm(p, "qwen2.5:7b") for p in sub_prompts]
            all_docs = "\n".join(project["docs"][:2])
            prompt = f"""
Ecco alcune riformulazioni della domanda: {expansions}.
Basandoti sul seguente contesto, rispondi nel modo più preciso possibile.

📘 CONTENUTO:
{all_docs}

❓ DOMANDA ORIGINALE:
{q.question}

✍️ RISPOSTA:
"""
            answer = call_llm(prompt, q.model)

        elif pipeline == "websearch":
            answer = "🔎 Questa domanda richiede informazioni aggiornate. Usa una pipeline con WebSearch (non implementata)."

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Errore durante query: {e}")

    return {
        "answer": answer,
        "pipeline": pipeline,
        "timestamp": time.time(),
        "citations": [f["file"] for f in project["files"]],
    }

# ------------------------------------------------------------
# STATUS
# ------------------------------------------------------------
@app.get("/status")
def status():
    try:
        r_ollama = requests.get(f"{OLLAMA}/api/tags", timeout=1.5)
        r_lm = requests.get(f"{LMSTUDIO}/v1/models", timeout=1.5)
        return {
            "engine": "agent_rag",
            "ollama_online": r_ollama.ok,
            "lmstudio_online": r_lm.ok,
            "indexed_projects": len(agent_instances),
        }
    except Exception:
        return {"engine": "agent_rag", "online": False}
    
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
