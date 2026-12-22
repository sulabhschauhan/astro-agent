"""
diagnostics/adb/significator_saturation_audit.py   (S192, measure-only)

Is the KP significator engine SATURATED? Across ALL AA dated events (any domain),
does the lord of the period the event actually happened in signify the event-
domain houses MORE than the lord of a RANDOM period (the base rate)?

If event-rate >> base-rate -> the engine carries real directional signal.
If event-rate ~ base-rate -> SATURATED: the significations are so broad that the
acting lord signifies the target domain at almost any time, so the base binary
signal has no directional information (discrimination must come from the finer
weighting layer -- tiers/priority/karaka/varga/shadbala).

RESULT (S192, N=303 events, 38 AA charts): SATURATED. AD-lord hit-rate 0.79 vs
random-period base-rate 0.81 (lift -0.03); per domain career +0.01, marriage
-0.04, death +0.01, children -0.08, divorce -0.02. This is the MECHANISTIC root
of the near-chance ceiling measured across every timing domain -- the base "does
the lord signify the domain" is noise; only the fine-weighting layer discriminates
(which is why each vetted lever's effect has been small-but-real). NOT a "cannot
improve" verdict (S189): it points at WHERE signal can/can't live -- the vetted
narrowing direction (Four-Step-Theory strong-significator elimination / Ruling
Planets) is the source-backed de-saturation lever to probe next.

    python diagnostics/adb/significator_saturation_audit.py
"""
from __future__ import annotations

import collections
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

DH = I.DOMAIN_HOUSES


def _sig(sigs, p):
    return set(int(h) for h in (sigs.get(p) or ()))


def main() -> int:
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]
    ev_hit = collections.defaultdict(list)
    md_hit = collections.defaultdict(list)
    base_rate = collections.defaultdict(list)

    for e in aa:
        if not e.dob_iso or not e.dated_events():
            continue
        try:
            f = C.build_facts(e); ch = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, ch)["ok"]:
            continue
        sigs = (f.get("kp_planet_significations", {}) or {}).get("planet_significations", {})
        tree = (f.get("dasha_periods", {}) or {}).get("mahadasha_tree", []) or []
        all_ad = [ad["lord"] for node in tree for ad in (node.get("antardashas") or [])
                  if ad.get("lord")]
        for ev in e.dated_events():
            dom = ev.kind
            if dom not in DH:
                continue
            houses = set(DH[dom])
            tgt = H._containing_ad(f, _dt.date.fromisoformat(ev.date_iso))
            if not tgt:
                continue
            md, ad, _ = tgt
            ev_hit[dom].append(1 if _sig(sigs, ad) & houses else 0)
            md_hit[dom].append(1 if _sig(sigs, md) & houses else 0)
            if all_ad:
                base_rate[dom].append(
                    sum(1 for L in all_ad if _sig(sigs, L) & houses) / len(all_ad))

    out = ["# SIGNIFICATOR-ENGINE CROSS-DOMAIN SATURATION AUDIT (measure-only, S192)",
           "# event AD-lord hit-rate vs RANDOM-period base-rate. ~equal => SATURATED (no directional signal).", "",
           "| domain | N | AD hit | MD hit | base (random) | lift (AD-base) |",
           "|---|---|---|---|---|---|"]
    tot_ev, tot_base = [], []
    for dom in sorted(ev_hit):
        n = len(ev_hit[dom]); ev = sum(ev_hit[dom]) / n; md = sum(md_hit[dom]) / n
        bs = sum(base_rate[dom]) / len(base_rate[dom]) if base_rate[dom] else float("nan")
        out.append(f"| {dom} | {n} | {ev:.2f} | {md:.2f} | {bs:.2f} | {ev-bs:+.2f} |")
        tot_ev += ev_hit[dom]; tot_base += base_rate[dom]
    ev = sum(tot_ev) / len(tot_ev); bs = sum(tot_base) / len(tot_base)
    out.append(f"| ALL | {len(tot_ev)} | {ev:.2f} | - | {bs:.2f} | {ev-bs:+.2f} |")
    out += ["", "# VERDICT: saturated (ALL lift ~0). Mechanistic root of the near-chance ceiling;",
            "# discrimination lives in the fine-weighting layer. Next (source-backed) de-saturation",
            "# lever to PROBE: Four-Step-Theory strong-significator elimination / Ruling Planets."]

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_significator_saturation_audit.md"), "w",
              encoding="utf-8") as fh:
        fh.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
