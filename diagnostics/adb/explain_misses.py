"""
diagnostics/adb/explain_misses.py
DIAGNOSE (before prescribing): WHY does the ranker miss on a clean domain?

For each event in a domain, show the TRUE (containing) antardasha's rank + score +
why, next to the TOP-ranked window's score + why, and tally what the higher-ranked
windows systematically HAVE that the true window LACKS (a transit hit, MD support, a
stronger KP significator tier, higher Shadbala capacity). That pattern is the lever --
which we then match to a VETTED source mechanism before changing any code (the S186/
S187 method). Measure only; production + ranker untouched.

    python diagnostics/adb/explain_misses.py [marriage|death|children|...] [export]
"""
from __future__ import annotations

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

H.KIND_HOUSES = dict(I.DOMAIN_HOUSES)


def _win(w):
    return (w.get("md_lord"), w.get("ad_lord"), w.get("start"))


def main() -> int:
    domain = sys.argv[1] if len(sys.argv) > 1 else "marriage"
    path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(_HERE, "public_figures.json")
    houses = I.DOMAIN_HOUSES[domain]
    entries = I.load_any(path)
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]

    print(f"# WHY misses on {domain!r}  (houses {houses})  export {os.path.basename(path)}")
    print("# true = containing antardasha; top = #1 in-horizon window the native would see.\n")
    # tallies of what the TOP window has that the TRUE window lacks (only for misses)
    lacks = {"transit_sat": 0, "transit_jup": 0, "md_support": 0,
             "more_sig_houses": 0, "higher_strength": 0}
    misses = 0
    scored = 0
    for e in aa:
        try:
            facts = C.build_facts(e)
            chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        for ev in e.dated_events():
            if ev.kind != domain:
                continue
            r = TR.build_timing_ranking(facts, houses, as_of=None) or {}
            # as_of = event date for the in-horizon set the native would see
            import datetime as _dt
            r = TR.build_timing_ranking(
                facts, houses, as_of=_dt.date.fromisoformat(ev.date_iso)) or {}
            windows = r.get("windows") or []
            if not windows:
                continue
            tgt = H._containing_ad(facts, _dt.date.fromisoformat(ev.date_iso))
            if not tgt:
                continue
            md, ad, start_s = tgt
            inh = H._inhorizon_list(windows, _dt.date.fromisoformat(ev.date_iso))
            if not inh:
                continue
            scored += 1
            true_w = next((w for w in windows if _win(w) == (md, ad, start_s)), None)
            ih_rank = next((i + 1 for i, w in enumerate(inh) if _win(w) == (md, ad, start_s)), None)
            top = inh[0]
            is_miss = ih_rank != 1
            if is_miss and true_w:
                misses += 1
                if top.get("transit_hits") and not true_w.get("transit_hits"):
                    lacks["transit_sat"] += 1
                if top.get("jupiter_hits") and not true_w.get("jupiter_hits"):
                    lacks["transit_jup"] += 1
                if top.get("md_supports") and not true_w.get("md_supports"):
                    lacks["md_support"] += 1
                if len(top.get("sig_hits") or []) > len(true_w.get("sig_hits") or []):
                    lacks["more_sig_houses"] += 1
                if (top.get("score") or 0) > (true_w.get("score") or 0):
                    # strength proxy: compare the Shadbala note presence in why
                    if "capacity x1.5" in (top.get("why") or "") and "capacity x1.5" not in (true_w.get("why") or ""):
                        lacks["higher_strength"] += 1
            tr_score = true_w.get("score") if true_w else None
            tr_why = (true_w.get("why") if true_w else "") or ""
            print(f"[{e.name} {ev.date_iso}] true {md}-{ad} rank {ih_rank}/{len(inh)} "
                  f"score {tr_score} | top {top.get('md_lord')}-{top.get('ad_lord')} "
                  f"score {top.get('score')}")
            if is_miss:
                print(f"    true.why: {tr_why}")
                print(f"    top.why : {top.get('why')}")
    print(f"\n# {domain}: {scored} events, {misses} where true != #1.")
    print("# Of those misses, the TOP window had, which the TRUE lacked:")
    for k, v in lacks.items():
        print(f"#   {k}: {v}/{misses}" + (f" ({100*v/misses:.0f}%)" if misses else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
