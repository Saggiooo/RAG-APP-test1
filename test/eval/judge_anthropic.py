"""Giudice Anthropic (Claude Opus 5.5) per ``judge_answers.py``.

Usa l'SDK ufficiale ``anthropic``. Le credenziali arrivano dall'ambiente
(ANTHROPIC_API_KEY oppure un profilo ``ant auth login``): la chiave non viene mai
letta da file, stampata o salvata.

Scelte:
- output strutturato (``output_config.format`` con JSON schema): il verdetto e' sempre
  uno dei 5 valori ammessi, niente parsing fragile;
- effort ``medium`` esplicito (e' il default di Opus 5.5; il thinking adattivo e'
  sempre attivo su questo modello e non si puo' disattivare);
- fallback lato server in caso di rifiuto per policy (``fallbacks: "default"``): il
  modello che ha effettivamente risposto viene registrato per ogni giudizio, cosi' un
  eventuale cambio di giudice e' tracciabile nella tesi.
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
        "motivazione": {"type": "string"},
    },
    "required": ["verdetto", "motivazione"],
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
    if response.stop_reason == "refusal":
        category = getattr(response.stop_details, "category", None) if response.stop_details else None
        raise ValueError(f"il giudice ha rifiutato la richiesta (categoria: {category})")
    if response.stop_reason == "max_tokens":
        raise ValueError("risposta del giudice troncata (max_tokens)")
    text = next(block.text for block in response.content if block.type == "text")
    data = json.loads(text)
    fallback_ran = any(
        getattr(entry, "type", "") == "fallback_message" for entry in (response.usage.iterations or [])
    )
    return {
        "verdict": data["verdetto"],
        "rationale": str(data.get("motivazione", ""))[:500],
        "resolved_model": response.model,
        "fallback_used": fallback_ran,
        "input_tokens": int(response.usage.input_tokens or 0),
        "output_tokens": int(response.usage.output_tokens or 0),
        "request_id": getattr(response, "_request_id", "") or "",
    }
