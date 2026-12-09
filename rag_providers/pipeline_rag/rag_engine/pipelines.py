from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any

from .cascade import gate_features, heuristic_confidence, is_refusal, load_gate, sufficiency_threshold  # noqa: F401 (is_refusal riesportato)
from .config import SUFFICIENCY_VERSION
from .config import (
    CASCADE_LEVELS,
    CASCADE_REFUSAL_MAX_STEPS,
    CASCADE_VISUAL,
    MAX_VISUAL_PAGES,
    RERANK_CANDIDATES,
    RRF_K,
    VISION_IMAGE_DETAIL,
    VISION_MAX_OUTPUT_TOKENS,
    VISION_MODEL,
    VISION_PROVIDER,
)
from .indexes import dense_search, rerank, visual_search
from .llm import corrective_query, inspect_visual_pages, plan_queries
from .models import Evidence
from .registry import get_pipeline
from .store import ProjectStore, stable_hash


COMPLEX_MARKERS = {
    "confronta",
    "confronto",
    "differenze",
    "relazione",
    "collega",
    "perché",
    "cause",
    "conseguenze",
    "tutti i documenti",
    "tra i documenti",
    "prima e dopo",
}
VISUAL_MARKERS = {
    "figura",
    "figure",
    "grafico",
    "grafici",
    "diagramma",
    "diagrammi",
    "immagine",
    "immagini",
    # "tabella"/"tabelle" esclusi: le tabelle sono estratte come testo (TableFormer), quindi
    # la parola da sola non giustifica l'invio di pagine alla visione cloud.
    "layout",
    "asse",
    "curva",
    "curve",
    "schema",
    "schemi",
    "mappa",
    "mappe",
    "foto",
    "fotografia",
    "fotografie",
    "screenshot",
    "screen shot",
    "schermata",
    "schermate",
    "cattura schermo",
    "visivo",
    "visiva",
    "visivi",
    "visive",
    "visivamente",
    "codice qr",
    "qr code",
}
SOURCE_REFERENCE_IGNORED = {
    "document",
    "documento",
    "file",
    "foto",
    "fotografia",
    "immagine",
    "pagina",
}


@dataclass(slots=True)
class RetrievalResult:
    requested_pipeline: str
    executed_pipeline: str
    evidence: list[Evidence]
    route: dict[str, Any]
    timings: dict[str, float]
    input_tokens: int = 0
    output_tokens: int = 0
    warnings: list[str] = field(default_factory=list)


def adaptive_k(scores: list[float], minimum: int = 2, maximum: int = 6) -> int:
    """Training-free score-gap policy inspired by adaptive-k visual retrieval.

    This is deliberately labelled as a local heuristic, not as a reproduction of ViSAR.
    """
    if not scores:
        return 0
    maximum = min(maximum, len(scores))
    minimum = min(max(1, minimum), maximum)
    if maximum <= minimum:
        return maximum
    values = scores[:maximum]
    high, low = values[0], values[-1]
    span = max(abs(high - low), 1e-6)
    normalised = [(value - low) / span for value in values]
    for index in range(minimum, maximum):
        gap = normalised[index - 1] - normalised[index]
        if gap >= 0.18 and normalised[index] <= 0.55:
            return index
    return maximum


def _marker_pattern(markers: set[str]) -> re.Pattern[str]:
    """Parole o frasi intere: "asse" non deve scattare dentro "assegnate"."""
    alternatives = "|".join(re.escape(marker) for marker in sorted(markers, key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)", flags=re.UNICODE)


_COMPLEX_PATTERN = _marker_pattern(COMPLEX_MARKERS)
_VISUAL_PATTERN = _marker_pattern(VISUAL_MARKERS)


def query_features(question: str) -> dict[str, Any]:
    folded = question.casefold()
    tokens = re.findall(r"\w+", folded, flags=re.UNICODE)
    fuzzy_screenshot = any(
        len(token) >= 8 and SequenceMatcher(None, token, "screenshot").ratio() >= 0.8
        for token in tokens
    )
    return {
        "token_count": len(tokens),
        "complex_marker": bool(_COMPLEX_PATTERN.search(folded)),
        "visual_marker": bool(_VISUAL_PATTERN.search(folded)) or fuzzy_screenshot,
        "quoted_or_code": bool(re.search(r"[\"'`]|\b[A-Z]{2,}\b|\d{3,}", question)),
        "multi_clause": len(re.findall(r"\b(e|oppure|ma|mentre|rispetto a)\b", folded)) >= 2,
    }


def focus_visual_candidates(
    question: str,
    candidates: list[tuple[dict, float]],
) -> tuple[list[tuple[dict, float]], list[str]]:
    """Prefer explicitly named files without changing their CLIP ordering.

    A query such as "nello screenshot" must not be diluted by unrelated PDF pages.
    Source matching is only activated by meaningful filename tokens; generic words and
    numeric timestamp fragments are ignored.
    """
    question_tokens = set(re.findall(r"\w+", question.casefold(), flags=re.UNICODE))
    source_matches: dict[str, int] = {}
    for page, _ in candidates:
        source = str(page.get("relative_path", ""))
        filename_tokens = {
            token
            for token in re.findall(r"\w+", source.rsplit(".", 1)[0].casefold(), flags=re.UNICODE)
            if len(token) >= 4 and not token.isdigit() and token not in SOURCE_REFERENCE_IGNORED
        }
        overlap = filename_tokens & question_tokens
        if overlap:
            source_matches[source] = len(overlap)

    if not source_matches:
        return candidates, []
    best_overlap = max(source_matches.values())
    selected_sources = sorted(
        source for source, overlap in source_matches.items() if overlap == best_overlap
    )
    selected_set = set(selected_sources)
    return [item for item in candidates if item[0].get("relative_path") in selected_set], selected_sources


def _score_maps(results: list[tuple[str, float]]) -> tuple[list[str], dict[str, float]]:
    return [chunk_id for chunk_id, _ in results], {chunk_id: score for chunk_id, score in results}


def _evidence_from_ids(
    store: ProjectStore,
    ids: list[str],
    score_maps: dict[str, dict[str, float]],
) -> list[Evidence]:
    chunks = store.chunks_by_ids(ids)
    root = store.root_path
    evidence: list[Evidence] = []
    for chunk in chunks:
        scores = {
            name: float(values[chunk["chunk_id"]])
            for name, values in score_maps.items()
            if chunk["chunk_id"] in values
        }
        evidence.append(
            Evidence(
                chunk_id=chunk["chunk_id"],
                document_id=chunk["document_id"],
                source=chunk["relative_path"],
                text=chunk["text"],
                page=chunk["page"],
                section=chunk["section"],
                modality=chunk["modality"],
                path=str((root / chunk["relative_path"]).resolve()),
                bbox=chunk.get("bbox"),
                scores=scores,
            )
        )
    return evidence


def dense_retrieve(store: ProjectStore, question: str, top_k: int) -> list[Evidence]:
    results = dense_search(store, question, max(top_k, 1))
    ids, dense_scores = _score_maps(results)
    return _evidence_from_ids(store, ids[:top_k], {"dense": dense_scores})


def sparse_retrieve(store: ProjectStore, question: str, top_k: int) -> list[Evidence]:
    results = store.search_fts(question, max(top_k, 1))
    ids, sparse_scores = _score_maps(results)
    return _evidence_from_ids(store, ids[:top_k], {"bm25": sparse_scores})


def hybrid_retrieve(
    store: ProjectStore,
    questions: list[str],
    top_k: int,
    pool_size: int | None = None,
) -> list[Evidence]:
    pool_size = pool_size or max(RERANK_CANDIDATES, top_k * 3)
    fused: dict[str, float] = {}
    dense_values: dict[str, float] = {}
    bm25_values: dict[str, float] = {}
    for question in questions:
        dense = dense_search(store, question, pool_size)
        sparse = store.search_fts(question, pool_size)
        for rank, (chunk_id, score) in enumerate(dense, start=1):
            fused[chunk_id] = fused.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank)
            dense_values[chunk_id] = max(dense_values.get(chunk_id, -1.0), score)
        for rank, (chunk_id, score) in enumerate(sparse, start=1):
            fused[chunk_id] = fused.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank)
            bm25_values[chunk_id] = max(bm25_values.get(chunk_id, 0.0), score)
    ordered = [chunk_id for chunk_id, _ in sorted(fused.items(), key=lambda item: item[1], reverse=True)]
    return _evidence_from_ids(
        store,
        ordered[:pool_size],
        {"dense": dense_values, "bm25": bm25_values, "rrf": fused},
    )


def rerank_evidence(question: str, evidence: list[Evidence], top_k: int) -> list[Evidence]:
    if not evidence:
        return []
    scores = rerank(question, [item.text for item in evidence])
    for item, score in zip(evidence, scores):
        item.scores["reranker"] = score
    return sorted(evidence, key=lambda item: item.scores["reranker"], reverse=True)[:top_k]


def evidence_sufficiency(evidence: list[Evidence]) -> dict[str, Any]:
    """Sufficienza dell'evidenza per adaptive, agentic e multimodale.

    Usa la stessa confidence del gate della cascata (``cascade.heuristic_confidence``) e la
    soglia tarata per il tipo di evidenza (con o senza reranker), cosi' le quattro pipeline
    adattive decidono con la stessa regola.
    """
    if not evidence:
        return {"sufficient": False, "confidence": 0.0, "reason": "no_evidence"}
    dense = sorted(
        [item.scores["dense"] for item in evidence if "dense" in item.scores], reverse=True
    )
    reranker_scores = sorted(
        [item.scores["reranker"] for item in evidence if "reranker" in item.scores], reverse=True
    )
    best_dense = dense[0] if dense else 0.0
    dense_margin = dense[0] - dense[1] if len(dense) > 1 else best_dense
    best_reranker = reranker_scores[0] if reranker_scores else None
    confidence = heuristic_confidence(evidence)
    threshold = sufficiency_threshold(evidence)
    return {
        "sufficient": confidence >= threshold,
        "confidence": round(confidence, 4),
        "threshold": threshold,
        "reason": SUFFICIENCY_VERSION,
        "best_dense": round(best_dense, 4),
        "dense_margin": round(dense_margin, 4),
        "best_reranker": round(best_reranker, 4) if best_reranker is not None else None,
        "source_count": len({item.source for item in evidence}),
    }


def choose_adaptive_route(question: str, probe: list[Evidence]) -> dict[str, Any]:
    features = query_features(question)
    sufficiency = evidence_sufficiency(probe)
    bm25_hits = sum(1 for item in probe if item.scores.get("bm25", 0.0) > 0)
    if features["complex_marker"] or features["multi_clause"]:
        selected = "agentic_iterative"
        reason = "query_complexity"
    elif sufficiency["sufficient"]:
        # sonda sufficiente (soglia tarata): basta il recupero denso, il piu' economico.
        # In v1 la regola era confidence >= 0,72 e similarita' densa >= 0,72: sempre vera con E5.
        selected = "dense_naive"
        reason = "high_dense_confidence"
    elif features["quoted_or_code"] or bm25_hits >= 2:
        selected = "hybrid_rrf"
        reason = "lexical_signal"
    else:
        selected = "hybrid_reranked"
        reason = "ambiguous_evidence"
    return {
        "router": "rules_v1",
        "selected": selected,
        "reason": reason,
        "features": features,
        "probe_sufficiency": sufficiency,
    }


def _assign_citations(evidence: list[Evidence]) -> list[Evidence]:
    for index, item in enumerate(evidence, start=1):
        item.citation_id = f"C{index}"
    return evidence


class PipelineRunner:
    def __init__(self, store: ProjectStore):
        self.store = store
        self._figures_by_page: dict[tuple[str, int], list[dict]] | None = None

    def _evidence_figures(self, evidence: list[Evidence]) -> list[dict]:
        """Figure (ritagli Docling) presenti nelle pagine dell'evidenza testuale, in ordine.

        Segnale dal lato del documento: se il testo recuperato sta su una pagina con figure,
        la risposta puo' trovarsi nella figura, di cui l'indice ha solo l'OCR (lossy).
        Le stesse figure sono le candidate migliori per la visione: il retrieval testuale
        localizza la pagina meglio di CLIP sull'intero corpus (validation: pagina gold
        trovata dal testo in 3 domande visual su 6, da CLIP in 1 su 6).
        """
        if self._figures_by_page is None:
            grouped: dict[tuple[str, int], list[dict]] = {}
            try:
                elements = self.store.visual_pages()
            except Exception:  # indice visuale assente
                elements = []
            for element in elements:
                if element.get("element_type") == "figure" and element.get("page") is not None:
                    grouped.setdefault((element["document_id"], int(element["page"])), []).append(element)
            self._figures_by_page = grouped
        figures: list[dict] = []
        seen: set[str] = set()
        for item in evidence:
            if item.page is None:
                continue
            for element in self._figures_by_page.get((item.document_id, int(item.page)), []):
                if element["page_id"] not in seen:
                    seen.add(element["page_id"])
                    figures.append(element)
        return figures

    def run(
        self,
        pipeline_id: str,
        question: str,
        model: str,
        top_k: int = 4,
        openai_api_key: str | None = None,
        resume_route: dict[str, Any] | None = None,
        resume_evidence: list[Evidence] | None = None,
    ) -> RetrievalResult:
        """``resume_route``/``resume_evidence`` (solo cascata): riprende dal livello dopo
        ``stopped_at``; l'evidenza di quel livello serve se resta solo il livello visuale."""
        get_pipeline(pipeline_id)
        started = time.perf_counter()
        timings: dict[str, float] = {}
        warnings: list[str] = []
        route: dict[str, Any] = {"router": "static", "selected": pipeline_id}
        input_tokens = output_tokens = 0

        retrieval_started = time.perf_counter()
        if pipeline_id == "bm25_only":
            evidence = sparse_retrieve(self.store, question, top_k)
            executed = pipeline_id
        elif pipeline_id == "dense_naive":
            evidence = dense_retrieve(self.store, question, top_k)
            executed = pipeline_id
        elif pipeline_id == "hybrid_rrf":
            evidence = hybrid_retrieve(self.store, [question], top_k)[:top_k]
            executed = pipeline_id
        elif pipeline_id == "hybrid_reranked":
            candidates = hybrid_retrieve(self.store, [question], top_k)
            rerank_started = time.perf_counter()
            evidence = rerank_evidence(question, candidates, top_k)
            timings["reranking_sec"] = round(time.perf_counter() - rerank_started, 6)
            executed = pipeline_id
        elif pipeline_id == "agentic_iterative":
            plan_started = time.perf_counter()
            plan = plan_queries(question, model, openai_api_key)
            timings["routing_sec"] = round(time.perf_counter() - plan_started, 6)
            input_tokens += plan["input_tokens"]
            output_tokens += plan["output_tokens"]
            candidates = hybrid_retrieve(self.store, plan["queries"], max(top_k, 6))
            rerank_started = time.perf_counter()
            evidence = rerank_evidence(question, candidates, top_k)
            timings["reranking_sec"] = round(time.perf_counter() - rerank_started, 6)
            sufficiency = evidence_sufficiency(evidence)
            route = {"router": "llm_planner", "selected": pipeline_id, "plan": plan, "sufficiency": sufficiency}
            if not sufficiency["sufficient"]:
                correction = corrective_query(
                    question,
                    "\n\n".join(item.text[:800] for item in evidence),
                    model,
                    openai_api_key,
                )
                input_tokens += correction["input_tokens"]
                output_tokens += correction["output_tokens"]
                extra = hybrid_retrieve(self.store, [correction["query"]], max(top_k, 6))
                by_id = {item.chunk_id: item for item in evidence + extra}
                rerank_started = time.perf_counter()
                evidence = rerank_evidence(question, list(by_id.values()), top_k)
                timings["reranking_sec"] += round(time.perf_counter() - rerank_started, 6)
                route["correction"] = correction
                route["escalated"] = True
            executed = pipeline_id
        elif pipeline_id == "adaptive_selective":
            probe = hybrid_retrieve(self.store, [question], max(top_k, 6))
            route = choose_adaptive_route(question, probe[:top_k])
            executed = str(route["selected"])
            if executed == "dense_naive":
                evidence = dense_retrieve(self.store, question, top_k)
            elif executed == "hybrid_rrf":
                evidence = probe[:top_k]
            elif executed == "agentic_iterative":
                nested = self.run("agentic_iterative", question, model, top_k, openai_api_key)
                evidence = nested.evidence
                input_tokens += nested.input_tokens
                output_tokens += nested.output_tokens
                for timing_name in ("routing_sec", "reranking_sec", "visual_sec"):
                    timings[timing_name] = timings.get(timing_name, 0.0) + nested.timings.get(timing_name, 0.0)
                route["nested_route"] = nested.route
            else:
                rerank_started = time.perf_counter()
                evidence = rerank_evidence(question, probe, top_k)
                timings["reranking_sec"] = round(time.perf_counter() - rerank_started, 6)
            final_sufficiency = evidence_sufficiency(evidence)
            route["final_sufficiency"] = final_sufficiency
            if not final_sufficiency["sufficient"] and executed not in {"agentic_iterative", "hybrid_reranked"}:
                rerank_started = time.perf_counter()
                evidence = rerank_evidence(question, probe, top_k)
                timings["reranking_sec"] = timings.get("reranking_sec", 0.0) + round(
                    time.perf_counter() - rerank_started, 6
                )
                route["escalated_to"] = "hybrid_reranked"
                executed = "hybrid_reranked"
        elif pipeline_id == "selective_multimodal":
            text_candidates = hybrid_retrieve(self.store, [question], max(top_k, 6))
            rerank_started = time.perf_counter()
            text_evidence = rerank_evidence(question, text_candidates, top_k)
            timings["reranking_sec"] = round(time.perf_counter() - rerank_started, 6)
            sufficiency = evidence_sufficiency(text_evidence)
            features = query_features(question)
            evidence_figures = self._evidence_figures(text_evidence)
            if features["visual_marker"]:
                trigger = "visual_marker"
            elif not sufficiency["sufficient"]:
                trigger = "insufficient_text"
            elif evidence_figures:
                trigger = "figure_on_evidence_page"
            else:
                trigger = None
            should_escalate = trigger is not None
            route = {
                "router": "selective_multimodal_rules_v2",
                "selected": "hybrid_reranked",
                "features": features,
                "text_sufficiency": sufficiency,
                "visual_escalation": should_escalate,
                "visual_trigger": trigger,
                "evidence_figure_count": len(evidence_figures),
            }
            evidence = text_evidence
            executed = "hybrid_reranked"
            if should_escalate:
                evidence, used_visual, visual_in, visual_out = self._visual_escalation(
                    question,
                    text_evidence,
                    top_k,
                    openai_api_key,
                    route,
                    warnings,
                    timings,
                    visual_first=bool(features["visual_marker"]),
                    clip_candidates=bool(features["visual_marker"]),
                )
                input_tokens += visual_in
                output_tokens += visual_out
                executed = "selective_multimodal" if used_visual else "hybrid_reranked"
        elif pipeline_id == "escalation_cascade":
            evidence, executed, route, cascade_in, cascade_out = self._run_cascade(
                question, model, top_k, openai_api_key, timings, warnings, resume_route, resume_evidence
            )
            input_tokens += cascade_in
            output_tokens += cascade_out
        else:  # protected by get_pipeline
            raise ValueError(f"Pipeline non implementata: {pipeline_id}")

        retrieval_total = time.perf_counter() - retrieval_started
        component_time = sum(
            timings.get(name, 0.0) for name in ("routing_sec", "reranking_sec", "visual_sec")
        )
        timings["retrieval_total_sec"] = round(retrieval_total, 6)
        timings["retrieval_sec"] = round(max(0.0, retrieval_total - component_time), 6)
        timings["pipeline_sec"] = round(time.perf_counter() - started, 6)
        return RetrievalResult(
            requested_pipeline=pipeline_id,
            executed_pipeline=executed,
            evidence=_assign_citations(evidence),
            route=route,
            timings=timings,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            warnings=warnings,
        )

    def _visual_escalation(
        self,
        question: str,
        text_evidence: list[Evidence],
        top_k: int,
        openai_api_key: str | None,
        route: dict[str, Any],
        warnings: list[str],
        timings: dict[str, float],
        visual_first: bool = True,
        clip_candidates: bool = True,
    ) -> tuple[list[Evidence], bool, int, int]:
        """Livello visuale condiviso da selective_multimodal ed escalation_cascade.

        Candidate in due gruppi: prima le figure che stanno sulle pagine dell'evidenza
        testuale (ancoraggio al testo), poi le pagine preselezionate da CLIP in locale,
        di cui adaptive-k sceglie quante tenere; il filtro source-aware restringe ai file
        nominati. Al VLM cloud vanno al massimo MAX_VISUAL_PAGES immagini.
        ``visual_first``: con intento visivo esplicito l'evidenza visuale va in testa,
        altrimenti resta dopo quella testuale per non distrarre il generatore.
        ``clip_candidates``: le pagine CLIP si aggiungono solo con intento visivo esplicito;
        senza, vanno al VLM soltanto le figure ancorate all'evidenza testuale.
        Se il VLM chiude con ``ESITO: INSUFFICIENTE`` l'evidenza visuale si scarta e si
        restituisce quella testuale (``visual_discarded``); i token VLM restano contati.
        Restituisce (evidenza, livello_visuale_usato, token_in, token_out).
        """
        visual_started = time.perf_counter()
        if clip_candidates:
            try:
                visual_candidates = visual_search(
                    self.store,
                    question,
                    max(MAX_VISUAL_PAGES * 4, MAX_VISUAL_PAGES),
                )
            except Exception as exc:  # indice visuale assente o modello non disponibile
                visual_candidates = []
                warnings.append(f"Retrieval visuale non disponibile: {exc}")
            visual_candidates, focused_sources = focus_visual_candidates(question, visual_candidates)
            visual_candidates = visual_candidates[:MAX_VISUAL_PAGES]
        else:
            # Senza intento visivo esplicito niente pagine CLIP: nella prova breve del 09/12
            # avevano punteggi quasi uguali (0,31-0,36) e venivano da documenti non pertinenti.
            # Il filtro sul nome del file si applica alle sole figure ancorate.
            visual_candidates = []
            _, focused_sources = focus_visual_candidates(
                question, [(page, 0.0) for page in self._evidence_figures(text_evidence)]
            )
        route["visual_clip_used"] = clip_candidates
        route["visual_source_filter"] = focused_sources
        if focused_sources:
            previous_text_count = len(text_evidence)
            focused_set = set(focused_sources)
            text_evidence = [item for item in text_evidence if item.source in focused_set]
            route["text_source_filter"] = focused_sources
            route["discarded_unrelated_text_evidence"] = previous_text_count - len(text_evidence)
        anchored = self._evidence_figures(text_evidence)
        if focused_sources:
            anchored = [page for page in anchored if page.get("relative_path") in set(focused_sources)]
        clip_k = adaptive_k(
            [score for _, score in visual_candidates],
            minimum=1 if len(visual_candidates) == 1 else 2,
            maximum=MAX_VISUAL_PAGES,
        )
        selected: list[tuple[dict, float | None]] = []
        seen_ids: set[str] = set()
        for page, score in [(page, None) for page in anchored] + visual_candidates[:clip_k]:
            if page["page_id"] not in seen_ids and len(selected) < MAX_VISUAL_PAGES:
                seen_ids.add(page["page_id"])
                selected.append((page, score))
        selected_pages = [page for page, _ in selected]
        selected_k = len(selected_pages)
        route["visual_adaptive_k"] = clip_k
        route["visual_anchored_figures"] = sum(1 for _, score in selected if score is None)
        route["visual_pages_selected"] = selected_k
        route["visual_backend"] = (
            "text-anchored-figures+clip-single-vector" if clip_candidates else "text-anchored-figures"
        )
        # Quali immagini vanno al VLM: resta nel trace anche se poi vengono scartate.
        route["vision_pages"] = [
            {
                "page_id": page["page_id"],
                "source": page.get("relative_path"),
                "page": page.get("page"),
                "element_type": page.get("element_type", "page"),
                "origin": "anchored" if score is None else "clip",
                "clip_score": None if score is None else round(float(score), 4),
            }
            for page, score in selected
        ]
        if not selected_pages:
            warnings.append(
                "Nessuna pagina visuale disponibile: fallback alla pipeline testuale reranked."
            )
            route["selected"] = "hybrid_reranked"
            route["fallback_reason"] = "no_visual_pages"
            timings["visual_sec"] = timings.get("visual_sec", 0.0) + round(
                time.perf_counter() - visual_started, 6
            )
            return text_evidence, False, 0, 0
        try:
            visual_result = inspect_visual_pages(question, selected_pages, api_key=openai_api_key)
        except Exception as exc:
            visual_result = {
                "text": "",
                "input_tokens": 0,
                "cached_input_tokens": 0,
                "output_tokens": 0,
                "reasoning_tokens": 0,
                "cache_write_tokens": None,
                "raw_usage": {},
                "latency_sec": 0.0,
                "status": "error",
                "verdict": "unknown",
                "prompt_version": None,
                "model": VISION_MODEL or None,
                "provider": VISION_PROVIDER,
                "image_detail": VISION_IMAGE_DETAIL,
                "degraded": True,
            }
            warnings.append(f"Interpretazione vision cloud fallita; fallback a OCR/testo pagina: {exc}")
        if visual_result["degraded"] and not any("vision cloud fallita" in item for item in warnings):
            warnings.append(
                "Vision cloud disabilitata: retrieval visuale attivo, interpretazione basata su OCR/testo pagina."
            )
        route["vision_provider"] = visual_result["provider"]
        route["vision_model"] = visual_result["model"]
        route["vision_image_detail"] = visual_result["image_detail"]
        route["vision_max_output_tokens"] = VISION_MAX_OUTPUT_TOKENS
        route["vision_prompt_version"] = visual_result.get("prompt_version")
        route["visual_degraded"] = visual_result["degraded"]
        route["vision_images_sent"] = 0 if visual_result["degraded"] else len(selected_pages)
        route["vision_verdict"] = visual_result.get("verdict", "unknown")
        # Usage della singola chiamata VLM, separato dai token del generatore locale:
        # e' la base del costo per domanda visuale (i token restano spesi anche se
        # l'evidenza viene poi scartata).
        route["vision_usage"] = {
            "calls": 0 if visual_result["degraded"] else 1,
            "images": route["vision_images_sent"],
            "input_tokens": int(visual_result.get("input_tokens", 0) or 0),
            "cached_input_tokens": int(visual_result.get("cached_input_tokens", 0) or 0),
            "output_tokens": int(visual_result.get("output_tokens", 0) or 0),
            "reasoning_tokens": int(visual_result.get("reasoning_tokens", 0) or 0),
            "cache_write_tokens": visual_result.get("cache_write_tokens"),
            "raw_usage": visual_result.get("raw_usage") or {},
            "latency_sec": float(visual_result.get("latency_sec", 0.0) or 0.0),
            "status": visual_result.get("status"),
        }
        visual_in = int(visual_result["input_tokens"])
        visual_out = int(visual_result["output_tokens"])
        if not visual_result["degraded"] and route["vision_verdict"] == "insufficient":
            # Il VLM dichiara che le immagini non rispondono: tenerle come evidenza
            # distrae il generatore (prova breve 09/12, E02-2). Si risponde col solo testo.
            route["visual_discarded"] = True
            route["selected"] = "hybrid_reranked"
            route["fallback_reason"] = "vlm_insufficient"
            timings["visual_sec"] = timings.get("visual_sec", 0.0) + round(
                time.perf_counter() - visual_started, 6
            )
            return text_evidence, False, visual_in, visual_out
        route["visual_discarded"] = False
        visual_evidence: list[Evidence] = []
        for index, (page, score) in enumerate(selected, start=1):
            element_type = str(page.get("element_type", "page"))
            page_text = str(page.get("text", "")).strip()
            if not page_text:
                page_text = self.store.page_text(page["document_id"], page["page"])
            if index == 1 and visual_result["text"]:
                page_text = f"Analisi VLM delle pagine selezionate:\n{visual_result['text']}\n\n{page_text}"
            visual_evidence.append(
                Evidence(
                    chunk_id=stable_hash("visual", page["page_id"]),
                    document_id=page["document_id"],
                    source=page["relative_path"],
                    text=page_text[:5000] or "Pagina recuperata visualmente.",
                    page=page["page"],
                    section=str(page.get("section", "")) or f"Elemento visuale: {element_type}",
                    modality=f"visual_{element_type}",
                    path=str((self.store.root_path / page["relative_path"]).resolve()),
                    bbox=page.get("bbox"),
                    scores={"visual_anchor": 1.0} if score is None else {"visual": score},
                )
            )
        # L'evidenza visuale e' primaria per una domanda esplicitamente visuale: tenerla
        # in testa evita che frammenti testuali generici distraggano un generatore piccolo.
        # Senza intento esplicito (es. figura sulla pagina del testo) il testo resta primo.
        ordered = visual_evidence + text_evidence if visual_first else text_evidence + visual_evidence
        dedup = {item.chunk_id: item for item in ordered}
        evidence = list(dedup.values())[: max(top_k, top_k + selected_k)]
        route["selected"] = "selective_multimodal"
        timings["visual_sec"] = timings.get("visual_sec", 0.0) + round(
            time.perf_counter() - visual_started, 6
        )
        return evidence, True, visual_in, visual_out


    def _run_cascade(
        self,
        question: str,
        model: str,
        top_k: int,
        openai_api_key: str | None,
        timings: dict[str, float],
        warnings: list[str],
        resume_route: dict[str, Any] | None = None,
        resume_evidence: list[Evidence] | None = None,
    ) -> tuple[list[Evidence], str, dict[str, Any], int, int]:
        """Escalation progressiva: livelli testuali a costo crescente con regola di arresto.

        Con ``resume_route`` (route di un tentativo precedente la cui risposta era un rifiuto)
        si riparte dal livello successivo a ``stopped_at``, conservando il trace dei livelli
        gia' eseguiti; se i livelli testuali sono finiti si passa alla politica visuale.

        Ogni livello produce evidenza; il gate decide se e' sufficiente. Se si', la
        cascata si ferma; altrimenti sale al livello successivo. Il livello visuale (VLM
        cloud) e' l'ultimo e viene raggiunto solo per intento visivo esplicito oppure, con
        CASCADE_VISUAL=intent_or_failure, quando tutti i livelli testuali falliscono.
        Il trace salva feature e decisione di ogni livello per la calibrazione offline.
        """
        unknown = [level for level in CASCADE_LEVELS if level not in _CASCADE_TEXT_LEVELS]
        if unknown or not CASCADE_LEVELS:
            raise ValueError(
                "CASCADE_LEVELS non valido: "
                f"{', '.join(unknown) or 'vuoto'}. Ammessi: {', '.join(_CASCADE_TEXT_LEVELS)}"
            )
        gate = load_gate()
        q_features = query_features(question)
        visual_intent = bool(q_features["visual_marker"]) and CASCADE_VISUAL != "off"
        levels = list(CASCADE_LEVELS)
        if visual_intent:
            # Con intento visivo esplicito non serve l'agente testuale: si prepara solo
            # l'evidenza testuale locale (fino al reranker) e si passa al livello visuale.
            levels = [level for level in levels if level != "agentic_iterative"] or levels[:1]
        trace: list[dict[str, Any]] = []
        route: dict[str, Any] = {
            "router": "escalation_cascade_v1",
            "gate": gate.name,
            "gate_source": gate.source or None,
            "visual_policy": CASCADE_VISUAL,
            "visual_intent": visual_intent,
            "query_features": q_features,
            "levels": trace,
        }
        input_tokens = output_tokens = 0
        pool: list[Evidence] | None = None
        evidence: list[Evidence] = []
        executed = levels[0]
        stopped = False
        if resume_route is not None:
            done = str(resume_route.get("stopped_at") or "")
            if done not in levels:
                raise ValueError(f"Impossibile riprendere la cascata dopo '{done}'")
            trace.extend(resume_route.get("levels") or [])
            for key in ("refusal_escalations",):
                if key in resume_route:
                    route[key] = list(resume_route[key])
            executed = done
            evidence = list(resume_evidence or [])
            levels = levels[levels.index(done) + 1 :]
        for level in levels:
            level_started = time.perf_counter()
            level_tokens = (input_tokens, output_tokens)
            if level == "bm25_only":
                evidence = sparse_retrieve(self.store, question, top_k)
            elif level == "dense_naive":
                evidence = dense_retrieve(self.store, question, top_k)
            elif level == "hybrid_rrf":
                pool = hybrid_retrieve(self.store, [question], top_k)
                evidence = pool[:top_k]
            elif level == "hybrid_reranked":
                if pool is None:
                    pool = hybrid_retrieve(self.store, [question], top_k)
                rerank_started = time.perf_counter()
                evidence = rerank_evidence(question, list(pool), top_k)
                timings["reranking_sec"] = timings.get("reranking_sec", 0.0) + round(
                    time.perf_counter() - rerank_started, 6
                )
            elif level == "agentic_iterative":
                nested = self.run("agentic_iterative", question, model, top_k, openai_api_key)
                evidence = nested.evidence
                input_tokens += nested.input_tokens
                output_tokens += nested.output_tokens
                for timing_name in ("routing_sec", "reranking_sec"):
                    timings[timing_name] = timings.get(timing_name, 0.0) + nested.timings.get(
                        timing_name, 0.0
                    )
                route["agentic_route"] = nested.route
            features = gate_features(q_features, evidence, question)
            decision = gate.decide(level, features)
            executed = level
            trace.append(
                {
                    "level": level,
                    "level_sec": round(time.perf_counter() - level_started, 6),
                    "input_tokens": input_tokens - level_tokens[0],
                    "output_tokens": output_tokens - level_tokens[1],
                    "evidence_ids": [item.chunk_id for item in evidence],
                    "features": features,
                    "decision": decision,
                }
            )
            if decision["sufficient"] and not visual_intent:
                route["stop_reason"] = "sufficient_evidence"
                stopped = True
                break

        if not stopped:
            go_visual = visual_intent or CASCADE_VISUAL == "intent_or_failure"
            if go_visual:
                reason = "visual_intent" if visual_intent else "text_levels_insufficient"
                visual_started = time.perf_counter()
                visual_route: dict[str, Any] = {}
                visual_evidence, used_visual, visual_in, visual_out = self._visual_escalation(
                    question,
                    evidence,
                    top_k,
                    openai_api_key,
                    visual_route,
                    warnings,
                    timings,
                    visual_first=visual_intent,
                    clip_candidates=visual_intent,
                )
                input_tokens += visual_in
                output_tokens += visual_out
                trace.append(
                    {
                        "level": "selective_multimodal",
                        "level_sec": round(time.perf_counter() - visual_started, 6),
                        "input_tokens": visual_in,
                        "output_tokens": visual_out,
                        "evidence_ids": [item.chunk_id for item in visual_evidence],
                        "decision": {"gate": "visual_policy", "reason": reason, "used": used_visual},
                    }
                )
                route["visual"] = visual_route
                if used_visual:
                    route["stop_reason"] = reason
                elif visual_route.get("visual_discarded"):
                    route["stop_reason"] = "visual_insufficient"
                else:
                    route["stop_reason"] = "no_visual_pages"
                evidence = visual_evidence
                if used_visual:
                    executed = "selective_multimodal"
            else:
                route["stop_reason"] = "levels_exhausted"

        route["selected"] = executed
        route["stopped_at"] = executed
        route["levels_executed"] = [item["level"] for item in trace]
        route["escalations"] = max(0, len(trace) - 1)
        return evidence, executed, route, input_tokens, output_tokens


_CASCADE_TEXT_LEVELS = ("bm25_only", "dense_naive", "hybrid_rrf", "hybrid_reranked", "agentic_iterative")


def cascade_can_escalate(route: dict[str, Any], max_steps: int | None = None) -> bool:
    """La cascata si e' fermata per evidenza sufficiente, ha ancora dove salire e non ha
    esaurito le salite per rifiuto (``CASCADE_REFUSAL_MAX_STEPS``, 0 = illimitato)."""
    if route.get("router") != "escalation_cascade_v1" or route.get("stop_reason") != "sufficient_evidence":
        return False
    limit = CASCADE_REFUSAL_MAX_STEPS if max_steps is None else max_steps
    if limit and len(route.get("refusal_escalations") or []) >= limit:
        return False
    stopped = route.get("stopped_at")
    remaining = list(CASCADE_LEVELS)[list(CASCADE_LEVELS).index(stopped) + 1 :] if stopped in CASCADE_LEVELS else []
    return bool(remaining) or CASCADE_VISUAL == "intent_or_failure"
