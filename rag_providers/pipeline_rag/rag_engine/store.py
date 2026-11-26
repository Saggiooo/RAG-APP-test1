from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from .config import PROJECTS_DIR, SCHEMA_VERSION
from .models import ChunkRecord, DocumentRecord, PageRecord


def stable_hash(*parts: object) -> str:
    h = hashlib.sha256()
    for part in parts:
        h.update(str(part).encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def safe_component(value: str) -> str:
    stem = re.sub(r"[^a-zA-Z0-9._-]+", "_", value).strip("._") or "artifact"
    return f"{stem[:64]}-{stable_hash(value)[:10]}"


def atomic_write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def atomic_save_numpy(path: Path, array: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".npy", dir=path.parent)
    os.close(fd)
    try:
        np.save(tmp_name, array)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


class ProjectStore:
    def __init__(self, project_id: int, root_path: Path | None = None):
        if project_id < 0:
            raise ValueError("project_id non valido")
        self.project_id = project_id
        self.base_dir = PROJECTS_DIR / str(project_id)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.base_dir / "catalog.sqlite"
        self.index_dir = self.base_dir / "indexes"
        self.index_dir.mkdir(exist_ok=True)
        self._init_schema()
        if root_path is not None:
            self.set_meta("root_path", str(root_path.resolve()))

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    @contextmanager
    def connection(self):
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self.connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS documents (
                    document_id TEXT PRIMARY KEY,
                    relative_path TEXT NOT NULL UNIQUE,
                    content_hash TEXT NOT NULL,
                    size INTEGER NOT NULL,
                    mtime_ns INTEGER NOT NULL,
                    mime_type TEXT NOT NULL,
                    parser TEXT NOT NULL,
                    status TEXT NOT NULL,
                    error TEXT NOT NULL DEFAULT '',
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    page INTEGER,
                    section TEXT NOT NULL DEFAULT '',
                    modality TEXT NOT NULL,
                    bbox_json TEXT,
                    UNIQUE(document_id, ordinal)
                );
                CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id);
                CREATE TABLE IF NOT EXISTS visual_pages (
                    page_id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
                    page INTEGER NOT NULL,
                    image_path TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    UNIQUE(document_id, page)
                );
                CREATE TABLE IF NOT EXISTS visual_elements (
                    visual_id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
                    page INTEGER NOT NULL,
                    element_type TEXT NOT NULL,
                    image_path TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    bbox_json TEXT,
                    text TEXT NOT NULL DEFAULT '',
                    section TEXT NOT NULL DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS idx_visual_elements_document_page
                    ON visual_elements(document_id, page);
                CREATE TABLE IF NOT EXISTS artifacts (
                    name TEXT PRIMARY KEY,
                    fingerprint TEXT NOT NULL,
                    status TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS query_runs (
                    request_id TEXT PRIMARY KEY,
                    created_at REAL NOT NULL,
                    pipeline_requested TEXT NOT NULL,
                    pipeline_executed TEXT NOT NULL,
                    question TEXT NOT NULL,
                    route_json TEXT NOT NULL,
                    metrics_json TEXT NOT NULL
                );
                """
            )
            conn.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts "
                "USING fts5(chunk_id UNINDEXED, text, tokenize='unicode61 remove_diacritics 2')"
            )
            conn.execute(
                "INSERT INTO metadata(key, value) VALUES('schema_version', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (str(SCHEMA_VERSION),),
            )

    def set_meta(self, key: str, value: str) -> None:
        with self.connection() as conn:
            conn.execute(
                "INSERT INTO metadata(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )

    def get_meta(self, key: str, default: str = "") -> str:
        with self.connection() as conn:
            row = conn.execute("SELECT value FROM metadata WHERE key=?", (key,)).fetchone()
        return str(row[0]) if row else default

    @property
    def root_path(self) -> Path:
        value = self.get_meta("root_path")
        if not value:
            raise RuntimeError("Il progetto non ha una root registrata")
        return Path(value).resolve()

    def documents(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM documents ORDER BY relative_path").fetchall()
        return [dict(row) for row in rows]

    def replace_document(self, document: DocumentRecord, chunks: Iterable[ChunkRecord]) -> None:
        chunks = list(chunks)
        now = time.time()
        with self.connection() as conn:
            previous = conn.execute(
                "SELECT chunk_id FROM chunks WHERE document_id=?", (document.document_id,)
            ).fetchall()
            if previous:
                conn.executemany(
                    "DELETE FROM chunks_fts WHERE chunk_id=?",
                    [(row[0],) for row in previous],
                )
            conn.execute("DELETE FROM chunks WHERE document_id=?", (document.document_id,))
            conn.execute(
                """
                INSERT INTO documents(
                    document_id, relative_path, content_hash, size, mtime_ns,
                    mime_type, parser, status, error, updated_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(document_id) DO UPDATE SET
                    relative_path=excluded.relative_path,
                    content_hash=excluded.content_hash,
                    size=excluded.size,
                    mtime_ns=excluded.mtime_ns,
                    mime_type=excluded.mime_type,
                    parser=excluded.parser,
                    status=excluded.status,
                    error=excluded.error,
                    updated_at=excluded.updated_at
                """,
                (
                    document.document_id,
                    document.relative_path,
                    document.content_hash,
                    document.size,
                    document.mtime_ns,
                    document.mime_type,
                    document.parser,
                    document.status,
                    document.error,
                    now,
                ),
            )
            for chunk in chunks:
                conn.execute(
                    """
                    INSERT INTO chunks(
                        chunk_id, document_id, ordinal, text, page, section, modality, bbox_json
                    ) VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chunk.chunk_id,
                        chunk.document_id,
                        chunk.ordinal,
                        chunk.text,
                        chunk.page,
                        chunk.section,
                        chunk.modality,
                        json.dumps(chunk.bbox) if chunk.bbox else None,
                    ),
                )
                conn.execute(
                    "INSERT INTO chunks_fts(chunk_id, text) VALUES(?, ?)",
                    (chunk.chunk_id, chunk.text),
                )

    def remove_documents_not_in(self, relative_paths: set[str]) -> int:
        removed = 0
        with self.connection() as conn:
            rows = conn.execute("SELECT document_id, relative_path FROM documents").fetchall()
            for row in rows:
                if row["relative_path"] in relative_paths:
                    continue
                chunk_ids = conn.execute(
                    "SELECT chunk_id FROM chunks WHERE document_id=?", (row["document_id"],)
                ).fetchall()
                conn.executemany(
                    "DELETE FROM chunks_fts WHERE chunk_id=?", [(x[0],) for x in chunk_ids]
                )
                conn.execute("DELETE FROM documents WHERE document_id=?", (row["document_id"],))
                removed += 1
        return removed

    def chunks(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT c.*, d.relative_path
                FROM chunks c JOIN documents d USING(document_id)
                ORDER BY d.relative_path, c.ordinal
                """
            ).fetchall()
        out: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            bbox_json = item.pop("bbox_json", None)
            item["bbox"] = json.loads(bbox_json) if bbox_json else None
            out.append(item)
        return out

    def chunks_by_ids(self, chunk_ids: list[str]) -> list[dict[str, Any]]:
        if not chunk_ids:
            return []
        placeholders = ",".join("?" for _ in chunk_ids)
        with self.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT c.*, d.relative_path
                FROM chunks c JOIN documents d USING(document_id)
                WHERE c.chunk_id IN ({placeholders})
                """,
                chunk_ids,
            ).fetchall()
        by_id: dict[str, dict[str, Any]] = {}
        for row in rows:
            item = dict(row)
            bbox_json = item.pop("bbox_json", None)
            item["bbox"] = json.loads(bbox_json) if bbox_json else None
            by_id[item["chunk_id"]] = item
        return [by_id[cid] for cid in chunk_ids if cid in by_id]

    def page_text(self, document_id: str, page: int) -> str:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT text FROM chunks WHERE document_id=? AND page=? ORDER BY ordinal",
                (document_id, page),
            ).fetchall()
        return "\n\n".join(row[0] for row in rows)

    def search_fts(self, query: str, limit: int) -> list[tuple[str, float]]:
        terms = re.findall(r"\w+", query.casefold(), flags=re.UNICODE)[:20]
        if not terms:
            return []
        expression = " OR ".join(f'"{term.replace(chr(34), "")}"' for term in terms)
        try:
            with self.connection() as conn:
                rows = conn.execute(
                    "SELECT chunk_id, -bm25(chunks_fts) AS score "
                    "FROM chunks_fts WHERE chunks_fts MATCH ? ORDER BY bm25(chunks_fts) LIMIT ?",
                    (expression, limit),
                ).fetchall()
            return [(str(row[0]), float(row[1])) for row in rows]
        except sqlite3.OperationalError:
            return []

    def replace_visual_pages(self, pages: Iterable[PageRecord]) -> None:
        pages = list(pages)
        with self.connection() as conn:
            conn.execute("DELETE FROM visual_elements")
            conn.executemany(
                """
                INSERT INTO visual_elements(
                    visual_id, document_id, page, element_type, image_path,
                    content_hash, width, height, bbox_json, text, section
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        p.page_id,
                        p.document_id,
                        p.page,
                        p.element_type,
                        p.image_path,
                        p.content_hash,
                        p.width,
                        p.height,
                        json.dumps(p.bbox) if p.bbox else None,
                        p.text,
                        p.section,
                    )
                    for p in pages
                ],
            )

    def visual_pages(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT p.visual_id AS page_id, p.*, d.relative_path
                FROM visual_elements p JOIN documents d USING(document_id)
                ORDER BY d.relative_path, p.page,
                    CASE p.element_type WHEN 'page' THEN 0 WHEN 'table' THEN 1 ELSE 2 END,
                    p.visual_id
                """
            ).fetchall()
        out: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item.pop("visual_id", None)
            bbox_json = item.pop("bbox_json", None)
            item["bbox"] = json.loads(bbox_json) if bbox_json else None
            out.append(item)
        return out

    def document_artifact_dir(self, document_id: str, content_hash: str) -> Path:
        """Directory versionata degli artifact strutturali di un documento."""
        return self.base_dir / "documents" / safe_component(document_id) / content_hash[:16]

    def document_structure(self, document_id: str) -> dict[str, Any]:
        with self.connection() as conn:
            document = conn.execute(
                "SELECT * FROM documents WHERE document_id=?", (document_id,)
            ).fetchone()
        if not document:
            raise KeyError(document_id)
        doc = dict(document)
        artifact_dir = self.document_artifact_dir(document_id, doc["content_hash"])
        canonical_path = artifact_dir / "canonical.json"
        manifest_path = artifact_dir / "visual_manifest.json"
        return {
            "document": doc,
            "chunks": [
                chunk for chunk in self.chunks() if chunk["document_id"] == document_id
            ],
            "visual_elements": [
                item for item in self.visual_pages() if item["document_id"] == document_id
            ],
            "canonical_path": str(canonical_path) if canonical_path.exists() else None,
            "visual_manifest": (
                json.loads(manifest_path.read_text(encoding="utf-8"))
                if manifest_path.exists()
                else None
            ),
        }

    def artifact(self, name: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM artifacts WHERE name=?", (name,)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["metadata"] = json.loads(item.pop("metadata_json"))
        return item

    def set_artifact(
        self,
        name: str,
        fingerprint: str,
        status: str = "ready",
        metadata: dict[str, Any] | None = None,
    ) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO artifacts(name, fingerprint, status, metadata_json, updated_at)
                VALUES(?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    fingerprint=excluded.fingerprint,
                    status=excluded.status,
                    metadata_json=excluded.metadata_json,
                    updated_at=excluded.updated_at
                """,
                (name, fingerprint, status, json.dumps(metadata or {}), time.time()),
            )

    def artifacts(self) -> dict[str, dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM artifacts ORDER BY name").fetchall()
        result: dict[str, dict[str, Any]] = {}
        for row in rows:
            item = dict(row)
            item["metadata"] = json.loads(item.pop("metadata_json"))
            result[item["name"]] = item
        return result

    def dense_paths(self, model_name: str) -> dict[str, Path]:
        base = self.index_dir / "dense" / safe_component(model_name)
        return {
            "base": base,
            "vectors": base / "vectors.npy",
            "ids": base / "row_ids.json",
            "meta": base / "meta.json",
        }

    def visual_paths(self, model_name: str) -> dict[str, Path]:
        base = self.index_dir / "visual" / safe_component(model_name)
        return {
            "base": base,
            "vectors": base / "vectors.npy",
            "ids": base / "page_ids.json",
            "meta": base / "meta.json",
        }

    def record_query(
        self,
        request_id: str,
        requested: str,
        executed: str,
        question: str,
        route: dict[str, Any],
        metrics: dict[str, Any],
    ) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO query_runs(
                    request_id, created_at, pipeline_requested, pipeline_executed,
                    question, route_json, metrics_json
                ) VALUES(?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    request_id,
                    time.time(),
                    requested,
                    executed,
                    question,
                    json.dumps(route, ensure_ascii=False),
                    json.dumps(metrics, ensure_ascii=False),
                ),
            )
