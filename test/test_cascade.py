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

from rag_engine import cascade as cascade_module  # noqa: E402
from rag_engine import pipelines  # noqa: E402
from rag_engine.cascade import SufficiencyGate, answer_check, answer_needs_escalation, gate_features, is_refusal, load_gate, query_coverage  # noqa: E402
from rag_engine.engine import RagEngine  # noqa: E402
from rag_engine.models import Evidence  # noqa: E402
from rag_engine.pipelines import PipelineRunner, RetrievalResult, cascade_can_escalate, query_features  # noqa: E402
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


# Similarita' dense sulla scala reale di E5 (0,80-0,94, vedi heuristic_v2 in config.py).
STRONG_POOL = [
    make_evidence("c1", "a.md", dense=0.93, bm25=3.0, rrf=0.03),
    make_evidence("c2", "b.md", dense=0.88, bm25=1.0, rrf=0.02),
    make_evidence("c3", "c.md", dense=0.86, rrf=0.01),
    make_evidence("c4", "d.md", dense=0.855, rrf=0.01),
]
# Evidenza intermedia: insufficiente senza reranker (confidence ~0,55 < 0,578).
MEDIUM_POOL = [
    make_evidence("m1", "a.md", dense=0.875, rrf=0.02),
    make_evidence("m2", "b.md", dense=0.870, rrf=0.02),
    make_evidence("m3", "c.md", dense=0.865, rrf=0.01),
]
WEAK_POOL = [
    make_evidence("w1", "a.md", dense=0.80, rrf=0.02),
    make_evidence("w2", "b.md", dense=0.799, rrf=0.02),
]


def fake_rerank(_question, evidence, top_k, score=4.0):
    for index, item in enumerate(evidence):
        item.scores["reranker"] = score - index
    return evidence[:top_k]


class CascadeTest(unittest.TestCase):
    def setUp(self):
        self.runner = PipelineRunner(store=None)  # lo store non serve: retriever stub

    def run_cascade(self, question: str, pool, rerank_score: float = 4.0, visual: str = "intent_or_failure", **resume):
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
            result = self.runner.run("escalation_cascade", question, "qwen2.5:7b", top_k=3, **resume)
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
        # Con le soglie tarate il riordino dello stesso insieme non basta a superare la soglia
        # del livello 2 (0,769): qui la si abbassa per verificare solo il meccanismo di salita.
        with patch.dict(cascade_module.CASCADE_THRESHOLDS, {"hybrid_reranked": 0.65}):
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
            self.assertEqual(gate.decide("hybrid_reranked", features)["gate"], "heuristic_v2")
        finally:
            os.unlink(handle.name)

    def test_empty_evidence_is_never_sufficient(self):
        decision = SufficiencyGate().decide("hybrid_rrf", gate_features(query_features("x"), []))
        self.assertFalse(decision["sufficient"])
        self.assertEqual(decision["reason"], "no_evidence")


class RefusalEscalationTest(unittest.TestCase):
    """Salita su rifiuto: il gate si ferma, la risposta e' un rifiuto, la cascata riprende."""

    def setUp(self):
        self.helper = CascadeTest("test_strong_evidence_stops_at_cheapest_level")
        self.helper.setUp()

    def test_only_full_refusals_count(self):
        self.assertTrue(is_refusal("Non posso rispondere: l'evidenza non contiene questa informazione."))
        self.assertTrue(is_refusal("**Non posso  rispondere**: manca il dato."))
        # risposta parziale che dichiara la parte mancante: non fa salire (caso C04, quarta prova)
        self.assertFalse(is_refusal("Servono 25 crediti [C2]. Non posso rispondere: manca il dato di Brescia."))
        check = answer_check("Servono 25 crediti [C2]. Non posso rispondere: manca il dato.", [{"citation_id": "C2", "text": "25 crediti"}])
        self.assertTrue(check["partial_refusal"])
        self.assertFalse(answer_needs_escalation(check, "refusal"))
        self.assertFalse(is_refusal("L'evidenza non specifica la quota esatta."))
        self.assertFalse(is_refusal("Servono 25 crediti [C2]."))

    def test_resume_continues_from_the_next_level_and_keeps_the_trace(self):
        first, _ = self.helper.run_cascade("Chi è il responsabile del progetto?", STRONG_POOL)
        self.assertTrue(cascade_can_escalate(first.route))
        route = dict(first.route)
        route["refusal_escalations"] = [{"level": "hybrid_rrf"}]
        second, visual_mock = self.helper.run_cascade(
            "Chi è il responsabile del progetto?", STRONG_POOL, resume_route=route, resume_evidence=first.evidence
        )
        self.assertEqual(second.route["levels_executed"], ["hybrid_rrf", "hybrid_reranked"])
        self.assertEqual(second.executed_pipeline, "hybrid_reranked")
        self.assertEqual(second.route["refusal_escalations"], [{"level": "hybrid_rrf"}])
        visual_mock.assert_not_called()

    def test_refusal_at_last_text_level_goes_visual_with_previous_evidence(self):
        previous = [make_evidence("g1", "a.md", dense=0.9)]
        route = {
            "router": "escalation_cascade_v1",
            "stop_reason": "sufficient_evidence",
            "stopped_at": "agentic_iterative",
            "levels": [{"level": "hybrid_rrf"}, {"level": "hybrid_reranked"}, {"level": "agentic_iterative"}],
        }
        self.assertTrue(cascade_can_escalate(route))
        result, visual_mock = self.helper.run_cascade(
            "Chi è il responsabile del progetto?", STRONG_POOL, resume_route=route, resume_evidence=previous
        )
        visual_mock.assert_called_once()
        self.assertEqual([e.chunk_id for e in visual_mock.call_args.args[1]], ["g1"])
        self.assertEqual(result.executed_pipeline, "selective_multimodal")
        self.assertEqual(result.route["levels_executed"][-1], "selective_multimodal")

    def test_refusal_step_limit(self):
        route = {"router": "escalation_cascade_v1", "stop_reason": "sufficient_evidence", "stopped_at": "hybrid_reranked",
                 "refusal_escalations": [{"level": "hybrid_rrf"}]}
        self.assertFalse(cascade_can_escalate(route, max_steps=1))
        self.assertTrue(cascade_can_escalate(route, max_steps=2))
        self.assertTrue(cascade_can_escalate(route, max_steps=0))  # 0 = illimitato
        with patch.object(pipelines, "CASCADE_REFUSAL_MAX_STEPS", 1):
            self.assertFalse(cascade_can_escalate(route))

    def test_no_escalation_without_remaining_levels(self):
        route = {"router": "escalation_cascade_v1", "stop_reason": "sufficient_evidence", "stopped_at": "agentic_iterative"}
        with patch.object(pipelines, "CASCADE_VISUAL", "intent"):
            self.assertFalse(cascade_can_escalate(route))
        self.assertFalse(cascade_can_escalate({**route, "stop_reason": "levels_exhausted"}))
        self.assertFalse(cascade_can_escalate({"router": "static", "stop_reason": "sufficient_evidence"}))

    def test_engine_regenerates_after_refusal_and_sums_costs(self):
        def result(level, chunk):
            return RetrievalResult(
                requested_pipeline="escalation_cascade",
                executed_pipeline=level,
                evidence=[make_evidence(chunk, "a.md", dense=0.9)],
                route={"router": "escalation_cascade_v1", "stop_reason": "sufficient_evidence", "stopped_at": level,
                       "levels": [{"level": level}]},
                timings={"retrieval_total_sec": 0.2},
                input_tokens=0,
                output_tokens=0,
            )

        calls = []

        def fake_retrieve(project_id, pipeline_id, question, model, top_k, key=None, resume_route=None, resume_evidence=None):
            calls.append(resume_route)
            return result("hybrid_reranked", "c2") if resume_route else result("hybrid_rrf", "c1")

        answers = iter([
            {"text": "Non posso rispondere: l'evidenza non contiene questa informazione.", "input_tokens": 100, "output_tokens": 10},
            {"text": "Il responsabile e' Rossi [C1].", "input_tokens": 120, "output_tokens": 12},
        ])

        class FakeStore:
            def record_query(self, *args):
                pass

        engine = RagEngine()
        with (
            patch.object(engine, "retrieve", side_effect=fake_retrieve),
            patch.object(engine, "store", return_value=FakeStore()),
            patch("rag_engine.engine.generate", side_effect=lambda *a, **k: next(answers)),
        ):
            response = engine.answer(1, "escalation_cascade", "Chi e' il responsabile?", "qwen3:8b", [], 4)
        self.assertEqual(response["answer"], "Il responsabile e' Rossi [C1].")
        self.assertEqual(response["pipeline"], "hybrid_reranked")
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1]["refusal_escalations"][0]["level"], "hybrid_rrf")
        self.assertTrue(calls[1]["levels"][0]["answer_refused"])
        metrics = response["benchmark"]
        self.assertEqual(metrics["generation_calls"], 2)
        self.assertEqual(metrics["refusal_escalations"], 1)
        self.assertEqual(metrics["input_tokens"], 220)
        self.assertEqual(metrics["rag_latency_sec"], 0.4)

    def test_static_pipeline_never_regenerates(self):
        static = RetrievalResult("hybrid_rrf", "hybrid_rrf", [make_evidence("c1", "a.md", dense=0.9)],
                                 {"router": "static", "selected": "hybrid_rrf"}, {})

        class FakeStore:
            def record_query(self, *args):
                pass

        engine = RagEngine()
        with (
            patch.object(engine, "retrieve", return_value=static) as retrieve,
            patch.object(engine, "store", return_value=FakeStore()),
            patch("rag_engine.engine.generate", return_value={"text": "Non posso rispondere: manca.", "input_tokens": 1, "output_tokens": 1}),
        ):
            response = engine.answer(1, "hybrid_rrf", "Domanda?", "qwen3:8b", [], 4)
        self.assertEqual(retrieve.call_count, 1)
        self.assertEqual(response["benchmark"]["generation_calls"], 1)


class QueryCoverageTest(unittest.TestCase):
    def test_coverage_uses_whole_words_and_five_char_prefixes(self):
        evidence = [
            make_evidence("a", "a.md", dense=0.9),
            make_evidence("b", "b.md", dense=0.8),
        ]
        evidence[0].text = "Il Partito popolare europeo ottenne 216 seggi."
        evidence[1].text = "Composizione del Parlamento europeo per gruppo politico."
        coverage, best = query_coverage("Che quota dei seggi del Parlamento europeo aveva il Partito popolare?", evidence)
        # termini: quota, seggi, parlamento, europeo, partito, popolare -> manca solo "quota"
        self.assertAlmostEqual(coverage, 5 / 6, places=5)
        self.assertAlmostEqual(best, 4 / 6, places=5)
        features = gate_features(query_features("Che quota dei seggi?"), evidence, "Che quota dei seggi?")
        self.assertIn("query_coverage", features)
        self.assertEqual(query_coverage("Domanda?", []), (0.0, 0.0))


class AnswerCheckTest(unittest.TestCase):
    CITATIONS = [{"citation_id": "C1", "text": "Il Partito popolare europeo ottenne 216 seggi su 751."}]

    def test_grounded_answer_passes(self):
        check = answer_check("Il PPE aveva 216 seggi su 751 [C1].", self.CITATIONS, "Quanti seggi aveva il PPE?")
        self.assertEqual(check["issues"], [])
        self.assertFalse(answer_needs_escalation(check, "grounding"))

    def test_invented_number_and_bad_citation_are_flagged(self):
        check = answer_check("Il PPE aveva 326 seggi [C3].", self.CITATIONS)
        self.assertEqual(check["ungrounded_numbers"], ["326"])
        self.assertEqual(check["invalid_citations"], ["C3"])
        self.assertTrue(answer_needs_escalation(check, "grounding"))
        self.assertFalse(answer_needs_escalation(check, "refusal"))
        self.assertFalse(answer_needs_escalation(check, "off"))

    def test_refusal_and_missing_citations(self):
        self.assertEqual(answer_check("Non posso rispondere: manca.", self.CITATIONS)["issues"], ["refusal"])
        self.assertEqual(answer_check("Il PPE aveva la maggioranza.", self.CITATIONS)["issues"], ["uncited"])


class SufficiencyCalibrationTest(unittest.TestCase):
    """heuristic_v2: la scala E5 non satura piu' e la soglia dipende dal reranker."""

    def test_e5_scale_no_longer_saturates(self):
        weak = pipelines.evidence_sufficiency(WEAK_POOL)
        strong = pipelines.evidence_sufficiency(STRONG_POOL)
        self.assertFalse(weak["sufficient"])
        self.assertTrue(strong["sufficient"])
        self.assertEqual(strong["reason"], "heuristic_v2")
        # stessa confidence nel gate della cascata e nelle pipeline adattive
        features = gate_features(query_features("domanda"), STRONG_POOL)
        self.assertAlmostEqual(features["heuristic_confidence"], strong["confidence"], places=3)

    def test_reranked_evidence_uses_its_own_threshold(self):
        plain = pipelines.evidence_sufficiency(MEDIUM_POOL)
        reranked = pipelines.evidence_sufficiency(fake_rerank("q", [make_evidence(e.chunk_id, e.source, **e.scores) for e in MEDIUM_POOL], 3))
        self.assertLess(plain["threshold"], reranked["threshold"])

    def test_adaptive_routes_to_dense_only_when_probe_is_sufficient(self):
        self.assertEqual(pipelines.choose_adaptive_route("Chi è il responsabile?", STRONG_POOL)["selected"], "dense_naive")
        self.assertNotEqual(pipelines.choose_adaptive_route("Chi è il responsabile?", WEAK_POOL)["selected"], "dense_naive")

    def test_sufficiency_config_is_exposed_for_the_manifest(self):
        # Il manifest del benchmark salva /status: deve dire quale confidence e quali soglie erano attive.
        from rag_engine import engine as engine_module

        config = engine_module.sufficiency_config()
        self.assertEqual(config["version"], "heuristic_v2")
        self.assertEqual(
            set(config),
            {"version", "dense_low", "dense_span", "margin_scale", "threshold_text", "threshold_reranked"},
        )
        self.assertLess(config["threshold_text"], config["threshold_reranked"])
        with patch.object(engine_module, "CASCADE_GATE_MODEL", ""):
            self.assertIsNone(engine_module._gate_model_info())
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            handle.write("{}")
        try:
            with patch.object(engine_module, "CASCADE_GATE_MODEL", handle.name):
                info = engine_module._gate_model_info()
            self.assertEqual(info["path"], handle.name)
            self.assertEqual(len(info["sha256"]), 64)
        finally:
            os.unlink(handle.name)


if __name__ == "__main__":
    unittest.main()
