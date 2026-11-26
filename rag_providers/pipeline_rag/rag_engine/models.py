from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class ChunkRecord:
    chunk_id: str
    document_id: str
    ordinal: int
    text: str
    page: int | None = None
    section: str = ""
    modality: str = "text"
    bbox: list[float] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class DocumentRecord:
    document_id: str
    relative_path: str
    content_hash: str
    size: int
    mtime_ns: int
    mime_type: str
    parser: str
    status: str = "ready"
    error: str = ""


@dataclass(slots=True)
class PageRecord:
    page_id: str
    document_id: str
    page: int
    image_path: str
    content_hash: str
    width: int
    height: int
    element_type: str = "page"
    bbox: list[float] | None = None
    text: str = ""
    section: str = ""


@dataclass(slots=True)
class Evidence:
    chunk_id: str
    document_id: str
    source: str
    text: str
    page: int | None
    section: str
    modality: str
    path: str
    bbox: list[float] | None = None
    scores: dict[str, float] = field(default_factory=dict)
    citation_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class PipelineDefinition:
    id: str
    label: str
    description: str
    artifacts: tuple[str, ...]
    stages: tuple[str, ...]
    experimental: bool = False
    benchmark_only: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "description": self.description,
            "artifacts": list(self.artifacts),
            "stages": list(self.stages),
            "experimental": self.experimental,
            "benchmark_only": self.benchmark_only,
        }
