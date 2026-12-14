"""
diagnostics/adb/run_adb_scorecard.py
THE DIAGNOSTIC: where is the timing model WORST vs GOOD, by domain?

Feeds an ADB export through the ingest pipeline and runs the UNCHANGED production
timing_ranker on every AA chart's dated events, then scores each DOMAIN against its
own chance baseline -- so improvement effort can target the weakest domain.

MEASURE ONLY. No weight is read from events (events are a CHECK, not a tuning target,
S186 lock). Reuses scripts/probe_timing_backtest_adb's validated per-event analysis
(_analyse) + honest metrics, with DOMAIN_HOUSES widened to all datable domains.

Chart build bypasses ONLY geocoding (ADB gives lat/lon); every chart is CROSS-CHECKED
against ADB's own jd_ut + Sun/Moon/Asc and QUARANTINED on disagreement (a tz / local-
mean-time or math discrepancy must not silently enter the scorecard).

    python diagnostics/adb/run_adb_scorecard.py [path_to_export]
    # default export: the synthetic fixture (proves the harness); point it at
    # diagnostics/adb/_local/<your_export>.local.json for the real run.

Offline, $0, NO OpenAI.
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

import datetime as _dt
import adb_ingest as I  # type: ignore
import adb_chart as C  # type: ignore
import probe_timing_backtest_adb as H  # type: ignore  # validated helpers + TOP_N
from agent.astro import timing_ranker as TR  # noqa: E402

TOP_N = H.TOP_N
_KARAKA_ON = "--karaka" in sys.argv  # A/B: pass the domain karaka to the ranker


def _analyse_k(facts, person, kind, date_iso):
    """H._analyse, but passes the matter's KARAKA when --karaka is set (S188).
    Same metric keys (ih/nh/rank/hit) so _metrics is unchanged."""
    houses = I.DOMAIN_HOUSES[kind]
    karaka = I.DOMAIN_KARAKA.get(kind) if _KARAKA_ON else None
    event_date = _dt.date.fromisoformat(date_iso)
    tgt = H._containing_ad(facts, event_date)
    if tgt is None:
        raise ValueError("event outside dasha tree")
    md, ad, start_s = tgt
    windows = (TR.build_timing_ranking(facts, houses, as_of=event_date,
                                       karaka=karaka) or {}).get("windows") or []
    rank, score, tie = H._locate(windows, md, ad, start_s)
    inh = H._inhorizon_list(windows, event_date)
    ih = next((i + 1 for i, w in enumerate(inh) if H._same(w, md, ad, start_s)), None)
    return {"person": person, "kind": kind, "date": date_iso, "rank": rank,
            "n": len(windows), "ih": ih, "nh": len(inh),
            "hit": ih is not None and ih <= TOP_N}
# Widen the harness's house map to every datable domain (marriage/career/death are
# already identical to its originals; this adds children/education/health/...).
H.KIND_HOUSES = dict(I.DOMAIN_HOUSES)

# Domains to score, in report order; the "core 5" first.
_ORDER = ["marriage", "career", "children", "education", "death",
          "health", "relocation", "legal"]


def _metrics(rows: list[dict]) -> dict | None:
    """Honest per-domain metrics (guard the small-N auto-hit), same defs as the
    ablation probe: strict#1 vs chance 1/N, disc@3 (in-horizon N>3) vs chance,
    median normalized in-horizon rank (0 best), DROP count."""
    if not rows:
        return None
    n = len(rows)
    strict1 = sum(1 for r in rows if r["ih"] == 1)
    drops = sum(1 for r in rows if r["rank"] is None)
    disc = [r for r in rows if r["nh"] and r["nh"] > TOP_N]
    disc_hit = sum(1 for r in disc if r["hit"])
    norm = sorted((r["ih"] / r["nh"]) for r in rows if r["ih"] is not None and r["nh"])
    med = norm[len(norm) // 2] if norm else None
    mean_norm = (sum(norm) / len(norm)) if norm else None   # rank MOVEMENT (not a threshold)
    _rr = [1.0 / r["ih"] for r in rows if r["ih"]]
    mrr = (sum(_rr) / len(_rr)) if _rr else None             # mean reciprocal rank (higher better)
    wn = [r for r in rows if r["nh"]]
    exp1 = sum(1 / r["nh"] for r in wn) / len(wn) if wn else 0.0
    expk = (sum(min(TOP_N, r["nh"]) / r["nh"] for r in disc) / len(disc)) if disc else None
    return {"n": n, "strict1": strict1, "exp1": exp1, "drops": drops,
            "disc_n": len(disc), "disc_hit": disc_hit, "expk": expk, "med": med,
            "mean_norm": mean_norm, "mrr": mrr,
            "edge": (strict1 / n) - exp1}  # strict#1 lift over chance = the headline


# Accept both AA (birth certificate) and A (accurate, from memory/record). The
# sign-level cross-check oracle quarantines any chart whose Asc/Sun disagrees with
# the source, so an A-rated time that is actually wrong is caught, not trusted.
_ACCEPT_RATINGS = {"AA", "A"}


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_HERE, "fixture_synthetic.json")
    entries = I.load_any(path)
    aa = [e for e in entries if e.rodden.upper() in _ACCEPT_RATINGS and not e.time_unknown]

    rows_by_domain: dict[str, list[dict]] = {k: [] for k in I.DOMAIN_HOUSES}
    quarantined, build_err, no_dasha = [], [], []
    charts_ok = 0

    for e in aa:
        try:
            facts = C.build_facts(e)
            chart = C.build_chart(e)  # for cross-check (cheap; cached ephemeris)
        except Exception as ex:  # noqa: BLE001
            build_err.append(f"{e.name} ({e.adb_id}): {type(ex).__name__}: {ex}")
            continue
        cc = C.cross_check(e, chart)
        if not cc["ok"]:
            quarantined.append(f"{e.name} ({e.adb_id}): {cc['sign_mismatches']} "
                               f"jd_gap={cc['jd_ut_gap_min']:.1f}min"
                               if cc["jd_ut_gap_min"] is not None
                               else f"{e.name} ({e.adb_id}): {cc['sign_mismatches']}")
            continue
        charts_ok += 1
        for ev in e.dated_events():
            try:
                r = _analyse_k(facts, e.name, ev.kind, ev.date_iso)
                rows_by_domain[ev.kind].append(r)
            except Exception as ex:  # noqa: BLE001
                no_dasha.append(f"{e.name} {ev.kind} {ev.date_iso}: "
                                f"{type(ex).__name__}: {ex}")

    out = ["# ADB timing scorecard -- where is the model WORST vs GOOD, by domain?",
           f"# KARAKA term: {('ON (S188: ' + ', '.join(f'{k}={v}' for k, v in I.DOMAIN_KARAKA.items()) + ')') if _KARAKA_ON else 'OFF (baseline)'}",
           f"# export: {os.path.basename(path)}   AA charts: {len(aa)}   "
           f"cross-check OK: {charts_ok}   quarantined: {len(quarantined)}",
           "# strict#1 = true window is the TOP in-horizon window (vs chance 1/N).",
           "# disc@3 = top-3 among in-horizon N>3 events (the non-trivial subset).",
           "# RANK MOVEMENT (primary, per Sulabh -- not just thresholds): mean-norm = mean",
           "#   normalized in-horizon rank (0 best, 1 worst); MRR = mean reciprocal rank (higher",
           "#   better). med.norm = median normalized rank. DROP = scored 0.",
           "# edge = strict#1 rate minus its chance baseline (the headline signal).",
           "",
           "| domain | N events | mean-norm | MRR | strict#1 | edge vs chance | disc@3 (N>3) | med.norm | DROP |",
           "|---|---|---|---|---|---|---|---|---|"]
    scored = []
    for k in _ORDER:
        m = _metrics(rows_by_domain.get(k) or [])
        if not m:
            out.append(f"| {k} | 0 | - | - | - | - | - | - | - |")
            continue
        scored.append((k, m))
        s1 = f"{m['strict1']}/{m['n']} ({100*m['strict1']/m['n']:.0f}%)"
        edge = f"{100*m['edge']:+.0f}pp (chance {100*m['exp1']:.0f}%)"
        dk = (f"{m['disc_hit']}/{m['disc_n']} ({100*m['disc_hit']/m['disc_n']:.0f}% "
              f"vs {100*m['expk']:.0f}%)") if m["disc_n"] else "n/a"
        med = f"{m['med']:.2f}" if m["med"] is not None else "n/a"
        mn = f"{m['mean_norm']:.2f}" if m['mean_norm'] is not None else "n/a"
        mrr = f"{m['mrr']:.2f}" if m['mrr'] is not None else "n/a"
        out.append(f"| {k} | {m['n']} | {mn} | {mrr} | {s1} | {edge} | {dk} | {med} | {m['drops']} |")

    # WEAKEST -> STRONGEST by edge (strict#1 lift over chance); needs enough N to trust.
    ranked = sorted(scored, key=lambda km: km[1]["edge"])
    out += ["", "## WHERE TO FOCUS (domains ranked WORST -> BEST by edge over chance)"]
    if ranked:
        for k, m in ranked:
            trust = "" if m["n"] >= 12 else "  [N too small to trust]"
            out.append(f"- {k}: edge {100*m['edge']:+.0f}pp  (strict#1 "
                       f"{100*m['strict1']/m['n']:.0f}% vs chance {100*m['exp1']:.0f}%, "
                       f"N={m['n']}, {m['drops']} DROP){trust}")
        out.append(f"\n**Weakest domain: {ranked[0][0]}** (lowest edge over chance) "
                   f"-> the place to focus improvement, once N>=~12 per domain makes it trustworthy.")
    else:
        out.append("- (no scored events -- the fixture has few; run on the real export)")

    # distinct sevcodes (escape-hatch report -- shows unmapped ADB codes to refine the map)
    rep = I.distinct_sevcodes(entries)
    unmapped = {c: r for c, r in rep.items() if r["kind"] is None}
    out += ["", "## sevcode COVERAGE (refine the map when codes go UNMAPPED)",
            f"- distinct sevcodes seen: {len(rep)}; UNMAPPED: {len(unmapped)}"]
    for c, r in list(unmapped.items())[:20]:
        out.append(f"  - UNMAPPED x{r['count']}: {c!r}")

    if quarantined:
        out += ["", "## QUARANTINED charts (our math disagrees with ADB -- excluded)"] \
            + [f"- {q}" for q in quarantined[:30]]
    if build_err:
        out += ["", "## BUILD ERRORS"] + [f"- {e}" for e in build_err[:30]]
    if no_dasha:
        out += ["", "## EVENTS SKIPPED (outside dasha tree / analysis error)"] \
            + [f"- {e}" for e in no_dasha[:30]]

    text = "\n".join(out)
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_adb_scorecard.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")  # UTF-8 file written FIRST (console may be cp1252)
    # Safe console echo: Windows cp1252 stdout chokes on non-Latin names (e.g. 'ń').
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    print(f"\n[written: diagnostics/runs/{ts}_adb_scorecard.md]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
