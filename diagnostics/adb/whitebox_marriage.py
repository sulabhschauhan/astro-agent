"""
diagnostics/adb/whitebox_marriage.py  (S189 -- LAYER-FIRST white-box)

The corrected measure + bootstrap showed marriage timing is at/below chance and the
true window's TOP-rank placement (MRR) is SIGNIFICANTLY WORSE than chance. That is an
anti-signal, not noise -> the RANKING METHODOLOGY is doing something wrong. The scoring
(timing_ranker.rank_windows) is additive over signified target houses:
    sig_score = W_SIG * strength * SUM over signified houses of (weight * tier)
so a lord signifying 2+7+11 scores ~3x a lord signifying only the 7th -- BREADTH beats
the PRIMARY trigger. This script quantifies that on the AA marriage sample:

  - true_nh   = # of target houses (of 2,7,11) the TRUE window's AD lord signifies
  - top_nh    = # the TOP-ranked plausible window's AD lord signifies
  - rank corr = do higher-house-count windows systematically rank higher (Spearman-ish)?

Plus 3 concrete worked charts (true window vs the windows out-ranking it).
MEASURE-ONLY. base config (no karaka/varga) to isolate the pure significator effect.

    python diagnostics/adb/whitebox_marriage.py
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

_HOUSES = I.DOMAIN_HOUSES["marriage"]   # [2,7,11]
LO, HI = 16, 75


def _overlaps(w, lo, hi):
    s = H._parse(w.get("start")); e = H._parse(w.get("end"))
    return s is not None and s <= hi and (e is None or e >= lo)


def main() -> int:
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]
    true_nh, top_nh = [], []
    n_top_broader = 0            # top plausible window signifies MORE houses than true
    n_total = 0
    # rank vs house-count: collect (nhouses, norm_rank) across ALL plausible windows
    pairs = []
    examples = []

    for e in aa:
        if not e.dob_iso:
            continue
        try:
            facts = C.build_facts(e)
        except Exception:  # noqa: BLE001
            continue
        try:
            chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        by = _dt.date.fromisoformat(e.dob_iso)
        lo = _dt.date(by.year + LO, by.month, min(by.day, 28))
        hi = _dt.date(by.year + HI, by.month, min(by.day, 28))
        for ev in e.dated_events():
            if ev.kind != "marriage":
                continue
            evd = _dt.date.fromisoformat(ev.date_iso)
            tgt = H._containing_ad(facts, evd)
            if not tgt:
                continue
            md, ad, start_s = tgt
            r = TR.build_timing_ranking(facts, _HOUSES, as_of=evd) or {}
            windows = r.get("windows") or []
            plaus = [w for w in windows if _overlaps(w, lo, hi)]
            if not plaus:
                continue
            npl = len(plaus)
            for i, w in enumerate(plaus):
                pairs.append((len(w.get("sig_hits") or []), (i + 1) / npl))
            tw = next((w for w in plaus if H._same(w, md, ad, start_s)), None)
            if tw is None:
                continue
            trank = plaus.index(tw) + 1
            tnh = len(tw.get("sig_hits") or [])
            topw = plaus[0]
            tonh = len(topw.get("sig_hits") or [])
            true_nh.append(tnh); top_nh.append(tonh)
            n_total += 1
            if tonh > tnh:
                n_top_broader += 1
            if len(examples) < 3 and trank > npl * 0.3:   # a clearly-buried true window
                examples.append((e.name, ev.date_iso, trank, npl, tw, plaus[:3]))

    # Spearman-ish: correlation of (nhouses, norm_rank). Negative => more houses -> better
    # (lower) rank -> BREADTH BIAS. Use simple Pearson on ranks of the two columns.
    def _pearson(xs, ys):
        n = len(xs)
        if n < 3:
            return None
        mx = sum(xs) / n; my = sum(ys) / n
        cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        vx = sum((x - mx) ** 2 for x in xs) ** 0.5
        vy = sum((y - my) ** 2 for y in ys) ** 0.5
        return cov / (vx * vy) if vx and vy else None

    corr = _pearson([p[0] for p in pairs], [p[1] for p in pairs])

    out = ["# WHITE-BOX: marriage ranking -- does BREADTH (house count) bury the trigger?",
           f"# {n_total} marriage events, base config (no karaka/varga).", "",
           f"- mean target-houses signified by the TRUE window's AD lord:  {sum(true_nh)/max(len(true_nh),1):.2f}",
           f"- mean target-houses signified by the TOP-ranked window's lord: {sum(top_nh)/max(len(top_nh),1):.2f}",
           f"- TOP window signifies MORE houses than the true window: {n_top_broader}/{n_total} "
           f"({100*n_top_broader/max(n_total,1):.0f}%)",
           f"- corr(house-count, normalized-rank) over all plausible windows: "
           f"{corr:.3f}  (negative = more houses -> better rank = BREADTH BIAS)",
           "",
           "## Worked examples (true window is buried; what out-ranks it)"]
    for name, d, trank, npl, tw, top3 in examples:
        out.append(f"\n### {name}  married {d} -- true window ranked #{trank} of {npl} plausible")
        out.append(f"  TRUE: {tw['md_lord']}-{tw['ad_lord']} score={tw['score']} "
                   f"sig_hits={tw.get('sig_hits')}  ({tw.get('why')})")
        for j, w in enumerate(top3):
            out.append(f"  #{j+1}:  {w['md_lord']}-{w['ad_lord']} score={w['score']} "
                       f"sig_hits={w.get('sig_hits')}")

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_whitebox_marriage.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
