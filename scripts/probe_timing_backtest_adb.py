"""OFFLINE multi-chart timing back-test ($0, no OpenAI): does a real, dated life
event (marriage / career / death) land in a HIGH-ranked window of the UNCHANGED
timing_ranker's output?

DECISION THIS SERVES: S186 validated the ranker on N=2 charts; this harness
extends the check to N charts from an external data module (adb_charts.CHARTS,
e.g. AA-rated Astro-Databank). MEASUREMENT ONLY: it never edits the ranker or any
production code, and no weight is read from events (events are a CHECK, not a
tuning target).

HIT = the true (containing) antardasha is in the TOP-3 of the IN-HORIZON ranking
(windows overlapping [event_date, +5y], as_of=event_date -- the set a user AT
that date would see). That is a reasonable "did the ranker surface it" bar, NOT
a truth claim. A window the ranker scored 0 is DROPPED from its list; it is
reported explicitly as DROP (and is never a HIT).

    python scripts/probe_timing_backtest_adb.py
"""
from __future__ import annotations

import datetime as _dt
import os
import shutil
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.join(_ROOT, "scripts"))

from expert_pilot import SULABH  # noqa: E402
from agent.chart_calculator import calculate_chart  # noqa: E402
from agent.astro.static_facts import build_static_facts  # noqa: E402
from agent.astro import timing_ranker  # noqa: E402  (UNCHANGED -- read only)

_WINDOW_DATE_FMT = "%d %b %Y"  # the dasha tree's human format, e.g. "28 Jan 2018"
TOP_N = 3  # HIT bar: true window within the top-3 in-horizon ranks

# Harness's OWN choice of classical target houses per event kind (not read from
# the ranker). Marriage/career match the sets the planner emits and the baseline
# probe (scripts/probe_timing_backtest_baseline.py) used. Death uses the 2nd/7th
# maraka houses + the 8th (randhra) per the BPHS longevity convention.
KIND_HOUSES = {
    "marriage": [7, 2, 11],
    "career": [2, 10, 6, 11],
    "death": [8, 2, 7],
}

try:
    from adb_charts import CHARTS  # type: ignore  # noqa: E402
    _SOURCE = "adb_charts"
except ImportError:
    _SOURCE = "PLACEHOLDER (SULABH, baseline-probe events)"
    CHARTS = [{
        "name": SULABH[0], "dob": SULABH[1], "tob": SULABH[2], "place": SULABH[3],
        "rodden": "n/a", "birth_source": "placeholder",
        "events": [
            {"kind": "marriage", "date": "2019-12-01", "desc": "Marriage",
             "source": "baseline probe"},
            {"kind": "career", "date": "2012-02-01", "desc": "First job",
             "source": "baseline probe"},
        ],
    }]


def _parse(s):
    try:
        return _dt.datetime.strptime(str(s).strip(), _WINDOW_DATE_FMT).date()
    except (ValueError, TypeError):
        return None


def _iter_antardashas(chart_facts):
    tree = ((chart_facts.get("dasha_periods") or {}).get("mahadasha_tree")) or []
    for node in tree:
        if not isinstance(node, dict):
            continue
        md = (node.get("mahadasha") or {}).get("lord")
        for ad in node.get("antardashas") or []:
            if isinstance(ad, dict):
                yield (md, ad.get("lord"), ad.get("start"),
                       _parse(ad.get("start")), _parse(ad.get("end")))


def _containing_ad(chart_facts, event_date):
    for md, ad, start_s, start_d, end_d in _iter_antardashas(chart_facts):
        if start_d is None:
            continue
        if start_d <= event_date and (end_d is None or event_date <= end_d):
            return (md, ad, start_s)
    return None


def _same(w, md, ad, start_s):
    return (w.get("md_lord") == md and w.get("ad_lord") == ad
            and w.get("start") == start_s)


def _locate(windows, md, ad, start_s):
    """(rank, score, tie) of the true window; (None, 0.0, None) if DROPPED."""
    idx = next((i for i, w in enumerate(windows) if _same(w, md, ad, start_s)), None)
    if idx is None:
        return None, 0.0, None
    score = windows[idx]["score"]
    return idx + 1, score, sum(1 for x in windows if x["score"] == score)


def _inhorizon_list(windows, event_date):
    horizon_end = timing_ranker._plus_years(
        event_date, timing_ranker.FIVE_YEAR_HORIZON_YEARS)
    return [w for w in windows
            if timing_ranker._overlaps_horizon(w, event_date, horizon_end)]


def _analyse(chart_facts, person, ev):
    kind = str(ev.get("kind", "")).lower()
    houses = KIND_HOUSES.get(kind)
    if houses is None:
        raise ValueError(f"unknown event kind {kind!r}")
    event_date = _dt.date.fromisoformat(ev["date"])
    target = _containing_ad(chart_facts, event_date)
    if target is None:
        raise ValueError("event date outside the dasha tree")
    md, ad, start_s = target
    windows = (timing_ranker.build_timing_ranking(
        chart_facts, houses, as_of=event_date) or {}).get("windows") or []
    rank, score, tie = _locate(windows, md, ad, start_s)
    inh = _inhorizon_list(windows, event_date)
    ih = next((i + 1 for i, w in enumerate(inh) if _same(w, md, ad, start_s)), None)
    top = inh[0] if inh else None
    return {
        "person": person, "kind": kind, "date": ev["date"],
        "window": f"{md}-{ad} {start_s}", "score": score,
        "rank": rank, "n": len(windows), "tie": tie, "ih": ih, "nh": len(inh),
        "hit": ih is not None and ih <= TOP_N,
        "top": (f"{top.get('md_lord')}-{top.get('ad_lord')} {top.get('start')} "
                f"({top.get('score')})") if top else "-",
    }


def main() -> int:
    out = ["# Timing-ranker multi-chart back-test (ADB harness)",
           f"# data source: {_SOURCE}.  Offline, $0, NO OpenAI.",
           f"# HIT = true window in top-{TOP_N} IN-HORIZON ranks (as_of=event date, +5y).",
           "# A 'did the ranker surface it' bar, NOT a truth claim. DROP = scored 0.",
           f"# house map: {KIND_HOUSES}", ""]
    rows, errors = [], []
    for ch in CHARTS:
        person = ch.get("name", "?")
        try:
            chart_facts = build_static_facts(
                calculate_chart(ch["name"], ch["dob"], ch["tob"], ch["place"]))
        except Exception as e:
            errors.append(f"{person}: chart build failed: {type(e).__name__}: {e}")
            continue
        for ev in ch.get("events", []):
            try:
                rows.append(_analyse(chart_facts, person, ev))
            except Exception as e:
                errors.append(f"{person} {ev.get('kind')} {ev.get('date')}: "
                              f"{type(e).__name__}: {e}")

    def _c(x):
        return "DROP" if x is None else x

    out += ["## SUMMARY", "",
            "| person | kind | date | true window | score | full-rank/N | "
            "in-horizon-rank/N | tie | HIT | in-horizon #1 |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['person']} | {r['kind']} | {r['date']} | {r['window']} | "
                   f"{r['score']} | {_c(r['rank'])}/{r['n']} | {_c(r['ih'])}/{r['nh']} | "
                   f"{_c(r['tie'])} | {'HIT' if r['hit'] else 'miss'} | {r['top']} |")
    out.append("")
    hits = sum(1 for r in rows if r["hit"])
    out.append(f"**Overall hit-rate: {hits}/{len(rows)}"
               f"{f' ({100*hits/len(rows):.0f}%)' if rows else ''}**")
    for kind in sorted({r['kind'] for r in rows}):
        ks = [r for r in rows if r["kind"] == kind]
        kh = sum(1 for r in ks if r["hit"])
        drops = sum(1 for r in ks if r["rank"] is None)
        out.append(f"- {kind}: {kh}/{len(ks)} HIT ({drops} DROP)")

    # --- Honest reads (the top-3 bar is trivial when in-horizon N<=3: for N=3
    # every window is "top-3", an AUTOMATIC hit). Report metrics that discriminate.
    strict1 = [r for r in rows if r["ih"] == 1]
    trivial = [r for r in rows if r["nh"] is not None and r["nh"] <= TOP_N]
    disc = [r for r in rows if r["nh"] is not None and r["nh"] > TOP_N]  # N>=4
    disc_hit = sum(1 for r in disc if r["hit"])
    norm = sorted((r["ih"] / r["nh"]) for r in rows
                  if r["ih"] is not None and r["nh"])  # 0=best, 1=worst
    med = norm[len(norm) // 2] if norm else None
    # Chance baseline: if the true window sat at a UNIFORMLY RANDOM in-horizon
    # rank, P(#1)=1/N and P(top-k)=min(k,N)/N. The ranker only has signal if it
    # beats these. Computed over the SAME events so it's apples-to-apples.
    _wn = [r for r in rows if r["nh"]]
    exp_1 = sum(1 / r["nh"] for r in _wn) / len(_wn) if _wn else None
    exp_k = sum(min(TOP_N, r["nh"]) / r["nh"] for r in _wn) / len(_wn) if _wn else None
    exp_k_disc = (sum(min(TOP_N, r["nh"]) / r["nh"] for r in disc) / len(disc)
                  if disc else None)
    out += [
        "",
        "## HONEST READS (guard against the small-N auto-hit)",
        f"- STRICT in-horizon #1 (true window is the top window shown): "
        f"{len(strict1)}/{len(rows)} ({100*len(strict1)/len(rows):.0f}%)"
        + (f"  [chance {100*exp_1:.0f}%]" if exp_1 is not None else ""),
        f"- TRIVIAL hits (in-horizon N<={TOP_N}, so top-{TOP_N} is automatic): "
        f"{len(trivial)}/{len(rows)} -- these inflate the headline.",
        f"- DISCRIMINATING subset (in-horizon N>{TOP_N}, top-{TOP_N} is a real "
        f"filter): {disc_hit}/{len(disc)} HIT "
        f"({100*disc_hit/len(disc):.0f}%)"
        + (f"  [chance {100*exp_k_disc:.0f}%]" if exp_k_disc is not None else "")
        if disc else
        "- DISCRIMINATING subset: none (all events had N<=3).",
        f"- MEDIAN normalized in-horizon rank (0=best window, 1=worst): "
        f"{med:.2f}" if med is not None else "- MEDIAN normalized rank: n/a",
    ]
    if errors:
        out += ["", "## ERRORS (skipped)"] + [f"- {e}" for e in errors]

    text = "\n".join(out)
    print(text)
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = os.path.join(runs, f"{ts}_timing_backtest_adb.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    shutil.copyfile(path, os.path.join(_ROOT, "diagnostics", "latest_run.md"))
    print(f"\n[written: {path}  + diagnostics/latest_run.md]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
