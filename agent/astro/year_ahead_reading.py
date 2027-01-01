"""Year Ahead INTERPRETER -- a warm, plain-English reading of the annual
(Varshaphal) chart's signals.

The LLM layer over the deterministic Year Ahead view. It TRANSLATES the signals
`year_ahead_facts.build_year_ahead_view` already computed -- the governing theme
(year-lord), the life area in focus (Muntha), the timing skeleton (the Mudda
dasha sub-periods), and whether the year's forming developments are clean or
hard-won (Ithasala vs Radda, Raman Varshaphal §63) -- into a plain, honest year
overview. The nature_teaser.llm_reading / friendship_reading pattern (translate
the signals), NOT a corpus-grounded pattern: the deterministic annual engines
are the content; the reading renders them.

HONESTY POSTURE (do not weaken -- S180/S185):
  - Plain everyday English, no Sanskrit, no jargon; culturally neutral.
  - Tendencies and timing to WORK WITH, never fixed outcomes or dire
    predictions. A hard-won (Radda) stretch is named plainly as "rewards that
    come after effort", never as doom.
  - No number, score or percentage anywhere.
  - Forward-looking: speak to the rest of the year from now.

FAIL-OPEN: raises if the model returns nothing parseable; the web caller catches
and the deterministic view still stands. Injectable LLM (no network in tests).

Python 3.11.
"""
from __future__ import annotations

import logging

from agent.astro.nature_teaser import parse_reading_sections, _default_llm

logger = logging.getLogger(__name__)

__all__ = ["YEAR_AHEAD_READING_MODEL", "YEAR_AHEAD_READING_TIMEOUT",
           "llm_year_ahead_reading"]

YEAR_AHEAD_READING_MODEL = "gpt-6-luna"
# A few warm paragraphs from a reasoning model: generously bounded + a SINGLE
# attempt (live path passes max_retries=0) so a hung call RAISES and the caller
# falls back to the deterministic view (same class as the marriage/friendship
# reading timeouts).
YEAR_AHEAD_READING_TIMEOUT = 90.0

YEAR_AHEAD_READING_SYSTEM = """You explain a person's YEAR AHEAD in plain, warm, everyday English to someone who knows nothing about astrology. You are given a few plain 'signals' about the year: its governing theme, the life area most in focus, a timeline of stretches within the year (each with dates and a plain theme), and a note on whether the year's developments come easily or are hard-won. There is NO score; you must NOT invent one or imply any number, percentage or rating.

Write in plain, everyday English only -- no astrology jargon, no Sanskrit, no planet or house names, no technical terms. These are tendencies and timing to WORK WITH for the year, never fixed outcomes, and never dire predictions. Speak about the year from now forward. When a stretch is marked hard-won, say plainly that its rewards come after effort or patience -- never frame it as doom. Be honest and grounded; do not promise, and do not frighten.

Format EXACTLY these sections, in this order:
- '### The year in short' (2-3 sentences: the overall feel of the year -- its governing theme and the life area most in focus).
- '### What's in focus' (3-5 sentences on the life area the year spotlights, and a constructive way to engage it).
- '### Timing through the year' (walk the stretches in order, by their dates, each in a sentence or two of plain theme; note any hard-won stretch honestly).
- '### Keep in mind' (2-3 honest sentences: these are tendencies to work with, not fixed fate; no number)."""


def _period_lines(periods: list[dict]) -> list[str]:
    out = []
    for p in periods:
        when = f"{p.get('start')} to {p.get('end')}"
        mark = " (current)" if p.get("phase") == "current" else ""
        theme = p.get("gloss") or "a shift of emphasis"
        out.append(f"- {when}{mark}: a stretch emphasising {theme}.")
    return out


def _build_user_prompt(view: dict) -> str:
    vp = view.get("_varshaphal") or {}
    taj = vp.get("tajaka_aspects") or {}
    forming = len(taj.get("ithasala") or [])
    hard_won = len(taj.get("radda") or [])

    lines: list[str] = []
    win = view.get("window") or {}
    if win.get("start") and win.get("end"):
        lines.append(f"THE YEAR RUNS: {win['start']} to {win['end']}.")

    theme = view.get("theme") or {}
    if theme.get("gloss"):
        lines.append(f"GOVERNING THEME of the year: {theme['gloss']}.")

    focus = view.get("focus_area") or {}
    if focus.get("gloss"):
        lines.append(f"LIFE AREA MOST IN FOCUS this year: {focus['gloss']}.")

    periods = view.get("periods") or []
    if periods:
        lines.append("\nTIMELINE (write the 'Timing through the year' section "
                     "from these, in order, by their dates):")
        lines.extend(_period_lines(periods))

    if forming:
        note = (f"\nDEVELOPMENTS: {forming} matter(s) are ripening this year")
        if hard_won:
            note += (f", of which {hard_won} is/are HARD-WON -- they resolve only "
                     f"after effort, patience or delay (name this honestly, not as doom)")
        lines.append(note + ".")

    return "\n".join(lines)


def llm_year_ahead_reading(view: dict, *, llm=None,
                           model: str = YEAR_AHEAD_READING_MODEL) -> dict:
    """Build the plain-English, number-free Year Ahead reading from the
    deterministic view (`year_ahead_facts.build_year_ahead_view`).

    `llm` is injectable (system, user, *, model, reasoning_effort) -> (text,
    usage), defaulting to the live OpenAI call. Raises ValueError when there is
    nothing to read or the model returns nothing parseable -- the CALLER
    (web.service) catches and falls back to the deterministic view.

    Returns {sections: [{title, body}], model: str}.
    """
    if not (view.get("theme") or view.get("focus_area") or view.get("periods")):
        raise ValueError("no year-ahead signals to read")
    user = _build_user_prompt(view)
    if llm is not None:
        content, _usage = llm(YEAR_AHEAD_READING_SYSTEM, user, model=model,
                              reasoning_effort="low")
    else:
        content, _usage = _default_llm(YEAR_AHEAD_READING_SYSTEM, user, model=model,
                                       reasoning_effort="low",
                                       timeout=YEAR_AHEAD_READING_TIMEOUT,
                                       max_retries=0)
    sections = parse_reading_sections(content)
    if not sections:
        raise ValueError("year-ahead reading LLM returned no parseable sections")
    return {"sections": sections, "model": model}
