"""Test unitari della escalation cascade: regola di arresto, escalation e trace.

I retriever sono sostituiti da stub deterministici: i test verificano la logica di
decisione, non la qualita' dei modelli.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TEMP_DATA = tempfile.TemporaryDirectory()
os.environ.setdefault("DATA_DIR", str(Path(TEMP_DATA.name) / "rag-data"))
os.environ.setdefault("PDF_PARSER", "pdfium")
PIPELINE_PROVIDER = Path(__file__).resolve().parents[1] / "rag_providers" / "pipeline_rag"
sys.path.insert(0, str(PIPELINE_PROVIDER))

from rag_engine import pipelines  # noqa: E402
from rag_engine.cascade import SufficiencyGate, gate_features, load_gate  # noqa: E402
from rag_engine.models import Evidence  # noqa: E402
from rag_engine.pipelines import PipelineRunner, RetrievalResult, query_features  # noqa: E402
from rag_engine.registry import PIPELINES  # noqa: E402


def make_evidence(chunk_id: str, source: str, **scores: float) -> Evidence:
    return Evidence(
        chunk_id=chunk_id,
        document_id=f"doc-{source}",
        source=source,
        text=f"testo {chunk_id}",
        page=1,
        section="",
        modality="text",
        path=f"/tmp/{source}",
        scores=dict(scores),
    )


STRONG_POOL = [
    make_evidence("c1", "a.md", dense=0.92, bm25=3.0, rrf=0.03),
    make_evidence("c2", "b.md", dense=0.70, bm25=1.0, rrf=0.02),
    make_evidence("c3", "c.md", dense=0.60, rrf=0.01),
    make_evidence("c4", "d.md", dense=0.55, rrf=0.01),
]
# Evidenza intermedia: insufficiente senza reranker, sufficiente con reranker confidente.
MEDIUM_POOL = [
    make_evidence("m1", "a.md", dense=0.62, rrf=0.02),
    make_evidence("m2", "b.md", dense=0.60, rrf=0.02),
    make_evidence("m3", "c.md", dense=0.58, rrf=0.01),
]
WEAK_POOL = [
    make_evidence("w1", "a.md", dense=0.50, rrf=0.02),
    make_evidence("w2", "b.md", dense=0.49, rrf=0.02),
]


def fake_rerank(_question, evidence, top_k, score=4.0):
    for index, item in enumerate(evidence):
        item.scores["reranker"] = score - index
    return evidence[:top_k]


class CascadeTest(unittest.TestCase):
    def setUp(self):
        self.runner = PipelineRunner(store=None)  # lo store non serve: retriever stub

    def run_cascade(self, question: str, pool, rerank_score: float = 4.0, visual: str = "intent_or_failure"):
        def fake_hybrid(_store, _questions, _top_k, pool_size=None):
            return [make_evidence(e.chunk_id, e.source, **e.scores) for e in pool]

        agentic = RetrievalResult(
            requested_pipeline="agentic_iterative",
            executed_pipeline="agentic_iterative",
            evidence=[make_evidence("g1", "a.md", dense=0.51, reranker=-2.0)],
            route={"router": "llm_planner"},
            timings={"routing_sec": 0.5, "reranking_sec": 0.1},
            input_tokens=120,
            output_tokens=30,
        )
        original_run = PipelineRunner.run

        def fake_run(runner, pipeline_id, *args, **kwargs):
            if pipeline_id == "agentic_iterative":
                return agentic
            return original_run(runner, pipeline_id, *args, **kwargs)

        with (
            patch.object(pipelines, "hybrid_retrieve", side_effect=fake_hybrid),
            patch.object(
                pipelines,
                "rerank_evidence",
                side_effect=lambda q, ev, k: fake_rerank(q, ev, k, rerank_score),
            ),
            patch.object(pipelines, "CASCADE_VISUAL", visual),
            patch.object(PipelineRunner, "run", fake_run),
            patch.object(
                PipelineRunner,
                "_visual_escalation",
                return_value=([make_evidence("v1", "screen.png", visual=0.3)], True, 900, 80),
            ) as visual_mock,
        ):
            result = self.runner.run("escalation_cascade", question, "qwen2.5:7b", top_k=3)
        return result, visual_mock

    def test_registry_declares_text_only_artifacts(self):
        self.assertEqual(PIPELINES["escalation_cascade"].artifacts, ("text", "dense", "sparse"))

    def test_strong_evidence_stops_at_cheapest_level(self):
        result, visual_mock = self.run_cascade("Chi è il responsabile del progetto?", STRONG_POOL)
        route = result.route
        self.assertEqual(result.executed_pipeline, "hybrid_rrf")
        self.assertEqual(route["levels_executed"], ["hybrid_rrf"])
        self.assertEqual(route["escalations"], 0)
        self.assertEqual(route["stop_reason"], "sufficient_evidence")
        self.assertEqual(result.input_tokens, 0)
        visual_mock.assert_not_called()

    def test_weak_evidence_escalates_and_traces_every_level(self):
        result, _ = self.run_cascade("Quale clausola regola il recesso?", MEDIUM_POOL, rerank_score=4.0)
        route = result.route
        self.assertEqual(route["levels_executed"], ["hybrid_rrf", "hybrid_reranked"])
        self.assertEqual(result.executed_pipeline, "hybrid_reranked")
        first, second = route["levels"]
        self.assertFalse(first["decision"]["sufficient"])
        self.assertTrue(second["decision"]["sufficient"])
        # Le feature salvate servono alla calibrazione offline.
        self.assertIn("best_dense", first["features"])
        self.assertEqual(second["features"]["has_reranker"], 1.0)
        self.assertIn("reranking_sec", result.timings)

    def test_exhausted_text_levels_fall_back_to_visual(self):
        result, visual_mock = self.run_cascade("Quale clausola regola il recesso?", WEAK_POOL, rerank_score=-5.0)
        route = result.route
        self.assertEqual(
            route["levels_executed"],
            ["hybrid_rrf", "hybrid_reranked", "agentic_iterative", "selective_multimodal"],
        )
        self.assertEqual(route["stop_reason"], "text_levels_insufficient")
        self.assertEqual(result.executed_pipeline, "selective_multimodal")
        self.assertEqual(result.input_tokens, 120 + 900)
        visual_mock.assert_called_once()

    def test_visual_off_stops_after_last_text_level(self):
        result, visual_mock = self.run_cascade(
            "Quale clausola regola il recesso?", WEAK_POOL, rerank_score=-5.0, visual="off"
        )
        self.assertEqual(result.route["stop_reason"], "levels_exhausted")
        self.assertEqual(result.executed_pipeline, "agentic_iterative")
        visual_mock.assert_not_called()

    def test_visual_intent_skips_agent_and_goes_visual(self):
        result, visual_mock = self.run_cascade("Cosa c'è nello screenshot?", STRONG_POOL)
        route = result.route
        self.assertTrue(route["visual_intent"])
        self.assertNotIn("agentic_iterative", route["levels_executed"])
        self.assertEqual(route["levels_executed"][-1], "selective_multimodal")
        self.assertEqual(route["stop_reason"], "visual_intent")
        visual_mock.assert_called_once()

    def test_logistic_gate_overrides_heuristic_per_level(self):
        model = {
            "name": "logistic_test",
            "levels": {
                "hybrid_rrf": {"intercept": -10.0, "weights": {"best_dense": 1.0}, "threshold": 0.5}
            },
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump(model, handle)
        try:
            gate = load_gate(handle.name)
            features = gate_features(query_features("domanda"), STRONG_POOL)
            rrf = gate.decide("hybrid_rrf", features)
            self.assertEqual(rrf["gate"], "logistic_test")
            self.assertFalse(rrf["sufficient"])
            # Livello assente dal modello: ricade sulla baseline euristica.
            self.assertEqual(gate.decide("hybrid_reranked", features)["gate"], "heuristic_v1")
        finally:
            os.unlink(handle.name)

    def test_empty_evidence_is_never_sufficient(self):
        decision = SufficiencyGate().decide("hybrid_rrf", gate_features(query_features("x"), []))
        self.assertFalse(decision["sufficient"])
        self.assertEqual(decision["reason"], "no_evidence")


if __name__ == "__main__":
    unittest.main()
