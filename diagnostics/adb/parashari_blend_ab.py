"""
diagnostics/adb/parashari_blend_ab.py   (S192 experiment -- Sulabh)

QUESTION: does ADDING a Parāśari significator channel (occupation + lordship +
graha-dṛṣṭi aspect -> houses) where the KP significator is SILENT improve timing
over the current KP-only production ranker? Motivated by a career case where KP
scores the period-lord career-blind (its significations fall outside the career
houses) though Parāśari would score it career-relevant (it occupies/owns a career
house and aspects the 10th). Research (web + KP texts) does NOT document a
merged significator as a known improvement, and S189 found BREADTH is an anti-
signal -- so the PRIOR is this regresses. MEASURE to settle it.

Validated on MARRIAGE + DEATH (the undeniable events), NOT career (confounded,
near-chance). Honest plausible-set metric under l2 (mirrors death_house_priority_ab).

Parāśari significations are built from the fact block (no new calc): occupation
(planet_positions), lordship (house_lords), aspect (aspects.aspects_by_planet).
They are passed as extra_significations, which only ADDS houses KP lacks (monotonic,
D1 tiers never downgraded). Tested at three strengths for the ADDED houses:
  weak    = tier 4 (0.25) for all three channels  (faint fill-in)
  graded  = occupation 2 / lordship 3 / aspect 4  (Parāśari's own strength order)
  strong  = tier 2 (0.75) for all three channels  (aggressive)
Each layered ON TOP of the live per-domain config (KP + karaka + varga + priority).

MEASURE-ONLY. No production change.

    python diagnostics/adb/parashari_blend_ab.py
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

# domain -> (plausible age bounds, live house weights, live karaka, live varga)
DOMAINS = {
    "marriage":  ((16, 75), hr.MARRIAGE_ROLES,  hr.karaka_for(["marriage"]),  "D9"),
    "death":     ((0, 105), hr.LONGEVITY_ROLES, hr.karaka_for(["longevity"]), None),
}
_LIVE_KIND = {"marriage": "marriage", "death": "death"}


def _put(d, p, h, tier):
    if not p or not h:
        return
    cur = d.setdefault(p, {})
    if h not in cur or tier < cur[h]:   # lower tier = stronger; keep strongest
        cur[h] = tier


def parashari_sigs(facts, t_occ, t_own, t_asp):
    """{planet: {house: tier}} from occupation + lordship + graha aspect."""
    out: dict = {}
    for p, info in (facts.get("planet_positions") or {}).items():
        _put(out, p, info.get("house"), t_occ)
    for hs, info in (facts.get("house_lords") or {}).items():
        try:
            _put(out, info.get("lord"), int(hs), t_own)
        except (TypeError, ValueError):
            pass
    for p, houses in ((facts.get("aspects") or {}).get("aspects_by_planet") or {}).items():
        for h in houses or []:
            _put(out, p, int(h), t_asp)
    return out


def _merge_extra(a, b):
    if not a:
        return b
    if not b:
        return a
    out = {p: dict(v) for p, v in a.items()}
    for p, hv in b.items():
        for h, t in hv.items():
            if h not in out.setdefault(p, {}) or t < out[p][h]:
                out[p][h] = t
    return out


PAR_CFGS = {
    "weak(t4)":        (4, 4, 4),
    "graded(occ2/own3/asp4)": (2, 3, 4),
    "strong(t2)":      (2, 2, 2),
}


def _chance(n):
    if n <= 0:
        return None, None
    return (n + 1) / (2 * n), sum(1.0 / i for i in range(1, n + 1)) / n


def _overlaps(w, lo, hi):
    s = H._parse(w.get("start")); e = H._parse(w.get("end"))
    return s is not None and s <= hi and (e is None or e >= lo)


def _boot(deltas, B=5000):
    import random
    if not deltas:
        return None
    n = len(deltas)
    means = [sum(deltas[random.randrange(n)] for _ in range(n)) / n for _ in range(B)]
    means.sort()
    return (sum(deltas) / n, means[int(0.025 * B)], means[int(0.975 * B)])


def run_domain(dom, aa, out):
    plaus, houses, karaka, varga = DOMAINS[dom]
    kind = _LIVE_KIND[dom]
    cfgs = ["live"] + [f"live+Par {k}" for k in PAR_CFGS]
    acc = {c: [] for c in cfgs}; dropped = {c: 0 for c in cfgs}; per = {c: {} for c in cfgs}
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
        lo = _dt.date(by.year + plaus[0], by.month, min(by.day, 28))
        hi = _dt.date(by.year + plaus[1], by.month, min(by.day, 28))
        varga_ex = VSF.merge_varga_significations(chart, [varga]) if varga else None
        par = {k: parashari_sigs(facts, *PAR_CFGS[k]) for k in PAR_CFGS}
        extra = {"live": varga_ex}
        for k in PAR_CFGS:
            extra[f"live+Par {k}"] = _merge_extra(varga_ex, par[k])
        for ev in e.dated_events():
            if ev.kind != kind:
                continue
            evd = _dt.date.fromisoformat(ev.date_iso)
            tgt = H._containing_ad(facts, evd)
            if not tgt:
                continue
            md, ad, ss = tgt
            ekey = f"{e.adb_id}:{ev.date_iso}"
            counted = False
            for c in cfgs:
                r = TR.build_timing_ranking(facts, houses, as_of=evd, karaka=karaka,
                                            extra_significations=extra[c]) or {}
                wins = r.get("windows") or []
                if not wins:
                    continue
                if not any(H._same(w, md, ad, ss) for w in wins):
                    dropped[c] += 1
                pl = [w for w in wins if _overlaps(w, lo, hi)]
                idx = next((i for i, w in enumerate(pl) if H._same(w, md, ad, ss)), None)
                if idx is None or not pl:
                    continue
                n = len(pl); rk = idx + 1
                cm, cr = _chance(n)
                acc[c].append((rk / n, rk, cm, cr)); per[c][ekey] = rk / n
                counted = counted or c == "live"
            if counted:
                nev += 1

    out.append(f"\n## {dom.upper()} -- events {nev}, plausible age {plaus}")
    out += ["| config | N | mean-norm | chance-mn | MRR | false-silence |",
            "|---|---|---|---|---|---|"]
    for c in cfgs:
        rows = acc[c]
        if not rows:
            out.append(f"| {c} | 0 | - | - | - | {dropped[c]} |"); continue
        n = len(rows)
        out.append(f"| {c} | {n} | {sum(r[0] for r in rows)/n:.3f} | "
                   f"{sum(r[2] for r in rows)/n:.3f} | {sum(1.0/r[1] for r in rows)/n:.3f} "
                   f"| {dropped[c]} |")
    out += ["", "| config | paired vs live b/w/s | mean-norm delta | boot 95% CI |",
            "|---|---|---|---|"]
    base = per["live"]
    for c in cfgs:
        if c == "live":
            continue
        pp = per[c]; b = w = s = 0; dd = []
        for k in set(pp) & set(base):
            d = pp[k] - base[k]; dd.append(d)
            if d < -1e-9:
                b += 1
            elif d > 1e-9:
                w += 1
            else:
                s += 1
        bt = _boot(dd)
        ci = f"{bt[0]:+.3f} [{bt[1]:+.3f},{bt[2]:+.3f}]" if bt else "-"
        md = sum(dd) / len(dd) if dd else 0.0
        out.append(f"| {c} | {b}/{w}/{s} | {md:+.3f} | {ci} |")


def main() -> int:
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]
    out = ["# PARĀŚARI-ADDS-SIGNAL BLEND A/B (S192 experiment)",
           "# Does adding a Parāśari (occ+lord+aspect) channel where KP is silent help?",
           "# Validated on marriage+death; plausible-set mean-norm (lower=better) + MRR + paired."]
    for dom in DOMAINS:
        run_domain(dom, aa, out)
    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_parashari_blend_ab.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
