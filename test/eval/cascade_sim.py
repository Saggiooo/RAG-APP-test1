"""Ricostruzione offline della cascata a partire dalle run delle pipeline statiche.

Idea (Capitolo 4/5): ogni livello della cascata coincide con una pipeline statica
(hybrid_rrf, hybrid_reranked, agentic_iterative, selective_multimodal). Eseguendo ogni
pipeline su ogni domanda UNA volta, si puo' simulare qualsiasi regola di arresto e
qualsiasi soglia senza rieseguire il sistema:

- qualita' della cascata ferma al livello L = qualita' della pipeline statica L;
- costo = somma dei costi incrementali dei livelli eseguiti + generazione al livello L
  (il reranker riusa il pool ibrido, quindi in cascata costa solo il reranking).

Politica visuale (``visual_policy``, come ``CASCADE_VISUAL`` del motore, default
``intent_or_failure``):
- ``intent``: livello visuale solo con intento visivo esplicito; si salta l'agente;
- ``intent_or_failure``: in piu', livello visuale quando anche l'ultimo livello testuale
  (agentic) e' giudicato insufficiente;
- ``off``: mai visuale; la parola visiva non cambia il percorso.

Approssimazione del livello visuale (dichiarata nella tesi, 4.1). La pipeline statica
``selective_multimodal`` parte dall'evidenza di ``hybrid_reranked`` e va alla visione solo
se scattano i suoi trigger; nella cascata, dopo il fallimento dei livelli testuali, la
visione parte sempre dall'evidenza di ``agentic_iterative``. Per questo percorso:
- visione usata e tenuta nella run statica -> qualita' della riga ``selective_multimodal``
  (``visual_estimate = measured``);
- immagini scartate dal VLM -> il motore risponde col solo testo dell'ultimo livello,
  quindi qualita' e generazione di ``agentic_iterative`` (``text_fallback``);
- visione mai chiamata nella run statica -> qualita' di ``agentic_iterative`` e costo
  visuale stimato con la media delle chiamate osservate (``not_observed``).

Controllo della risposta (``answer_check``, come ``CASCADE_ANSWER_CHECK`` del motore:
``off``, ``refusal``, ``grounding``): la cascata si ferma al livello L solo se il gate dice
"basta" E la risposta generata con l'evidenza di L passa il controllo (niente rifiuto; con
``grounding`` anche niente numeri assenti dall'evidenza e citazioni valide); altrimenti sale. La risposta della
cascata al livello L coincide con quella della pipeline statica L (stessa evidenza, stesso
prompt, generazione deterministica); ogni rifiuto scartato aggiunge il costo di una
generazione.
"""

from __future__ import annotations

import json
import random
import statistics
from dataclasses import dataclass, field
from typing import Any, Callable

from common import (
    TEXT_LEVELS,
    VISUAL_LEVEL,
    Run,
    SufficiencyGate,
    answer_check,
    answer_needs_escalation,
    answer_score,
    corpus_origin,
    generation_cost,
    is_correct,
    judged_flag,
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
    precise: bool | None = None
    faithful: bool | None = None
    check: dict[str, Any] = field(default_factory=dict)


VISUAL_POLICIES = ("off", "intent", "intent_or_failure")
DEFAULT_VISUAL_POLICY = "intent_or_failure"  # default del motore (CASCADE_VISUAL)


@dataclass
class QuestionData:
    question_id: str
    category: str
    split: str
    answerable: bool
    visual_intent: bool
    levels: dict[str, LevelData] = field(default_factory=dict)
    visual_policy: str = DEFAULT_VISUAL_POLICY
    visual_cost_estimate: dict[str, float] = field(default_factory=dict)
    origin: str = ""
    answer_check: str = "off"
    max_answer_escalations: int = 0  # come CASCADE_REFUSAL_MAX_STEPS: 0 = illimitato

    def sequence(self) -> list[str]:
        """Ordine dei livelli effettivamente percorribili per questa domanda."""
        if self.visual_intent:
            seq = ["hybrid_rrf", "hybrid_reranked", VISUAL_LEVEL]
        elif self.visual_policy == "intent_or_failure":
            seq = list(TEXT_LEVELS) + [VISUAL_LEVEL]
        else:
            seq = list(TEXT_LEVELS)
        return [level for level in seq if level in self.levels]


def visual_cost_estimate(run: Run) -> dict[str, float]:
    """Costo medio di una chiamata visuale osservata nella run (per i casi non osservati)."""
    observed = [
        row
        for row in run.rows
        if row.get("pipeline_requested") == VISUAL_LEVEL and not row.get("error") and to_float(row.get("vision_images_sent")) > 0
    ]
    if not observed:
        return {"latency": 0.0, "cloud_images": 0.0, "cloud_cost_usd": 0.0, "n": 0}
    return {
        "latency": statistics.fmean(to_float(r.get("visual_latency_sec")) for r in observed),
        "cloud_images": statistics.fmean(to_float(r.get("vision_images_sent")) for r in observed),
        "cloud_cost_usd": statistics.fmean(to_float(r.get("vision_cost_usd")) for r in observed),
        "n": len(observed),
    }


def build_questions(
    run: Run,
    dataset: dict,
    judgments: dict,
    question_ids: set[str],
    visual_policy: str = DEFAULT_VISUAL_POLICY,
    answer_check_mode: str = "off",
    max_answer_escalations: int = 0,
) -> list[QuestionData]:
    if visual_policy not in VISUAL_POLICIES:
        raise ValueError(f"visual_policy non valida: {visual_policy!r} (ammesse: {', '.join(VISUAL_POLICIES)})")
    estimate = visual_cost_estimate(run)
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
            # Come nel motore: con CASCADE_VISUAL=off la parola visiva non cambia il percorso.
            visual_intent=bool(query_features(text)["visual_marker"]) and visual_policy != "off",
            visual_policy=visual_policy,
            visual_cost_estimate=estimate,
            origin=corpus_origin(item),
            answer_check=answer_check_mode,
            max_answer_escalations=max_answer_escalations,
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
                precise=judged_flag(judgments, qid, level, "precise"),
                faithful=judged_flag(judgments, qid, level, "faithful"),
                check=answer_check(row.get("answer", ""), run.trace(row).get("citations", []), text),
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


def visual_after_failure(question: QuestionData) -> tuple[LevelData, str]:
    """Livello da cui prendere qualita' e generazione quando la cascata arriva alla
    visione dopo il fallimento dei livelli testuali (vedi docstring del modulo)."""
    visual = question.levels[VISUAL_LEVEL]
    text_level = next((lvl for lvl in reversed(TEXT_LEVELS) if lvl in question.levels), None)
    try:
        route = json.loads(visual.row.get("route") or "{}")
    except ValueError:
        route = {}
    if visual.row.get("pipeline_executed") == VISUAL_LEVEL:
        return visual, "measured"
    estimate = "text_fallback" if route.get("visual_discarded") else "not_observed"
    if text_level is None:
        return visual, estimate
    return question.levels[text_level], estimate


def outcome(
    run: Run,
    question: QuestionData,
    stop_level: str,
    executed: list[str],
    refused_levels: list[str] | None = None,
) -> dict[str, Any]:
    latency = 0.0
    retrieval_tokens = 0.0
    llm_calls = 0.0
    cloud_images = 0.0
    cloud_cost = 0.0
    final = question.levels[stop_level]
    visual_estimate = ""
    if stop_level == VISUAL_LEVEL and not question.visual_intent:
        final, visual_estimate = visual_after_failure(question)
    elif stop_level == VISUAL_LEVEL:
        visual_estimate = "measured" if final.row.get("pipeline_executed") == VISUAL_LEVEL else "text_fallback"
    for index, level in enumerate(executed):
        inc = level_increment(run, question.levels[level].row, level, executed[:index])
        if level == VISUAL_LEVEL and visual_estimate == "not_observed":
            # La run statica non ha chiamato la visione: costo medio delle chiamate osservate.
            inc = {**inc, **{k: question.visual_cost_estimate.get(k, 0.0) for k in ("latency", "cloud_images", "cloud_cost_usd")}}
        latency += inc["latency"]
        retrieval_tokens += inc["retrieval_input_tokens"] + inc["retrieval_output_tokens"]
        llm_calls += inc["llm_calls"]
        cloud_images += inc["cloud_images"]
        cloud_cost += inc.get("cloud_cost_usd", 0.0)
    gen = generation_cost(final.row)
    for level in refused_levels or []:  # risposte generate e scartate dal controllo
        extra = generation_cost(question.levels[level].row)
        gen = {key: gen[key] + extra[key] for key in gen}
    return {
        "question_id": question.question_id,
        "category": question.category,
        "origin": question.origin,
        "split": question.split,
        "answerable": question.answerable,
        "visual_intent": question.visual_intent,
        "stop_level": stop_level,
        "levels_executed": ">".join(executed),
        "escalations": len(executed) - 1,
        "answer_escalations": len(refused_levels or []),
        "correct": final.correct,
        "score": final.score,
        "precise": final.precise,
        "faithful": final.faithful,
        "chunk_recall": final.chunk_recall,
        "latency": latency + gen["latency"],
        "tokens": retrieval_tokens + gen["tokens"],
        "llm_calls": llm_calls + gen["llm_calls"],
        "cloud_images": cloud_images,
        "cloud_cost_usd": cloud_cost,
        "visual_estimate": visual_estimate,
    }


def run_cascade(run: Run, question: QuestionData, decide: Decide) -> dict[str, Any]:
    sequence = question.sequence()
    executed: list[str] = []
    refused: list[str] = []
    for level in sequence:
        executed.append(level)
        if level == sequence[-1]:
            break
        if question.visual_intent:
            continue  # con intento visivo si arriva comunque al livello visuale
        if decide(level, question.levels[level].features):
            room = not question.max_answer_escalations or len(refused) < question.max_answer_escalations
            if room and answer_needs_escalation(question.levels[level].check, question.answer_check):
                refused.append(level)  # il gate si ferma, ma la risposta non passa il controllo: si sale
                continue
            break
    return outcome(run, question, executed[-1], executed, refused)


def run_static(run: Run, question: QuestionData, pipeline: str) -> dict[str, Any] | None:
    data = question.levels.get(pipeline)
    if data is None:
        return None
    cost = static_cost(run, data.row, pipeline)
    return {
        "question_id": question.question_id,
        "category": question.category,
        "origin": question.origin,
        "split": question.split,
        "answerable": question.answerable,
        "visual_intent": question.visual_intent,
        "stop_level": pipeline,
        "levels_executed": pipeline,
        "escalations": 0,
        "correct": data.correct,
        "score": data.score,
        "precise": data.precise,
        "faithful": data.faithful,
        "chunk_recall": data.chunk_recall,
        "latency": cost["latency"],
        "tokens": cost["tokens"],
        "llm_calls": cost["llm_calls"],
        "cloud_images": cost["cloud_images"],
        "cloud_cost_usd": cost.get("cloud_cost_usd", 0.0),
        "visual_estimate": "",
    }


def run_oracle(run: Run, question: QuestionData) -> dict[str, Any]:
    """Livello piu' economico (in ordine di cascata) che risponde correttamente."""
    sequence = question.sequence()
    for index, level in enumerate(sequence):
        result = outcome(run, question, level, sequence[: index + 1])
        if result["correct"]:
            return result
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
