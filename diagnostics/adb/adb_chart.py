"""
diagnostics/adb/adb_chart.py
Build chart_facts from an AdbEntry via the PRODUCTION path, bypassing ONLY geocoding.

Sulabh's ruling: a chart is built from LOCAL birth date/time at the place, exactly as
a user enters it. ADB gives lat/lon, so we monkeypatch ONLY `geocode_place` to return
ADB's coordinates; `to_julian_day` then resolves the timezone from lat/lon and builds
jd_ut itself -- the same code a real user hits. Nothing else is injected.

ADB's own `jd_ut` and Sun/Moon/Asc `positions` are used as CROSS-CHECKS (cross_check):
compare ours vs ADB's and flag disagreement. A sign mismatch or a large jd_ut gap is
where a historical-timezone / local-mean-time case shows up -- those charts are
flagged so the diagnostic can drop or quarantine them, and it independently validates
our own chart math against ADB.

DIAGNOSTIC-ONLY; production untouched.
Python 3.11.
"""
from __future__ import annotations

import contextlib
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent import chart_calculator
from agent.chart_calculator import calculate_chart, SIGNS
from agent.astro.static_facts import build_static_facts

from adb_ingest import AdbEntry  # type: ignore

# ADB abbreviates signs (first 3 letters, lowercase): "can"=Cancer, "vir"=Virgo, ...
_ADB_SIGN = {s[:3].lower(): s for s in SIGNS}


@contextlib.contextmanager
def _geocode_fixed(lat: float, lon: float):
    """Temporarily force chart_calculator.geocode_place to return (lat, lon).
    Restores the real geocoder on exit -- diagnostic-local, production untouched."""
    saved = chart_calculator.geocode_place
    chart_calculator.geocode_place = lambda _place: (lat, lon)
    try:
        yield
    finally:
        chart_calculator.geocode_place = saved


def build_chart(entry: AdbEntry) -> dict:
    """calculate_chart() for an AdbEntry using ADB's local date/time + lat/lon
    (geocoding bypassed). Raises on an unbuildable entry (caller decides fail-soft)."""
    dob = entry.dob_iso or entry.dob_dmy
    with _geocode_fixed(entry.lat, entry.lon):
        return calculate_chart(entry.name or f"adb:{entry.adb_id}", dob, entry.tob,
                               entry.place or entry.country or "ADB")


def build_facts(entry: AdbEntry) -> dict:
    """chart_facts (static_facts incl. KP/dasha) for an AdbEntry."""
    return build_static_facts(build_chart(entry))


def cross_check(entry: AdbEntry, chart: dict) -> dict:
    """Compare OUR computed chart vs ADB's own jd_ut + Sun/Moon/Asc signs.

    Returns {"jd_ut_gap_min": float|None, "sign_mismatches": [...], "ok": bool}.
    `ok` is False if any of Sun/Moon/Asc sign differs OR |jd_ut gap| > 1 minute
    (~0.25deg of Moon motion) -- i.e. a chart to quarantine. A missing ADB field is
    skipped, never counted as a mismatch."""
    meta = chart.get("meta", {})
    our_jd = meta.get("jd_ut")
    gap_min = None
    if entry.jd_ut_adb is not None and isinstance(our_jd, (int, float)):
        gap_min = abs(our_jd - entry.jd_ut_adb) * 24 * 60  # days -> minutes

    lagna = chart.get("lagna_chart", {})
    pp = chart.get("planetary_positions", {})
    ours = {
        "sun_sign": (pp.get("Sun") or {}).get("sign"),
        "moon_sign": (pp.get("Moon") or {}).get("sign"),
        "asc_sign": lagna.get("ascendant"),
    }
    mism = []
    for key in ("sun_sign", "moon_sign", "asc_sign"):
        adb_abbr = str(entry.pos_adb.get(key, "")).lower()
        adb_full = _ADB_SIGN.get(adb_abbr)
        if adb_full and ours[key] and adb_full != ours[key]:
            mism.append(f"{key}: ours={ours[key]} vs ADB={adb_full}")
    ok = not mism and (gap_min is None or gap_min <= 1.0)
    return {"jd_ut_gap_min": gap_min, "sign_mismatches": mism, "ok": ok}
