"""MEASUREMENT ONLY: does Ashtakavarga transit favourability discriminate events?

WHY (S187, Sulabh): Ashtakavarga is the ONE numeric classical transit system
(BPHS R.Santhanam pp.355-402; PVR ch.25.5), and unlike KP star-agreement its
bindu counts VARY by chart and sign, so it is not saturated. Before wiring it,
measure whether it is TRUE on our AA sample: do POSITIVE events (marriage/career)
coincide with FAVOURABLE slow-planet transits, and DEATH with UNFAVOURABLE, more
than at random dates? Touches NO production code; the fact-block diff stays IDENTICAL.

THE VETTED RULE (PVR ch.25.5, via the existing scorer): a planet transiting a sign
where it holds many bindus gives benefic results (>=5 of 8 BAV favourable, SAV
dominant). We use the project's own score_av_transit() -- NOT a reinvention.
SCOPE: Saturn + Jupiter get full scoring (slow, kakshya-stable -> the robust signal);
Sun + Mars are sign-level; Moon/Mercury/Venus/nodes are excluded by that module's
own design (too fast / no bindus).

METHOD: transit at the EVENT DATE (noon UT) vs 40 random dates/chart (null model,
seeded). Per planet: sav_value (bindus of the transited sign, 0-56) and the scorer's
verdict (FAVORABLE / AVERAGE / UNFAVORABLE). LIFT = event - base.
  - marriage/career (benefic events): expect event FAVOURABLE lift POSITIVE.
  - death (malefic event): expect event FAVOURABLE lift NEGATIVE (low-bindu transit).

    python scripts/probe_av_transit.py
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

from agent.chart_calculator import calculate_chart, SIGNS  # noqa: E402
from agent.calculations.ashtakavarga.ashtakavarga import (  # noqa: E402
    compute_bav, compute_sav, compute_bav_contributors)
from agent.calculations.transits.av_transit_scorer import score_av_transit  # noqa: E402
from agent.calculations.transits import gochara as _gochara  # noqa: E402

_SEVEN = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
_SCORABLE = ("Saturn", "Jupiter", "Sun", "Mars")   # per score_av_transit scope
_SLOW = ("Saturn", "Jupiter")                       # the robust, kakshya-stable signal
_N_RANDOM = 40
_RNG = random.Random(8187)

try:
    from adb_charts import CHARTS  # type: ignore
except ImportError:
    print("FATAL: scripts/adb_charts.py not found.")
    raise SystemExit(1)


def _jd(y, m, d):
    return swe.julday(y, m, d, 12.0)


def _natal_av(chart):
    pp = chart["planetary_positions"]
    hlm = chart["house_lord_mapping"]
    lagna_sign = next(r["sign"] for r in hlm if r["house"] == 1)
    placements = {p: pp[p]["sign"] for p in _SEVEN}
    placements["Lagna"] = lagna_sign
    bav = compute_bav(placements)
    return bav, compute_sav(bav), compute_bav_contributors(placements)


def _scores_at(jd, natal_asc_lon, natal_moon_lon, bav, sav, contrib):
    """{planet: (sav_value, is_favorable)} for the scorable planets at jd."""
    snap = _gochara.compute_gochara(jd, natal_asc_lon, natal_moon_lon)
    pos = {p.planet_name: p for p in snap.placements}
    out = {}
    for planet in _SCORABLE:
        p = pos.get(planet)
        if p is None:
            continue
        sign_name = SIGNS[(p.sign - 1) % 12]
        deg = p.longitude_sidereal % 30.0
        try:
            sc = score_av_transit(planet, sign_name, deg, bav, sav, contrib)
        except Exception:  # noqa: BLE001 -- skip a planet the scorer rejects
            continue
        out[planet] = (sc.sav_value, sc.verdict.name == "FAVORABLE")
    return out


def main() -> int:
    per_kind: dict[str, list[tuple[dict, dict]]] = {"marriage": [], "career": [], "death": []}
    errors = []
    for ch in CHARTS:
        try:
            chart = calculate_chart(ch["name"], ch["dob"], ch["tob"], ch["place"])
            pp = chart.get("planetary_positions") or {}
            natal_moon_lon = float(pp["Moon"]["longitude"]) % 360.0
            natal_asc_lon = float(chart["meta"]["asc_lon_sidereal"]) % 360.0
            bav, sav, contrib = _natal_av(chart)
            byear = int(str(ch["dob"]).split()[-1])
        except Exception as e:  # noqa: BLE001
            errors.append(f"{ch.get('name','?')}: build {type(e).__name__}: {e}")
            continue

        def _signals(jd):
            s = _scores_at(jd, natal_asc_lon, natal_moon_lon, bav, sav, contrib)
            slow_fav = [s[p][1] for p in _SLOW if p in s]
            slow_sav = [s[p][0] for p in _SLOW if p in s]
            return {
                "sat_sav": s.get("Saturn", (None,))[0],
                "jup_sav": s.get("Jupiter", (None,))[0],
                "slow_sav_mean": (sum(slow_sav) / len(slow_sav)) if slow_sav else None,
                "slow_fav_frac": (sum(slow_fav) / len(slow_fav)) if slow_fav else None,
            }

        for ev in ch.get("events", []):
            kind = str(ev.get("kind", "")).lower()
            if kind not in per_kind:
                continue
            try:
                ed = _dt.date.fromisoformat(ev["date"])
                ev_sig = _signals(_jd(ed.year, ed.month, ed.day))
            except Exception as e:  # noqa: BLE001
                errors.append(f"{ch['name']} {kind} {ev.get('date')}: {type(e).__name__}: {e}")
                continue
            acc, cnt = {"slow_sav_mean": 0.0, "slow_fav_frac": 0.0}, 0
            for _ in range(_N_RANDOM):
                s = _signals(_jd(_RNG.randint(byear + 15, byear + 75),
                                 _RNG.randint(1, 12), _RNG.randint(1, 28)))
                if s["slow_sav_mean"] is None:
                    continue
                acc["slow_sav_mean"] += s["slow_sav_mean"]
                acc["slow_fav_frac"] += s["slow_fav_frac"]
                cnt += 1
            base = {k: (acc[k] / cnt if cnt else None) for k in acc}
            per_kind[kind].append((ev_sig, base))

    out = ["# Ashtakavarga transit favourability: do events beat the base rate?",
           "# MEASURE ONLY (no production code; fact-block diff stays IDENTICAL).",
           "# Slow planets = Saturn+Jupiter (robust). sav = bindus of transited sign (0-56).",
           "# Event date vs 40 random dates/chart. Expect: marriage/career FAV lift > 0;",
           "# death FAV lift < 0 (death on LOW-bindu transits).",
           ""]
    out.append("| kind | N | metric | event | base(rand) | LIFT |")
    out.append("|---|---|---|---|---|---|")

    def _rows(label, rows):
        n = len(rows)
        if not n:
            out.append(f"| {label} | 0 | -- | -- | -- | -- |")
            return
        for key, nm in (("slow_sav_mean", "mean slow SAV"),
                        ("slow_fav_frac", "P(slow FAVORABLE)")):
            ev = [e[key] for e, _ in rows if e[key] is not None]
            ba = [b[key] for _, b in rows if b[key] is not None]
            if not ev or not ba:
                continue
            em, bm = sum(ev) / len(ev), sum(ba) / len(ba)
            out.append(f"| {label} | {n} | {nm} | {em:.2f} | {bm:.2f} | {em-bm:+.2f} |")

    allr = []
    for kind in ("marriage", "career", "death"):
        _rows(kind, per_kind[kind])
        allr.extend(per_kind[kind])
    _rows("ALL", allr)
    if errors:
        out += ["", "## ERRORS"] + [f"- {e}" for e in errors]

    text = "\n".join(out)
    print(text)
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = os.path.join(runs, f"{ts}_av_transit.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    shutil.copyfile(path, os.path.join(_ROOT, "diagnostics", "latest_run.md"))
    print(f"\n[written: {path}  + diagnostics/latest_run.md]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
