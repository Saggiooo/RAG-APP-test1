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


# Confidence di sufficienza dell'evidenza (heuristic_v2), condivisa da evidence_sufficiency
# (adaptive, agentic, multimodale) e dal gate della cascata. Stessa forma e stessi pesi di
# heuristic_v1; normalizzazione e soglie tarate sul solo validation (49 domande, etichetta:
# l'evidenza contiene un chunk gold) da test/eval/calibrate_sufficiency.py, report in
# test/results/calibrazione_sufficienza/sufficiency_calibration.json. Con E5 la similarita'
# densa sta tra 0,80 e 0,94: la scala di v1 (0,45-0,80; margine 0,12) saturava e l'evidenza
# era "sufficiente" nel 100% dei casi. Per riprodurre v1: DENSE_LOW=0.45, DENSE_SPAN=0.35,
# MARGIN_SCALE=0.12, THRESHOLD_TEXT=0.62 (0.52 in evidence_sufficiency), THRESHOLD_RERANKED=0.52.
SUFFICIENCY_DENSE_LOW = float(os.getenv("SUFFICIENCY_DENSE_LOW", "0.8494"))
SUFFICIENCY_DENSE_SPAN = float(os.getenv("SUFFICIENCY_DENSE_SPAN", "0.0475"))
SUFFICIENCY_MARGIN_SCALE = float(os.getenv("SUFFICIENCY_MARGIN_SCALE", "0.0221"))
# Due soglie: la formula ha un'altra scala quando l'evidenza ha il punteggio del reranker.
SUFFICIENCY_THRESHOLD_TEXT = float(os.getenv("SUFFICIENCY_THRESHOLD_TEXT", "0.5783"))
SUFFICIENCY_THRESHOLD_RERANKED = float(os.getenv("SUFFICIENCY_THRESHOLD_RERANKED", "0.7688"))
if SUFFICIENCY_DENSE_SPAN <= 0 or SUFFICIENCY_MARGIN_SCALE <= 0:
    raise ValueError("SUFFICIENCY_DENSE_SPAN e SUFFICIENCY_MARGIN_SCALE devono essere > 0")
SUFFICIENCY_VERSION = os.getenv("SUFFICIENCY_VERSION", "heuristic_v2").strip() or "heuristic_v2"

# Soglie per livello del gate della cascata. Vuoto (default) = le soglie tarate sopra:
# livelli con reranker -> soglia "reranked", gli altri -> soglia "text".
_RERANKED_LEVELS = {"hybrid_reranked", "agentic_iterative"}
CASCADE_THRESHOLDS = _parse_thresholds(os.getenv("CASCADE_THRESHOLDS", "").strip()) or {
    level: (SUFFICIENCY_THRESHOLD_RERANKED if level in _RERANKED_LEVELS else SUFFICIENCY_THRESHOLD_TEXT)
    for level in ("bm25_only", "dense_naive", "hybrid_rrf", "hybrid_reranked", "agentic_iterative")
}
# off: mai visuale | intent: solo con intento visivo esplicito |
# intent_or_failure: anche quando tutti i livelli testuali risultano insufficienti.
CASCADE_VISUAL = os.getenv("CASCADE_VISUAL", "intent_or_failure").strip().casefold()
if CASCADE_VISUAL not in {"off", "intent", "intent_or_failure"}:
    raise ValueError("CASCADE_VISUAL deve essere 'off', 'intent' oppure 'intent_or_failure'")
# Salita su rifiuto: se la risposta generata con l'evidenza di un livello contiene la frase
# di rifiuto del prompt ("Non posso rispondere"), la cascata riprende dal livello successivo
# e rigenera. Il gate giudica i punteggi del recupero; questo segnale giudica la lettura.
CASCADE_REFUSAL_ESCALATION = os.getenv("CASCADE_REFUSAL_ESCALATION", "1").strip().casefold() not in {
    "0",
    "false",
    "no",
    "off",
}
# Numero massimo di salite dovute a un rifiuto per domanda (0 = illimitato). Con 1 la
# cascata sale per rifiuto solo dal livello 1 al 2; oltre decide solo il gate. Ogni salita
# costa una generazione in piu' e sulle domande senza risposta non porta nulla.
CASCADE_REFUSAL_MAX_STEPS = int(os.getenv("CASCADE_REFUSAL_MAX_STEPS", "1"))
if CASCADE_REFUSAL_MAX_STEPS < 0:
    raise ValueError("CASCADE_REFUSAL_MAX_STEPS deve essere >= 0 (0 = illimitato)")
# Modello logistico calibrato opzionale (JSON). Se assente si usa la confidence euristica (heuristic_v2).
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
