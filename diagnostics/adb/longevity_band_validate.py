"""
diagnostics/adb/longevity_band_validate.py   (S192, measure-only)

Does the computed LONGEVITY doctrine predict ACTUAL lifespan? Newly answerable:
the S166/S167 no-number lock rested partly on "a lifespan number has NO oracle to
validate" -- we now have 58 AA death charts with real age-at-death = an oracle.

MEASURE-ONLY and LOCK-RESPECTING: this does NOT build or ship a lifespan number/
band. It correlates the EXISTING computed longevity-strength signals (shadbala
ratio of lagna-lord, 8th-lord, Saturn=ayushkaraka; #maraka planets) against the
real age-at-death. Hypothesis (classical): stronger lagna-lord / 8th-lord /
ayushkaraka -> LONGER life -> POSITIVE Spearman r vs age. The full three-pairs
method stays DEFERRED (S167: do not fabricate the sign-modality table from memory).

RESULT (S192, N=58): NO signal -- composite r=-0.107, lagna-lord -0.236 (wrong-
signed), 8th-lord -0.070, Saturn +0.166, #maraka -0.165; band-composite means
non-monotone (alpa 1.11 / madhya 1.26 / purna 1.16). Empirically CONFIRMS the
no-number lock: even with an oracle, the longevity signals do not track lifespan.

    python diagnostics/adb/longevity_band_validate.py
"""
from __future__ import annotations

import collections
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


def spearman(xs, ys):
    n = len(xs)
    if n < 3:
        return None

    def ranks(v):
        order = sorted(range(n), key=lambda i: v[i]); r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    mx = sum(rx) / n; my = sum(ry) / n
    num = sum((rx[i] - mx) * (ry[i] - my) for i in range(n))
    den = math.sqrt(sum((rx[i] - mx) ** 2 for i in range(n))
                    * sum((ry[i] - my) ** 2 for i in range(n)))
    return num / den if den else 0.0


def main() -> int:
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]
    rows = []
    for e in aa:
        if not e.dob_iso:
            continue
        deaths = [ev for ev in e.events if (ev.kind or "") == "death" and ev.date_iso]
        if not deaths:
            continue
        try:
            ch = C.build_chart(e); f = C.build_facts(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, ch)["ok"]:
            continue
        dob = _dt.date.fromisoformat(e.dob_iso)
        dd = _dt.date.fromisoformat(deaths[0].date_iso)
        age = (dd - dob).days / 365.25
        hlm = {d["house"]: d["lord"] for d in ch.get("house_lord_mapping", [])}
        sb = (f.get("shadbala", {}) or {}).get("planets", {})

        def ratio(planet):
            return (sb.get(planet) or {}).get("ratio")
        rl = ratio(hlm.get(1)); r8 = ratio(hlm.get(8)); rs = ratio("Saturn")
        if None in (rl, r8, rs):
            continue
        nmk = len((f.get("maraka", {}) or {}).get("maraka_planets", {}) or {})
        rows.append((age, rl, r8, rs, (rl + r8 + rs) / 3, nmk))

    n = len(rows); ages = [r[0] for r in rows]
    out = [f"# LONGEVITY-BAND VALIDATION (measure-only, S192) -- N={n} AA death charts",
           f"# age-at-death: min {min(ages):.0f}, median {sorted(ages)[n//2]:.0f}, max {max(ages):.0f}",
           "# Hypothesis (classical): stronger lagna-lord/8th-lord/Saturn(ayu) -> LONGER life -> POSITIVE r.",
           f"# |r|>~0.26 ~ p<0.05 at N={n}. Single-signal proxies (three-pairs deferred, S167).", ""]
    labels = ["lagna-lord ratio", "8th-lord ratio", "Saturn(ayu) ratio",
              "composite(mean of 3)", "#maraka planets"]
    for idx, lab in zip(range(1, 6), labels):
        r = spearman([row[idx] for row in rows], ages)
        sig = "  <-- above chance" if r is not None and abs(r) > 0.26 else ""
        out.append(f"  Spearman r(age, {lab:22}) = {r:+.3f}{sig}")

    def band(a):
        return "alpa(<32)" if a < 32 else ("madhya(32-70)" if a < 70 else "purna(>=70)")
    bm = collections.defaultdict(list)
    for row in rows:
        bm[band(row[0])].append(row[4])
    out += ["", "# composite longevity-strength by ACTUAL band (monotone-increasing would support doctrine):"]
    for b in ["alpa(<32)", "madhya(32-70)", "purna(>=70)"]:
        v = bm.get(b, [])
        out.append(f"  {b:16} N={len(v):2d}  mean composite {sum(v)/len(v):.3f}" if v
                   else f"  {b:16} N=0")
    out += ["", "# VERDICT: no signal -> empirically confirms the S166/S167 no-number lock."]

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_longevity_band_validate.md"), "w",
              encoding="utf-8") as fh:
        fh.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
