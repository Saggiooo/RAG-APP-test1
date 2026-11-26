from __future__ import annotations

import os
from pathlib import Path


PROVIDER_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("DATA_DIR", PROVIDER_ROOT / ".data")).expanduser().resolve()
PROJECTS_DIR = DATA_DIR / "projects"
PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
DEFAULT_LLM = os.getenv("DEFAULT_LLM", "qwen2.5:7b")
VISION_PROVIDER = os.getenv("VISION_PROVIDER", "openai").strip().casefold()
if VISION_PROVIDER not in {"openai", "disabled"}:
    raise ValueError("VISION_PROVIDER deve essere 'openai' oppure 'disabled'")
VISION_MODEL = os.getenv("VISION_MODEL", "gpt-5.6-luna").strip()
VISION_IMAGE_DETAIL = os.getenv("VISION_IMAGE_DETAIL", "high").strip().casefold()
if VISION_IMAGE_DETAIL not in {"auto", "low", "high"}:
    raise ValueError("VISION_IMAGE_DETAIL deve essere 'auto', 'low' oppure 'high'")
VISION_MAX_OUTPUT_TOKENS = int(os.getenv("VISION_MAX_OUTPUT_TOKENS", "900"))

EMBED_MODEL = os.getenv("EMBED_MODEL", "intfloat/multilingual-e5-small")
EMBED_MODEL_REVISION = os.getenv("EMBED_MODEL_REVISION", "default")
RERANKER_MODEL = os.getenv(
    "RERANKER_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
)
VISUAL_EMBED_MODEL = os.getenv(
    "VISUAL_EMBED_MODEL", "sentence-transformers/clip-ViT-B-32"
)
VISUAL_MODEL_REVISION = os.getenv("VISUAL_MODEL_REVISION", "default")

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
DOCLING_FALLBACK_TO_PDFIUM = os.getenv("DOCLING_FALLBACK_TO_PDFIUM", "true").casefold() in {
    "1",
    "true",
    "yes",
}
VISUAL_ARTIFACT_VERSION = "visual-elements-v2"

SCHEMA_VERSION = 2
INGESTION_PROFILE = (
    f"{PDF_PARSER}-structure-v3-adaptive-ocr-c{CHUNK_SIZE}-o{CHUNK_OVERLAP}"
    + (f"-docling{DOCLING_VERSION}" if PDF_PARSER == "docling" else "")
)
ANSWER_PROMPT_VERSION = "grounded-citations-v1"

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
