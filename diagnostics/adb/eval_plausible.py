"""
diagnostics/adb/eval_plausible.py   (S189 -- success-measure audit, Sulabh)

THE QUESTION: vetted indicators showed "no improvement" -- is the signal absent, or
is the SUCCESS MEASURE measuring the wrong set? The existing measures both mishandle
age-logic:
  - FULL-lifetime rank ranks the true window against ALL ~50-80 windows birth->~120y,
    including age-2 / infancy / age-90 windows where the event is IMPOSSIBLE (no age
    filter). Pollution.
  - IN-HORIZON rank only looks at [event, event+5y] -- all age-plausible, but circular:
    it never confronts the decades BEFORE the event (adult, did-not-marry).

THE HONEST MEASURE (this file): rank the true (containing) window among the
AGE-PLAUSIBLE windows of the whole life -- exactly the set the INTERPRETER keeps in
production (age-plausibility is the interpreter's job, S185; the ranker stays age-blind,
so the filter lives HERE in the evaluator, NOT in the ranker/calculator -- no hardcoded
age gate in production). Scores are as_of-independent (build_timing_ranking's `windows`
list is the full scored life; as_of only trims convenience keys), so no as_of games.

Compared against the PROPER per-event chance baseline = expected rank of a uniformly
random window in the SAME plausible set: mean-norm chance = mean((N+1)/2N), MRR chance =
mean((H_N)/N) where H_N = sum 1/i. If the ranker beats these, there IS signal the old
measure hid; if not, the problem is approach/base-calc, not the metric.

MEASURE-ONLY. No production change. Reports base (D1 significators only) vs the LIVE
config (karaka + varga per house_roles) so we see whether the levers help on the HONEST
set.

    python diagnostics/adb/eval_plausible.py [marriage|divorce|death|children|all]
"""
from __future__ import annotations

import datetime as _dt
import math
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

# age-plausibility bounds per matter (years). Rough, logical, Sulabh's framing:
# an event cannot fall before this age or after it. The ranker never sees these;
# the EVALUATOR applies them to mimic the interpreter's age reasoning.
PLAUSIBLE_AGE = {
    "marriage": (16, 75),
    "divorce":  (18, 80),
    "children": (16, 60),
    "death":    (0, 105),   # death can be any age -> filter barely bites (control)
    "career":   (16, 80),
}

# the live ranker domain whose karaka/varga apply to each event kind
_LIVE_DOMAIN = {"marriage": "marriage", "divorce": "divorce", "death": "longevity",
                "children": "children", "career": "career"}


def _overlaps(w, lo: _dt.date, hi: _dt.date) -> bool:
    s = H._parse(w.get("start"))
    e = H._parse(w.get("end"))
    if s is None:
        return False
    return s <= hi and (e is None or e >= lo)


def _rank_in(windows, md, ad, start_s):
    """rank (1-indexed) and N of the true window within `windows` (already score-sorted)."""
    idx = next((i for i, w in enumerate(windows) if H._same(w, md, ad, start_s)), None)
    if idx is None:
        return None, len(windows)
    return idx + 1, len(windows)


def _chance(n: int):
    """(mean-norm, MRR) if the true window were uniformly random among n windows."""
    if n <= 0:
        return None, None
    mn = (n + 1) / (2 * n)
    mrr = sum(1.0 / i for i in range(1, n + 1)) / n
    return mn, mrr


def _eval_kind(entries, kind):
    houses = I.DOMAIN_HOUSES[kind]
    lo_age, hi_age = PLAUSIBLE_AGE[kind]
    live_dom = _LIVE_DOMAIN[kind]
    kar = hr.karaka_for([live_dom])
    vargas = hr.varga_for([live_dom])
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]

    # config -> list of (norm_rank, rank, chance_norm, chance_mrr), per metric family
    acc = {c: {"plaus": [], "full": [], "inh": []} for c in ("base", "live")}
    dropped = {c: 0 for c in ("base", "live")}   # false-silence: true window not in windows
    n_full_avg, n_plaus_avg, nev = 0, 0, 0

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
        lo = _dt.date(by.year + lo_age, by.month, min(by.day, 28))
        hi = _dt.date(by.year + hi_age, by.month, min(by.day, 28))
        d9v = VSF.merge_varga_significations(chart, vargas) if vargas else None
        cfgs = {"base": (None, None), "live": (kar, d9v)}
        for ev in e.dated_events():
            if ev.kind != kind:
                continue
            evd = _dt.date.fromisoformat(ev.date_iso)
            tgt = H._containing_ad(facts, evd)
            if not tgt:
                continue
            md, ad, start_s = tgt
            got = False
            for cname, (k, extra) in cfgs.items():
                r = TR.build_timing_ranking(facts, houses, as_of=evd, karaka=k,
                                            extra_significations=extra) or {}
                windows = r.get("windows") or []
                if not windows:
                    continue
                if not any(H._same(w, md, ad, start_s) for w in windows):
                    dropped[cname] += 1   # true window scored 0 / absent = false silence
                plaus = [w for w in windows if _overlaps(w, lo, hi)]
                inh = H._inhorizon_list(windows, evd)
                for setname, wl in (("plaus", plaus), ("full", windows), ("inh", inh)):
                    rk, n = _rank_in(wl, md, ad, start_s)
                    if rk is None or n == 0:
                        continue
                    cm, cr = _chance(n)
                    acc[cname][setname].append((rk / n, rk, cm, cr))
                if cname == "base":
                    n_full_avg += len(windows); n_plaus_avg += len(plaus)
                    got = True
            if got:
                nev += 1

    def _boot(deltas, B=5000):
        """95% CI of the mean of per-event deltas (ranker - chance), bootstrap over
        events. CI entirely < 0 => significantly BETTER than chance."""
        import random
        if not deltas:
            return None
        n = len(deltas)
        means = []
        for _ in range(B):
            s = sum(deltas[random.randrange(n)] for _ in range(n))
            means.append(s / n)
        means.sort()
        return (sum(deltas) / n, means[int(0.025 * B)], means[int(0.975 * B)])

    def _agg(rows):
        if not rows:
            return None
        n = len(rows)
        mn = sum(r[0] for r in rows) / n
        mrr = sum(1.0 / r[1] for r in rows) / n
        cmn = sum(r[2] for r in rows) / n
        cmr = sum(r[3] for r in rows) / n
        return n, mn, mrr, cmn, cmr

    out = [f"## {kind.upper()}  (plausible age {lo_age}-{hi_age})",
           f"- events scored: {nev}; avg windows/life FULL={n_full_avg/max(nev,1):.0f}, "
           f"PLAUSIBLE={n_plaus_avg/max(nev,1):.0f} (the filter removes the rest)",
           f"- FALSE-SILENCE (true window dropped from ranking): base={dropped['base']}, "
           f"live={dropped['live']}  (must stay 0 for a wired change)",
           "",
           "| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |",
           "|---|---|---|---|---|---|---|"]
    for cname in ("base", "live"):
        for setname in ("plaus", "full", "inh"):
            a = _agg(acc[cname][setname])
            if not a:
                continue
            n, mn, mrr, cmn, cmr = a
            flag = ""
            if setname == "plaus":
                flag = "  <== honest set"
            out.append(f"| {cname} | {setname} | {n} | {mn:.3f} | {cmn:.3f} "
                       f"| {mrr:.3f} | {cmr:.3f} |{flag}")
    out.append("")
    out.append("### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean "
               "delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)")
    out.append("| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |")
    out.append("|---|---|---|---|")
    for cname in ("base", "live"):
        rows = acc[cname]["plaus"]
        if not rows:
            continue
        dn = [r[0] - r[2] for r in rows]          # norm: ranker - chance (want <0)
        dm = [(1.0 / r[1]) - r[3] for r in rows]  # mrr:  ranker - chance (want >0)
        bn = _boot(dn); bm = _boot(dm)
        sig_n = bn and bn[2] < 0            # whole CI below 0 => better
        sig_m = bm and bm[1] > 0            # whole CI above 0 => better
        verdict = "BEATS chance" if (sig_n or sig_m) else "= chance (CI spans 0)"
        out.append(f"| {cname} | {bn[0]:+.3f} [{bn[1]:+.3f},{bn[2]:+.3f}] | "
                   f"{bm[0]:+.3f} [{bm[1]:+.3f},{bm[2]:+.3f}] | {verdict} |")
    out.append("")
    out.append("# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)")
    out.append("#   => real signal. On the PLAUSIBLE set is the honest test.")
    return out


def main() -> int:
    which = sys.argv[1] if len(sys.argv) > 1 else "marriage"
    kinds = ["marriage", "divorce", "children", "death"] if which == "all" else [which]
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    out = ["# SUCCESS-MEASURE AUDIT -- rank true window among AGE-PLAUSIBLE windows (S189)",
           "# base = D1 significators only; live = + karaka/varga per house_roles.", ""]
    for k in kinds:
        out += _eval_kind(entries, k) + [""]
    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_eval_plausible_{which}.md"), "w",
              encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
