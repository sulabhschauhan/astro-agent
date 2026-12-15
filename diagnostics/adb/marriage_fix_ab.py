"""
diagnostics/adb/marriage_fix_ab.py   (S189)

TRY the LOCK-COMPLIANT, SOURCED fixes for the marriage ranking anti-signal, on the
HONEST measure (age-plausible set + bootstrap CI vs chance). Measure-only; no prod change.

The diagnosis (whitebox_marriage + eval_plausible): the ranker scores the AD lord's
COUNT of {2,7,11} co-equally (breadth bias, corr -0.46) and weights NODE significations
weakest (0.25) though KP says nodes are the STRONGEST (first preference, KP Readers
l.4117). The vetted method is 7th-PRINCIPAL (KP-P3 l.740; Phaladeepika Adh.X Sl.13 uses
only the 7th), not a house tally.

Configs tested (all vs the SAME per-event chance baseline on the plausible 16-75 set):
  base        : flat {2,7,11}            -- current behaviour
  7th-primary : {7:1.0, 2:0.5, 11:0.5}   -- 7th principal, 2/11 supporting
  7th-only    : {7:1.0}                   -- pure primary (max de-breadth)
  node-strong : flat, but node sig weight 0.25 -> 1.0 (KP "nodes strongest")
  7primary+node: 7th-primary + node-strong
  (karaka/varga OFF throughout -- isolate the house/node effect from S188 levers)

node-strong is simulated by monkeypatching timing_ranker._TIER_WEIGHT_NODE (measure
only; production untouched).

    python diagnostics/adb/marriage_fix_ab.py
"""
from __future__ import annotations

import datetime as _dt
import os
import random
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

LO, HI = 16, 75
CONFIGS = [
    ("base flat [2,7,11]", {2: 1.0, 7: 1.0, 11: 1.0}, 0.25),
    ("7th-primary {7:1,2:.5,11:.5}", {7: 1.0, 2: 0.5, 11: 0.5}, 0.25),
    ("7th-only {7:1}", {7: 1.0}, 0.25),
    ("node-strong (flat, node wt 1.0)", {2: 1.0, 7: 1.0, 11: 1.0}, 1.0),
    ("7primary + node-strong", {7: 1.0, 2: 0.5, 11: 0.5}, 1.0),
]


def _overlaps(w, lo, hi):
    s = H._parse(w.get("start")); e = H._parse(w.get("end"))
    return s is not None and s <= hi and (e is None or e >= lo)


def _chance(n):
    return ((n + 1) / (2 * n), sum(1.0 / i for i in range(1, n + 1)) / n) if n else (None, None)


def _boot(ds, B=5000):
    if not ds:
        return None
    n = len(ds); m = []
    for _ in range(B):
        m.append(sum(ds[random.randrange(n)] for _ in range(n)) / n)
    m.sort()
    return sum(ds) / n, m[int(0.025 * B)], m[int(0.975 * B)]


def main() -> int:
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]
    # pre-build facts once
    charts = []
    for e in aa:
        if not e.dob_iso:
            continue
        try:
            facts = C.build_facts(e); chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        evs = [ev for ev in e.dated_events() if ev.kind == "marriage"]
        if evs:
            charts.append((e, facts, evs))

    saved_node = TR._TIER_WEIGHT_NODE
    rows = {}
    for label, weights, nodew in CONFIGS:
        TR._TIER_WEIGHT_NODE = nodew
        data = []
        for e, facts, evs in charts:
            by = _dt.date.fromisoformat(e.dob_iso)
            lo = _dt.date(by.year + LO, by.month, min(by.day, 28))
            hi = _dt.date(by.year + HI, by.month, min(by.day, 28))
            for ev in evs:
                evd = _dt.date.fromisoformat(ev.date_iso)
                tgt = H._containing_ad(facts, evd)
                if not tgt:
                    continue
                md, ad, ss = tgt
                r = TR.build_timing_ranking(facts, weights, as_of=evd) or {}
                w = r.get("windows") or []
                plaus = [x for x in w if _overlaps(x, lo, hi)]
                idx = next((i for i, x in enumerate(plaus) if H._same(x, md, ad, ss)), None)
                if idx is None or not plaus:
                    continue
                n = len(plaus); rk = idx + 1
                cm, cr = _chance(n)
                data.append((rk / n, rk, cm, cr))
        rows[label] = data
    TR._TIER_WEIGHT_NODE = saved_node

    out = ["# MARRIAGE lock-compliant fixes on the HONEST (plausible 16-75) measure (S189)",
           "# base config (no karaka/varga). mean-norm 0 best; want ranker<chance & MRR>chance.",
           "",
           "| config | N | ranker mn | chance mn | ranker MRR | chance MRR "
           "| mn delta [95% CI] | MRR delta [95% CI] | verdict |",
           "|---|---|---|---|---|---|---|---|---|"]
    for label, _, _ in CONFIGS:
        d = rows[label]
        if not d:
            continue
        n = len(d)
        mn = sum(x[0] for x in d) / n
        mrr = sum(1.0 / x[1] for x in d) / n
        cmn = sum(x[2] for x in d) / n
        cmr = sum(x[3] for x in d) / n
        dn = _boot([x[0] - x[2] for x in d])
        dm = _boot([(1.0 / x[1]) - x[3] for x in d])
        sig = (dn and dn[2] < 0) or (dm and dm[1] > 0)
        verdict = "BEATS chance" if sig else "= chance"
        out.append(f"| {label} | {n} | {mn:.3f} | {cmn:.3f} | {mrr:.3f} | {cmr:.3f} "
                   f"| {dn[0]:+.3f}[{dn[1]:+.3f},{dn[2]:+.3f}] "
                   f"| {dm[0]:+.3f}[{dm[1]:+.3f},{dm[2]:+.3f}] | {verdict} |")

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_marriage_fix_ab.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
