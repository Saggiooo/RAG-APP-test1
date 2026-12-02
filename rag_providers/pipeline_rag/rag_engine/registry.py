from __future__ import annotations

from .models import PipelineDefinition


PIPELINES: dict[str, PipelineDefinition] = {
    "bm25_only": PipelineDefinition(
        id="bm25_only",
        label="BM25 Only",
        description="Baseline lessicale persistente, senza embedding vettoriali.",
        artifacts=("text", "sparse"),
        stages=("bm25", "generate"),
        benchmark_only=True,
    ),
    "dense_naive": PipelineDefinition(
        id="dense_naive",
        label="Dense Naive",
        description="E5 cosine retrieval con top-k fisso e generazione.",
        artifacts=("text", "dense"),
        stages=("dense", "generate"),
    ),
    "hybrid_rrf": PipelineDefinition(
        id="hybrid_rrf",
        label="Hybrid RRF",
        description="Dense + BM25 con Reciprocal Rank Fusion.",
        artifacts=("text", "dense", "sparse"),
        stages=("dense", "bm25", "rrf", "generate"),
    ),
    "hybrid_reranked": PipelineDefinition(
        id="hybrid_reranked",
        label="Hybrid + Reranker",
        description="Hybrid RRF seguito da cross-encoder multilingue.",
        artifacts=("text", "dense", "sparse"),
        stages=("dense", "bm25", "rrf", "cross_encoder", "generate"),
    ),
    "agentic_iterative": PipelineDefinition(
        id="agentic_iterative",
        label="Agentic Iterative",
        description="Decomposizione, hybrid retrieval, reranking e ciclo correttivo.",
        artifacts=("text", "dense", "sparse"),
        stages=("plan", "decompose", "hybrid", "cross_encoder", "correct", "generate"),
        experimental=True,
    ),
    "adaptive_selective": PipelineDefinition(
        id="adaptive_selective",
        label="Adaptive Selective",
        description="Router query/evidence-aware tra pipeline testuali a costo crescente.",
        artifacts=("text", "dense", "sparse"),
        stages=("probe", "route", "escalate", "generate"),
        experimental=True,
    ),
    "escalation_cascade": PipelineDefinition(
        id="escalation_cascade",
        label="Escalation Cascade",
        description=(
            "Parte dal livello piu' economico e sale (reranker, agente, visuale) "
            "solo se l'evidenza recuperata e' insufficiente."
        ),
        # Il livello visuale e' opportunistico: se l'indice visuale manca la cascata
        # resta testuale, quindi non e' un artifact obbligatorio.
        artifacts=("text", "dense", "sparse"),
        stages=("level_retrieve", "sufficiency_gate", "escalate", "generate"),
        experimental=True,
    ),
    "selective_multimodal": PipelineDefinition(
        id="selective_multimodal",
        label="Selective Multimodal Adaptive-k",
        description=(
            "Text-first con escalation visuale, retrieval pagina-immagine e top-k adattivo."
        ),
        artifacts=("text", "dense", "sparse", "visual_pages", "visual"),
        stages=("text_probe", "evidence_check", "visual_route", "adaptive_k", "vlm", "generate"),
        experimental=True,
    ),
}


def get_pipeline(pipeline_id: str) -> PipelineDefinition:
    try:
        return PIPELINES[pipeline_id]
    except KeyError as exc:
        valid = ", ".join(PIPELINES)
        raise ValueError(f"Pipeline sconosciuta '{pipeline_id}'. Valori validi: {valid}") from exc
