"""Ricostruzione offline della cascata a partire dalle run delle pipeline statiche.

Idea (Capitolo 4/5): ogni livello della cascata coincide con una pipeline statica
(hybrid_rrf, hybrid_reranked, agentic_iterative, selective_multimodal). Eseguendo ogni
pipeline su ogni domanda UNA volta, si puo' simulare qualsiasi regola di arresto e
qualsiasi soglia senza rieseguire il sistema:

- qualita' della cascata ferma al livello L = qualita' della pipeline statica L;
- costo = somma dei costi incrementali dei livelli eseguiti + generazione al livello L
  (il reranker riusa il pool ibrido, quindi in cascata costa solo il reranking).

La simulazione assume CASCADE_VISUAL=intent: il livello visuale e' raggiunto solo con
intento visivo esplicito, come nell'implementazione; in quel caso si salta l'agente.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Callable

from common import (
    TEXT_LEVELS,
    VISUAL_LEVEL,
    Run,
    SufficiencyGate,
    answer_score,
    generation_cost,
    is_correct,
    level_features,
    level_increment,
    query_features,
    static_cost,
    to_float,
)


@dataclass
class LevelData:
    level: str
    row: dict[str, str]
    features: dict[str, float]
    correct: bool | None
    score: float | None
    chunk_recall: float | None


@dataclass
class QuestionData:
    question_id: str
    category: str
    split: str
    answerable: bool
    visual_intent: bool
    levels: dict[str, LevelData] = field(default_factory=dict)

    def sequence(self) -> list[str]:
        """Ordine dei livelli effettivamente percorribili per questa domanda."""
        if self.visual_intent:
            seq = ["hybrid_rrf", "hybrid_reranked", VISUAL_LEVEL]
        else:
            seq = list(TEXT_LEVELS)
        return [level for level in seq if level in self.levels]


def build_questions(run: Run, dataset: dict, judgments: dict, question_ids: set[str]) -> list[QuestionData]:
    questions: list[QuestionData] = []
    for qid in run.question_ids:
        if qid not in question_ids or qid not in dataset:
            continue
        item = dataset[qid]
        text = item.get("question", "")
        data = QuestionData(
            question_id=qid,
            category=item.get("category", ""),
            split=item.get("split", ""),
            answerable=str(item.get("answerable", "true")).strip().casefold() not in {"false", "0", "no"},
            visual_intent=bool(query_features(text)["visual_marker"]),
        )
        for level in TEXT_LEVELS + [VISUAL_LEVEL]:
            row = run.row(qid, level)
            if row is None:
                continue
            recall = row.get("chunk_recall")
            data.levels[level] = LevelData(
                level=level,
                row=row,
                features=level_features(run, row, text),
                correct=is_correct(judgments, qid, level, row),
                score=answer_score(judgments, qid, level, row),
                chunk_recall=None if recall in (None, "") else to_float(recall),
            )
        if data.sequence():
            questions.append(data)
    return questions


# Una "decisione" riceve (livello, feature) e restituisce True per fermarsi.
Decide = Callable[[str, dict[str, float]], bool]


def gate_decider(gate: SufficiencyGate) -> Decide:
    return lambda level, features: bool(gate.decide(level, features)["sufficient"])


def logistic_score(gate_model: dict, level: str, features: dict[str, float]) -> float | None:
    import math

    level_model = (gate_model.get("levels") or {}).get(level)
    if not level_model:
        return None
    logit = float(level_model.get("intercept", 0.0))
    for name, weight in (level_model.get("weights") or {}).items():
        logit += float(weight) * float(features.get(name, 0.0))
    return 1.0 / (1.0 + math.exp(-max(-50.0, min(50.0, logit))))


def threshold_decider(gate_model: dict, threshold: float) -> Decide:
    """Stessa soglia per tutti i livelli: serve per la curva qualita'/costo."""

    def decide(level: str, features: dict[str, float]) -> bool:
        score = logistic_score(gate_model, level, features)
        if score is None:
            score = features.get("heuristic_confidence", 0.0)
        return score >= threshold

    return decide


def heuristic_threshold_decider(threshold: float) -> Decide:
    return lambda level, features: features.get("evidence_count", 0) > 0 and features.get(
        "heuristic_confidence", 0.0
    ) >= threshold


def outcome(run: Run, question: QuestionData, stop_level: str, executed: list[str]) -> dict[str, Any]:
    latency = 0.0
    retrieval_tokens = 0.0
    llm_calls = 0.0
    cloud_images = 0.0
    for index, level in enumerate(executed):
        inc = level_increment(run, question.levels[level].row, level, executed[:index])
        latency += inc["latency"]
        retrieval_tokens += inc["retrieval_input_tokens"] + inc["retrieval_output_tokens"]
        llm_calls += inc["llm_calls"]
        cloud_images += inc["cloud_images"]
    final = question.levels[stop_level]
    gen = generation_cost(final.row)
    return {
        "question_id": question.question_id,
        "category": question.category,
        "split": question.split,
        "answerable": question.answerable,
        "visual_intent": question.visual_intent,
        "stop_level": stop_level,
        "levels_executed": ">".join(executed),
        "escalations": len(executed) - 1,
        "correct": final.correct,
        "score": final.score,
        "chunk_recall": final.chunk_recall,
        "latency": latency + gen["latency"],
        "tokens": retrieval_tokens + gen["tokens"],
        "llm_calls": llm_calls + gen["llm_calls"],
        "cloud_images": cloud_images,
    }


def run_cascade(run: Run, question: QuestionData, decide: Decide) -> dict[str, Any]:
    sequence = question.sequence()
    executed: list[str] = []
    for level in sequence:
        executed.append(level)
        if level == sequence[-1]:
            break
        if question.visual_intent:
            continue  # con intento visivo si arriva comunque al livello visuale
        if decide(level, question.levels[level].features):
            break
    return outcome(run, question, executed[-1], executed)


def run_static(run: Run, question: QuestionData, pipeline: str) -> dict[str, Any] | None:
    data = question.levels.get(pipeline)
    if data is None:
        return None
    cost = static_cost(run, data.row, pipeline)
    return {
        "question_id": question.question_id,
        "category": question.category,
        "split": question.split,
        "answerable": question.answerable,
        "visual_intent": question.visual_intent,
        "stop_level": pipeline,
        "levels_executed": pipeline,
        "escalations": 0,
        "correct": data.correct,
        "score": data.score,
        "chunk_recall": data.chunk_recall,
        "latency": cost["latency"],
        "tokens": cost["tokens"],
        "llm_calls": cost["llm_calls"],
        "cloud_images": cost["cloud_images"],
    }


def run_oracle(run: Run, question: QuestionData) -> dict[str, Any]:
    """Livello piu' economico (in ordine di cascata) che risponde correttamente."""
    sequence = question.sequence()
    for index, level in enumerate(sequence):
        if question.levels[level].correct:
            return outcome(run, question, level, sequence[: index + 1])
    return outcome(run, question, sequence[0], sequence[:1])


def run_random(run: Run, question: QuestionData, stop_rates: dict[str, float], rng: random.Random) -> dict[str, Any]:
    return run_cascade(run, question, lambda level, _f: rng.random() < stop_rates.get(level, 0.0))


def stop_rates(results: list[dict[str, Any]]) -> dict[str, float]:
    """Probabilita' di fermarsi a ciascun livello tra le domande che lo raggiungono."""
    reached: dict[str, int] = {}
    stopped: dict[str, int] = {}
    for result in results:
        if result.get("visual_intent"):
            continue
        executed = result["levels_executed"].split(">")
        for level in executed:
            reached[level] = reached.get(level, 0) + 1
        stopped[executed[-1]] = stopped.get(executed[-1], 0) + 1
    return {level: stopped.get(level, 0) / count for level, count in reached.items() if count}
