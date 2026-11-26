from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from rag_engine.config import DEFAULT_LLM
from rag_engine.engine import RagEngine
from rag_engine.registry import PIPELINES


app = FastAPI(title="Versioned Multi-Pipeline RAG Engine", version="1.0.0")
allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:8765,http://127.0.0.1:8765,null",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["content-type"],
)

engine = RagEngine()


class IndexRequest(BaseModel):
    project_id: int = Field(..., ge=0)
    folder_path: str
    pipeline_id: str = "dense_naive"
    prepare_all: bool = False


class QueryRequest(BaseModel):
    project_id: int = Field(..., ge=0)
    pipeline_id: str = "dense_naive"
    question: str = Field(..., min_length=1, max_length=20_000)
    model: str | None = None
    openai_api_key: str | None = Field(default=None, max_length=512)
    top_k: int = Field(default=4, ge=1, le=20)
    history: list[dict[str, Any]] = Field(default_factory=list)


@app.get("/health")
@app.get("/status")
def status():
    return engine.status()


@app.get("/pipelines")
def pipelines(project_id: int | None = None):
    if project_id is None:
        return {"pipelines": [definition.to_dict() for definition in PIPELINES.values()]}
    try:
        return {"pipelines": engine.pipeline_status(project_id)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/projects/{project_id}/artifacts")
def artifacts(project_id: int):
    try:
        store = engine.store(project_id)
        return {
            "project_id": project_id,
            "corpus_version": store.get_meta("corpus_version"),
            "artifacts": store.artifacts(),
            "pipelines": engine.pipeline_status(project_id),
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/projects/{project_id}/chunks")
def chunks(
    project_id: int,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
    include_text: bool = True,
):
    """Esporta i chunk condivisi e i loro ID stabili per annotare i gold retrieval."""
    try:
        store = engine.store(project_id)
        all_chunks = store.chunks()
        selected = all_chunks[offset : offset + limit]
        if not include_text:
            selected = [{key: value for key, value in item.items() if key != "text"} for item in selected]
        return {
            "project_id": project_id,
            "corpus_version": store.get_meta("corpus_version"),
            "total": len(all_chunks),
            "offset": offset,
            "limit": limit,
            "chunks": selected,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/projects/{project_id}/documents")
def documents(project_id: int):
    """Catalogo dei documenti e dei parser realmente usati."""
    try:
        store = engine.store(project_id)
        items = store.documents()
        return {"project_id": project_id, "documents": items, "total": len(items)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/projects/{project_id}/documents/{document_id}/structure")
def document_structure(project_id: int, document_id: str):
    """Espone blocchi, tabelle/figure e coordinate della rappresentazione canonica."""
    try:
        return engine.store(project_id).document_structure(document_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Documento non trovato") from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/projects/{project_id}/visual-elements/{visual_id}/image")
def visual_element_image(project_id: int, visual_id: str):
    """Restituisce un crop visuale risolto tramite ID, senza accettare path arbitrari."""
    try:
        store = engine.store(project_id)
        element = next(
            (item for item in store.visual_pages() if item["page_id"] == visual_id),
            None,
        )
        if not element:
            raise HTTPException(status_code=404, detail="Elemento visuale non trovato")
        path = Path(element["image_path"]).resolve()
        path.relative_to(store.base_dir.resolve())
        if not path.is_file():
            raise HTTPException(status_code=404, detail="Immagine non trovata")
        return FileResponse(path, media_type="image/jpeg")
    except HTTPException:
        raise
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=403, detail="Artifact visuale non valido") from exc


@app.post("/index")
@app.post("/prepare")
def prepare(request: IndexRequest):
    try:
        return engine.prepare(
            request.project_id,
            request.folder_path,
            request.pipeline_id,
            request.prepare_all,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Preparazione fallita: {exc}") from exc


@app.post("/query")
def query(request: QueryRequest):
    try:
        return engine.answer(
            request.project_id,
            request.pipeline_id,
            request.question.strip(),
            request.model or DEFAULT_LLM,
            request.history,
            request.top_k,
            request.openai_api_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Query fallita: {exc}") from exc


@app.post("/query/stream")
def query_stream(request: QueryRequest):
    def events():
        try:
            for event in engine.stream_answer(
                request.project_id,
                request.pipeline_id,
                request.question.strip(),
                request.model or DEFAULT_LLM,
                request.history,
                request.top_k,
                request.openai_api_key,
            ):
                yield json.dumps(event, ensure_ascii=False) + "\n"
        except Exception as exc:
            yield json.dumps(
                {
                    "type": "error",
                    "code": "PIPELINE_QUERY_FAILED",
                    "message": str(exc),
                    "retryable": False,
                },
                ensure_ascii=False,
            ) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")
