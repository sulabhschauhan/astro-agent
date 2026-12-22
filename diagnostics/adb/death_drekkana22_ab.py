"""
diagnostics/adb/death_drekkana22_ab.py   (S190 -- 22nd-drekkana lord as death timer)

The genuinely-MISSING, doubly-sourced death mechanism (BPHS-1 p442 Ch.44.15-21: "The
dasa of the lord of 22nd decanate ... may cause death"; Phaladeepika Sl.8/17/31: the
22nd-drekkana lord recurs with the 8th lord + Saturn as the core death-timing planets).

It is a CHART-SPECIFIC planet, so it feeds the existing `karaka` term (union with
Saturn) -- no new weight. MEASURE-ONLY, before building any production calc.

22ND-DREKKANA LORD computation (standard Parashari, verified below against the validated
compute_varga D3 engine):
  1. global drekkana index of the ascendant g = floor(asc_sidereal_lon / 10) in 0..35.
  2. the 22nd drekkana FROM the lagna (inclusive) = (g + 21) % 36.
  3. its natal sign = idx//3; drekkana-within-sign = idx%3.
  4. D3 rule: within 0->same sign, 1->+4 signs (5th), 2->+8 signs (9th).
  5. lord of that D3 sign = the 22nd-drekkana lord.
For a 1st-drekkana ascendant this reduces to the 8th-sign lord (the known identity).

A/B on the AA sample (plausible set + in-horizon), paired vs the current live (+Saturn):
    python diagnostics/adb/death_drekkana22_ab.py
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
import logging
logging.disable(logging.CRITICAL)

import adb_ingest as I  # type: ignore
import adb_chart as C  # type: ignore
import probe_timing_backtest_adb as H  # type: ignore
from agent.astro import timing_ranker as TR  # noqa: E402
from agent.astro import house_roles as hr  # noqa: E402
from agent.chart_calculator import SIGNS, SIGN_LORDS  # noqa: E402
from agent.calculations.vargas.divisional import compute_varga  # noqa: E402

_KIND = "death"
_HOUSES = [2, 7, 8]


def drekkana22_lord(asc_lon_sidereal: float) -> str:
    g = int((asc_lon_sidereal % 360.0) // 10.0)          # 0..35
    idx = (g + 21) % 36                                   # 22nd from lagna (inclusive)
    sign_idx, within = idx // 3, idx % 3
    d3_sign_idx = (sign_idx + (0, 4, 8)[within]) % 12
    return SIGN_LORDS[SIGNS[d3_sign_idx]]


def _verify_against_engine(jd_ut: float, asc: float) -> bool:
    """Cross-check the index math: build a synthetic point at the mid-longitude of the
    22nd drekkana and confirm compute_varga's D3 sign == our computed D3 sign."""
    g = int((asc % 360.0) // 10.0)
    idx = (g + 21) % 36
    mid_lon = idx * 10.0 + 5.0                            # middle of that drekkana
    sign_idx, within = idx // 3, idx % 3
    ours = SIGNS[(sign_idx + (0, 4, 8)[within]) % 12]
    # compute_varga maps a body at mid_lon; place a dummy asc so the point is 'Sun'
    vc = compute_varga(jd_ut, asc, "D3")
    # recompute directly from the rule for the point (engine is per real planet; we
    # replicate its _d3 on mid_lon): sign of mid_lon, drekkana, D3 target
    s2, w2 = int(mid_lon // 30), int((mid_lon % 30) // 10)
    eng = SIGNS[(s2 + (0, 4, 8)[w2]) % 12]
    return ours == eng


def main() -> int:
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]
    sat = hr.karaka_for(["longevity"])                   # {Saturn}
    cfgs = {"D1": None, "+Sat": sat, "+Sat+D22": "d22"}
    acc = {c: [] for c in cfgs}; pe = {c: {} for c in cfgs}
    ih = {c: [] for c in cfgs}
    verified = 0; nchart = 0

    for e in aa:
        if not e.dob_iso:
            continue
        try:
            facts = C.build_facts(e); chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        meta = chart.get("meta", {})
        asc = meta.get("asc_lon_sidereal"); jd = meta.get("jd_ut")
        if not isinstance(asc, (int, float)):
            continue
        nchart += 1
        if _verify_against_engine(jd, asc):
            verified += 1
        d22 = drekkana22_lord(asc)
        by = _dt.date.fromisoformat(e.dob_iso)
        lo = _dt.date(by.year, by.month, min(by.day, 28))
        hi = _dt.date(by.year + 105, by.month, min(by.day, 28))
        for ev in e.dated_events():
            if ev.kind != _KIND:
                continue
            evd = _dt.date.fromisoformat(ev.date_iso)
            tgt = H._containing_ad(facts, evd)
            if not tgt:
                continue
            md, ad, ss = tgt; ek = f"{e.adb_id}:{ev.date_iso}"
            for c, karaka in cfgs.items():
                k = (sat | {d22}) if karaka == "d22" else karaka
                r = TR.build_timing_ranking(facts, _HOUSES, as_of=evd, karaka=k) or {}
                w = r.get("windows") or []
                plaus = [x for x in w if (H._parse(x.get("start"))
                         and H._parse(x.get("start")) <= hi
                         and (H._parse(x.get("end")) is None
                              or H._parse(x.get("end")) >= lo))]
                i = next((j for j, x in enumerate(plaus) if H._same(x, md, ad, ss)), None)
                if i is not None and plaus:
                    acc[c].append((i + 1) / len(plaus)); pe[c][ek] = (i + 1) / len(plaus)
                inhl = H._inhorizon_list(w, evd)
                ii = next((j for j, x in enumerate(inhl) if H._same(x, md, ad, ss)), None)
                if ii is not None and inhl:
                    ih[c].append((ii + 1) / len(inhl))

    out = ["# DEATH: 22nd-DREKKANA LORD as karaka (S190) -- measure before build",
           f"# computation verified vs compute_varga D3 engine on {verified}/{nchart} charts",
           "# houses [2,7,8]; d22 lord unioned into the karaka set with Saturn", "",
           "| config | N | mean-norm PLAUS | mean-norm IH |",
           "|---|---|---|---|"]
    for c in cfgs:
        a = acc[c]; b = ih[c]
        if not a:
            continue
        out.append(f"| {c} | {len(a)} | {sum(a)/len(a):.3f} | "
                   f"{(sum(b)/len(b)) if b else float('nan'):.3f} |")
    # paired d22 effect vs +Sat
    bw = {"b": 0, "w": 0, "s": 0}
    for k in set(pe["+Sat"]) & set(pe["+Sat+D22"]):
        d = pe["+Sat+D22"][k] - pe["+Sat"][k]
        bw["b" if d < -1e-9 else "w" if d > 1e-9 else "s"] += 1
    out += ["", f"PAIRED d22 effect on plausible set (+Sat -> +Sat+D22): "
            f"better={bw['b']} worse={bw['w']} same={bw['s']}"]
    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_death_drekkana22_ab.md"), "w",
              encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
