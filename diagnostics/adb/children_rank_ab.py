"""
diagnostics/adb/children_rank_ab.py
End-to-end for CHILDREN, same method as marriage, judged by RANK MOVEMENT (mean-norm +
MRR), not binary thresholds (the earlier Jupiter/D7 children verdicts were on strict#1/
top3 and must be re-judged, per Sulabh).

Vetted levers (BPHS-1 ~#1228: offspring = 5th from JUPITER -> Jupiter putra karaka;
children's divisional = D7 Saptamsa). Cumulative configs over all children events
(as_of = child's birth date), in-horizon + full-lifetime:
  D1-only -> +Jupiter karaka -> +Jupiter+D7 -> +5th-lord (on Jup+D7)
mean-norm (0 best), MRR (higher better); paired vs D1-only (better/worse/same).

    python diagnostics/adb/children_rank_ab.py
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
from agent.astro import varga_significator_facts as VSF  # noqa: E402

_KIND = "children"
_HOUSES = I.DOMAIN_HOUSES[_KIND]      # [2,5,11]
_PRIMARY = 5


def _hlord(chart, h):
    for r in chart.get("house_lord_mapping") or []:
        if r.get("house") == h:
            return r.get("lord")
    return None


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
    rows, per_event = {}, {}
    for e in aa:
        try:
            facts = C.build_facts(e); chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        d7 = VSF.merge_varga_significations(chart, ["D7"])
        l5 = _hlord(chart, _PRIMARY)
        cfgs = [
            ("D1-only", None, None),
            ("+Jupiter karaka", {"Jupiter"}, None),
            ("+Jupiter+D7", {"Jupiter"}, d7),
            ("+5th-lord (Jup+D7)", {"Jupiter"} | ({l5} if l5 else set()), d7),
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

    out = ["# CHILDREN levers by RANK MOVEMENT (D7=Saptamsa, Jupiter=putra karaka)",
           "# mean-norm: rank/N (0 best). MRR higher better. paired vs D1-only.", "",
           "| config | N | mean-norm IH | MRR IH | mean-norm FULL | vs D1-only b/w/s |",
           "|---|---|---|---|---|---|"]
    base_pe = per_event.get("D1-only", {})
    for label in ("D1-only", "+Jupiter karaka", "+Jupiter+D7", "+5th-lord (Jup+D7)"):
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
            if kk in base_pe:
                if vv < base_pe[kk] - 1e-9:
                    b += 1
                elif vv > base_pe[kk] + 1e-9:
                    w += 1
                else:
                    s += 1
        cmp = "-" if label == "D1-only" else f"{b}/{w}/{s}"
        out.append(f"| {label} | {n} | {mn:.3f} | {mrr:.3f} | {mnf:.3f} | {cmp} |")

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_children_rank_ab.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
