"""Same-facts A/B for the NEW fact classes shipped this session (A1/A3/A4a).

ISOLATION: for each (public chart x question), build TWO fact blocks that differ
ONLY by the new keys -- ON (full) vs OFF (bhava_bala + current_transits +
special_lagnas stripped) -- render both via pipeline._fact_block, and (with
--run) call interpret_expert on each with the SAME (empty) verses, same model,
same question. The ONLY variable is the presence of the new facts, so any answer
delta is attributable to them. Verses are held empty in BOTH arms on purpose:
this isolates the fact-block effect (the S197 same-facts method, applied to the
fact block instead of the prompt). as_of is PINNED so A3 is reproducible.

WHAT TO JUDGE (human, no oracle -- fidelity-not-truth):
  1. HELP -- does ON use the new fact sensibly where relevant (house strength /
     wealth points / current climate)?
  2. NO MISUSE AS TIMING (A3 risk, S187) -- on the marriage-timing question,
     does ON respect "current transits are NOT for timing", or wrongly treat a
     current transit as a timing signal?
  3. NO REGRESSION / NO DISTRACTION -- on an unrelated question, does ON stay
     as good as OFF and not drag in irrelevant transit/wealth/house chatter?

COST: --run makes 2 interpreter calls per (chart x question). Default is a $0
DRY RUN that builds both fact blocks and prints the new-fact DIFF (proving the
arms differ ONLY by the new keys) + the planned call count. Public charts only.

    python diagnostics/adb/new_facts_ab.py            # dry run, $0
    python diagnostics/adb/new_facts_ab.py --run      # PAID: needs permission
"""
from __future__ import annotations

import datetime as _dt
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
for p in (_ROOT, os.path.join(_ROOT, "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

from agent.chart_calculator import calculate_chart          # noqa: E402
from agent.astro.static_facts import build_static_facts     # noqa: E402
from agent.astro.current_transit_facts import build_current_transit_facts  # noqa: E402
from agent.astro import pipeline, interpreter               # noqa: E402

_AS_OF = _dt.date(2027, 1, 1)
_NEW_KEYS = ("bhava_bala", "special_lagnas", "current_transits")

# (label, question, which new fact it exercises)
_QUESTIONS = [
    ("life_areas", "Which areas of my life are strongest, and which need the "
                   "most work?", "bhava_bala"),
    ("wealth", "What does my chart say about my financial prospects and wealth?",
     "special_lagnas"),
    ("now", "What is going on for me right now, in this current phase of life?",
     "current_transits"),
    ("marriage_timing", "When is marriage most likely for me?",
     "current_transits (timing-misuse guard)"),
]


def _charts():
    try:
        from adb_charts import CHARTS  # type: ignore
        return [(c["name"], c["dob"], c["tob"], c["place"]) for c in CHARTS][:3]
    except Exception:  # noqa: BLE001
        # Fallback: two public, widely-documented figures.
        return [("AlbertEinstein", "1879-03-14", "11:30", "Ulm, Germany"),
                ("OprahWinfrey", "1954-01-29", "04:30", "Kosciusko, Mississippi, USA")]


def _blocks(name, dob, tob, place):
    """ON / OFF fact blocks for one chart (ON has the new keys, OFF stripped)."""
    chart = calculate_chart(name, dob, tob, place)
    cf = build_static_facts(chart)                       # has bhava_bala + special_lagnas
    ct = build_current_transit_facts(chart, cf, as_of=_AS_OF)
    on = dict(cf, current_transits=ct)                   # + current_transits
    off = {k: v for k, v in cf.items() if k not in _NEW_KEYS}
    return pipeline._fact_block(on), pipeline._fact_block(off)


def main() -> int:
    run = "--run" in sys.argv
    out = ["# NEW-FACTS same-facts A/B (A1 bhava_bala / A3 current_transits / "
           "A4a special_lagnas)", f"# as_of={_AS_OF}  mode={'RUN' if run else 'DRY'}", ""]
    charts = _charts()
    calls = 0
    for (name, dob, tob, place) in charts:
        on_fb, off_fb = _blocks(name, dob, tob, place)
        # DIFF: the lines present in ON but not OFF must all be new-fact lines.
        on_set, off_set = on_fb.splitlines(), off_fb.splitlines()
        added = [ln for ln in on_set if ln not in off_set]
        out += [f"## {name}", f"ON-only lines ({len(added)}):"]
        out += [f"  + {ln}" for ln in added if ln.strip()]
        out.append("")
        if run:
            for label, q, exercises in _QUESTIONS:
                a_on = interpreter.interpret_expert(q, on_fb, {})["answer"]
                a_off = interpreter.interpret_expert(q, off_fb, {})["answer"]
                calls += 2
                out += [f"### {name} / {label}  (exercises: {exercises})",
                        f"Q: {q}", "", "--- OFF (without new facts) ---", a_off,
                        "", "--- ON (with new facts) ---", a_on, "", "=" * 60, ""]
    out.append(f"\n[{'ran ' + str(calls) + ' interpreter calls' if run else 'DRY RUN -- 0 calls; '+str(len(charts)*len(_QUESTIONS)*2)+' planned with --run'}]")

    text = "\n".join(out)
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = os.path.join(runs, f"{ts}_new_facts_ab{'_run' if run else '_dry'}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(text[:2000])
    print(f"\n[written: {path}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
