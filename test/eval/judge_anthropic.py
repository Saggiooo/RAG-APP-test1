"""Giudice Anthropic (Claude Opus 5.5) per ``judge_answers.py``.

Usa l'SDK ufficiale ``anthropic``. Le credenziali arrivano dall'ambiente
(ANTHROPIC_API_KEY oppure un profilo ``ant auth login``): la chiave non viene mai
letta da file, stampata o salvata.

Scelte:
- output strutturato (``output_config.format`` con JSON schema): verdetto, errori
  aggiuntivi e fedelta' sono sempre tra i valori ammessi, niente parsing fragile;
- effort ``medium`` esplicito (e' il default di Opus 5.5; il thinking adattivo e'
  sempre attivo su questo modello e non si puo' disattivare);
- fallback lato server in caso di rifiuto per policy (``fallbacks: "default"``): il
  modello che ha effettivamente risposto viene registrato per ogni giudizio, cosi' un
  eventuale cambio di giudice e' tracciabile nella tesi.

Modalita' batch (Message Batches API, -50 % sul costo dei token, risultati entro 24 h):
stesse richieste, stesso schema e stesso effort, ma senza ``fallbacks`` (il parametro e'
rifiutato dal batch): una richiesta rifiutata o in errore resta senza giudizio e viene
reinviata al batch successivo.
"""

from __future__ import annotations

import json

import anthropic

VERDICT_SCHEMA = {
    "type": "object",
    "properties": {
        "verdetto": {
            "type": "string",
            "enum": ["corretta", "parziale", "errata", "rifiuto_corretto", "rifiuto_errato"],
        },
        "errori_aggiuntivi": {"type": "boolean"},
        "fedelta": {
            "type": "string",
            "enum": ["supportata", "parzialmente_supportata", "non_supportata", "non_applicabile"],
        },
        "motivazione": {"type": "string"},
    },
    "required": ["verdetto", "errori_aggiuntivi", "fedelta", "motivazione"],
    "additionalProperties": False,
}

_CLIENT: anthropic.Anthropic | None = None


def _client() -> anthropic.Anthropic:
    global _CLIENT
    if _CLIENT is None:
        try:
            _CLIENT = anthropic.Anthropic(max_retries=4)
        except anthropic.AnthropicError as exc:
            raise SystemExit(f"Credenziali Anthropic assenti: esporta ANTHROPIC_API_KEY nel terminale ({exc})") from exc
    return _CLIENT


def _create(model: str, prompt: str, effort: str):
    return _client().beta.messages.create(
        model=model,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={
            "effort": effort,
            "format": {"type": "json_schema", "schema": VERDICT_SCHEMA},
        },
        messages=[{"role": "user", "content": prompt}],
    )


def batch_params(model: str, prompt: str, effort: str) -> dict:
    """Parametri di una richiesta del batch (Messages API GA, niente beta ne' fallbacks)."""
    return {
        "model": model,
        "max_tokens": 16000,
        "output_config": {
            "effort": effort,
            "format": {"type": "json_schema", "schema": VERDICT_SCHEMA},
        },
        "messages": [{"role": "user", "content": prompt}],
    }


def parse_message(message) -> dict:
    """Giudizio da un messaggio completato (chiamata diretta o risultato del batch)."""
    if message.stop_reason == "refusal":
        category = getattr(getattr(message, "stop_details", None), "category", None)
        raise ValueError(f"il giudice ha rifiutato la richiesta (categoria: {category})")
    if message.stop_reason == "max_tokens":
        raise ValueError("risposta del giudice troncata (max_tokens)")
    text = next(block.text for block in message.content if block.type == "text")
    data = json.loads(text)
    return {
        "verdict": data["verdetto"],
        "extra_errors": bool(data["errori_aggiuntivi"]),
        "faithfulness": data["fedelta"],
        "rationale": str(data.get("motivazione", ""))[:800],
        "resolved_model": message.model,
        "input_tokens": int(message.usage.input_tokens or 0),
        "output_tokens": int(message.usage.output_tokens or 0),
    }


def submit_batch(requests: list[dict]) -> str:
    """Invia le richieste ``{"custom_id", "params"}``; restituisce l'id del batch."""
    try:
        batch = _client().messages.batches.create(requests=requests)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as exc:
        raise SystemExit(f"Credenziali Anthropic non valide o senza permessi: {exc.message}") from exc
    return batch.id


def batch_status(batch_id: str) -> dict:
    batch = _client().messages.batches.retrieve(batch_id)
    counts = batch.request_counts
    return {
        "status": batch.processing_status,
        "processing": counts.processing,
        "succeeded": counts.succeeded,
        "errored": counts.errored,
        "canceled": counts.canceled,
        "expired": counts.expired,
    }


def batch_results(batch_id: str):
    """Per ogni risultato: (custom_id, giudizio o None, errore)."""
    for item in _client().messages.batches.results(batch_id):
        kind = item.result.type
        if kind == "succeeded":
            try:
                yield item.custom_id, parse_message(item.result.message), ""
            except (ValueError, KeyError, StopIteration, json.JSONDecodeError) as exc:
                yield item.custom_id, None, str(exc)[:300]
        elif kind == "errored":
            error = getattr(item.result, "error", None)
            detail = getattr(getattr(error, "error", None), "type", None) or getattr(error, "type", "errored")
            yield item.custom_id, None, f"errore del batch: {detail}"
        else:  # canceled, expired
            yield item.custom_id, None, f"richiesta {kind}"


def ask_anthropic(model: str, prompt: str, effort: str = "medium") -> dict:
    """Restituisce verdetto, motivazione, modello effettivo e token consumati."""
    try:
        response = _create(model, prompt, effort)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as exc:
        raise SystemExit(f"Credenziali Anthropic non valide o senza permessi: {exc.message}") from exc
    except anthropic.NotFoundError as exc:
        raise SystemExit(f"Modello giudice non trovato ({model}): {exc.message}") from exc
    except TypeError as exc:
        # L'SDK segnala cosi' l'assenza di qualsiasi credenziale (chiave, token o profilo).
        if "authentication" in str(exc).casefold():
            raise SystemExit("Credenziali Anthropic assenti: esporta ANTHROPIC_API_KEY nel terminale.") from exc
        raise
    outcome = parse_message(response)
    outcome["fallback_used"] = any(
        getattr(entry, "type", "") == "fallback_message" for entry in (response.usage.iterations or [])
    )
    outcome["request_id"] = getattr(response, "_request_id", "") or ""
    return outcome
