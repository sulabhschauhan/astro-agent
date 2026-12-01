"""Orchestration for the HTTP layer: the Streamlit app flow minus Streamlit.

Mirrors frontend/app.py (chart -> chart_id -> fact_store -> answer_question).
Pipeline functions are imported at module top so tests can monkeypatch them.
Telemetry is fail-open: it never breaks a response.
"""
from __future__ import annotations

import logging
import uuid

from agent.astro import fact_store, trace_log
from agent.astro.answer_view import render_user_answer
from agent.astro.pipeline import answer_question
from agent.astro.static_facts import build_static_facts
from agent.chart_calculator import (calculate_chart, format_kundali_context,
                                    geocode_place_candidates)

log = logging.getLogger(__name__)


def _chart_and_id(birth):
    chart = calculate_chart(birth.name, birth.dob, birth.tob, birth.place)
    meta = chart.get("meta") or {}
    chart_id = fact_store.chart_identity_key(
        meta.get("jd_ut"), meta.get("asc_lon_sidereal"),
        exact=birth.birth_time_confident)
    return chart, chart_id


def compute_chart(birth):
    """Return (chart, chart_id, kundali_str)."""
    chart, chart_id = _chart_and_id(birth)
    return chart, chart_id, format_kundali_context(chart)


def answer(birth, question: str, history=None) -> dict:
    """Run the full answer pipeline; returns an AskResponse-shaped dict."""
    run_id = uuid.uuid4().hex[:16]  # minted BEFORE the try so crashes log too
    chart_id = None
    chart_facts = None
    result: dict = {}
    try:
        chart, chart_id = _chart_and_id(birth)
        bd = chart.get("birth_details") or {}
        chart_facts = fact_store.load_or_build(
            chart_id, lambda: build_static_facts(chart),
            identity={k: bd.get(k) for k in ("name", "place", "dob", "tob")})
        # TODO(S174 later phase): optional life_context via life_context_store.
        result = answer_question(
            question, chart_facts, chart=chart, history=history or [],
            expert=True, birth_time_confident=birth.birth_time_confident,
            display_tz=None)
    finally:
        try:
            trace_log.log_trace(
                run_id, question, result, chart_facts,
                chart_id=chart_id or None, user_id=None,
                versions={"schema_version": fact_store.SCHEMA_VERSION})
        except Exception:  # noqa: BLE001 - telemetry is fail-open
            log.warning("log_trace failed", exc_info=True)
    return {
        "answer": render_user_answer(result),
        "run_id": run_id,
        "chart_id": chart_id or None,
        "refused": bool(result.get("refused")),
        "declined": [list(d) if isinstance(d, (tuple, list)) else d
                     for d in (result.get("declined") or [])],
    }


def place_candidates(q: str, limit: int = 5) -> list[dict]:
    """Standardized location suggestions for a typed place (fail-open -> [])."""
    q = (q or "").strip()
    if len(q) < 3:
        return []
    try:
        return geocode_place_candidates(q, max_results=limit)
    except Exception:  # noqa: BLE001 - geocoding is best-effort, never 500 on it
        log.warning("place_candidates failed", exc_info=True)
        return []


def feedback(run_id: str, rating: str, reason=None) -> None:
    try:
        trace_log.log_feedback(run_id, rating, reason=reason, user_id=None)
    except Exception:  # noqa: BLE001 - fail-open
        log.warning("log_feedback failed", exc_info=True)
