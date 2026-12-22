"""
diagnostics/adb/death_house_priority_ab.py   (S190 -- death house-priority, Sulabh)

Apply the S189 per-domain weight-selection SKILL to DEATH. Measure a sourced house-
priority ordinal over the death houses [2,7,8] on the HONEST plausible set under l2,
BEFORE any wiring.

SOURCE (reasoned-from-meaning + vetted; book:line):
  BPHS-1 p440 (Ch.44): "The 2nd and 7th are denoted as Maraka houses. But the 2nd is
    given a MORE IMPORTANT place to kill than the 7th ... the 2nd is 12th from the 3rd,
    and 7th from the 8th." -> 2 > 7 among the killers.
  BPHS-1 p439 (Ch.44.2-5): "the 3rd and 8th are the two houses of LONGEVITY. The houses
    related to death are the 12th from each ... the 2nd and 7th are Maraka houses."
    -> the 8th is the ayus/longevity CONTAINER, not a death-INFLICTOR -> least specific
    of the three for timing the death EVENT.
  Phaladeepika Sl.8/17/31 converge on {8th lord, 22nd-drekkana lord, Saturn} as the
    core death-timing planets (the 22nd-drekkana lord is a SEPARATE probe).

ORDER reasoned from MEANING (S189 Step 3): 2nd = maraka + DOUBLE-qualified (12th-from-3rd
AND 7th-from-8th) = PRINCIPAL; 7th = maraka (single qualification) = first support; 8th =
randhra/ayus, the longevity container (manner/lifespan, not the trigger) = second support.
Encoded on the ratified 0.25 ordinal ladder (step is CONVENTION, order is sourced):
    {2: 1.0, 7: 0.75, 8: 0.5}
The ranker combines house_weight x tier per connection under l2 (S189).

MEASURE-ONLY. No production change. Configs on the honest plausible set (death 0-105 ->
the age filter barely bites; paired priority-vs-flat is the clean signal):
  base-flat      D1 sig, flat [2,7,8], no karaka/varga      (S189 Step-0 baseline)
  base-priority  D1 sig, {2:1,7:.75,8:.5}, no karaka/varga  (isolates house-priority)
  live-flat      +Saturn +D30, flat [2,7,8]                 (current production)
  live-priority  +Saturn +D30, {2:1,7:.75,8:.5}             (proposed)

    python diagnostics/adb/death_house_priority_ab.py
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

_KIND = "death"
_PLAUS = (0, 105)                      # eval_plausible.py death bounds (control)
_FLAT = I.DOMAIN_HOUSES[_KIND]         # [2,7,8]
_PRIORITY = {2: 1.0, 7: 0.75, 8: 0.5}  # sourced ordinal (docstring)


def _chance(n: int):
    if n <= 0:
        return None, None
    mn = (n + 1) / (2 * n)
    mrr = sum(1.0 / i for i in range(1, n + 1)) / n
    return mn, mrr


def _overlaps(w, lo, hi):
    s = H._parse(w.get("start"))
    e = H._parse(w.get("end"))
    if s is None:
        return False
    return s <= hi and (e is None or e >= lo)


def _boot(deltas, B=5000):
    import random
    if not deltas:
        return None
    n = len(deltas)
    means = []
    for _ in range(B):
        means.append(sum(deltas[random.randrange(n)] for _ in range(n)) / n)
    means.sort()
    return (sum(deltas) / n, means[int(0.025 * B)], means[int(0.975 * B)])


def main() -> int:
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]
    sat = hr.karaka_for(["longevity"])      # {Saturn}

    cfgs = {
        "base-flat":     (_FLAT,     None, False),
        "base-priority": (_PRIORITY, None, False),
        "live-flat":     (_FLAT,     sat,  True),
        "live-priority": (_PRIORITY, sat,  True),
    }
    # per config: list of (norm_rank, rank, chance_mn, chance_mrr) on plausible set
    acc = {c: [] for c in cfgs}
    dropped = {c: 0 for c in cfgs}
    per_event = {c: {} for c in cfgs}       # ekey -> norm_rank (paired)
    nev = 0

    for e in aa:
        if not e.dob_iso:
            continue
        try:
            facts = C.build_facts(e); chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        by = _dt.date.fromisoformat(e.dob_iso)
        lo = _dt.date(by.year + _PLAUS[0], by.month, min(by.day, 28))
        hi = _dt.date(by.year + _PLAUS[1], by.month, min(by.day, 28))
        d30 = VSF.merge_varga_significations(chart, ["D30"])
        for ev in e.dated_events():
            if ev.kind != _KIND:
                continue
            evd = _dt.date.fromisoformat(ev.date_iso)
            tgt = H._containing_ad(facts, evd)
            if not tgt:
                continue
            md, ad, start_s = tgt
            ekey = f"{e.adb_id}:{ev.date_iso}"
            counted = False
            for cname, (houses, kar, use_d30) in cfgs.items():
                r = TR.build_timing_ranking(
                    facts, houses, as_of=evd, karaka=kar,
                    extra_significations=(d30 if use_d30 else None)) or {}
                windows = r.get("windows") or []
                if not windows:
                    continue
                if not any(H._same(w, md, ad, start_s) for w in windows):
                    dropped[cname] += 1
                plaus = [w for w in windows if _overlaps(w, lo, hi)]
                idx = next((i for i, w in enumerate(plaus)
                            if H._same(w, md, ad, start_s)), None)
                if idx is None or not plaus:
                    continue
                n = len(plaus); rk = idx + 1
                cm, cr = _chance(n)
                acc[cname].append((rk / n, rk, cm, cr))
                per_event[cname][ekey] = rk / n
                counted = counted or cname == "base-flat"
            if counted:
                nev += 1

    def _agg(rows):
        if not rows:
            return None
        n = len(rows)
        return (n, sum(r[0] for r in rows) / n, sum(1.0 / r[1] for r in rows) / n,
                sum(r[2] for r in rows) / n, sum(r[3] for r in rows) / n)

    out = [f"# DEATH HOUSE-PRIORITY A/B (S190) -- honest plausible set, under l2",
           f"# houses flat={_FLAT}  priority={_PRIORITY}  (source: BPHS-1 p440/p439)",
           f"# events scored (base-flat): {nev}", "",
           "| config | N | mean-norm | chance-mn | MRR | chance-MRR | false-silence |",
           "|---|---|---|---|---|---|---|"]
    for cname in cfgs:
        a = _agg(acc[cname])
        if not a:
            continue
        n, mn, mrr, cmn, cmr = a
        out.append(f"| {cname} | {n} | {mn:.3f} | {cmn:.3f} | {mrr:.3f} | {cmr:.3f} "
                   f"| {dropped[cname]} |")

    out += ["", "### Bootstrap 95% CI of mean delta (ranker - chance) on plausible set",
            "### CI<0 on mean-norm OR CI>0 on MRR => beats chance", "",
            "| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |",
            "|---|---|---|---|"]
    for cname in cfgs:
        rows = acc[cname]
        if not rows:
            continue
        dn = [r[0] - r[2] for r in rows]
        dm = [(1.0 / r[1]) - r[3] for r in rows]
        bn = _boot(dn); bm = _boot(dm)
        verdict = "BEATS chance" if ((bn and bn[2] < 0) or (bm and bm[1] > 0)) \
            else "= chance (CI spans 0)"
        out.append(f"| {cname} | {bn[0]:+.3f} [{bn[1]:+.3f},{bn[2]:+.3f}] | "
                   f"{bm[0]:+.3f} [{bm[1]:+.3f},{bm[2]:+.3f}] | {verdict} |")

    # PAIRED: priority vs flat (per-event), for base and live separately
    out += ["", "### PAIRED priority-vs-flat (per-event norm-rank; better=lower)",
            "| comparison | better | worse | same | mean-norm delta |",
            "|---|---|---|---|---|"]
    for prio, flat, label in (("base-priority", "base-flat", "base (no karaka/varga)"),
                              ("live-priority", "live-flat", "live (+Saturn+D30)")):
        pp, ff = per_event[prio], per_event[flat]
        b = w = s = 0; deltas = []
        for k in set(pp) & set(ff):
            d = pp[k] - ff[k]; deltas.append(d)
            if d < -1e-9:
                b += 1
            elif d > 1e-9:
                w += 1
            else:
                s += 1
        md = sum(deltas) / len(deltas) if deltas else 0.0
        out.append(f"| {label} | {b} | {w} | {s} | {md:+.3f} |")

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_death_house_priority_ab.md"), "w",
              encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
