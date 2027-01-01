"""Year Ahead (Varshaphal) DETERMINISTIC VIEW -- the plain, jargon-free surface
the Year Ahead tab always shows, even if the LLM reading is off or fails.

This is the `build_today_view` analogue for the annual (solar-return) chart. It
RESTATES the already-validated `varshaphal_facts.build_varshaphal_facts` output
(year-lord, Muntha, the annual Mudda dasha periods) as plain English a layperson
can read -- NO Sanskrit, NO technical pair notation. The raw Tajika aspect deals
(Ithasala/Radda) are deliberately NOT surfaced here (they are jargon); they feed
the LLM reading only (year_ahead_reading), which translates them.

The planet/house glosses are standard, plain-English significations (the same
lay meanings the interpreter uses), a CLOSED table -- not fabricated doctrine.

FAIL-SOFT: returns {} when the annual chart can't be built (the web caller 400s),
never raises on a missing sub-field.

Python 3.11.
"""
from __future__ import annotations

import datetime as _dt
import logging

from agent.astro.varshaphal_facts import build_varshaphal_facts

logger = logging.getLogger(__name__)

__all__ = ["build_year_ahead_view", "YEAR_AHEAD_DISCLAIMER"]

YEAR_AHEAD_DISCLAIMER = (
    "This is a reading of the themes your year emphasises -- tendencies and "
    "timing to work with, never fixed outcomes. What you do with them is yours."
)

# Year-lord / period-lord -> the plain life-theme that planet governs for the year.
_LORD_GLOSS = {
    "Sun": "vitality, confidence, recognition and matters of status",
    "Moon": "emotions, home, family and day-to-day well-being",
    "Mars": "energy, drive and initiative -- and managing friction",
    "Mercury": "communication, learning, business and practical matters",
    "Jupiter": "growth, opportunity, learning and optimism",
    "Venus": "relationships, comfort, creativity and enjoyment",
    "Saturn": "discipline, responsibility and steady effort -- with patience for delays",
}

# Muntha house (from the annual Lagna) -> the plain life area it spotlights.
_MUNTHA_HOUSE_GLOSS = {
    1: "yourself -- health, vitality and how you show up",
    2: "money, family and what you value",
    3: "courage, communication, siblings and short travels",
    4: "home, family, property and inner peace",
    5: "creativity, learning, romance and children",
    6: "work, health routines and overcoming obstacles",
    7: "partnership, marriage and close one-to-one relationships",
    8: "change, shared resources and deeper transformation",
    9: "luck, higher learning, travel and belief",
    10: "career, status and public life",
    11: "gains, friendships, networks and aspirations",
    12: "rest, retreat, expenses and letting go",
}


def _phase(start: str, end: str, today: str) -> str:
    if end < today:
        return "past"
    if start <= today < end:
        return "current"
    return "future"


def build_year_ahead_view(chart: dict, as_of: _dt.date | None = None) -> dict:
    """Plain deterministic Year Ahead view for `chart` (calculate_chart output).

    Picks the solar year that contains `as_of` (default today). Returns {} if the
    annual chart can't be built, so the HTTP layer can 400 it. Never raises.
    """
    try:
        ref = as_of or _dt.date.today()
        vp = build_varshaphal_facts(chart, as_of=ref)
        if not vp:
            return {}
        today = ref.isoformat()

        lord = (vp.get("year_lord") or {}).get("winner")
        theme = {"lord": lord, "gloss": _LORD_GLOSS.get(lord)} if lord else {}

        mu = vp.get("muntha") or {}
        m_house = mu.get("house_from_lagna")
        focus = {"house": m_house, "sign": mu.get("sign"),
                 "gloss": _MUNTHA_HOUSE_GLOSS.get(m_house)} if m_house else {}

        # The Mudda dasha is the annual timing skeleton -- surface the current and
        # upcoming sub-periods only (forward-looking, S152), each as a plain theme.
        periods = []
        for p in (vp.get("dashas") or {}).get("mudda") or []:
            start, end, plord = p.get("start"), p.get("end"), p.get("lord")
            if not (start and end and plord):
                continue
            ph = _phase(start, end, today)
            if ph == "past":
                continue
            periods.append({"lord": plord, "start": start, "end": end,
                            "phase": ph, "gloss": _LORD_GLOSS.get(plord)})

        return {
            "year": vp.get("year"),
            "window": {"start": vp.get("pravesh"), "end": vp.get("pravesh_end")},
            "theme": theme,
            "focus_area": focus,
            "periods": periods,
            "disclaimer": YEAR_AHEAD_DISCLAIMER,
            # The full annual facts ride along for the LLM reading; the web layer
            # does NOT return this to the client (it is the reading's input).
            "_varshaphal": vp,
        }
    except Exception as exc:  # noqa: BLE001 -- a bad chart costs the view, not a crash
        logger.warning("build_year_ahead_view failed; omitting: %s", exc)
        return {}
