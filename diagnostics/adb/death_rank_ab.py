"""
diagnostics/adb/death_rank_ab.py
End-to-end for DEATH, same method as marriage, judged by RANK MOVEMENT (mean-norm +
MRR). Vetted levers (BPHS-1 ~#1228: death = 8th & 12th from SATURN -> Saturn ayu
karaka, ALREADY wired for longevity, S188). What is NOT yet tested: a death VARGA.
Candidate = D30 Trimsamsa (the classical arishta/misfortune chart); D3 Drekkana is a
secondary longevity varga in some texts -- both tested. House set [2,7,8] (maraka 2,7 +
randhra 8). as_of = death date.

CAVEAT: death N=14 on the AA sample -- SMALL; treat any delta as indicative, not firm.
Cumulative configs: D1-only -> +Saturn karaka (=current live) -> +Saturn+D30 -> +Saturn+D3.
mean-norm (0 best), MRR (higher better); paired vs the current-live (+Saturn) config.

    python diagnostics/adb/death_rank_ab.py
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

_KIND = "death"
_HOUSES = I.DOMAIN_HOUSES[_KIND]      # [2,7,8]


def _ranks(facts, date_iso, karaka, extra):
    ev = _dt.date.fromisoformat(date_iso)
    r = TR.build_timing_ranking(facts, _HOUSES, as_of=ev, karaka=karaka,
                                extra_significations=extra) or {}
    w = r.get("windows") or []
    tgt = H._containing_ad(facts, ev)
    if not tgt or not w:
        return None
    full = next((i + 1 for i, x in enumerate(w) if H._same(x, *tgt)), None)
    inh = H._inhorizon_list(w, ev)
    ih = next((i + 1 for i, x in enumerate(inh) if H._same(x, *tgt)), None)
    if ih is None or not inh:
        return None
    return (ih / len(inh), ih, (full / len(w)) if full else 1.0)


def main() -> int:
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]
    sat = hr.karaka_for(["longevity"])    # {Saturn}, already live
    rows, per_event = {}, {}
    for e in aa:
        try:
            facts = C.build_facts(e); chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        d30 = VSF.merge_varga_significations(chart, ["D30"])
        d3 = VSF.merge_varga_significations(chart, ["D3"])
        cfgs = [
            ("D1-only", None, None),
            ("+Saturn karaka (LIVE)", sat, None),
            ("+Saturn+D30", sat, d30),
            ("+Saturn+D3", sat, d3),
        ]
        for ev in e.dated_events():
            if ev.kind != _KIND:
                continue
            ekey = f"{e.adb_id}:{ev.date_iso}"
            for label, k, extra in cfgs:
                m = _ranks(facts, ev.date_iso, (k or None), extra)
                if m is None:
                    continue
                rows.setdefault(label, []).append(m)
                per_event.setdefault(label, {})[ekey] = m[0]

    out = ["# DEATH levers by RANK MOVEMENT (Saturn ayu karaka + D30 Trimsamsa / D3)",
           "# N=14 -- SMALL; indicative only. mean-norm 0 best, MRR higher better.", "",
           "| config | N | mean-norm IH | MRR IH | mean-norm FULL | vs LIVE b/w/s |",
           "|---|---|---|---|---|---|"]
    live_pe = per_event.get("+Saturn karaka (LIVE)", {})
    for label in ("D1-only", "+Saturn karaka (LIVE)", "+Saturn+D30", "+Saturn+D3"):
        data = rows.get(label) or []
        if not data:
            continue
        n = len(data)
        mn = sum(d[0] for d in data) / n
        mrr = sum(1.0 / d[1] for d in data) / n
        mnf = sum(d[2] for d in data) / n
        pe = per_event.get(label, {})
        b = w = s = 0
        for kk, vv in pe.items():
            if kk in live_pe:
                if vv < live_pe[kk] - 1e-9:
                    b += 1
                elif vv > live_pe[kk] + 1e-9:
                    w += 1
                else:
                    s += 1
        cmp = "-" if label == "+Saturn karaka (LIVE)" else f"{b}/{w}/{s}"
        out.append(f"| {label} | {n} | {mn:.3f} | {mrr:.3f} | {mnf:.3f} | {cmp} |")

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_death_rank_ab.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
