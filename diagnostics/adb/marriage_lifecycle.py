"""
diagnostics/adb/marriage_lifecycle.py
CONFIDENCE check (Sulabh S188): do the TOP-ranked marriage windows lie within the
marriageable lifecycle? A ranking that peaks before ~16, after ~60, or after the
native's death is not confident, however good its in-horizon rank looks.

For each chart it ranks marriage windows exactly as the LIVE pipeline does (karaka
Venus ON, full lifetime), takes the lifetime-peak window(s) + the full top-3, and
reports the native's AGE at each, flagging implausible ones (and any that fall after
a known death). Measure only.

    python diagnostics/adb/marriage_lifecycle.py [export]
"""
from __future__ import annotations

import datetime as _dt
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
for p in (_ROOT, _HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import adb_ingest as I  # type: ignore
import adb_chart as C  # type: ignore
from agent.astro import timing_ranker as TR  # noqa: E402
from agent.astro import house_roles as hr  # noqa: E402

PLAUSIBLE_LOW, PLAUSIBLE_HIGH = 16, 60   # marriageable age band (generous)


def _age(dob_iso: str, window_start: str):
    d0 = _dt.date.fromisoformat(dob_iso)
    ws = TR._parse_window_date(window_start)
    if ws is None:
        return None
    return round((ws - d0).days / 365.25, 1)


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_HERE, "public_figures.json")
    entries = I.load_any(path)
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]
    karaka = hr.karaka_for(["marriage"])  # exactly what the live pipeline passes

    rows, n_ok, n_total = [], 0, 0
    for e in aa:
        if not e.dob_iso:
            continue
        try:
            facts = C.build_facts(e)
            chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        r = TR.build_timing_ranking(facts, {2: 1.0, 7: 1.0, 11: 1.0}, karaka=karaka) or {}
        peaks = r.get("lifetime_peaks") or []
        if not peaks:
            continue
        n_total += 1
        death = next((ev.date_iso for ev in e.events if ev.kind == "death" and ev.date_iso), None)
        death_age = _age(e.dob_iso, _dt.date.fromisoformat(death).strftime("%d %b %Y")) if death else None
        top = peaks[0]
        a = _age(e.dob_iso, top.get("start"))
        plausible = a is not None and PLAUSIBLE_LOW <= a <= PLAUSIBLE_HIGH and \
            (death_age is None or a <= death_age)
        if plausible:
            n_ok += 1
        # real marriage ages (for comparison)
        real = sorted({_age(e.dob_iso, _dt.date.fromisoformat(ev.date_iso).strftime("%d %b %Y"))
                       for ev in e.events if ev.kind == "marriage" and ev.date_iso})
        rows.append((e.name, a, plausible, real, death_age,
                     f"{top.get('md_lord')}-{top.get('ad_lord')} {top.get('start')} (sc {top.get('score')})"))

    out = ["# Marriage lifecycle-confidence check (top lifetime window age)",
           f"# export {os.path.basename(path)}  band [{PLAUSIBLE_LOW},{PLAUSIBLE_HIGH}]  karaka={karaka}",
           "# plausible = top window age in band AND not after death.", "",
           "| person | top-window age | plausible? | real marriage age(s) | death age | top window |",
           "|---|---|---|---|---|---|"]
    for name, a, ok, real, da, w in sorted(rows, key=lambda r: (r[2], r[1] or 0)):
        out.append(f"| {name} | {a} | {'YES' if ok else 'NO'} | "
                   f"{','.join(str(x) for x in real) or '-'} | {da or '-'} | {w} |")
    out.append("")
    out.append(f"**Top marriage window is within the marriageable lifecycle: "
               f"{n_ok}/{n_total} ({100*n_ok/n_total:.0f}%)**" if n_total else "no charts")
    implausible = [r for r in rows if not r[2]]
    if implausible:
        out.append(f"\n## IMPLAUSIBLE top windows ({len(implausible)}):")
        for name, a, ok, real, da, w in implausible:
            why = ("pre-16" if a is not None and a < PLAUSIBLE_LOW else
                   "post-60" if a is not None and a > PLAUSIBLE_HIGH else
                   "after death" if da is not None and a is not None and a > da else "?")
            out.append(f"- {name}: age {a} ({why}) -- {w}")

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_marriage_lifecycle.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
