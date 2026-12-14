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
import re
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


# ADB's `positions` are TROPICAL (astro.com is a Western-astrology site: Sun/Moon/Asc
# are ~24deg = one Lahiri-ayanamsha ahead of our SIDEREAL chart -- confirmed on the
# real sample, where every body was exactly one sign ahead). So the cross-check must
# convert ADB tropical -> sidereal (subtract the chart's ayanamsha) before comparing,
# and compare at LONGITUDE precision, not raw sign (robust near sign boundaries).
_POS_GAP_THRESHOLD_DEG = 1.5  # tropical->sidereal + ADB arcmin rounding -> sub-degree;
#   1.5deg flags a genuine frame/time error (a wrong sign is 30deg) without tripping on
#   boundary/rounding. An LMT time gap that moves the Asc by >1.5deg correctly fails.


def _degmin_to_deg(s: str) -> float | None:
    """ADB degmin like '01°59' (deg°min) -> 1.9833. None if unparseable."""
    nums = re.findall(r"\d+", str(s))
    if not nums:
        return None
    deg = float(nums[0])
    minutes = float(nums[1]) if len(nums) > 1 else 0.0
    return deg + minutes / 60.0


def _ang_gap(a: float, b: float) -> float:
    d = abs((a - b) % 360.0)
    return min(d, 360.0 - d)


def cross_check(entry: AdbEntry, chart: dict) -> dict:
    """Compare OUR SIDEREAL chart vs ADB's (TROPICAL) jd_ut + Sun/Moon/Asc.

    Returns {"jd_ut_gap_min": float|None, "sign_mismatches": [...], "ok": bool}.
    ADB tropical longitudes are converted to sidereal via the chart's Lahiri
    ayanamsha, then compared at longitude precision (gap > _POS_GAP_THRESHOLD_DEG =
    mismatch). `ok` is False on any body mismatch OR |jd_ut gap| > 1 min. A body whose
    ADB degmin is missing is SKIPPED (sign-only can't be frame-shifted safely), never
    counted as a mismatch."""
    meta = chart.get("meta", {})
    our_jd = meta.get("jd_ut")
    ayan = meta.get("ayanamsha_lahiri")
    gap_min = None
    if entry.jd_ut_adb is not None and isinstance(our_jd, (int, float)):
        gap_min = abs(our_jd - entry.jd_ut_adb) * 24 * 60  # days -> minutes

    pp = chart.get("planetary_positions", {})
    our_long = {
        "sun": (pp.get("Sun") or {}).get("longitude"),
        "moon": (pp.get("Moon") or {}).get("longitude"),
        "asc": meta.get("asc_lon_sidereal"),
    }
    mism = []
    if isinstance(ayan, (int, float)):
        for body, (sk, dk) in {"sun": ("sun_sign", "sun_degmin"),
                               "moon": ("moon_sign", "moon_degmin"),
                               "asc": ("asc_sign", "asc_degmin")}.items():
            adb_sign = _ADB_SIGN.get(str(entry.pos_adb.get(sk, "")).lower())
            adb_dm = _degmin_to_deg(entry.pos_adb.get(dk, ""))
            ours = our_long[body]
            if not adb_sign or not isinstance(ours, (int, float)):
                continue
            our_trop = (ours + ayan) % 360.0
            if adb_dm is not None:
                # LONGITUDE precision (ADB export carries degmin).
                adb_sid = (SIGNS.index(adb_sign) * 30.0 + adb_dm - ayan) % 360.0
                gap = _ang_gap(ours % 360.0, adb_sid)
                if gap > _POS_GAP_THRESHOLD_DEG:
                    mism.append(f"{body}: ours={ours % 360.0:.2f} vs ADB-sidereal="
                                f"{adb_sid:.2f} (gap {gap:.1f}deg)")
            else:
                # SIGN-level fallback (hand-compiled data has sign-only positions):
                # compare our body's TROPICAL sign to ADB's. A wrong Asc sign is a
                # ~2h time error; a wrong Sun sign a gross date/ayanamsha error.
                # Boundary cases (body within ~1deg of a sign cusp) may false-flag ->
                # conservatively quarantined (drops a few good charts, admits no bad).
                our_trop_sign = SIGNS[int(our_trop // 30)]
                if our_trop_sign != adb_sign:
                    mism.append(f"{body}: our tropical {our_trop_sign} vs ADB {adb_sign}")
    ok = not mism and (gap_min is None or gap_min <= 1.0)
    return {"jd_ut_gap_min": gap_min, "sign_mismatches": mism, "ok": ok}
