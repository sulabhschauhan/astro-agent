"""
diagnostics/adb/combo_ab.py
Two questions (Sulabh, S188):
  A) Do the REJECTED marriage prime-timers UPLIFT when applied TOGETHER (not just
     individually)? Aggregate A/B on the 38-chart sample: baseline {Venus}+D9 vs the
     full combo {Venus, Moon, 7th-lord, Vivaha-Sahama-lord}+D9, plus the cumulative
     steps so we see if any combination beats Venus+D9.
  B) Are they rejected for SULABH specifically, or does his own chart differ from the
     aggregate? Reports his true marriage window's in-horizon rank under each config.
     DIAGNOSTIC ONLY -- N=1 is NEVER a tuning target (WS#18 / S186 lock); we report,
     we do not wire to his chart. His birth data stays local (expert_pilot, gitignored)
     and is never printed; the marriage date is a CLI arg (no personal date committed).

    python diagnostics/adb/combo_ab.py                 # part A only
    python diagnostics/adb/combo_ab.py --sulabh YYYY-MM-DD   # + part B
"""
from __future__ import annotations

import datetime as _dt
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
for p in (_ROOT, _HERE, os.path.join(_ROOT, "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

import adb_ingest as I  # type: ignore
import adb_chart as C  # type: ignore
import probe_timing_backtest_adb as H  # type: ignore
from agent.astro import timing_ranker as TR  # noqa: E402
from agent.astro import house_roles as hr  # noqa: E402
from agent.astro import varga_significator_facts as VSF  # noqa: E402
from agent.astro.varshaphal_facts import _is_night  # noqa: E402
from agent.calculations.annual.sahams import compute_sahams  # noqa: E402
from agent.chart_calculator import SIGN_LORDS, SIGNS, calculate_chart  # noqa: E402

_CODE = {"Su": "Sun", "Mo": "Moon", "Ma": "Mars", "Me": "Mercury",
         "Ju": "Jupiter", "Ve": "Venus", "Sa": "Saturn", "Ra": "Rahu", "Ke": "Ketu"}


def _house_lord(chart, house):
    for row in chart.get("house_lord_mapping") or []:
        if row.get("house") == house:
            return row.get("lord")
    return None


def _vivaha_lord(chart):
    pp = chart.get("planetary_positions") or {}; meta = chart.get("meta") or {}
    bd = chart.get("birth_details") or {}
    try:
        pts = {c: float(pp[n]["longitude"]) % 360.0 for c, n in _CODE.items()}
        pts["La"] = float(meta["asc_lon_sidereal"]) % 360.0
        night = _is_night(float(meta["jd_ut"]), float(bd["lat"]), float(bd["lon"]))
        lon = compute_sahams(pts, night).get("Vivaha")
        return SIGN_LORDS[SIGNS[int(lon / 30) % 12]] if lon is not None else None
    except Exception:  # noqa: BLE001
        return None


def _karaka_variants(chart):
    """Ordered cumulative karaka sets for marriage, baseline first."""
    v = {"Venus"}
    moon = v | {"Moon"}
    lord7 = _house_lord(chart, 7)
    with7 = v | ({lord7} if lord7 else set())
    sl = _vivaha_lord(chart)
    combo = v | {"Moon"} | ({lord7} if lord7 else set()) | ({sl} if sl else set())
    return [("baseline {Venus}", v), ("+Moon", moon), ("+7th-lord", with7),
            ("+ALL combined", combo)]


def _ih_rank(facts, date_iso, karaka, extra):
    ev = _dt.date.fromisoformat(date_iso)
    r = TR.build_timing_ranking(facts, I.DOMAIN_HOUSES["marriage"], as_of=ev,
                                karaka=karaka, extra_significations=extra) or {}
    windows = r.get("windows") or []
    tgt = H._containing_ad(facts, ev)
    if not tgt or not windows:
        return None, None
    inh = H._inhorizon_list(windows, ev)
    ih = next((i + 1 for i, w in enumerate(inh) if H._same(w, *tgt)), None)
    return ih, len(inh)


def main() -> int:
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]
    agg = {}
    for e in aa:
        try:
            facts = C.build_facts(e); chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        extra = VSF.merge_varga_significations(chart, hr.varga_for(["marriage"]))
        variants = _karaka_variants(chart)
        for ev in e.dated_events():
            if ev.kind != "marriage":
                continue
            for label, k in variants:
                ih, nh = _ih_rank(facts, ev.date_iso, k or None, extra)
                if ih is None:
                    continue
                c = agg.setdefault(label, {"n": 0, "s1": 0, "s3": 0})
                c["n"] += 1
                c["s1"] += 1 if ih == 1 else 0
                c["s3"] += 1 if ih <= 3 else 0

    out = ["# PART A -- marriage prime-timers COMBINED (aggregate, 38 charts, +D9)",
           "# does any combination beat baseline Venus+D9?", "",
           "| variant | N | strict#1 | top3 |", "|---|---|---|---|"]
    for label in ("baseline {Venus}", "+Moon", "+7th-lord", "+ALL combined"):
        c = agg.get(label)
        if c and c["n"]:
            n = c["n"]
            out.append(f"| {label} | {n} | {c['s1']}/{n} ({100*c['s1']/n:.0f}%) | "
                       f"{c['s3']}/{n} ({100*c['s3']/n:.0f}%) |")

    # PART B -- Sulabh (local, gitignored; ranks only, no birth data printed)
    sdate = None
    if "--sulabh" in sys.argv:
        i = sys.argv.index("--sulabh")
        sdate = sys.argv[i + 1] if i + 1 < len(sys.argv) else None
    if sdate:
        out += ["", "# PART B -- SULABH chart (DIAGNOSTIC ONLY; N=1 is NOT a tuning target)",
                f"# marriage date supplied: {sdate}  (confirm this is correct)", ""]
        try:
            from expert_pilot import SULABH  # type: ignore
            schart = calculate_chart(*SULABH)
        except Exception as ex:  # noqa: BLE001
            out.append(f"# Sulabh build failed: {type(ex).__name__}: {ex}")
            schart = None
        if schart is not None:
            from agent.astro.static_facts import build_static_facts
            sfacts = build_static_facts(schart)
            extra = VSF.merge_varga_significations(schart, hr.varga_for(["marriage"]))
            out.append("| variant | true-window in-horizon rank |")
            out.append("|---|---|")
            for label, k in _karaka_variants(schart):
                ih, nh = _ih_rank(sfacts, sdate, k or None, extra)
                out.append(f"| {label} | {('#'+str(ih)+' of '+str(nh)) if ih else 'not in horizon'} |")

    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8", errors="replace"))
    # SAVE PART A ONLY -- never persist the Sulabh section / personal date.
    part_a = []
    for ln in out:
        if ln.startswith("# PART B"):
            break
        part_a.append(ln)
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_combo_ab.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(part_a) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
