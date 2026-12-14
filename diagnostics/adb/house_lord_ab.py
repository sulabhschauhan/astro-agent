"""
diagnostics/adb/house_lord_ab.py
MEASURE (before wiring): does adding the matter's PRIMARY-HOUSE LORD as a prime timer
help? The house lord is co-equal with the natural karaka (Phaladeepika Adh.X Sl.14;
BPHS-1 ~#1228 "the lord is equally important"), so it goes into the SAME karaka set
the ranker already rewards -- no new weight, chart-derived rather than fixed.

A/B is INCREMENTAL on the current LIVE config (karaka Venus for marriage / Saturn for
death, + D9 significators for marriage):
  baseline = live                       vs   +house-lord = live + primary-house lord
Primary house: marriage->7, death->8. The lord is read from the chart's
house_lord_mapping. In-horizon metric (as_of=event, +5y), strict#1 / top3 vs chance.

    python diagnostics/adb/house_lord_ab.py [export]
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

PRIMARY_HOUSE = {"marriage": 7, "death": 8}       # the matter's own bhava


def _house_lord(chart, house):
    for row in chart.get("house_lord_mapping") or []:
        if row.get("house") == house:
            return row.get("lord")
    return None


def _metrics(facts, kind, date_iso, karaka, extra):
    houses = I.DOMAIN_HOUSES[kind]
    ev = _dt.date.fromisoformat(date_iso)
    r = TR.build_timing_ranking(facts, houses, as_of=ev, karaka=karaka,
                                extra_significations=extra) or {}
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
        raw = chart
        for ev in e.dated_events():
            if ev.kind not in PRIMARY_HOUSE:
                continue
            dom = "marriage" if ev.kind == "marriage" else "longevity"
            base_k = hr.karaka_for([dom]) or set()
            lord = _house_lord(chart, PRIMARY_HOUSE[ev.kind])
            plus_k = set(base_k) | ({lord} if lord else set())
            extra = VSF.merge_varga_significations(raw, hr.varga_for([dom]))
            for variant, k in (("baseline", base_k), ("+house-lord", plus_k)):
                m = _metrics(facts, ev.kind, ev.date_iso, k or None, extra)
                if m is None:
                    continue
                ih, nh = m
                c = agg.setdefault((ev.kind, variant),
                                   {"n": 0, "s1": 0, "s3": 0, "e1": 0.0, "e3": 0.0})
                c["n"] += 1
                c["s1"] += 1 if ih == 1 else 0
                c["s3"] += 1 if (ih and ih <= 3) else 0
                if nh:
                    c["e1"] += 1 / nh; c["e3"] += min(3, nh) / nh

    out = ["# House-lord-as-timer A/B (marriage=7th lord, death=8th lord) incremental on live",
           f"# export {os.path.basename(path)}  (baseline = live: karaka + D9-marriage)", "",
           "| matter | variant | N | strict#1 | top3 | chance#1 | chance top3 |",
           "|---|---|---|---|---|---|---|"]
    for kind in ("marriage", "death"):
        for variant in ("baseline", "+house-lord"):
            c = agg.get((kind, variant))
            if not c or not c["n"]:
                continue
            n = c["n"]
            out.append(f"| {kind} | {variant} | {n} | {c['s1']}/{n} ({100*c['s1']/n:.0f}%) | "
                       f"{c['s3']}/{n} ({100*c['s3']/n:.0f}%) | {100*c['e1']/n:.0f}% | "
                       f"{100*c['e3']/n:.0f}% |")
    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_house_lord_ab.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
