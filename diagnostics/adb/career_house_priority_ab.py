"""
diagnostics/adb/career_house_priority_ab.py   (S192 -- career house-priority, Sulabh)

Apply the S189 per-domain weight-selection SKILL to CAREER. Measure sourced house-
priority ordinals over the KP career group [2,6,10,11], plus the D10 Dasamsa varga
and the two candidate karakas (Sun / Saturn), on the HONEST plausible set under l2,
BEFORE any wiring.

CONFOUND (measured first, S192): the 61 public-figure "career" events are a MIX --
~21 ASCENSION (inaugurated / became PM/President/King / appointed), 15 lagging AWARDS
(Oscar/Nobel, years after the peak), 12 DEBUT/first-break, 2 FALL (resignation, the
OPPOSITE sign), 11 other. A single career-timing ranker cannot be validated on that
mix (the S188 "career is confounded" finding, now quantified). So this harness scores
ONLY the clean ASCENSION subset -- unambiguous 10th-house fruition / rise to office.

SOURCE (reasoned-from-meaning + vetted; book:line in data/pdfs/krishnamurti-padhdhati-
vol-3-english/):
  KP career/promotion group = {2,6,10,11}: "Consider the houses 2,6,10 and 11 for
    promotion rise in career or fortune" (KP-Simple-Rules l.167/888); "For promotion
    houses 2,6,10,11 are considered" (Jyotish-KP-Horary l.14281). (The 1st, if the
    planner emits it, is self/effort -- outside the KP group -> stays fail-safe flat.)
  10th = PRINCIPAL: "10th house denotes appointment, profession, occupation/business"
    (Astro-secrets P5 l.14389); "the house of profession" (P1 l.671). Undisputed.
  11th "a must along with 10th" for a PROSPEROUS profession (P1 l.9650) -> paired
    directly with the 10th = strong support.
  6th = "subordinate position ... both [6 and 10] related with job and employed"
    (Jyotish-KP-Horary l.14281) = the employment/service aspect = support.
  2nd = income/wealth from the profession = the financial consequence, least specific
    to the ATTAINMENT event.
The internal order of 2/6/11 is NOT cleanly settled by source (6=subordinate/job vs
11=prosperity-paired-with-10), so -- per the S189 skill -- we MEASURE both defensible
orders rather than invent one:
  orderA  {10:1.0, 11:0.75, 6:0.5, 2:0.25}   (11 paired-with-10 reading)
  orderB  {10:1.0, 6:0.75, 11:0.5, 2:0.25}   (6 = the job/appointment house reading)
Encoded on the ratified 0.25 ladder (step = CONVENTION; 10-principal is sourced).

Also tested (parallel to marriage D9 / death D30 + karaka): D10 Dasamsa (the career
divisional) and the two cited career karakas Sun (authority) / Saturn (karma). Wire
ONLY what reasons + measures no-regression + zero false-silence on the ascension set.

MEASURE-ONLY. No production change.

    python diagnostics/adb/career_house_priority_ab.py
"""
from __future__ import annotations

import datetime as _dt
import os
import re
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

_KIND = "career"
_PLAUS = (16, 80)                         # eval_plausible.py career bounds
_FLAT = I.DOMAIN_HOUSES[_KIND]            # [2,6,10,11]
_ORDER_A = {10: 1.0, 11: 0.75, 6: 0.5, 2: 0.25}
_ORDER_B = {10: 1.0, 6: 0.75, 11: 0.5, 2: 0.25}

# ASCENSION = unambiguous 10th-house fruition. Exclude lagging awards, debuts,
# resignations (the confound). Matched on the event description (ev.notes).
_ASCEND = re.compile(
    r"inaugurat|took office|sworn|became (president|prime minister|pm|king|governor|"
    r"senator|secretary|chancellor|chief)|elected|appointed|crowned|assumed office",
    re.I)
_EXCLUDE = re.compile(r"resign|step(ped)? down|left office|ousted|removed|lost", re.I)


def _is_ascension(ev) -> bool:
    n = ev.notes or ""
    return bool(_ASCEND.search(n)) and not _EXCLUDE.search(n)


def _chance(n: int):
    if n <= 0:
        return None, None
    return (n + 1) / (2 * n), sum(1.0 / i for i in range(1, n + 1)) / n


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
    means = [sum(deltas[random.randrange(n)] for _ in range(n)) / n for _ in range(B)]
    means.sort()
    return (sum(deltas) / n, means[int(0.025 * B)], means[int(0.975 * B)])


def main() -> int:
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]

    # cfg name -> (houses_or_weights, karaka_set_or_None, varga_code_or_None)
    cfgs = {
        "base-flat":          (_FLAT,    None,       None),
        "orderA(10>11>6>2)":  (_ORDER_A, None,       None),
        "orderB(10>6>11>2)":  (_ORDER_B, None,       None),
        "+D10(flat)":         (_FLAT,    None,       "D10"),
        "+Sun karaka(flat)":  (_FLAT,    {"Sun"},    None),
        "+Saturn karaka(flat)": (_FLAT,  {"Saturn"}, None),
    }
    acc = {c: [] for c in cfgs}
    dropped = {c: 0 for c in cfgs}
    per_event = {c: {} for c in cfgs}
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
        vcache = {}
        for ev in e.dated_events():
            if ev.kind != _KIND or not _is_ascension(ev):
                continue
            evd = _dt.date.fromisoformat(ev.date_iso)
            tgt = H._containing_ad(facts, evd)
            if not tgt:
                continue
            md, ad, start_s = tgt
            ekey = f"{e.adb_id}:{ev.date_iso}"
            counted = False
            for cname, (houses, kar, varga) in cfgs.items():
                extra = None
                if varga:
                    if varga not in vcache:
                        vcache[varga] = VSF.merge_varga_significations(chart, [varga])
                    extra = vcache[varga]
                r = TR.build_timing_ranking(
                    facts, houses, as_of=evd, karaka=kar,
                    extra_significations=extra) or {}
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

    out = ["# CAREER HOUSE-PRIORITY / VARGA / KARAKA A/B (S192) -- ASCENSION subset only",
           f"# flat={_FLAT}  orderA={_ORDER_A}  orderB={_ORDER_B}  (KP promotion group, sourced)",
           f"# ascension events scored (base-flat): {nev}", "",
           "| config | N | mean-norm | chance-mn | MRR | chance-MRR | false-silence |",
           "|---|---|---|---|---|---|---|"]
    for cname in cfgs:
        a = _agg(acc[cname])
        if not a:
            out.append(f"| {cname} | 0 | - | - | - | - | {dropped[cname]} |")
            continue
        n, mn, mrr, cmn, cmr = a
        out.append(f"| {cname} | {n} | {mn:.3f} | {cmn:.3f} | {mrr:.3f} | {cmr:.3f} "
                   f"| {dropped[cname]} |")

    out += ["", "### Bootstrap 95% CI of mean delta (ranker - chance); CI<0 mean-norm OR CI>0 MRR => beats chance", "",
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

    out += ["", "### PAIRED each config vs base-flat (per-event norm-rank; better=lower)",
            "| comparison | better | worse | same | mean-norm delta |",
            "|---|---|---|---|---|"]
    ff = per_event["base-flat"]
    for cname in cfgs:
        if cname == "base-flat":
            continue
        pp = per_event[cname]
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
        out.append(f"| {cname} vs flat | {b} | {w} | {s} | {md:+.3f} |")

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_career_house_priority_ab.md"), "w",
              encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
