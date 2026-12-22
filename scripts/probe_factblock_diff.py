"""Fact-block DIFF guard: make SILENT result-changes VISIBLE.

WHY (Sulabh's concern, S187): a ranker/transit change can pass all of pytest and
still change what the INTERPRETER reads -- pytest asserts the deterministic ranker
output and that the pipeline does not crash, but there is NO oracle for the LLM's
answer. The LLM, however, only ever sees the DETERMINISTIC fact-block text. So:
if that text is byte-identical before and after a change, the answer cannot change;
if it differs, this shows EXACTLY what moved. This is the guard pytest cannot be.

WHAT IT CAPTURES per chart = the interpreter-visible deterministic surface that
Tier-2 transit work can touch:
  - pipeline._fact_block(cf)                         (contains the transit clauses)
  - timing_ranker.render_ranking(build_timing_ranking(cf, houses)) for each of
    marriage / career / death house sets.

USAGE:
  python scripts/probe_factblock_diff.py --save-baseline   # snapshot CURRENT output
  python scripts/probe_factblock_diff.py                   # diff vs the saved baseline

The baseline lives at diagnostics/factblock_baseline.txt (git-ignored or committed
per Sulabh's call; it contains only PUBLIC-figure + Sulabh-local charts already in
scripts/). Offline, $0, NO OpenAI.
"""
from __future__ import annotations

import difflib
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.join(_ROOT, "scripts"))

from agent.chart_calculator import calculate_chart  # noqa: E402
from agent.astro.static_facts import build_static_facts  # noqa: E402
from agent.astro import pipeline  # noqa: E402
from agent.astro import timing_ranker  # noqa: E402
from agent.astro import varga_significator_facts  # noqa: E402
from agent.astro import house_roles  # noqa: E402

# death mirrors the live S190 house-priority (house_roles.LONGEVITY_ROLES, {2:1,7:.75,
# 8:.5}) so the guard reflects the ranker's weighted death scoring; marriage is still
# flat here (the guard has never mirrored MARRIAGE_ROLES -- a pre-existing simplification
# out of scope for S190).
KIND_HOUSES = {"marriage": [7, 2, 11], "career": [2, 10, 6, 11],
               "death": dict(house_roles.LONGEVITY_ROLES)}
# S188: mirror the live pipeline's karaka wiring (house_roles.karaka_for) so this
# guard reflects what the interpreter actually sees. marriage->Venus, death->Saturn
# (the planner's domain for death is "longevity"); career has no karaka.
KIND_KARAKA = {"marriage": ["Venus"], "death": ["Saturn"]}
# S188: mirror the live DOMAIN_VARGA (marriage->D9) so the guard reflects the ranker's
# divisional-significator merge. career/death have no live varga.
KIND_VARGA = {"marriage": ["D9"], "career": ["D10"]}  # S190: D30 removed from death; S192: career D10 wired
_BASELINE = os.path.join(_ROOT, "diagnostics", "factblock_baseline.txt")


def _charts():
    charts = []
    try:
        from adb_charts import CHARTS  # type: ignore
        charts.extend((c["name"], c["dob"], c["tob"], c["place"]) for c in CHARTS)
    except ImportError:
        pass
    try:
        from expert_pilot import SULABH  # type: ignore
        charts.append(tuple(SULABH))
    except ImportError:
        pass
    return charts


def _render_all() -> str:
    """The full interpreter-visible deterministic surface, as one text blob."""
    out = []
    for name, dob, tob, place in _charts():
        out.append("=" * 72)
        out.append(f"CHART: {name} | {dob} {tob} | {place}")
        out.append("=" * 72)
        try:
            _raw = calculate_chart(name, dob, tob, place)
            cf = build_static_facts(_raw)
        except Exception as e:  # noqa: BLE001
            out.append(f"  [chart build FAILED: {type(e).__name__}: {e}]")
            continue
        try:
            out.append("--- _fact_block ---")
            out.append(pipeline._fact_block(cf))
        except Exception as e:  # noqa: BLE001
            out.append(f"  [_fact_block FAILED: {type(e).__name__}: {e}]")
        for kind, houses in KIND_HOUSES.items():
            out.append(f"--- timing ranking [{kind}] houses {houses} ---")
            try:
                r = timing_ranker.build_timing_ranking(
                    cf, houses, karaka=KIND_KARAKA.get(kind),
                    extra_significations=varga_significator_facts.merge_varga_significations(
                        _raw, KIND_VARGA.get(kind)))
                out.append(timing_ranker.render_ranking(r) or "(empty ranking)")
            except Exception as e:  # noqa: BLE001
                out.append(f"  [ranking FAILED: {type(e).__name__}: {e}]")
    return "\n".join(out) + "\n"


def main() -> int:
    text = _render_all()
    save = "--save-baseline" in sys.argv
    os.makedirs(os.path.dirname(_BASELINE), exist_ok=True)
    if save:
        with open(_BASELINE, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"[baseline saved: {_BASELINE}  ({len(text)} chars, "
              f"{text.count('CHART:')} charts)]")
        return 0
    if not os.path.exists(_BASELINE):
        print("NO BASELINE. Run with --save-baseline first.")
        return 1
    with open(_BASELINE, "r", encoding="utf-8") as f:
        baseline = f.read()
    if text == baseline:
        print(f"IDENTICAL -- the interpreter-visible surface is byte-for-byte "
              f"unchanged ({text.count('CHART:')} charts). Zero result impact.")
        return 0
    diff = list(difflib.unified_diff(
        baseline.splitlines(), text.splitlines(),
        fromfile="baseline", tofile="current", lineterm=""))
    print(f"CHANGED -- {sum(1 for d in diff if d and d[0] in '+-' and d[:2] not in ('++','--'))} "
          f"lines differ. Review every change below:\n")
    print("\n".join(diff))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
