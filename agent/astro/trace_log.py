"""Structured pipeline trace sink (S171 Phase 0).

ONE JSONL line per answered question -> diagnostics/trace/<YYYY-MM-DD>.jsonl.
The queryable counterpart to qa_capture.py's human-readable Markdown: same event,
same single call site (frontend/app.py), but a flat, PII-FREE structural record
that a Phase-1 rollup can aggregate across runs.

WHAT THIS IS / IS NOT
- IS: the per-stage routing/selection/cost/outcome telemetry already assembled on
  result["trace"], rendered as data -- not recomputed. Join key: run_id, also
  stamped into the qa_capture Markdown header for the same turn.
- IS NOT: a second copy of any stage logic. This module imports NOTHING from
  agent.astro (the qa_capture imports-nothing rule / KNOWN_PATTERNS P-030): a
  drifting second computation is exactly the defect we avoid. It only reads keys
  off the result dict the pipeline already returns.

PRIVACY (the reason this is separate from qa_capture): stores NO birth details,
NO chart_facts, NO fact-block text, NO verse/corpus text. Two caveats, stated
honestly rather than labelled "PII-free":
  - `chart_id` is a truncated sha256 of the birth identity -- a PSEUDONYMOUS
    grouping key, NOT anonymisation (the birth-detail space is enumerable, so a
    plain hash is reversible by brute force). Salt/HMAC it if unlinkability is
    ever required.
  - `question` is the user's OWN query text and may itself contain personal
    details ("...before my move to Dubai in March"). It is the one free-text
    field to hash or scrub first if this stream is ever retained long-term,
    shipped off the box, or opened to Phase-2 user-level logging.
qa_capture keeps the full, PII-bearing, gitignored Markdown.

FAIL-OPEN: every path swallows its own errors at WARNING. Telemetry must never
cost the user an answer (same posture as qa_capture).

Python 3.11.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

__all__ = ["TRACE_LOG_VERSION", "enabled", "log_trace", "log_error", "log_feedback",
           "log_palm_reading"]

TRACE_LOG_VERSION = "trace-log-1.0"

_REPO_ROOT = Path(__file__).resolve().parents[2]
_TRACE_DIR = _REPO_ROOT / "diagnostics" / "trace"

# Set ASTRO_TRACE_LOG=0 to turn it off. ON by default (same posture as qa_capture).
_DISABLED_VALUES = {"0", "false", "no", "off"}


def enabled() -> bool:
    return os.environ.get("ASTRO_TRACE_LOG", "1").strip().lower() not in _DISABLED_VALUES


def _chart_id(chart_facts: Optional[dict]) -> Optional[str]:
    """A stable, PII-free handle for one chart: a truncated sha256 of its birth
    identity. Source values are hashed, NEVER stored. Returns None if no stable
    identity is present."""
    if not isinstance(chart_facts, dict):
        return None
    ident: Any = None
    bd = chart_facts.get("birth_details")
    meta = chart_facts.get("meta")
    if isinstance(bd, dict) and bd:
        ident = bd
    elif isinstance(meta, dict) and meta.get("local_datetime"):
        ident = {"ldt": meta.get("local_datetime"), "asc": chart_facts.get("ascendant_sign")}
    elif chart_facts.get("ascendant_sign"):
        ident = {"asc": chart_facts.get("ascendant_sign")}
    if ident is None:
        return None
    try:
        blob = json.dumps(ident, sort_keys=True, default=str, ensure_ascii=False)
    except (TypeError, ValueError):
        return None
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def _plan_fields(obj: Any) -> Optional[dict]:
    if obj is None:
        return None
    return {
        "domains": list(getattr(obj, "domains", None) or []),
        "houses": list(getattr(obj, "houses", None) or []),
        "time_scope": getattr(obj, "time_scope", None),
        "whose_chart": getattr(obj, "whose_chart", None),
        "capabilities": list(getattr(obj, "capabilities", None) or []),
    }


def _outcome(result: dict, trace: dict) -> str:
    """Single terminal-disposition label for the turn (S172), earliest-stage-first.
    Ghost citations are a SEPARATE quality flag (ghost_citations), NOT an outcome
    -- an answer with a ghost is still an answer."""
    if trace.get("gate_refused_outright"):
        return "GATE_REFUSED"
    if trace.get("over_budget") and result.get("refused"):
        return "OVER_BUDGET"
    if trace.get("interpreter_refused"):
        return "INTERP_REFUSED"
    if result.get("refused"):
        return "REFUSED"
    if result.get("declined"):
        return "DECLINED"
    return "OK"


def _record(run_id: str, question: str, result: dict,
            chart_facts: Optional[dict], *,
            chart_id: Optional[str] = None, event: str = "qa_turn",
            user_id: Optional[str] = None,
            versions: Optional[dict] = None) -> dict:
    """The PII-free structural subset. Missing keys -> None/0; never raises."""
    result = result or {}
    trace = result.get("trace") or {}
    payload = trace.get("payload") or {}
    segments = payload.get("segments") or []
    kept = result.get("kept_claims") or []
    dropped = result.get("dropped_claims") or []
    verif = result.get("verifiability") if isinstance(result.get("verifiability"), dict) else {}
    usage = result.get("usage") or {}
    fanout = trace.get("fanout") or {}
    return {
        "trace_log_version": TRACE_LOG_VERSION,
        "event": event,
        "run_id": run_id,
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "chart_id": chart_id if chart_id is not None else _chart_id(chart_facts),
        "question": question,                       # user's own query; free text, may contain PII (see docstring)
        "pipeline_version": result.get("pipeline_version"),
        "schema_version": (versions or {}).get("schema_version"),
        "git_sha": (versions or {}).get("git_sha"),
        "outcome": _outcome(result, trace),
        "user_id": user_id,
        "plan_before_gate": trace.get("plan_before_gate"),
        "plan_after_gate": _plan_fields(result.get("plan")),
        "gate_refused_outright": trace.get("gate_refused_outright"),
        "declined": result.get("declined"),
        "dropped_domains": result.get("dropped_domains"),
        "refused": bool(result.get("refused")),
        "refused_at": trace.get("refused_at"),
        "unit_ids": trace.get("unit_ids"),
        "per_domain_units": trace.get("per_domain_units"),
        "segments_total": len(segments),
        "segments_kept": len([s for s in segments if s.get("kept")]),
        "whole_units": len(payload.get("units") or []),
        "domain_filter": payload.get("domain_filter"),
        "approx_tokens": result.get("tokens"),
        "estimated_real_tokens": trace.get("estimated_real_tokens"),
        "over_budget": trace.get("over_budget"),
        "corpus_fraction": trace.get("corpus_fraction"),
        "model": result.get("model"),
        "usage": {"prompt_tokens": usage.get("prompt_tokens"),
                  "completion_tokens": usage.get("completion_tokens"),
                  "cost_usd": usage.get("cost_usd") or usage.get("cost")},
        "interpreter_refused": trace.get("interpreter_refused"),
        "ghost_citations": result.get("ghost_citations"),
        "claims_kept": len(kept),
        "claims_dropped": len(dropped),
        "silent_on_count": len(result.get("silent_on") or []),
        "caught_miss_rate_pct": verif.get("caught_miss_rate_pct"),
        "fanout_triggered": bool(fanout.get("triggered")),
        "timings": trace.get("timings") or {},
    }


def _append(rec: dict) -> Optional[Path]:
    """Append one JSONL record to today's trace file. May raise -- callers wrap
    it so telemetry never breaks the turn (the shared write path for log_trace
    and log_error, S172)."""
    _TRACE_DIR.mkdir(parents=True, exist_ok=True)
    day = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    path = _TRACE_DIR / f"{day}.jsonl"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    return path


def log_trace(run_id: str, question: str, result: dict,
              chart_facts: Optional[dict] = None, *,
              chart_id: Optional[str] = None,
              user_id: Optional[str] = None,
              versions: Optional[dict] = None) -> Optional[Path]:
    """Append one structural JSONL line for this answer. Never raises.

    chart_id (S172): the CANONICAL chart identity -- the same value the caller
    uses as the fact-cache key (fact_store.chart_identity_key). When supplied it
    is written verbatim; trace_log does NOT re-derive identity (P-030: one
    identity, one owner). The in-module _chart_id(chart_facts) survives ONLY as a
    fallback for a caller that cannot supply it (e.g. an early crash before the
    key is computed)."""
    try:
        if not enabled():
            return None
        rec = _record(run_id, question, result, chart_facts, chart_id=chart_id,
                      user_id=user_id, versions=versions)
        return _append(rec)
    except Exception as e:  # noqa: BLE001 -- telemetry must never break an answer
        logger.warning("trace_log.log_trace failed: %s: %s", type(e).__name__, e)
        return None


def log_error(run_id: str, question: str, exc: BaseException, *,
              chart_id: Optional[str] = None,
              user_id: Optional[str] = None,
              versions: Optional[dict] = None) -> Optional[Path]:
    """Log a crashed/aborted turn as an ``event="error"`` row so even failures are
    joinable by run_id (S172 crash-invisibility fix). Minimal by design -- no
    result dict exists on this path. Never raises."""
    try:
        if not enabled():
            return None
        rec = {
            "trace_log_version": TRACE_LOG_VERSION,
            "event": "error",
            "outcome": "ERROR",
            "run_id": run_id,
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "chart_id": chart_id,
            "user_id": user_id,
            "schema_version": (versions or {}).get("schema_version"),
            "git_sha": (versions or {}).get("git_sha"),
            "question": question,  # user's own query; free text, may contain PII
            "error_type": type(exc).__name__,
            "error_msg": str(exc)[:500],
        }
        return _append(rec)
    except Exception as e:  # noqa: BLE001 -- telemetry must never break anything
        logger.warning("trace_log.log_error failed: %s: %s", type(e).__name__, e)
        return None


def log_feedback(run_id: str, rating: str, *, reason: Optional[str] = None,
                 chart_id: Optional[str] = None, user_id: Optional[str] = None,
                 versions: Optional[dict] = None) -> Optional[Path]:
    """Append an ``event="feedback"`` row for a rated answer, joined to its turn by
    run_id (S172). It arrives on a LATER rerun than the answer -- possibly a later
    UTC day / file -- so the rollup joins by run_id and takes the LATEST rating per
    run_id. That makes feedback idempotent at the rollup layer, so this hot path
    only ever appends (no read-modify-write, safe under concurrency). Never raises.

    rating: "up" | "down". reason: optional free text (may contain PII)."""
    try:
        if not enabled():
            return None
        rec = {
            "trace_log_version": TRACE_LOG_VERSION,
            "event": "feedback",
            "run_id": run_id,
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "chart_id": chart_id,
            "user_id": user_id,
            "schema_version": (versions or {}).get("schema_version"),
            "git_sha": (versions or {}).get("git_sha"),
            "rating": rating,
            "reason": reason,
        }
        return _append(rec)
    except Exception as e:  # noqa: BLE001 -- telemetry must never break anything
        logger.warning("trace_log.log_feedback failed: %s: %s", type(e).__name__, e)
        return None


def log_palm_reading(run_id: str, *, chart_id: Optional[str] = None,
                     flagged: Optional[list] = None,
                     validation_passed: Optional[bool] = None,
                     hands: Optional[dict] = None,
                     supported: Optional[int] = None,
                     unsupported: Optional[int] = None,
                     absent: Optional[int] = None,
                     sources: Optional[int] = None,
                     claims: Optional[int] = None,
                     user_id: Optional[str] = None,
                     versions: Optional[dict] = None) -> Optional[Path]:
    """Append an ``event="palm_reading"`` row for a palm-reading generation (S172),
    folding the dogfood capture into the one trace stream, joined by run_id to its
    full-content markdown block. PII-FREE: structural counts/flags only -- no palm
    descriptions, no reading text. Never raises."""
    try:
        if not enabled():
            return None
        rec = {
            "trace_log_version": TRACE_LOG_VERSION,
            "event": "palm_reading",
            "run_id": run_id,
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "chart_id": chart_id,
            "user_id": user_id,
            "schema_version": (versions or {}).get("schema_version"),
            "git_sha": (versions or {}).get("git_sha"),
            "flagged": list(flagged or []),
            "validation_passed": validation_passed,
            "hands": hands or {},
            "supported": supported,
            "unsupported": unsupported,
            "absent": absent,
            "sources": sources,
            "claims": claims,
        }
        return _append(rec)
    except Exception as e:  # noqa: BLE001 -- telemetry must never break anything
        logger.warning("trace_log.log_palm_reading failed: %s: %s", type(e).__name__, e)
        return None
