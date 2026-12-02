"""Production cost of one LLM call, in USD, from the committed rate card.

LEAF MODULE (imports only stdlib) -- used by the web layer to meter per-user
spend (S176 credits). The logic mirrors scripts/terra_cost_validation.py's
compute_cost (the validated reference), but that lives under scripts/ (excluded
from the deployed image by .dockerignore), so the runtime needs its own copy.

Rates come from diagnostics/model_rates.json (USD per 1M tokens, per context
tier). NEVER invent a rate (S172 lock): an unknown model raises, and the caller
decides how to fail (the credits layer fails OPEN -- an un-priced answer is
free rather than wrongly charged).
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

# diagnostics/model_rates.json lives at the repo root; in the container data/
# and diagnostics/ are not both present, so allow an override and fall back to
# the packaged copy path. The file is tiny; load once.
_RATES_ENV = "ASTRO_MODEL_RATES_PATH"
_DEFAULT_RATES = Path(__file__).resolve().parents[2] / "diagnostics" / "model_rates.json"


class RateError(KeyError):
    """No rate row for a model/tier -- caller must fail open, never guess."""


@lru_cache(maxsize=1)
def _load_rates(path_str: str) -> dict:
    with open(path_str, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _rates() -> dict:
    path = os.environ.get(_RATES_ENV) or str(_DEFAULT_RATES)
    return _load_rates(path)


def _tier_for(prompt_tokens: int, rates: dict) -> str:
    """short vs long: the WHOLE request bills at the long-context rate once its
    input tokens exceed the vendor threshold (model_rates _meta)."""
    threshold = rates["_meta"]["context_tier"]["threshold_input_tokens"]
    return "long" if (prompt_tokens or 0) > threshold else "short"


def compute_cost_usd(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    cached_tokens: int = 0,
    service_tier: str = "standard",
) -> float:
    """USD for one call. `completion_tokens` already includes reasoning tokens
    (OpenAI bills them at the output rate). cache-write is not exposed by the
    usage object, so it is not priced. Raises RateError on an unknown
    model/tier so the caller can fail open rather than mis-charge."""
    rates = _rates()
    try:
        block = rates["models"][model]
    except KeyError as exc:
        raise RateError(f"no rate row for model {model!r}") from exc
    tier = _tier_for(prompt_tokens, rates)
    row = block.get(tier) or block.get("flat")
    if row is None:
        raise RateError(f"model {model!r} has no {tier!r} (or flat) rate block")
    mult = rates["_meta"]["service_tier_multipliers"].get(service_tier)
    if mult is None:
        raise RateError(f"unknown service_tier {service_tier!r}")

    cached = cached_tokens or 0
    non_cached_in = max((prompt_tokens or 0) - cached, 0)
    usd = (
        non_cached_in / 1e6 * row["input"]
        + cached / 1e6 * row["cached"]
        + (completion_tokens or 0) / 1e6 * row["output"]
    ) * mult
    return round(usd, 6)


def cost_from_usage(usage: dict | None, model: str | None,
                    service_tier: str = "standard") -> float | None:
    """Convenience bridge from the pipeline's usage dict
    ({prompt_tokens, completion_tokens, cached_tokens, ...}) + model to USD.
    Returns None when it cannot be priced (missing model/usage or unknown rate)
    so the credits layer can fail open."""
    if not model or not usage:
        return None
    try:
        return compute_cost_usd(
            model,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            cached_tokens=int(usage.get("cached_tokens") or 0),
            service_tier=service_tier,
        )
    except (RateError, TypeError, ValueError):
        return None
