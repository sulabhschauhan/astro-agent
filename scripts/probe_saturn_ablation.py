"""Saturn-ablation back-test: does the ranker do BETTER or WORSE on the real
AA sample WITH vs WITHOUT its Saturn-specific weighting?

DECISION THIS SERVES: Sulabh's question -- "Saturn seems to cause a lot of
issues; with Saturn consideration would things be better or worse?" Saturn is the
only malefic transit scored and owns the two largest non-significator terms:
  W_ACT = 1.0  (transiting Saturn contacts a target house -- own house + 3/7/10
                aspects = 4 of 12 houses, so it fires on a large fraction of windows)
  W_RET = 2.0  (Saturn return -- the single largest weight in the model)
Neither is scaled by the S186 Shadbala capacity multiplier (that scales only the
significator term), so a WEAK Saturn still fires the full return bonus.

This MEASURES ONLY. It monkeypatches the module weights to zero per variant and
re-runs the UNCHANGED ranker. It changes NO production code and proposes NO fix --
per the S186 lock, any change must be source-pinned in a vetted book first.

METRICS (honest, guarding the small-N auto-hit, same as probe_timing_backtest_adb):
  strict#1   -- true window is the TOP in-horizon window (vs chance 1/N)
  disc@3     -- top-3 among events with in-horizon N>3 (vs chance min(3,N)/N)
  med.norm   -- median normalized in-horizon rank (0=best, 1=worst)
  DROP       -- the true window scored 0 and vanished (always a miss)

    python scripts/probe_saturn_ablation.py
"""
from __future__ import annotations

import datetime as _dt
import os
import shutil
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.join(_ROOT, "scripts"))

from agent.chart_calculator import calculate_chart  # noqa: E402
from agent.astro.static_facts import build_static_facts  # noqa: E402
from agent.astro import timing_ranker  # noqa: E402
import probe_timing_backtest_adb as H  # noqa: E402  (reuse CHARTS/_analyse/TOP_N)

TOP_N = H.TOP_N

# Each variant = the module weights to force (others stay at their live value).
VARIANTS = [
    ("baseline (live)",        {}),
    ("no Saturn RETURN",       {"W_RET": 0.0}),
    ("no Saturn transit+ret",  {"W_RET": 0.0, "W_ACT": 0.0}),
    ("significator-only",      {"W_RET": 0.0, "W_ACT": 0.0, "W_JUP": 0.0, "W_MD": 0.0}),
]

_WEIGHT_NAMES = ("W_SIG", "W_MD", "W_ACT", "W_RET", "W_JUP")


def _build_facts():
    """chart_facts per chart (weight-independent -> built once, reused per variant)."""
    facts, errors = [], []
    for ch in H.CHARTS:
        try:
            cf = build_static_facts(
                calculate_chart(ch["name"], ch["dob"], ch["tob"], ch["place"]))
            facts.append((ch, cf))
        except Exception as e:  # noqa: BLE001
            errors.append(f"{ch.get('name','?')}: build failed {type(e).__name__}: {e}")
    return facts, errors


def _rows_for_variant(facts, overrides):
    saved = {k: getattr(timing_ranker, k) for k in _WEIGHT_NAMES}
    for k, v in overrides.items():
        setattr(timing_ranker, k, v)
    rows, errors = [], []
    try:
        for ch, cf in facts:
            for ev in ch.get("events", []):
                try:
                    rows.append(H._analyse(cf, ch["name"], ev))
                except Exception as e:  # noqa: BLE001
                    errors.append(f"{ch['name']} {ev.get('kind')} {ev.get('date')}: "
                                  f"{type(e).__name__}: {e}")
    finally:
        for k, v in saved.items():
            setattr(timing_ranker, k, v)
    return rows, errors


def _metrics(rows):
    n = len(rows)
    if not n:
        return None
    strict1 = sum(1 for r in rows if r["ih"] == 1)
    drops = sum(1 for r in rows if r["rank"] is None)
    disc = [r for r in rows if r["nh"] and r["nh"] > TOP_N]
    disc_hit = sum(1 for r in disc if r["hit"])
    norm = sorted((r["ih"] / r["nh"]) for r in rows if r["ih"] is not None and r["nh"])
    med = norm[len(norm) // 2] if norm else None
    wn = [r for r in rows if r["nh"]]
    exp1 = sum(1 / r["nh"] for r in wn) / len(wn) if wn else 0.0
    expk = (sum(min(TOP_N, r["nh"]) / r["nh"] for r in disc) / len(disc)
            if disc else None)
    return {"n": n, "strict1": strict1, "exp1": exp1, "drops": drops,
            "disc_n": len(disc), "disc_hit": disc_hit, "expk": expk, "med": med}


def _fmt(m):
    if not m:
        return "| (no events) |"
    s1 = f"{m['strict1']}/{m['n']} ({100*m['strict1']/m['n']:.0f}%)"
    s1 += f" vs {100*m['exp1']:.0f}% chance"
    if m["disc_n"]:
        dk = f"{m['disc_hit']}/{m['disc_n']} ({100*m['disc_hit']/m['disc_n']:.0f}%)"
        dk += f" vs {100*m['expk']:.0f}%"
    else:
        dk = "n/a"
    med = f"{m['med']:.2f}" if m["med"] is not None else "n/a"
    return f"| {s1} | {dk} | {med} | {m['drops']} |"


def main() -> int:
    facts, build_err = _build_facts()
    if not facts:
        print("FATAL: no charts built.\n" + "\n".join(build_err))
        return 1

    out = ["# Saturn-ablation back-test (does Saturn weighting help or hurt?)",
           f"# data: {H._SOURCE}.  Offline, $0, NO OpenAI.  MEASURE ONLY -- no code change.",
           "# strict#1 = true window is the TOP in-horizon window (beats chance => signal).",
           "# disc@3  = top-3 among in-horizon N>3 events (the non-trivial subset).",
           "# med.norm = median normalized in-horizon rank (0 best, 1 worst). DROP = scored 0.",
           ""]

    for scope in ("ALL events", "DEATH only", "MARRIAGE only", "CAREER only"):
        out.append(f"## {scope}")
        out.append("| variant | strict #1 | disc@3 (N>3) | med.norm | DROP |")
        out.append("|---|---|---|---|---|")
        for label, ov in VARIANTS:
            rows, _ = _rows_for_variant(facts, ov)
            if scope != "ALL events":
                k = scope.split()[0].lower()
                rows = [r for r in rows if r["kind"] == k]
            out.append(f"| {label} {_fmt(_metrics(rows))}")
        out.append("")

    if build_err:
        out += ["## BUILD ERRORS"] + [f"- {e}" for e in build_err]

    text = "\n".join(out)
    print(text)
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = os.path.join(runs, f"{ts}_saturn_ablation.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    shutil.copyfile(path, os.path.join(_ROOT, "diagnostics", "latest_run.md"))
    print(f"\n[written: {path}  + diagnostics/latest_run.md]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
