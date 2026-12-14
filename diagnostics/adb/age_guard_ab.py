"""
diagnostics/adb/age_guard_ab.py
TEST-ONLY: how much does the INTERPRETER's age-plausibility filtering buy us?

Production keeps age-plausibility in the interpreter (S185: DOB + today are already
fed; the LLM drops age-implausible windows). This probe SIMULATES that filter in the
test harness ("act as the interpreter") and measures the marriage/death ranking
accuracy WITH vs WITHOUT it on the FULL-lifetime ranking -- so we see the ceiling the
age guard alone reaches before building any new mechanism (D9, etc.). No production
code changes; the age band here is a TEST stand-in for the LLM's common-sense judgement,
NOT a hardcoded production rule.

Metric per event (full-lifetime ranking, karaka-on, as the live ranker produces):
  rank of the TRUE (containing) antardasha among ALL scored windows        [raw]
  vs among only the AGE-PLAUSIBLE survivors (+ before a known death)       [guarded]
strict#1 = true window is #1; top3 = true in the top 3. Chance = 1/N and 3/N over the
SAME survivor counts, so the comparison is apples-to-apples.

    python diagnostics/adb/age_guard_ab.py [export]
"""
from __future__ import annotations

import datetime as _dt
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
for p in (_ROOT, _HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import adb_ingest as I  # type: ignore
import adb_chart as C  # type: ignore
from agent.astro import timing_ranker as TR  # noqa: E402
from agent.astro import house_roles as hr  # noqa: E402

# TEST stand-in for the interpreter's common-sense age judgement (NOT production).
# Generous bands so real late/early events survive (Eastwood married at 65, Taylor at
# 59). Upper life cap 100 applies to all. These are the LLM's job in production.
AGE_BAND = {"marriage": (16, 75), "children": (16, 55), "death": (0, 100)}


def _age(dob_iso, start):
    ws = TR._parse_window_date(start)
    return None if ws is None else (ws - _dt.date.fromisoformat(dob_iso)).days / 365.25


def _rank_of(windows, md, ad, start):
    for i, w in enumerate(windows):
        if (w.get("md_lord"), w.get("ad_lord"), w.get("start")) == (md, ad, start):
            return i + 1
    return None


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_HERE, "public_figures.json")
    entries = I.load_any(path)
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]

    agg = {}  # kind -> dict of counters
    for e in aa:
        if not e.dob_iso:
            continue
        try:
            facts = C.build_facts(e)
            chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        death_age = None
        d = next((ev.date_iso for ev in e.events if ev.kind == "death" and ev.date_iso), None)
        if d:
            death_age = (_dt.date.fromisoformat(d) - _dt.date.fromisoformat(e.dob_iso)).days / 365.25
        for ev in e.dated_events():
            if ev.kind not in AGE_BAND:
                continue
            lo, hi = AGE_BAND[ev.kind]
            karaka = hr.karaka_for(["marriage" if ev.kind == "marriage"
                                    else "longevity" if ev.kind == "death" else ev.kind])
            houses = I.DOMAIN_HOUSES[ev.kind]
            r = TR.build_timing_ranking(facts, houses, karaka=karaka) or {}
            allw = r.get("windows") or []
            if not allw:
                continue
            ev_date = _dt.date.fromisoformat(ev.date_iso)
            tgt = None
            for w in allw:
                st = TR._parse_window_date(w["start"]); en = TR._parse_window_date(w.get("end"))
                if st and st <= ev_date and (en is None or ev_date <= en):
                    tgt = (w["md_lord"], w["ad_lord"], w["start"]); break
            if not tgt:
                continue
            # age-guarded survivors: age band + before known death cap
            def ok(w):
                a = _age(e.dob_iso, w["start"])
                if a is None or not (lo <= a <= hi):
                    return False
                cap = min(hi, death_age) if death_age is not None else hi
                return a <= cap
            guarded = [w for w in allw if ok(w)]
            raw_rank = _rank_of(allw, *tgt)
            g_rank = _rank_of(guarded, *tgt)
            c = agg.setdefault(ev.kind, {"n": 0, "raw1": 0, "raw3": 0, "g1": 0, "g3": 0,
                                         "raw_n": 0, "g_n": 0, "dropped_true": 0})
            c["n"] += 1
            c["raw_n"] += len(allw); c["g_n"] += len(guarded)
            if raw_rank == 1:
                c["raw1"] += 1
            if raw_rank and raw_rank <= 3:
                c["raw3"] += 1
            if g_rank is None:
                c["dropped_true"] += 1   # the age guard wrongly dropped the true window
            else:
                if g_rank == 1:
                    c["g1"] += 1
                if g_rank <= 3:
                    c["g3"] += 1

    out = ["# Age-guard A/B (TEST sim of the interpreter's S185 age-filtering)",
           f"# export {os.path.basename(path)}  bands {AGE_BAND}  (TEST stand-in, not prod)",
           "# raw = full-lifetime rank; guarded = rank among age-plausible survivors.",
           "",
           "| matter | N | raw strict#1 | guarded strict#1 | raw top3 | guarded top3 | true dropped by guard |",
           "|---|---|---|---|---|---|---|"]
    for k in ("marriage", "death", "children"):
        c = agg.get(k)
        if not c or not c["n"]:
            out.append(f"| {k} | 0 | - | - | - | - | - |"); continue
        n = c["n"]
        out.append(f"| {k} | {n} | {c['raw1']}/{n} ({100*c['raw1']/n:.0f}%) | "
                   f"{c['g1']}/{n} ({100*c['g1']/n:.0f}%) | "
                   f"{c['raw3']}/{n} ({100*c['raw3']/n:.0f}%) | "
                   f"{c['g3']}/{n} ({100*c['g3']/n:.0f}%) | {c['dropped_true']} |")
    out.append("")
    out.append("# avg windows: raw vs age-guarded (the guard shrinks the candidate set):")
    for k in ("marriage", "death", "children"):
        c = agg.get(k)
        if c and c["n"]:
            out.append(f"#   {k}: {c['raw_n']/c['n']:.0f} -> {c['g_n']/c['n']:.0f} windows")

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_age_guard_ab.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
