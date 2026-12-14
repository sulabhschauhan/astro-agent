"""
diagnostics/adb/moon_karaka_ab.py
MEASURE (before wiring): add the MOON as a secondary marriage karaka (Phaladeepika
Adh.X Sl.14 names "Venus and the Moon" as the marriage timers). It's just another
member of the marriage karaka set -- no new mechanism. Incremental A/B on the LIVE
config (karaka Venus + D9 significators):
  baseline = karaka {Venus}        vs   +Moon = karaka {Venus, Moon}   (both + D9)
In-horizon metric (as_of=event, +5y), strict#1 / top3 vs chance.

    python diagnostics/adb/moon_karaka_ab.py [export]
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


def _metrics(facts, date_iso, karaka, extra):
    ev = _dt.date.fromisoformat(date_iso)
    r = TR.build_timing_ranking(facts, I.DOMAIN_HOUSES["marriage"], as_of=ev,
                                karaka=karaka, extra_significations=extra) or {}
    windows = r.get("windows") or []
    tgt = H._containing_ad(facts, ev)
    if not tgt or not windows:
        return None
    inh = H._inhorizon_list(windows, ev)
    ih = next((i + 1 for i, w in enumerate(inh) if H._same(w, *tgt)), None)
    return (ih, len(inh))


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_HERE, "public_figures.json")
    entries = I.load_any(path)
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
        base_k = hr.karaka_for(["marriage"]) or set()
        for variant, k in (("baseline {Venus}", base_k),
                           ("+Moon {Venus,Moon}", set(base_k) | {"Moon"})):
            for ev in e.dated_events():
                if ev.kind != "marriage":
                    continue
                m = _metrics(facts, ev.date_iso, k or None, extra)
                if m is None:
                    continue
                ih, nh = m
                c = agg.setdefault(variant, {"n": 0, "s1": 0, "s3": 0, "e1": 0.0, "e3": 0.0})
                c["n"] += 1
                c["s1"] += 1 if ih == 1 else 0
                c["s3"] += 1 if (ih and ih <= 3) else 0
                if nh:
                    c["e1"] += 1 / nh; c["e3"] += min(3, nh) / nh

    out = ["# Moon-secondary-karaka A/B (marriage) incremental on live (karaka Venus + D9)",
           f"# export {os.path.basename(path)}", "",
           "| variant | N | strict#1 | top3 | chance#1 | chance top3 |",
           "|---|---|---|---|---|---|"]
    for variant in ("baseline {Venus}", "+Moon {Venus,Moon}"):
        c = agg.get(variant)
        if not c or not c["n"]:
            continue
        n = c["n"]
        out.append(f"| {variant} | {n} | {c['s1']}/{n} ({100*c['s1']/n:.0f}%) | "
                   f"{c['s3']}/{n} ({100*c['s3']/n:.0f}%) | {100*c['e1']/n:.0f}% | "
                   f"{100*c['e3']/n:.0f}% |")
    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_moon_karaka_ab.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
