from __future__ import annotations

import os
from pathlib import Path


PROVIDER_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("DATA_DIR", PROVIDER_ROOT / ".data")).expanduser().resolve()
PROJECTS_DIR = DATA_DIR / "projects"
PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
DEFAULT_LLM = os.getenv("DEFAULT_LLM", "qwen3:8b")
# Ragionamento ("thinking") dei modelli Ollama che lo supportano (Qwen3 & co.). Spento di
# default: allunga latenza e token di ogni risposta e del pianificatore di Agentic, e
# falserebbe il confronto di costo tra pipeline. Ollama ignora false sui modelli senza thinking.
OLLAMA_THINK = os.getenv("OLLAMA_THINK", "false").strip().casefold() in {"1", "true", "yes"}
# Opzioni di generazione inviate a OGNI chiamata Ollama (risposta, pianificatore, correzione).
# - num_ctx: senza, Ollama usa ~2.048 token e taglia l'INIZIO del prompt (le regole) senza
#   avvisare; 8.192 copre il contesto massimo (MAX_CONTEXT_CHARS) piu' la risposta.
# - temperature 0 + seed fisso: la stessa domanda produce la stessa risposta (riproducibilita').
# - num_predict: tetto alla lunghezza della risposta.
# Devono essere identiche tra le chiamate: se cambiano, Ollama ricarica il modello e la
# latenza misurata si gonfia.
OLLAMA_OPTIONS = {
    "num_ctx": int(os.getenv("OLLAMA_NUM_CTX", "8192")),
    "temperature": float(os.getenv("OLLAMA_TEMPERATURE", "0")),
    "seed": int(os.getenv("OLLAMA_SEED", "2026")),
    "num_predict": int(os.getenv("OLLAMA_NUM_PREDICT", "1024")),
}
VISION_PROVIDER = os.getenv("VISION_PROVIDER", "openai").strip().casefold()
if VISION_PROVIDER not in {"openai", "disabled"}:
    raise ValueError("VISION_PROVIDER deve essere 'openai' oppure 'disabled'")
VISION_MODEL = os.getenv("VISION_MODEL", "gpt-6-luna").strip()
VISION_IMAGE_DETAIL = os.getenv("VISION_IMAGE_DETAIL", "high").strip().casefold()
if VISION_IMAGE_DETAIL not in {"auto", "low", "high"}:
    raise ValueError("VISION_IMAGE_DETAIL deve essere 'auto', 'low' oppure 'high'")
VISION_MAX_OUTPUT_TOKENS = int(os.getenv("VISION_MAX_OUTPUT_TOKENS", "900"))

EMBED_MODEL = os.getenv("EMBED_MODEL", "intfloat/multilingual-e5-small")
# Commit Hugging Face fissati: ogni benchmark usa esattamente gli stessi pesi.
# "default" = ultima versione disponibile (sconsigliato per gli esperimenti).
EMBED_MODEL_REVISION = os.getenv(
    "EMBED_MODEL_REVISION", "614241f622f53c4eeff9890bdc4f31cfecc418b3"
)
RERANKER_MODEL = os.getenv(
    "RERANKER_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
)
RERANKER_MODEL_REVISION = os.getenv(
    "RERANKER_MODEL_REVISION", "1427fd652930e4ba29e8149678df786c240d8825"
)
VISUAL_EMBED_MODEL = os.getenv(
    "VISUAL_EMBED_MODEL", "sentence-transformers/clip-ViT-B-32"
)
VISUAL_MODEL_REVISION = os.getenv(
    "VISUAL_MODEL_REVISION", "327ab6726d33c0e22f920c83f2ff9e4bd38ca37f"
)

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))
RRF_K = int(os.getenv("RRF_K", "60"))
RERANK_CANDIDATES = int(os.getenv("RERANK_CANDIDATES", "16"))
MAX_CONTEXT_CHARS = int(os.getenv("MAX_CONTEXT_CHARS", "18000"))
MAX_VISUAL_PAGES = int(os.getenv("MAX_VISUAL_PAGES", "6"))
VISUAL_RENDER_SCALE = float(os.getenv("VISUAL_RENDER_SCALE", "1.5"))
PDF_PARSER = os.getenv("PDF_PARSER", "docling").strip().casefold()
if PDF_PARSER not in {"docling", "pdfium"}:
    raise ValueError("PDF_PARSER deve essere 'docling' oppure 'pdfium'")
DOCLING_VERSION = os.getenv("DOCLING_VERSION", "2.125.0").strip()
# Pagine convertite da Docling per volta: limita la RAM (vedi docling_parser).
DOCLING_PAGE_WINDOW = int(os.getenv("DOCLING_PAGE_WINDOW", "8"))
DOCLING_FALLBACK_TO_PDFIUM = os.getenv("DOCLING_FALLBACK_TO_PDFIUM", "true").casefold() in {
    "1",
    "true",
    "yes",
}
VISUAL_ARTIFACT_VERSION = "visual-elements-v2"

# --- Escalation cascade -------------------------------------------------------------
# Livelli testuali in ordine di costo crescente. Ogni livello deve essere una pipeline
# statica del registry; il livello visuale e' gestito separatamente (CASCADE_VISUAL).
CASCADE_LEVELS = tuple(
    level.strip()
    for level in os.getenv(
        "CASCADE_LEVELS", "hybrid_rrf,hybrid_reranked,agentic_iterative"
    ).split(",")
    if level.strip()
)


def _parse_thresholds(raw: str) -> dict[str, float]:
    thresholds: dict[str, float] = {}
    for item in raw.split(","):
        if ":" not in item:
            continue
        name, value = item.split(":", 1)
        thresholds[name.strip()] = float(value)
    return thresholds


# Soglie della baseline euristica (heuristic_v1), NON calibrate: il livello senza
# reranker usa una soglia piu' alta perche' la sua confidence e' meno informativa.
CASCADE_THRESHOLDS = _parse_thresholds(
    os.getenv(
        "CASCADE_THRESHOLDS",
        "bm25_only:0.62,dense_naive:0.62,hybrid_rrf:0.62,hybrid_reranked:0.52,agentic_iterative:0.52",
    )
)
# off: mai visuale | intent: solo con intento visivo esplicito |
# intent_or_failure: anche quando tutti i livelli testuali risultano insufficienti.
CASCADE_VISUAL = os.getenv("CASCADE_VISUAL", "intent_or_failure").strip().casefold()
if CASCADE_VISUAL not in {"off", "intent", "intent_or_failure"}:
    raise ValueError("CASCADE_VISUAL deve essere 'off', 'intent' oppure 'intent_or_failure'")
# Modello logistico calibrato opzionale (JSON). Se assente si usa heuristic_v1.
CASCADE_GATE_MODEL = os.getenv("CASCADE_GATE_MODEL", "").strip()

SCHEMA_VERSION = 2
INGESTION_PROFILE = (
    f"{PDF_PARSER}-structure-v5-merged-osdguard-adaptive-ocr-c{CHUNK_SIZE}-o{CHUNK_OVERLAP}"
    + (f"-docling{DOCLING_VERSION}" if PDF_PARSER == "docling" else "")
)
ANSWER_PROMPT_VERSION = "grounded-citations-v2"

SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".md",
    ".csv",
    ".json",
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".log",
    ".ini",
    ".yaml",
    ".yml",
    ".html",
    ".css",
    ".png",
    ".jpg",
    ".jpeg",
    ".bmp",
    ".webp",
    ".tif",
    ".tiff",
}
