"""
diagnostics/adb/varga_ab.py
MEASURE (before wiring live): does merging the matter's DIVISIONAL-chart significators
into the ranker improve the clean domains? marriage<-D9 (navamsa), children<-D7
(saptamsa). A/B: baseline (karaka-on, D1 only, exactly live) vs +varga significators.

Uses the general capability agent.calculations.kp.varga_significators (whole-sign
occupant+owner, merged into the existing significator term -- no new weight). Measure
only; production ranker already accepts extra_significations default-off.

Metric = the in-horizon rank the scorecard uses (as_of=event, +5y), per the realistic
"near when we look" framing. strict#1 / top3 vs chance.

    python diagnostics/adb/varga_ab.py [export]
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
from agent.calculations.kp.varga_significators import compute_varga_significators  # noqa: E402

DOMAIN_VARGA = {"marriage": "D9", "children": "D7"}   # the matters we test here


def _rank_metrics(facts, kind, date_iso, extra):
    houses = I.DOMAIN_HOUSES[kind]
    karaka = hr.karaka_for(["marriage" if kind == "marriage" else kind])
    ev = _dt.date.fromisoformat(date_iso)
    r = TR.build_timing_ranking(facts, houses, as_of=ev, karaka=karaka,
                                extra_significations=extra) or {}
    windows = r.get("windows") or []
    tgt = H._containing_ad(facts, ev)
    if not tgt or not windows:
        return None
    md, ad, start_s = tgt
    inh = H._inhorizon_list(windows, ev)
    ih = next((i + 1 for i, w in enumerate(inh) if H._same(w, md, ad, start_s)), None)
    return (ih, len(inh))


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_HERE, "public_figures.json")
    entries = I.load_any(path)
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]

    agg = {}  # (kind, variant) -> counters
    for e in aa:
        try:
            facts = C.build_facts(e)
            chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        jd = chart["meta"]["jd_ut"]; asc = chart["meta"]["asc_lon_sidereal"]
        varga_sig_cache = {}
        for ev in e.dated_events():
            if ev.kind not in DOMAIN_VARGA:
                continue
            v = DOMAIN_VARGA[ev.kind]
            if v not in varga_sig_cache:
                try:
                    varga_sig_cache[v] = compute_varga_significators(jd, asc, v)
                except Exception:  # noqa: BLE001
                    varga_sig_cache[v] = None
            vsig = varga_sig_cache[v]
            # varga sig -> {planet: {house: tier}} (drop the 'via')
            extra = ({p: {h: d["tier"] for h, d in hm.items()} for p, hm in vsig.items()}
                     if vsig else None)
            for variant, x in (("baseline", None), ("+varga", extra)):
                m = _rank_metrics(facts, ev.kind, ev.date_iso, x)
                if m is None:
                    continue
                ih, nh = m
                c = agg.setdefault((ev.kind, variant),
                                   {"n": 0, "s1": 0, "s3": 0, "exp1": 0.0, "exp3": 0.0})
                c["n"] += 1
                if ih == 1:
                    c["s1"] += 1
                if ih is not None and ih <= 3:
                    c["s3"] += 1
                if nh:
                    c["exp1"] += 1 / nh
                    c["exp3"] += min(3, nh) / nh

    out = ["# Varga-significator A/B (marriage<-D9, children<-D7) -- in-horizon metric",
           f"# export {os.path.basename(path)}  (baseline = live: karaka-on, D1-only)", "",
           "| matter | variant | N | strict#1 | top3 | chance#1 | chance top3 |",
           "|---|---|---|---|---|---|---|"]
    for kind in ("marriage", "children"):
        for variant in ("baseline", "+varga"):
            c = agg.get((kind, variant))
            if not c or not c["n"]:
                continue
            n = c["n"]
            out.append(f"| {kind} | {variant} | {n} | {c['s1']}/{n} ({100*c['s1']/n:.0f}%) | "
                       f"{c['s3']}/{n} ({100*c['s3']/n:.0f}%) | {100*c['exp1']/n:.0f}% | "
                       f"{100*c['exp3']/n:.0f}% |")
    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_varga_ab.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
