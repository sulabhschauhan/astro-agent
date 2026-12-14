"""
diagnostics/adb/rank_metrics_ab.py
Re-judge every marriage lever by RANK MOVEMENT, not just strict#1 / top3 thresholds
(Sulabh's point: a lever that moves the true window 8->4 is real improvement a binary
metric misses). For each cumulative config, over all marriage events:
  - mean NORMALIZED rank (rank/N; 0=best, 1=worst) -- IN-HORIZON and FULL-lifetime
  - MRR (mean of 1/rank) -- higher = the true window sits higher on average
  - vs the live config (Venus+D9): paired improved / worsened / unchanged counts
Lower mean-norm + higher MRR = genuinely better ranking, even with no threshold flip.

    python diagnostics/adb/rank_metrics_ab.py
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
from agent.chart_calculator import SIGN_LORDS, SIGNS  # noqa: E402

_CODE = {"Su": "Sun", "Mo": "Moon", "Ma": "Mars", "Me": "Mercury",
         "Ju": "Jupiter", "Ve": "Venus", "Sa": "Saturn", "Ra": "Rahu", "Ke": "Ketu"}


def _hlord(chart, h):
    for r in chart.get("house_lord_mapping") or []:
        if r.get("house") == h:
            return r.get("lord")
    return None


def _vivaha(chart):
    pp = chart.get("planetary_positions") or {}; m = chart.get("meta") or {}; bd = chart.get("birth_details") or {}
    try:
        pts = {c: float(pp[n]["longitude"]) % 360.0 for c, n in _CODE.items()}
        pts["La"] = float(m["asc_lon_sidereal"]) % 360.0
        lon = compute_sahams(pts, _is_night(float(m["jd_ut"]), float(bd["lat"]), float(bd["lon"]))).get("Vivaha")
        return SIGN_LORDS[SIGNS[int(lon / 30) % 12]] if lon is not None else None
    except Exception:  # noqa: BLE001
        return None


def _ranks(facts, date_iso, karaka, extra):
    """(normalized in-horizon rank, in-horizon raw rank, normalized full rank)."""
    ev = _dt.date.fromisoformat(date_iso)
    r = TR.build_timing_ranking(facts, I.DOMAIN_HOUSES["marriage"], as_of=ev,
                                karaka=karaka, extra_significations=extra) or {}
    windows = r.get("windows") or []
    tgt = H._containing_ad(facts, ev)
    if not tgt or not windows:
        return None
    full_rank = next((i + 1 for i, w in enumerate(windows) if H._same(w, *tgt)), None)
    inh = H._inhorizon_list(windows, ev)
    ih = next((i + 1 for i, w in enumerate(inh) if H._same(w, *tgt)), None)
    if ih is None or not inh:
        return None
    return (ih / len(inh), ih, (full_rank / len(windows)) if full_rank else 1.0)


def main() -> int:
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]

    # cumulative configs (karaka set, use_d9)
    def configs(chart):
        l7 = _hlord(chart, 7); sl = _vivaha(chart)
        return [
            ("D1-only (pre-S188)", None, False),
            ("+Venus", {"Venus"}, False),
            ("+Venus+D9 (LIVE)", {"Venus"}, True),
            ("LIVE +Moon", {"Venus", "Moon"}, True),
            ("LIVE +7th-lord", {"Venus"} | ({l7} if l7 else set()), True),
            ("LIVE +VivahaSaham", {"Venus"} | ({sl} if sl else set()), True),
            ("LIVE +ALL", {"Venus", "Moon"} | ({l7} if l7 else set()) | ({sl} if sl else set()), True),
        ]

    rows = {}   # label -> list of (norm_ih, ih, norm_full), aligned per event across configs
    per_event = {}   # label -> {event_key: norm_ih} for paired vs LIVE
    for e in aa:
        try:
            facts = C.build_facts(e); chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        d9 = VSF.merge_varga_significations(chart, hr.varga_for(["marriage"]))
        for ev in e.dated_events():
            if ev.kind != "marriage":
                continue
            ekey = f"{e.adb_id}:{ev.date_iso}"
            for label, k, use_d9 in configs(chart):
                m = _ranks(facts, ev.date_iso, (k or None), d9 if use_d9 else None)
                if m is None:
                    continue
                rows.setdefault(label, []).append(m)
                per_event.setdefault(label, {})[ekey] = m[0]

    out = ["# Marriage levers judged by RANK MOVEMENT (not just strict#1/top3)",
           "# mean-norm: rank/N averaged (0 best, 1 worst). MRR: mean 1/rank (higher better).", "",
           "| config | N | mean-norm IH | MRR IH | mean-norm FULL | vs LIVE: better/worse/same |",
           "|---|---|---|---|---|---|"]
    live_pe = per_event.get("+Venus+D9 (LIVE)", {})
    order = ["D1-only (pre-S188)", "+Venus", "+Venus+D9 (LIVE)", "LIVE +Moon",
             "LIVE +7th-lord", "LIVE +VivahaSaham", "LIVE +ALL"]
    for label in order:
        data = rows.get(label) or []
        if not data:
            continue
        n = len(data)
        mn_ih = sum(d[0] for d in data) / n
        mrr = sum(1.0 / d[1] for d in data) / n
        mn_full = sum(d[2] for d in data) / n
        pe = per_event.get(label, {})
        better = worse = same = 0
        for k, v in pe.items():
            if k in live_pe:
                if v < live_pe[k] - 1e-9:
                    better += 1
                elif v > live_pe[k] + 1e-9:
                    worse += 1
                else:
                    same += 1
        cmp = "-" if label == "+Venus+D9 (LIVE)" else f"{better}/{worse}/{same}"
        out.append(f"| {label} | {n} | {mn_ih:.3f} | {mrr:.3f} | {mn_full:.3f} | {cmp} |")

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_rank_metrics_ab.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
