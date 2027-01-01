"""Orchestration for the HTTP layer: the Streamlit app flow minus Streamlit.

Mirrors frontend/app.py (chart -> chart_id -> fact_store -> answer_question).
Pipeline functions are imported at module top so tests can monkeypatch them.
Telemetry is fail-open: it never breaks a response.
"""
from __future__ import annotations

import logging
import os
import time
import uuid
from datetime import date

from agent.astro import (accounts, cost, fact_store, friendship_reading,
                         marriage_reading, trace_log)
from agent.astro.answer_view import render_user_answer
from agent.astro.marriage_facts import (build_marriage_compatibility,
                                        render_marriage_compatibility)
from agent.astro.friend_compatibility import (build_friend_compatibility,
                                              render_friend_compatibility)
from agent.astro.nature_teaser import (NATURE_MODEL, build_nature_teaser,
                                       inject_name, llm_reading, split_hook)
from agent.astro.pipeline import answer_question
from agent.astro.today_facts import build_today_view
from agent.astro.year_ahead_facts import build_year_ahead_view
from agent.astro import year_ahead_reading
from agent.astro.static_facts import build_static_facts
from agent.chart_calculator import (calculate_chart, format_kundali_context,
                                    geocode_place_candidates)
from web import features

log = logging.getLogger(__name__)


def _chart_and_id(birth):
    chart = calculate_chart(birth.name, birth.dob, birth.tob, birth.place)
    meta = chart.get("meta") or {}
    chart_id = fact_store.chart_identity_key(
        meta.get("jd_ut"), meta.get("asc_lon_sidereal"),
        exact=birth.birth_time_confident)
    return chart, chart_id


def compute_chart(birth, user_id=None):
    """Return (chart, chart_id, kundali_str). For a logged-in user the birth is
    saved as their profile (pre-fill convenience, S176) -- the Ask tab is framed
    as the user's OWN chart. Profile save is fail-open: never break a chart on it."""
    chart, chart_id = _chart_and_id(birth)
    if user_id:
        try:
            accounts.save_profile(
                user_id, birth.name, birth.dob, birth.tob, birth.place,
                birth.birth_time_confident, getattr(birth, "gender", None))
        except Exception:  # noqa: BLE001 - profile save is best-effort
            log.warning("save_profile failed", exc_info=True)
    return chart, chart_id, format_kundali_context(chart)


def _birth_dict(birth) -> dict:
    """The birth inputs as a plain dict for T2 content capture (PII; gitignored
    volume). Mirrors the fields calculate_chart / save_profile take."""
    return {"name": getattr(birth, "name", None),
            "dob": getattr(birth, "dob", None),
            "tob": getattr(birth, "tob", None),
            "place": getattr(birth, "place", None),
            "gender": getattr(birth, "gender", None),
            "birth_time_confident": getattr(birth, "birth_time_confident", None)}


def _nature_answer_text(view: dict) -> str:
    """Flatten the served nature-reveal view into the text the user actually saw
    (headline + one-line summary + each titled section), for T2 answer_text."""
    parts: list[str] = []
    if view.get("headline"):
        parts.append(str(view["headline"]))
    if view.get("summary"):
        parts.append(str(view["summary"]))
    for s in (view.get("sections") or []):
        title, body = s.get("title") or "", s.get("body") or ""
        parts.append(f"## {title}\n{body}".strip())
    return "\n\n".join(p for p in parts if p)


def _nature_reading(chart, chart_id, gender=None):
    """Name-free LLM reading sections for this chart, cached per chart_id.
    Returns None (caller keeps the deterministic template) when the kill-switch
    ASTRO_NATURE_LLM=0 is set or ANY failure occurs -- never raises."""
    import os
    if os.environ.get("ASTRO_NATURE_LLM", "1") == "0":
        return None
    try:
        cached = fact_store.load_nature_reading(chart_id, gender=gender)
        if cached:
            return cached
        sections = llm_reading(chart, gender=gender)
        fact_store.store_nature_reading(chart_id, sections, gender=gender)
        return sections
    except Exception:  # noqa: BLE001 - LLM trouble must never break the teaser
        log.warning("nature LLM reading failed; using deterministic", exc_info=True)
        return None


def nature_teaser(birth, user_id=None) -> dict:
    """Free, PRE-LOGIN 'nature & behaviour' reveal (S178). Deterministic, no LLM
    -> free to serve and abuse-safe. Returns a TeaserResponse-shaped dict.

    If a user IS logged in, their birth is saved as their profile (same
    convenience as compute_chart, fail-open). Raises on a structurally unusable
    chart so the HTTP layer can 400 it. Telemetry is fail-open."""
    run_id = uuid.uuid4().hex[:16]
    chart, chart_id = _chart_and_id(birth)
    view = build_nature_teaser(chart)  # deterministic: fallback + signature/dasha/disclaimer
    reading = _nature_reading(chart, chart_id, getattr(birth, "gender", None))
    if reading:
        # LLM reading replaces the template sections; the LLM 'In a line' hook
        # replaces the deterministic template summary (which stays only as the
        # fail-open fallback when no LLM reading / no hook). Name injected at render.
        hook, body = split_hook(reading)
        view["sections"] = inject_name(body, birth.name)
        if hook:
            view["summary"] = hook
    view["chart_id"] = chart_id or None
    view["kundali"] = format_kundali_context(chart)
    if user_id:
        try:
            accounts.save_profile(
                user_id, birth.name, birth.dob, birth.tob, birth.place,
                birth.birth_time_confident, getattr(birth, "gender", None))
        except Exception:  # noqa: BLE001 - profile save is best-effort
            log.warning("teaser save_profile failed", exc_info=True)
    try:
        trace_log.log_trace(
            run_id, "[nature_teaser]",
            {"nature_teaser": {"headline": view.get("headline")}},
            None, chart_id=chart_id or None, user_id=user_id,
            versions={"schema_version": fact_store.SCHEMA_VERSION})
    except Exception:  # noqa: BLE001 - telemetry is fail-open
        log.warning("teaser log_trace failed", exc_info=True)
    # T2 full-content capture for the nature reveal (requested after S195): unlike
    # today/marriage/friendship, every reveal run keeps its INPUT (birth) + served
    # reading text + which model produced it, joined to the T1 event by run_id. The
    # reveal is the pre-login free hook, so this is the one place a NOT-logged-in
    # visitor's birth input is persisted -- deliberate, scoped to the gitignored
    # accounts/telemetry volume, under the same ASTRO_QA_CONTENT_CAPTURE kill-switch
    # that log_qa_content already honours. Fail-open: never breaks the reveal.
    try:
        trace_log.log_qa_content(
            run_id, question="[nature_teaser]",
            answer_text=_nature_answer_text(view),
            result={"model": NATURE_MODEL if reading else "deterministic_template"},
            birth=_birth_dict(birth), chart_id=chart_id or None, user_id=user_id)
    except Exception:  # noqa: BLE001 - capture is fail-open
        log.warning("teaser log_qa_content failed", exc_info=True)
    return view


def today(birth, as_of: str | None = None, user_id=None) -> dict:
    """Deterministic daily 'weather for your chart' (S178). No LLM. `as_of` is
    the client's LOCAL date (so the civil day is theirs); default server today.
    Saves the profile if the caller is logged in. Raises if the chart can't
    support a Today view so the HTTP layer can 400 it. Telemetry fail-open."""
    run_id = uuid.uuid4().hex[:16]
    chart, chart_id = _chart_and_id(birth)
    d = None
    if as_of:
        try:
            d = date.fromisoformat(as_of)
        except ValueError:
            d = None
    view = build_today_view(chart, as_of=d)
    if not view:
        raise ValueError("today view unavailable for this chart")
    view["chart_id"] = chart_id or None
    if user_id:
        try:
            accounts.save_profile(
                user_id, birth.name, birth.dob, birth.tob, birth.place,
                birth.birth_time_confident, getattr(birth, "gender", None))
        except Exception:  # noqa: BLE001 - best-effort
            log.warning("today save_profile failed", exc_info=True)
    try:
        trace_log.log_trace(
            run_id, "[today]",
            {"today": {"quality": (view.get("card") or {}).get("headline")}},
            None, chart_id=chart_id or None, user_id=user_id,
            versions={"schema_version": fact_store.SCHEMA_VERSION})
    except Exception:  # noqa: BLE001 - telemetry is fail-open
        log.warning("today log_trace failed", exc_info=True)
    return view


def year_ahead(birth, as_of: str | None = None, user_id=None) -> dict:
    """Varshaphal 'Year Ahead': the deterministic annual view + an optional
    plain-English LLM reading (gated by the single readings switch). LOGIN-gated
    but NOT credit-charged -- a free hook like today/marriage/friendship (S182);
    the deep, corpus-grounded version is what Ask already provides.

    `as_of` is the client's LOCAL date so the solar year picked is theirs.
    Saves the profile if logged in (fail-open). Raises if the annual chart can't
    be built so the HTTP layer can 400 it. Telemetry + reading are fail-open.
    """
    run_id = uuid.uuid4().hex[:16]
    view: dict = {}
    reading_meta: dict = {}
    chart_id = None
    try:
        chart, chart_id = _chart_and_id(birth)
        d = None
        if as_of:
            try:
                d = date.fromisoformat(as_of)
            except ValueError:
                d = None
        view = build_year_ahead_view(chart, as_of=d)
        if not view:
            raise ValueError("year-ahead view unavailable for this chart")
        view["chart_id"] = chart_id or None
        if user_id:
            try:
                accounts.save_profile(
                    user_id, birth.name, birth.dob, birth.tob, birth.place,
                    birth.birth_time_confident, getattr(birth, "gender", None))
            except Exception:  # noqa: BLE001 - best-effort
                log.warning("year_ahead save_profile failed", exc_info=True)
        # ADD a plain-English reading beside the deterministic view (which always
        # stands). ON for the pilot via the single readings switch
        # (features.llm_readings_enabled; adds real LLM cost). Translate-the-signals,
        # NO corpus. FAIL-OPEN: any failure leaves reading=None and the view intact.
        view["reading"] = None
        if features.llm_readings_enabled():
            t0 = time.perf_counter()
            try:
                reading = year_ahead_reading.llm_year_ahead_reading(view)
                view["reading"] = reading
                elapsed = round(time.perf_counter() - t0, 2)
                reading_meta = {"ok": True, "elapsed_s": elapsed,
                                "sections": len(reading["sections"]),
                                "model": reading.get("model")}
                log.info("year_ahead reading OK: run_id=%s elapsed=%.2fs sections=%d "
                         "model=%s", run_id, elapsed, len(reading["sections"]),
                         reading.get("model"))
            except Exception:  # noqa: BLE001 -- additive; never break the response
                elapsed = round(time.perf_counter() - t0, 2)
                reading_meta = {"ok": False, "elapsed_s": elapsed}
                log.warning("year_ahead reading failed after %.2fs; serving "
                            "deterministic view (run_id=%s)", elapsed, run_id,
                            exc_info=True)
    finally:
        try:
            trace_log.log_trace(
                run_id, "[year_ahead]",
                {"year_ahead": {"year": view.get("year"),
                                "theme": (view.get("theme") or {}).get("lord"),
                                "reading": reading_meta or None}},
                None, chart_id=chart_id or None, user_id=user_id,
                versions={"schema_version": fact_store.SCHEMA_VERSION})
        except Exception:  # noqa: BLE001 - telemetry is fail-open
            log.warning("year_ahead log_trace failed", exc_info=True)
    view.pop("_varshaphal", None)  # internal reading input; never sent to the client
    view["run_id"] = run_id
    return view


def answer(birth, question: str, history=None, user_id=None) -> dict:
    """Run the full answer pipeline; returns an AskResponse-shaped dict.

    When `user_id` is set (logged-in), the real cost of the answer is metered:
    the chart is claimed, the cost is computed from the pipeline's token usage,
    and the credit-equivalent is charged (S176). Credit accounting is fail-open
    like telemetry -- a metering failure never breaks an answer the user already
    received; the gate that PREVENTS over-spend runs before this, in the
    endpoint (has_credits)."""
    run_id = uuid.uuid4().hex[:16]  # minted BEFORE the try so crashes log too
    chart_id = None
    chart_facts = None
    result: dict = {}
    cost_usd = None
    balance = None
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
            display_tz=None, native_gender=getattr(birth, "gender", None))
        cost_usd = cost.cost_from_usage(result.get("usage"), result.get("model"))
    finally:
        try:
            trace_log.log_trace(
                run_id, question, result, chart_facts,
                chart_id=chart_id or None, user_id=user_id,
                versions={"schema_version": fact_store.SCHEMA_VERSION})
        except Exception:  # noqa: BLE001 - telemetry is fail-open
            log.warning("log_trace failed", exc_info=True)
        # Credit metering is also fail-open (never break a delivered answer).
        if user_id:
            try:
                u = result.get("usage") or {}
                balance = accounts.charge(
                    user_id, cost_usd or 0.0, run_id=run_id,
                    model=result.get("model"),
                    prompt_tokens=u.get("prompt_tokens"),
                    completion_tokens=u.get("completion_tokens"))
                accounts.claim_chart(user_id, chart_id or "", label=None)
            except Exception:  # noqa: BLE001 - metering is fail-open
                log.warning("credit charge failed", exc_info=True)
    answer_text = render_user_answer(result)
    # T2 full-content capture (S180): input + intermediate + output, joined to the
    # T1 row by run_id. Fail-open -- never breaks or delays the delivered answer.
    try:
        trace_log.log_qa_content(
            run_id, question=question, answer_text=answer_text, result=result,
            birth={"name": birth.name, "dob": birth.dob, "tob": birth.tob,
                   "place": birth.place,
                   "birth_time_confident": birth.birth_time_confident,
                   "gender": getattr(birth, "gender", None)},
            history=history, chart_id=chart_id or None, user_id=user_id,
            cost_usd=cost_usd)
    except Exception:  # noqa: BLE001 - capture is fail-open
        log.warning("log_qa_content failed", exc_info=True)
    return {
        "answer": answer_text,
        "run_id": run_id,
        "chart_id": chart_id or None,
        "refused": bool(result.get("refused")),
        "declined": [list(d) if isinstance(d, (tuple, list)) else d
                     for d in (result.get("declined") or [])],
        "cost_usd": cost_usd,
        "balance": balance,
    }


def _stamp_gender(view: dict, a, b) -> None:
    """Record each person's stated gender on the response's `people` (native
    metadata only; the deterministic koota/friendship maths never reads it)."""
    people = view.get("people")
    if isinstance(people, dict):
        for slot, p in (("a", a), ("b", b)):
            if isinstance(people.get(slot), dict):
                people[slot]["gender"] = getattr(p, "gender", None)


def friend_compatibility(you, friend, user_id=None) -> dict:
    """Build a two-chart friendship reading; returns a FriendCompatResponse dict.

    Both charts go through the same validated calculate_chart path (so the
    ascendant / Vedic-day-boundary handling is identical for both people).
    Telemetry is fail-open, mirroring answer(). Raises on a structurally
    unusable chart (bad date/place) so the HTTP layer can 400 it honestly.
    """
    run_id = uuid.uuid4().hex[:16]
    view: dict = {}
    reading_meta: dict = {}
    try:
        chart_you = calculate_chart(you.name, you.dob, you.tob, you.place)
        chart_friend = calculate_chart(
            friend.name, friend.dob, friend.tob, friend.place)
        facts = build_friend_compatibility(
            chart_you, chart_friend,
            a_time_confident=you.birth_time_confident,
            b_time_confident=friend.birth_time_confident)
        view = render_friend_compatibility(facts)
        _stamp_gender(view, you, friend)
        # S183 #3: ADD a warm, number-free plain-English reading beside the
        # deterministic signals (which always stand). ON for the pilot via the
        # single readings switch (features.llm_readings_enabled; adds real LLM
        # cost); NO corpus needed (translate-the-signals, S183).
        # FAIL-OPEN: any failure leaves reading=None and the view intact.
        view["reading"] = None
        if features.llm_readings_enabled():
            t0 = time.perf_counter()
            try:
                reading = friendship_reading.llm_friendship_reading(facts)
                view["reading"] = reading
                elapsed = round(time.perf_counter() - t0, 2)
                reading_meta = {"ok": True, "elapsed_s": elapsed,
                                "sections": len(reading["sections"]),
                                "model": reading.get("model")}
                log.info("friendship reading OK: run_id=%s elapsed=%.2fs sections=%d "
                         "model=%s", run_id, elapsed, len(reading["sections"]),
                         reading.get("model"))
            except Exception:  # noqa: BLE001 -- additive; never break the response
                elapsed = round(time.perf_counter() - t0, 2)
                reading_meta = {"ok": False, "elapsed_s": elapsed}
                log.warning("friendship reading failed after %.2fs; serving "
                            "deterministic view (run_id=%s)", elapsed, run_id,
                            exc_info=True)
    finally:
        try:
            trace_log.log_trace(
                run_id, "[friend_compatibility]",
                {"friend_compatibility": {
                    "genders": [getattr(you, "gender", None),
                                getattr(friend, "gender", None)],
                    "headline": view.get("headline"),
                    "one_line": view.get("one_line"),
                    "reading": reading_meta or None}},
                None, chart_id=None, user_id=user_id,
                versions={"schema_version": fact_store.SCHEMA_VERSION})
        except Exception:  # noqa: BLE001 - telemetry is fail-open
            log.warning("friend_compatibility log_trace failed", exc_info=True)
    view["run_id"] = run_id
    return view


def marriage_compatibility(you, partner, you_role="groom", user_id=None) -> dict:
    """Two-chart Marriage Compatibility (Guna Milan); deterministic, no LLM.

    Mirrors friend_compatibility(): same calculate_chart path for both people,
    fail-open telemetry, raises on an unusable chart so the HTTP layer 400s.
    """
    run_id = uuid.uuid4().hex[:16]
    view: dict = {}
    reading_meta: dict = {}
    try:
        chart_you = calculate_chart(you.name, you.dob, you.tob, you.place)
        chart_partner = calculate_chart(
            partner.name, partner.dob, partner.tob, partner.place)
        facts = build_marriage_compatibility(
            chart_you, chart_partner, a_role=you_role,
            a_time_confident=you.birth_time_confident,
            b_time_confident=partner.birth_time_confident)
        view = render_marriage_compatibility(facts)
        _stamp_gender(view, you, partner)
        # S182 #4: ADD the grounded per-koota LLM reading beside the deterministic
        # breakdown (which always stands). ON for the pilot via the single
        # readings switch (features.llm_readings_enabled; adds real LLM cost). MC
        # is a permanent active book (corpus_registry), so the koota doctrine is
        # always available. FAIL-OPEN: any failure leaves reading=None and the
        # deterministic view intact.
        view["reading"] = None
        if features.llm_readings_enabled():
            t0 = time.perf_counter()
            try:
                doctrine = marriage_reading.collect_koota_doctrine()
                reading = marriage_reading.llm_marriage_reading(facts, doctrine)
                view["reading"] = reading
                elapsed = round(time.perf_counter() - t0, 2)
                reading_meta = {"ok": True, "elapsed_s": elapsed,
                                "sections": len(reading["sections"]),
                                "doctrine_units": len(doctrine),
                                "model": reading.get("model")}
                log.info("marriage reading OK: run_id=%s elapsed=%.2fs sections=%d "
                         "doctrine_units=%d model=%s", run_id, elapsed,
                         len(reading["sections"]), len(doctrine), reading.get("model"))
            except Exception:  # noqa: BLE001 -- additive; never break the response
                elapsed = round(time.perf_counter() - t0, 2)
                reading_meta = {"ok": False, "elapsed_s": elapsed}
                log.warning("marriage reading failed after %.2fs; serving deterministic "
                            "view (run_id=%s)", elapsed, run_id, exc_info=True)
    finally:
        try:
            trace_log.log_trace(
                run_id, "[marriage_compatibility]",
                {"marriage_compatibility": {
                    "genders": [getattr(you, "gender", None),
                                getattr(partner, "gender", None)],
                    "headline": view.get("headline"),
                    "total_score": view.get("total_score"),
                    "reading": reading_meta or None}},
                None, chart_id=None, user_id=user_id,
                versions={"schema_version": fact_store.SCHEMA_VERSION})
        except Exception:  # noqa: BLE001 - telemetry is fail-open
            log.warning("marriage_compatibility log_trace failed", exc_info=True)
    view["run_id"] = run_id
    return view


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
