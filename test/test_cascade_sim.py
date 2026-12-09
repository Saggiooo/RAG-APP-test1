"""Test della simulazione offline della cascata (test/eval/cascade_sim.py).

Controllano che la simulazione segua la stessa politica visuale del motore
(CASCADE_VISUAL, default intent_or_failure) e l'approssimazione dichiarata per il
livello visuale raggiunto dopo il fallimento dei livelli testuali.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "eval"))

from cascade_sim import (  # noqa: E402
    DEFAULT_VISUAL_POLICY,
    LevelData,
    QuestionData,
    run_cascade,
    run_oracle,
)


class FakeRun:
    def route(self, row):
        return json.loads(row.get("route") or "{}")


def level(name: str, correct: bool, **row) -> LevelData:
    base = {
        "rag_latency_sec": "1.0",
        "reranking_latency_sec": "0.5",
        "visual_latency_sec": "0.0",
        "generation_latency_sec": "2.0",
        "vision_images_sent": "0",
        "vision_cost_usd": "0",
        "route": "{}",
        "pipeline_executed": name,
    }
    base.update(row)
    return LevelData(level=name, row=base, features={}, correct=correct, score=float(correct), chunk_recall=None)


def question(visual_row: dict, *, agentic_correct: bool, visual_correct: bool, policy: str = DEFAULT_VISUAL_POLICY):
    return QuestionData(
        question_id="q1",
        category="fact",
        split="test",
        answerable=True,
        visual_intent=False,
        visual_policy=policy,
        visual_cost_estimate={"latency": 4.0, "cloud_images": 5.0, "cloud_cost_usd": 0.0004},
        levels={
            "hybrid_rrf": level("hybrid_rrf", False),
            "hybrid_reranked": level("hybrid_reranked", False),
            "agentic_iterative": level("agentic_iterative", agentic_correct),
            "selective_multimodal": level("selective_multimodal", visual_correct, **visual_row),
        },
    )


NEVER_STOP = lambda _level, _features: False  # noqa: E731


class CascadeSimulationTest(unittest.TestCase):
    def test_default_policy_matches_engine(self):
        self.assertEqual(DEFAULT_VISUAL_POLICY, "intent_or_failure")

    def test_failure_path_reaches_visual_and_uses_measured_vision(self):
        q = question(
            {"visual_latency_sec": "3.0", "vision_images_sent": "4", "vision_cost_usd": "0.0005"},
            agentic_correct=False,
            visual_correct=True,
        )
        result = run_cascade(FakeRun(), q, NEVER_STOP)
        self.assertEqual(result["stop_level"], "selective_multimodal")
        self.assertEqual(result["levels_executed"], "hybrid_rrf>hybrid_reranked>agentic_iterative>selective_multimodal")
        self.assertEqual(result["visual_estimate"], "measured")
        self.assertTrue(result["correct"])
        self.assertEqual(result["cloud_images"], 4.0)
        self.assertAlmostEqual(result["cloud_cost_usd"], 0.0005)

    def test_discarded_vision_answers_with_last_text_level(self):
        q = question(
            {
                "pipeline_executed": "hybrid_reranked",
                "route": json.dumps({"visual_discarded": True}),
                "vision_images_sent": "3",
                "vision_cost_usd": "0.0004",
            },
            agentic_correct=True,
            visual_correct=False,
        )
        result = run_cascade(FakeRun(), q, NEVER_STOP)
        self.assertEqual(result["visual_estimate"], "text_fallback")
        self.assertTrue(result["correct"])  # qualita' di agentic, non della riga statica
        self.assertAlmostEqual(result["cloud_cost_usd"], 0.0004)  # la chiamata e' pagata

    def test_unobserved_vision_uses_mean_cost(self):
        q = question({"pipeline_executed": "hybrid_reranked"}, agentic_correct=False, visual_correct=True)
        result = run_cascade(FakeRun(), q, NEVER_STOP)
        self.assertEqual(result["visual_estimate"], "not_observed")
        self.assertFalse(result["correct"])  # niente visione osservata: risposta di agentic
        self.assertEqual(result["cloud_images"], 5.0)
        self.assertAlmostEqual(result["cloud_cost_usd"], 0.0004)

    def test_intent_policy_stops_after_text_levels(self):
        q = question({}, agentic_correct=False, visual_correct=True, policy="intent")
        result = run_cascade(FakeRun(), q, NEVER_STOP)
        self.assertEqual(result["stop_level"], "agentic_iterative")
        self.assertEqual(result["cloud_images"], 0.0)

    def test_sufficient_agentic_does_not_go_visual(self):
        q = question({}, agentic_correct=True, visual_correct=True)
        stop_at_agentic = lambda lvl, _f: lvl == "agentic_iterative"  # noqa: E731
        self.assertEqual(run_cascade(FakeRun(), q, stop_at_agentic)["stop_level"], "agentic_iterative")

    def test_oracle_uses_the_same_quality_as_the_simulated_path(self):
        q = question({"pipeline_executed": "hybrid_reranked"}, agentic_correct=False, visual_correct=True)
        # la riga statica visuale e' "corretta" ma nella cascata la visione non e' osservata:
        # l'oracolo non deve contarla come risolta
        self.assertFalse(run_oracle(FakeRun(), q)["correct"])


class RefusalEscalationSimulationTest(unittest.TestCase):
    def build(self, refused_rrf: bool, enabled: bool = True):
        q = question({}, agentic_correct=True, visual_correct=False)
        q.levels["hybrid_rrf"].check = {"refusal": refused_rrf, "issues": ["refusal"] if refused_rrf else []}
        q.levels["hybrid_reranked"].correct = True
        q.answer_check = "refusal" if enabled else "off"
        return q

    def test_refused_answer_overrides_the_gate_and_adds_a_generation(self):
        always_stop = lambda _level, _features: True  # noqa: E731
        result = run_cascade(FakeRun(), self.build(refused_rrf=True), always_stop)
        self.assertEqual(result["levels_executed"], "hybrid_rrf>hybrid_reranked")
        self.assertEqual(result["answer_escalations"], 1)
        self.assertTrue(result["correct"])
        plain = run_cascade(FakeRun(), self.build(refused_rrf=False), always_stop)
        self.assertEqual(plain["stop_level"], "hybrid_rrf")
        self.assertAlmostEqual(result["latency"] - plain["latency"], 0.5 + 2.0)  # reranker + generazione scartata

    def test_step_limit_stops_climbing_after_the_allowed_refusals(self):
        always_stop = lambda _level, _features: True  # noqa: E731
        q = self.build(refused_rrf=True)
        q.levels["hybrid_reranked"].check = {"refusal": True, "issues": ["refusal"]}
        q.max_answer_escalations = 1
        limited = run_cascade(FakeRun(), q, always_stop)
        self.assertEqual(limited["levels_executed"], "hybrid_rrf>hybrid_reranked")
        q.max_answer_escalations = 0
        unlimited = run_cascade(FakeRun(), q, always_stop)
        self.assertEqual(unlimited["levels_executed"], "hybrid_rrf>hybrid_reranked>agentic_iterative")

    def test_disabled_policy_keeps_the_refusal(self):
        always_stop = lambda _level, _features: True  # noqa: E731
        result = run_cascade(FakeRun(), self.build(refused_rrf=True, enabled=False), always_stop)
        self.assertEqual(result["stop_level"], "hybrid_rrf")
        self.assertEqual(result["answer_escalations"], 0)


if __name__ == "__main__":
    unittest.main()
