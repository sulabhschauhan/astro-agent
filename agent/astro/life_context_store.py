"""Per-chart life-context store (S172).

The MUTABLE status of a chart's subject -- marital status, current city -- that
changes over time and is NOT a computed chart fact. Keyed by the canonical
chart_id (fact_store.chart_identity_key), so a returning user with the same birth
details has their stated status remembered without re-entering it, and WITHOUT
any login (chart_id exists without accounts).

Distinct from fact_store: that holds the chart-FIXED computed facts (immutable);
this holds the mutable life-context. One file per chart_id. Local and gitignored
(data/life_context_cache/) -- never committed.

Save MERGES over the existing record, so adding one field (e.g. current_place)
never wipes another (e.g. marital_status).

Leaf module (stdlib only). Fail-open: a store fault never blocks an answer.
Python 3.11.
"""
from __future__ import annotations

import json
import logging
import os

logger = logging.getLogger(__name__)

__all__ = ["DEFAULT_DIR", "load", "save"]

# MUST be listed in .gitignore -- real personal status is never committed.
DEFAULT_DIR = os.path.join("data", "life_context_cache")


def _path(chart_id: str, cache_dir: str) -> str:
    return os.path.join(cache_dir, f"{chart_id}.json")


def load(chart_id: str, *, cache_dir: str = DEFAULT_DIR) -> dict:
    """Return the stored life-context dict for chart_id, or {} if none / on fault.

    Never raises -- a missing, unreadable or malformed file yields {}, so a store
    fault can never block an answer.
    """
    if not chart_id:
        return {}
    try:
        p = _path(chart_id, cache_dir)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                blob = json.load(f)
            ctx = blob.get("life_context") if isinstance(blob, dict) else None
            return ctx if isinstance(ctx, dict) else {}
    except Exception as exc:  # noqa: BLE001 -- a bad read must never block an answer
        logger.warning("life_context_store: load failed (%s)", exc)
    return {}


def save(chart_id: str, life_context: dict, *, cache_dir: str = DEFAULT_DIR) -> None:
    """Persist life_context for chart_id, MERGED over any existing record.

    Best-effort; never raises. Atomic (tmp + os.replace) so a crash mid-write
    cannot leave a half-written file. A falsy chart_id or empty context is a no-op.
    """
    if not chart_id or not isinstance(life_context, dict) or not life_context:
        return
    try:
        merged = load(chart_id, cache_dir=cache_dir)
        merged.update(life_context)
        os.makedirs(cache_dir, exist_ok=True)
        p = _path(chart_id, cache_dir)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"chart_id": chart_id, "life_context": merged},
                      f, ensure_ascii=False)
        os.replace(tmp, p)  # atomic publish
    except Exception as exc:  # noqa: BLE001 -- persistence is best-effort
        logger.warning("life_context_store: save failed (%s)", exc)
