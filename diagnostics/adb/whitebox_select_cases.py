"""
diagnostics/adb/whitebox_select_cases.py  (S189)

Find the ONLY cases worth an interpreter test (Sulabh): the production ranker BURIES
the true marriage window, YET proper POST-RANKING KP criteria would RECOVER it -- i.e.
NOT no-signal cases. For each AA marriage event:

  * RANK the true (containing) window in the plausible set under the PRODUCTION config
    (Venus karaka + D9) -- what the interpreter actually receives.
  * RECOVERABLE?  the true window has a legitimate marriage connection the interpreter
    should act on: its AD or MD lord signifies the 7th (primary), OR its AD lord's
    SUB-LORD confirms (signifies 2/7/11). (D1 significators -- production/v1; node-v2 NOT
    used here, so this isolates "criteria recover it" from "node fix recovers it".)
  * DEMOTABLE windows above it: how many of the windows ranked ABOVE the true window are
    "not fruitful" by KP -- their AD lord signifies a NEGATION house 6/10/12 (tier<=2,
    strong) OR its SUB-LORD does NOT confirm (sub-lord signifies none of 2/7/11).

A GOOD case = true window not in top-3  AND recoverable  AND a majority of the windows
above it are demotable (so applying the criteria post-ranking reorders it up).

Difficulty = how buried + how many demotions needed. Output sorted easy->hard; pick 3.
MEASURE-ONLY, no OpenAI, no prod change.

    python diagnostics/adb/whitebox_select_cases.py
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
from agent.calculations.kp.significator_engine import compute_kp_significators  # noqa: E402
from agent.calculations.kp.sub_lords import sub_lord_for_longitude  # noqa: E402

MARR = {2, 7, 11}
NEG = {6, 10, 12}
LO, HI = 16, 75


def _overlaps(w, lo, hi):
    s = H._parse(w.get("start")); e = H._parse(w.get("end"))
    return s is not None and s <= hi and (e is None or e >= lo)


def _houses(sig_planet):          # {house: tier} -> set of houses
    return set(sig_planet.keys())


def main() -> int:
    os.environ["ASTRO_KP_NODE_V2"] = "0"   # production significators (isolate criteria)
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]
    kar = hr.karaka_for(["marriage"])
    cands = []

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
        lo = _dt.date(by.year + LO, by.month, min(by.day, 28))
        hi = _dt.date(by.year + HI, by.month, min(by.day, 28))
        sig = compute_kp_significators(chart)["significators"]
        lon = {p: float(chart["planetary_positions"][p]["longitude"]) % 360.0
               for p in sig}
        # per-planet: houses it signifies, its sub-lord, sub-lord's houses
        phouses = {p: _houses(sig[p]) for p in sig}

        def sub_confirms(planet):
            if planet not in lon:
                return None
            sub = sub_lord_for_longitude(lon[planet])
            return bool(phouses.get(sub, set()) & MARR)

        def strong_neg(planet):     # signifies a negation house at a strong tier
            return any(h in NEG and (sig[planet][h]["tier"] or 9) <= 2 for h in sig[planet])

        d9 = VSF.merge_varga_significations(chart, hr.varga_for(["marriage"]))
        for ev in e.dated_events():
            if ev.kind != "marriage":
                continue
            evd = _dt.date.fromisoformat(ev.date_iso)
            tgt = H._containing_ad(facts, evd)
            if not tgt:
                continue
            md, ad, ss = tgt
            r = TR.build_timing_ranking(facts, [2, 7, 11], as_of=evd, karaka=kar,
                                        extra_significations=d9) or {}
            w = r.get("windows") or []
            plaus = [x for x in w if _overlaps(x, lo, hi)]
            ti = next((i for i, x in enumerate(plaus) if H._same(x, md, ad, ss)), None)
            if ti is None or not plaus:
                continue
            rank, n = ti + 1, len(plaus)
            # recoverability
            md_7 = 7 in phouses.get(md, set())
            ad_7 = 7 in phouses.get(ad, set())
            ad_subok = sub_confirms(ad)
            recoverable = md_7 or ad_7 or bool(ad_subok)
            # demotable windows above
            above = plaus[:ti]
            dem = 0
            for x in above:
                xad = x["ad_lord"]
                sc = sub_confirms(xad)
                if (xad in sig and strong_neg(xad)) or (sc is False):
                    dem += 1
            dem_frac = dem / len(above) if above else 0.0
            good = rank > 3 and recoverable and dem_frac >= 0.5
            if good:
                rec_why = []
                if ad_7: rec_why.append(f"{ad}(AD) signifies 7")
                if md_7: rec_why.append(f"{md}(MD) signifies 7")
                if ad_subok: rec_why.append(f"{ad} sub-lord confirms (signifies 2/7/11)")
                cands.append({
                    "name": e.name, "date": ev.date_iso, "md": md, "ad": ad,
                    "rank": rank, "n": n, "above": len(above), "dem": dem,
                    "dem_frac": dem_frac, "rec": "; ".join(rec_why),
                    "true_marr": sorted(phouses.get(ad, set()) & MARR),
                    "top3": [(x["md_lord"], x["ad_lord"], x.get("sig_hits")) for x in plaus[:3]],
                })

    # difficulty = rank depth (primary) then #demotions needed
    cands.sort(key=lambda c: (c["rank"], c["dem"]))
    out = [f"# SELECTED CASES: ranker buries, criteria should recover ({len(cands)} found)",
           "# good = true window rank>3, recoverable, >=50% of windows above are demotable.", ""]
    for c in cands:
        out.append(f"## {c['name']}  married {c['date']}  [difficulty rank#{c['rank']}/{c['n']}]")
        out.append(f"   true window: {c['md']}-{c['ad']}  (AD signifies marriage houses {c['true_marr']})")
        out.append(f"   RECOVERABLE via: {c['rec']}")
        out.append(f"   windows above it: {c['above']}, demotable by criteria: {c['dem']} ({100*c['dem_frac']:.0f}%)")
        out.append(f"   current top-3: {c['top3']}")
        out.append("")
    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_whitebox_select_cases.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
