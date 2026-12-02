from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image
from sentence_transformers import CrossEncoder, SentenceTransformer

from .config import (
    EMBED_MODEL,
    EMBED_MODEL_REVISION,
    RERANKER_MODEL,
    RERANKER_MODEL_REVISION,
    VISUAL_EMBED_MODEL,
    VISUAL_MODEL_REVISION,
)
from .store import ProjectStore, atomic_save_numpy, atomic_write_json, stable_hash


def _revision(value: str) -> str | None:
    """"default" lascia scegliere a Hugging Face; altrimenti carica quel commit."""
    return None if value in {"", "default"} else value


class ModelRegistry:
    """Loads heavyweight models only when an artifact or query needs them."""

    def __init__(self):
        self._lock = threading.RLock()
        self._embedder: SentenceTransformer | None = None
        self._reranker: CrossEncoder | None = None
        self._visual_embedder: SentenceTransformer | None = None

    def embedder(self) -> SentenceTransformer:
        with self._lock:
            if self._embedder is None:
                self._embedder = SentenceTransformer(
                    EMBED_MODEL, revision=_revision(EMBED_MODEL_REVISION)
                )
            return self._embedder

    def reranker(self) -> CrossEncoder:
        with self._lock:
            if self._reranker is None:
                self._reranker = CrossEncoder(
                    RERANKER_MODEL, revision=_revision(RERANKER_MODEL_REVISION)
                )
            return self._reranker

    def visual_embedder(self) -> SentenceTransformer:
        with self._lock:
            if self._visual_embedder is None:
                self._visual_embedder = SentenceTransformer(
                    VISUAL_EMBED_MODEL, revision=_revision(VISUAL_MODEL_REVISION)
                )
            return self._visual_embedder


MODELS = ModelRegistry()



def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _encode_passages(texts: list[str]) -> np.ndarray:
    if not texts:
        return np.empty((0, 0), dtype=np.float32)
    return MODELS.embedder().encode(
        [f"passage: {text}" for text in texts],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    ).astype(np.float32)


def encode_query(query: str) -> np.ndarray:
    return MODELS.embedder().encode(
        [f"query: {query}"],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )[0].astype(np.float32)


def ensure_dense_index(
    store: ProjectStore,
    encode_passages: Callable[[list[str]], np.ndarray] = _encode_passages,
) -> dict:
    corpus_version = store.get_meta("corpus_version")
    if not corpus_version:
        raise RuntimeError("Corpus non inizializzato")
    fingerprint = stable_hash(corpus_version, EMBED_MODEL, EMBED_MODEL_REVISION)
    artifact_name = "dense"
    paths = store.dense_paths(f"{EMBED_MODEL}@{EMBED_MODEL_REVISION}")
    artifact = store.artifact(artifact_name)
    if (
        artifact
        and artifact["fingerprint"] == fingerprint
        and artifact["status"] == "ready"
        and paths["vectors"].exists()
        and paths["ids"].exists()
    ):
        return {
            "rebuilt": False,
            **artifact["metadata"],
            "work_reused": artifact["metadata"].get("vectors", 0),
            "work_embedded": 0,
        }

    chunks = store.chunks()
    wanted_ids = [chunk["chunk_id"] for chunk in chunks]
    previous_ids = _read_json(paths["ids"], [])
    previous_meta = _read_json(paths["meta"], {})
    previous_vectors: np.ndarray | None = None
    compatible_previous = (
        previous_meta.get("model") == EMBED_MODEL
        and previous_meta.get("model_revision") == EMBED_MODEL_REVISION
    )
    if paths["vectors"].exists() and previous_ids and compatible_previous:
        try:
            previous_vectors = np.load(paths["vectors"], mmap_mode="r")
            if len(previous_vectors) != len(previous_ids):
                previous_vectors = None
        except Exception:
            previous_vectors = None

    previous_row = {chunk_id: i for i, chunk_id in enumerate(previous_ids)}
    reusable: dict[str, np.ndarray] = {}
    if previous_vectors is not None:
        for chunk_id in wanted_ids:
            row = previous_row.get(chunk_id)
            if row is not None:
                reusable[chunk_id] = np.asarray(previous_vectors[row], dtype=np.float32)

    missing = [chunk for chunk in chunks if chunk["chunk_id"] not in reusable]
    encoded = encode_passages([chunk["text"] for chunk in missing])
    if missing and len(encoded) != len(missing):
        raise RuntimeError("L'embedder ha restituito un numero di vettori non valido")
    new_by_id = {chunk["chunk_id"]: encoded[i] for i, chunk in enumerate(missing)}

    rows = [reusable.get(chunk_id, new_by_id.get(chunk_id)) for chunk_id in wanted_ids]
    if rows:
        vectors = np.vstack(rows).astype(np.float32)
    else:
        vectors = np.empty((0, 0), dtype=np.float32)

    paths["base"].mkdir(parents=True, exist_ok=True)
    atomic_save_numpy(paths["vectors"], vectors)
    atomic_write_json(paths["ids"], wanted_ids)
    metadata = {
        "model": EMBED_MODEL,
        "model_revision": EMBED_MODEL_REVISION,
        "vectors": len(wanted_ids),
        "dimensions": int(vectors.shape[1]) if vectors.ndim == 2 and vectors.size else 0,
        "reused": len(reusable),
        "embedded": len(missing),
        "memory_mapped": True,
        "dtype": str(vectors.dtype),
        "built_at": time.time(),
    }
    atomic_write_json(paths["meta"], {"fingerprint": fingerprint, **metadata})
    store.set_artifact(artifact_name, fingerprint, "ready", metadata)
    return {"rebuilt": True, **metadata}


def load_dense_index(store: ProjectStore) -> tuple[list[str], np.ndarray]:
    paths = store.dense_paths(f"{EMBED_MODEL}@{EMBED_MODEL_REVISION}")
    ids = _read_json(paths["ids"], [])
    if not paths["vectors"].exists():
        raise RuntimeError("Indice dense non disponibile")
    vectors = np.load(paths["vectors"], mmap_mode="r")
    if len(ids) != len(vectors):
        raise RuntimeError("Indice dense incoerente: row IDs e vettori non coincidono")
    return ids, vectors


def dense_search(store: ProjectStore, query: str, limit: int) -> list[tuple[str, float]]:
    ids, vectors = load_dense_index(store)
    if not ids or vectors.size == 0:
        return []
    query_vector = encode_query(query)
    scores = np.asarray(vectors @ query_vector)
    limit = min(max(1, limit), len(ids))
    candidate = np.argpartition(scores, -limit)[-limit:]
    order = candidate[np.argsort(scores[candidate])[::-1]]
    return [(ids[int(i)], float(scores[int(i)])) for i in order]


def rerank(query: str, texts: list[str]) -> list[float]:
    if not texts:
        return []
    scores = MODELS.reranker().predict([(query, text) for text in texts])
    return [float(score) for score in scores]


def _encode_visual_pages(paths: list[str]) -> np.ndarray:
    if not paths:
        return np.empty((0, 0), dtype=np.float32)
    rows: list[np.ndarray] = []
    batch_size = 8
    model = MODELS.visual_embedder()
    for start in range(0, len(paths), batch_size):
        images: list[Image.Image] = []
        try:
            for image_path in paths[start : start + batch_size]:
                with Image.open(image_path) as image:
                    images.append(image.convert("RGB").copy())
            encoded = model.encode(
                images,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            rows.extend(np.asarray(encoded, dtype=np.float32))
        finally:
            for image in images:
                image.close()
    return np.vstack(rows).astype(np.float32) if rows else np.empty((0, 0), dtype=np.float32)


def ensure_visual_index(
    store: ProjectStore,
    encode_visual_pages: Callable[[list[str]], np.ndarray] = _encode_visual_pages,
) -> dict:
    corpus_version = store.get_meta("corpus_version")
    if not corpus_version:
        raise RuntimeError("Corpus non inizializzato")
    pages_artifact = store.artifact("visual_pages")
    if not pages_artifact or pages_artifact["status"] != "ready":
        raise RuntimeError("Artifact visual_pages non disponibile")
    fingerprint = stable_hash(
        pages_artifact["fingerprint"], VISUAL_EMBED_MODEL, VISUAL_MODEL_REVISION
    )
    paths = store.visual_paths(f"{VISUAL_EMBED_MODEL}@{VISUAL_MODEL_REVISION}")
    artifact = store.artifact("visual")
    if (
        artifact
        and artifact["fingerprint"] == fingerprint
        and artifact["status"] == "ready"
        and paths["vectors"].exists()
        and paths["ids"].exists()
    ):
        return {
            "rebuilt": False,
            **artifact["metadata"],
            "work_embedded": 0,
        }

    elements = store.visual_pages()
    page_ids = [element["page_id"] for element in elements]
    vectors = encode_visual_pages([element["image_path"] for element in elements])
    if len(vectors) != len(page_ids):
        raise RuntimeError("Indice visuale incoerente")
    paths["base"].mkdir(parents=True, exist_ok=True)
    atomic_save_numpy(paths["vectors"], vectors)
    atomic_write_json(paths["ids"], page_ids)
    metadata = {
        "model": VISUAL_EMBED_MODEL,
        "model_revision": VISUAL_MODEL_REVISION,
        "elements": len(page_ids),
        "pages": sum(1 for element in elements if element.get("element_type") == "page"),
        "regions": sum(1 for element in elements if element.get("element_type") != "page"),
        "dimensions": int(vectors.shape[1]) if vectors.ndim == 2 and vectors.size else 0,
        "backend": "clip-single-vector",
        "late_interaction": False,
        "built_at": time.time(),
    }
    atomic_write_json(paths["meta"], {"fingerprint": fingerprint, **metadata})
    store.set_artifact("visual", fingerprint, "ready", metadata)
    return {"rebuilt": True, **metadata}


def visual_search(store: ProjectStore, query: str, limit: int) -> list[tuple[dict, float]]:
    paths = store.visual_paths(f"{VISUAL_EMBED_MODEL}@{VISUAL_MODEL_REVISION}")
    page_ids = _read_json(paths["ids"], [])
    if not paths["vectors"].exists() or not page_ids:
        return []
    vectors = np.load(paths["vectors"], mmap_mode="r")
    query_vector = MODELS.visual_embedder().encode(
        [query],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )[0]
    scores = np.asarray(vectors @ query_vector)
    limit = min(max(1, limit), len(page_ids))
    candidate = np.argpartition(scores, -limit)[-limit:]
    order = candidate[np.argsort(scores[candidate])[::-1]]
    pages_by_id = {page["page_id"]: page for page in store.visual_pages()}
    return [
        (pages_by_id[page_ids[int(i)]], float(scores[int(i)]))
        for i in order
        if page_ids[int(i)] in pages_by_id
    ]
