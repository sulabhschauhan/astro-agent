"""MEASUREMENT ONLY: does KP transit star-agreement discriminate real events?

WHY (S187, Sulabh): before we DESIGN any scoring that uses KP transit agreement,
measure whether the vetted KP rule is even TRUE on our AA sample -- does it hold at
real marriage/career/death events more than at random dates? If it does not
discriminate, we do not wire it. This touches NO production code and changes no
result (the fact-block diff stays IDENTICAL).

THE KP RULE TESTED (verified sources, S187 research):
  KP Readers @47833: at the time of an event, a timer is found "in the Star of the
  significator of that event." So a transiting body B "AGREES toward houses H" iff
  the STAR-LORD of the nakshatra B transits is a KP SIGNIFICATOR of some house in H.
  (star level only; the sub-lord refinement is KP @57378 -> deferred, D3.)

METHOD:
  - Transit is computed at the EVENT DATE (noon UT), NOT the antardasha midpoint,
    because KP agreement is an event-INSTANT test (Sun moves ~1deg/day, Moon ~13;
    the AD-midpoint tells us nothing about the instant). We only have the date, so
    the Moon's nakshatra is +/-1 (reported separately from the slow bodies).
  - NULL MODEL: for each (chart, kind) we sample 40 random dates across the adult
    span and measure the same agreement, giving the base rate. A real signal must
    beat its own base rate. Seeded for reproducibility.
  - Signals per date: n_agree (0-9), and whether the SUN / MOON / any SLOW body
    (Saturn/Jupiter/Rahu/Ketu) / ANY body agrees.

    python scripts/probe_kp_agreement.py
"""
from __future__ import annotations

import datetime as _dt
import os
import random
import shutil
import sys

import swisseph as swe

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.join(_ROOT, "scripts"))

from agent.chart_calculator import calculate_chart, _nakshatra  # noqa: E402
from agent.calculations.kp.significator_engine import (  # noqa: E402
    compute_kp_significators, significators_for_house)
from agent.calculations.transits import gochara as _gochara  # noqa: E402

KIND_HOUSES = {"marriage": [7, 2, 11], "career": [2, 10, 6, 11], "death": [8, 2, 7]}
_SLOW = {"Saturn", "Jupiter", "Rahu", "Ketu"}
_N_RANDOM = 40
_RNG = random.Random(8187)  # fixed seed -> reproducible base rates

try:
    from adb_charts import CHARTS  # type: ignore
except ImportError:
    print("FATAL: scripts/adb_charts.py not found.")
    raise SystemExit(1)


def _sig_planets(table: dict, houses) -> set[str]:
    """The set of planets that KP-signify ANY house in `houses`."""
    out: set[str] = set()
    for h in houses:
        for planet, _tier, _via in significators_for_house(table, h):
            out.add(planet)
    return out


def _agreement(jd: float, natal_asc_lon: float, natal_moon_lon: float,
               sig_planets: set[str]) -> dict:
    """KP star-agreement signals for the sky at `jd` against sig_planets."""
    snap = _gochara.compute_gochara(jd, natal_asc_lon, natal_moon_lon)
    agree = {}
    for p in snap.placements:
        star_lord = _nakshatra(p.longitude_sidereal)[2]
        agree[p.planet_name] = star_lord in sig_planets
    n = sum(1 for v in agree.values() if v)
    return {
        "n": n,
        "sun": bool(agree.get("Sun")),
        "moon": bool(agree.get("Moon")),
        "slow": any(agree.get(b) for b in _SLOW),
        "any": n > 0,
    }


def _jd(y: int, m: int, d: int) -> float:
    return swe.julday(y, m, d, 12.0)  # noon UT; pure, no ephemeris file needed


def main() -> int:
    # rows[kind] = list of (event_signals, base_signals) per event
    per_kind: dict[str, list[tuple[dict, dict]]] = {k: [] for k in KIND_HOUSES}
    errors = []

    for ch in CHARTS:
        try:
            chart = calculate_chart(ch["name"], ch["dob"], ch["tob"], ch["place"])
            pp = chart.get("planetary_positions") or {}
            natal_moon_lon = float(pp["Moon"]["longitude"]) % 360.0
            natal_asc_lon = float(chart["meta"]["asc_lon_sidereal"]) % 360.0
            table = compute_kp_significators(chart)["significators"]
            birth_year = int(str(ch["dob"]).split()[-1])
        except Exception as e:  # noqa: BLE001
            errors.append(f"{ch.get('name','?')}: build {type(e).__name__}: {e}")
            continue

        for ev in ch.get("events", []):
            kind = str(ev.get("kind", "")).lower()
            houses = KIND_HOUSES.get(kind)
            if houses is None:
                continue
            sig = _sig_planets(table, houses)
            try:
                ed = _dt.date.fromisoformat(ev["date"])
                ev_sig = _agreement(_jd(ed.year, ed.month, ed.day),
                                    natal_asc_lon, natal_moon_lon, sig)
            except Exception as e:  # noqa: BLE001
                errors.append(f"{ch['name']} {kind} {ev.get('date')}: {type(e).__name__}: {e}")
                continue
            # base rate: 40 random dates in [birth+15y, birth+75y]
            acc = {"n": 0.0, "sun": 0, "moon": 0, "slow": 0, "any": 0}
            for _ in range(_N_RANDOM):
                yr = _RNG.randint(birth_year + 15, birth_year + 75)
                mo = _RNG.randint(1, 12)
                dy = _RNG.randint(1, 28)
                s = _agreement(_jd(yr, mo, dy), natal_asc_lon, natal_moon_lon, sig)
                for k in acc:
                    acc[k] += s[k]
            base = {k: acc[k] / _N_RANDOM for k in acc}
            per_kind[kind].append((ev_sig, base))

    out = ["# KP transit star-agreement: do real events beat the base rate?",
           "# MEASURE ONLY (no production code touched; fact-block diff stays IDENTICAL).",
           "# 'in star of a significator of the target houses.' Event date vs 40 random",
           "# dates/chart. LIFT = event - base; positive & large => the rule discriminates.",
           "# Moon is +/-1 nakshatra (date has no time); read SLOW as the robust signal.",
           ""]
    out.append("| kind | N | metric | event | base(rand) | LIFT |")
    out.append("|---|---|---|---|---|---|")

    def _rows(label, rows):
        n = len(rows)
        if not n:
            out.append(f"| {label} | 0 | -- | -- | -- | -- |")
            return
        # continuous: mean agreeing-bodies out of 9
        ev_n = sum(e["n"] for e, _ in rows) / n
        ba_n = sum(b["n"] for _, b in rows) / n
        out.append(f"| {label} | {n} | mean #agree/9 | {ev_n:.2f} | {ba_n:.2f} | {ev_n-ba_n:+.2f} |")
        for key in ("sun", "moon", "slow", "any"):
            ev = sum(float(e[key]) for e, _ in rows) / n
            ba = sum(b[key] for _, b in rows) / n
            out.append(f"| {label} | {n} | P({key} agrees) | {ev:.2f} | {ba:.2f} | {ev-ba:+.2f} |")

    all_rows = []
    for kind in KIND_HOUSES:
        _rows(kind, per_kind[kind])
        all_rows.extend(per_kind[kind])
    _rows("ALL", all_rows)

    if errors:
        out += ["", "## ERRORS"] + [f"- {e}" for e in errors]

    text = "\n".join(out)
    print(text)
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = os.path.join(runs, f"{ts}_kp_agreement.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    shutil.copyfile(path, os.path.join(_ROOT, "diagnostics", "latest_run.md"))
    print(f"\n[written: {path}  + diagnostics/latest_run.md]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
