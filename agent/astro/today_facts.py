"""Deterministic 'Today' engine (S178, Phase 3.1) -- the daily re-engagement surface.

HONESTY POSTURE (this is the whole point -- do not weaken):
  - This is NOT a horoscope. We never predict EVENTS. We state TRUE astronomical
    facts about today relative to the person's own birth chart (where the Moon
    is in THEIR houses, today's Tara against THEIR janma nakshatra, whether it's
    a Chandrashtama day, their current dasha, any active Sade Sati) and the
    plain classical ASSOCIATION -- framed as context/"weather", never a forecast.
  - The daily Moon signal is honestly LOW-amplitude: real pattern, gentle force.
    The card earns its place as a true, chart-specific, daily-CHANGING touchpoint
    (the habit), not as an oracle. The consequential signals (dasha, Sade Sati)
    are slow and surfaced as context/events, not daily drama.
  - Output is PLAIN life-language (jargon like "10th house / Sadhaka tara" is the
    optional "why", never the takeaway). Tone is QI-KIND: no fear, no fixed fate,
    no "disaster" language, and a protective low-day note is CARING, never upsell.
  - Deterministic: same chart + same date = same card. A Vedic-literate user can
    verify it against JHora/any panchanga.

Composed from existing locked calculators (gochara transit snapshot + the sourced
TARA table + sade_sati phase). ONE compute_gochara() call carries today's Moon
house-from-lagna (life area), house-from-moon (Chandrashtama / Chandrabala), the
Moon's nakshatra (Tara), plus Saturn/Jupiter (Sade Sati). The days-ahead scan is
the same call per day (~0.2ms each). Never raises on a well-formed chart.

INSTANT CHOICE: we evaluate at 12:00 UT of the civil date (location-independent,
deterministic). Near a nakshatra/sign boundary the sunrise-anchored value (S132
Vedic day) could differ; that refinement is deferred and noted, not silently
wrong. The client passes its LOCAL date as `as_of` so the civil day is the user's.

Python 3.11.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta

import swisseph as swe

from agent.calculations.compatibility._ashtakoot_tables import TARA_REMAINDER_CATEGORY
from agent.calculations.transits import gochara as _gochara
from agent.calculations.transits import sade_sati as _sade_sati

logger = logging.getLogger(__name__)

__all__ = ["build_today_view"]

_SIGN_NAMES = (
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
)

# Plain life-area for the Moon's transit house FROM THE ASCENDANT (what's "lit up"
# today). Standard bhava significations, in layman words -- the takeaway, no jargon.
_HOUSE_AREA: dict[int, str] = {
    1: "you — your energy, mood and how you come across",
    2: "money, family and the things you say",
    3: "effort, courage and getting things moving",
    4: "home, comfort and peace of mind",
    5: "creativity, romance, children and learning",
    6: "work, health and sorting out problems",
    7: "partners, clients and the people close to you",
    8: "change, research and what's below the surface",
    9: "luck, travel, learning and the bigger picture",
    10: "work, status and your public life",
    11: "income, friends, networks and goals",
    12: "rest, winding down and letting go",
}
# Short label per house, for crisp headlines (the full _HOUSE_AREA goes in the body).
_HOUSE_SHORT: dict[int, str] = {
    1: "your energy & mood", 2: "money & family", 3: "effort & momentum",
    4: "home & comfort", 5: "creativity & love", 6: "work & health",
    7: "relationships", 8: "change & depth", 9: "luck & the big picture",
    10: "work & public life", 11: "friends & goals", 12: "rest & winding down",
}
# A concrete, gentle "do" per house -- action, never a command.
_HOUSE_DO: dict[int, str] = {
    1: "lead, start something, put yourself forward",
    2: "sort finances or have the family conversation",
    3: "push a project, make the calls, take initiative",
    4: "tend to home, rest, reconnect with family",
    5: "create, play, or spend time with people you love",
    6: "clear the to-do list, handle a nagging issue, move your body",
    7: "meet people, negotiate, nurture a key relationship",
    8: "research and dig deep — but don't rush big commitments",
    9: "plan ahead, learn something, take the broader view",
    10: "make the work move, show up, have the career conversation",
    11: "network, chase a goal, reconnect with friends",
    12: "rest, reflect, and close loops rather than open new ones",
}
# The nine Taras (day-rhythm vs the person's janma star). Names for the "why".
_TARA_NAMES = ("Janma", "Sampat", "Vipat", "Kshema", "Pratyak",
               "Sadhaka", "Vadha", "Mitra", "Ati-Mitra")

_FAVOURABLE_FROM_MOON = frozenset({1, 3, 6, 7, 10, 11})  # Chandrabala favourable houses


def _jd_noon_ut(d: date) -> float:
    """Julian day at 12:00 UT of a civil date (pure calendar math; no ephemeris)."""
    return swe.julday(d.year, d.month, d.day, 12.0)


def _nak_1_27(longitude: float) -> int:
    return int((longitude % 360.0) / (360.0 / 27.0)) % 27 + 1


def _tara(from_nak: int, to_nak: int) -> tuple[str, int]:
    """(category, tara_position 1..9) for to_nak measured FROM from_nak. Uses the
    Muhurtha-Chinthamani-sourced TARA_REMAINDER_CATEGORY (Vipat/Pratyak/Vadha =
    the three inauspicious taras)."""
    count = ((to_nak - from_nak) % 27) + 1
    category = TARA_REMAINDER_CATEGORY[count % 9]       # AUSPICIOUS | INAUSPICIOUS
    position = ((count - 1) % 9) + 1                    # 1..9
    return category, position


def _moon_from(snap) -> object | None:
    return next((p for p in snap.placements if p.planet_name == "Moon"), None)


def _day_signals(chart_meta: tuple, d: date) -> dict | None:
    """Core per-day signals from ONE gochara snapshot. chart_meta is the
    (natal_asc_lon, natal_moon_lon, natal_moon_nak, natal_moon_sign0) tuple."""
    natal_asc_lon, natal_moon_lon, natal_moon_nak, natal_moon_sign0 = chart_meta
    snap = _gochara.compute_gochara(_jd_noon_ut(d), natal_asc_lon, natal_moon_lon)
    moon = _moon_from(snap)
    if moon is None:
        return None
    tara_cat, tara_pos = _tara(natal_moon_nak, moon.nakshatra)
    chandrashtama = moon.house_from_moon == 8
    favourable = moon.house_from_moon in _FAVOURABLE_FROM_MOON
    # quality bucket (honest, gentle)
    if chandrashtama:
        quality = "low"
    elif tara_cat == "AUSPICIOUS" and favourable:
        quality = "good"
    elif tara_cat == "INAUSPICIOUS":
        quality = "tender"
    else:
        quality = "steady"
    return {
        "snap": snap,
        "moon_house_from_lagna": moon.house_from_lagna,
        "moon_house_from_moon": moon.house_from_moon,
        "moon_nakshatra": moon.nakshatra,
        "tara_category": tara_cat,
        "tara_name": _TARA_NAMES[tara_pos - 1],
        "chandrashtama": chandrashtama,
        "chandrabala_favourable": favourable,
        "quality": quality,
    }


def _render_today(sig: dict, dasha_line: str | None, sade_phase: str) -> dict:
    """Plain-English card from the day's signals. Jargon only in `why`."""
    h = sig["moon_house_from_lagna"]
    area = _HOUSE_AREA.get(h, "the day ahead")
    short = _HOUSE_SHORT.get(h, "the day ahead")
    do_action = _HOUSE_DO.get(h, "take the day as it comes")
    q = sig["quality"]

    if q == "low":  # Chandrashtama -- caring, never fear
        headline = "A lower-energy day — be kind to yourself."
        body = (f"Your reserves tend to run a little thin today. It's a better day "
                f"for rest, routine and finishing things than for launching or "
                f"confronting. Nothing's wrong — it passes in a day or two.")
        do = "rest, tie up loose ends, keep it light"
        ease = "big decisions, confrontations or signing things — let them wait"
    elif q == "good":
        headline = f"A good day for {short}."
        body = (f"Today leans toward {area}, and the day's rhythm is with you. "
                f"A fine day to act on it.")
        do = do_action
        ease = None
    elif q == "tender":
        headline = f"Go gently today — {short}."
        body = (f"Today leans toward {area}, but the day's rhythm asks for a "
                f"softer touch. Move steadily rather than forcing things.")
        do = do_action
        ease = "forcing big moves or picking battles"
    else:  # steady
        headline = f"A steady day — {short} in focus."
        body = f"Today leans toward {area}. A fine day to {do_action}."
        do = do_action
        ease = None

    why_bits = [f"Moon in your {_ordinal(h)} house", f"Tara: {sig['tara_name']}"]
    if sig["chandrashtama"]:
        why_bits.append("Chandrashtama (Moon 8th from your Moon)")
    if sade_phase and sade_phase != "NONE":
        why_bits.append(f"Sade Sati: {sade_phase.title()}")

    return {
        "headline": headline,
        "body": body,
        "do": do,
        "ease": ease,
        "dasha_line": dasha_line,
        "why": " · ".join(why_bits),
    }


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _dasha_line(chart: dict) -> str | None:
    da = chart.get("dasha") or {}
    md = da.get("current_mahadasha") or {}
    ad = da.get("current_antardasha") or {}
    if not md.get("lord"):
        return None
    if ad.get("lord"):
        return (f"You're in a {md['lord']}–{ad['lord']} chapter"
                + (f", through {ad['end']}." if ad.get("end") else "."))
    return f"You're in your {md['lord']} chapter" + (f", through {md['end']}." if md.get("end") else ".")


def _events(chart: dict, days_ahead: list[dict], sade_phase: str) -> list[dict]:
    """High-signal, slow events -- the things actually worth noticing (dasha
    change, active Sade Sati, upcoming low days). Honest, never fear."""
    events: list[dict] = []
    da = chart.get("dasha") or {}
    ad = da.get("current_antardasha") or {}
    nexts = da.get("next_5_antardashas") or []
    if ad.get("end") and nexts:
        nxt = nexts[0] if isinstance(nexts[0], dict) else {}
        new_lord = nxt.get("lord")
        if new_lord:
            events.append({"kind": "dasha", "when": ad["end"],
                           "text": f"Your sub-period shifts to {new_lord} around {ad['end']} — "
                                   f"a gentle change of theme."})
    if sade_phase and sade_phase != "NONE":
        events.append({"kind": "sade_sati", "when": None,
                       "text": f"You're in the {sade_phase.title()} phase of Sade Sati "
                               f"(Saturn moving through your Moon-houses) — a slow, "
                               f"maturing period, not a doom sentence."})
    low = next((d for d in days_ahead if d["quality"] == "low"), None)
    if low:
        events.append({"kind": "low_day", "when": low["date"],
                       "text": f"A lower-energy day is coming on {low['date']} — "
                               f"worth planning lightly."})
    return events


def build_today_view(chart: dict, as_of: date | None = None, days: int = 10) -> dict:
    """Full Today payload: the plain daily card + a days-ahead strip + events.
    Deterministic. Returns {} if the chart lacks the needed inputs; never raises.
    """
    try:
        as_of = as_of or date.today()
        pp = chart.get("planetary_positions") or {}
        meta = chart.get("meta") or {}
        moon = pp.get("Moon") or {}
        moon_lon = moon.get("longitude")
        asc_lon = meta.get("asc_lon_sidereal")
        if moon_lon is None or asc_lon is None:
            return {}
        natal_moon_lon = float(moon_lon) % 360.0
        natal_asc_lon = float(asc_lon) % 360.0
        natal_moon_nak = _nak_1_27(natal_moon_lon)
        natal_moon_sign0 = int(natal_moon_lon / 30.0) % 12
        cmeta = (natal_asc_lon, natal_moon_lon, natal_moon_nak, natal_moon_sign0)

        today_sig = _day_signals(cmeta, as_of)
        if today_sig is None:
            return {}

        # Sade Sati phase from today's Saturn.
        saturn = next((p for p in today_sig["snap"].placements
                       if p.planet_name == "Saturn"), None)
        sade_phase = "NONE"
        if saturn is not None:
            sade_phase = _sade_sati.sade_sati_phase_for_signs(
                natal_moon_sign0, (saturn.sign - 1) % 12)

        # Days-ahead strip.
        days_ahead: list[dict] = []
        for i in range(days):
            d = as_of + timedelta(days=i)
            s = _day_signals(cmeta, d)
            if s is None:
                continue
            h = s["moon_house_from_lagna"]
            # A clear, DISTINCT short phrase per day (e.g. "friends & goals" vs
            # "money & family") -- the one-word form made 11th/2nd read the same.
            area_short = _HOUSE_SHORT.get(h, "the day ahead")
            days_ahead.append({
                "date": d.isoformat(),
                "weekday": d.strftime("%a"),
                "quality": s["quality"],
                "area": area_short,
                "note": {"good": f"good for {area_short}", "steady": f"{area_short}",
                         "tender": f"{area_short} — go gently",
                         "low": "low day — rest, don't force"}[s["quality"]],
            })

        card = _render_today(today_sig, _dasha_line(chart), sade_phase)
        events = _events(chart, days_ahead, sade_phase)

        return {
            "date": as_of.isoformat(),
            "card": card,
            "days_ahead": days_ahead,
            "events": events,
            "disclaimer": (
                "This is today's astrological weather — where the sky sits against your "
                "birth chart right now, not a forecast of events. It changes each day as "
                "the planets move; it's computed from real astronomy, never guessed."
            ),
        }
    except Exception as exc:  # noqa: BLE001 -- a bad chart costs Today, never the app
        logger.warning("build_today_view failed: %s: %s", type(exc).__name__, exc)
        return {}
