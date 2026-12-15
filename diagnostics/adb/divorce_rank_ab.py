"""
diagnostics/adb/divorce_rank_ab.py
End-to-end for DIVORCE / SEPARATION timing, same method + rank-movement metric as
death_rank_ab.py (mean-norm IH + MRR IH; paired vs a baseline).

VETTED SOURCE (S189, quotes pinned in SESSION_LOG / the doctrine sweep):
  KP is the explicit school for separation TIMING.
  - Houses 6 + 12 are THE consensus separation houses: "Separation of husband and
    wife 6-12" (Astro-secrets&KP Pt1 l.8606); "the three planets which are
    significators of 6 or 12 give separation which may even lead to divorce"
    (Pt5 l.8412); KSK: 12th = separation from partner, 6th = temporary separation,
    8th = quarrel/discord BUT STILL LIVING TOGETHER (Pt3 l.7485).
  - 1 + 10 are the trigger: significators of 2,7,11 that are ALSO of 1,6,10 cause
    separation (Pt5 l.8358; Pt3 l.7510 "separation when significators of 1,6,10
    operate").
  - 8 is CONTESTED: Pt3 l.703 lists "6,10,12 and 8" for divorce, but
    K-P-Progeny-Romance l.8951 EXCLUDES it ("8 cannot be taken as house for
    separation since it is 2nd from 7th" = maraka for the union = death of spouse).
  - Karaka = VENUS (kalatra karaka; BPHS-1 l.3832 "7th from Venus = wife",
    l.1912 "Venus joining a malefic -> loss of wife").
  - Navamsa (D9) governs the spouse generally (BPHS-1 l.1084 "Navamsa for spouse");
    NO breakdown-specific D9 rule was found -> D9 is an extension to TEST, not assume.

So we test the SOURCE-DEFENSIBLE house sets (not a data-fit search), then on the
core [6,12] set the Venus karaka + D9 varga levers. as_of = divorce/separation date.

CAVEAT: divorce N is SMALL on the AA sample (built S189 from public figures); many
dates are FILING/SEPARATION not finalized -- within a dasha-period's resolution.
Treat every delta as indicative, not firm.

    python diagnostics/adb/divorce_rank_ab.py [export]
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
from agent.astro import varga_significator_facts as VSF  # noqa: E402

_KIND = "divorce"
VENUS = {"Venus"}

# source-defensible house sets (NOT a data-fit sweep -- each is cited above)
HOUSE_SETS = {
    "[6,12] core":        [6, 12],
    "[1,6,10,12] negation": [1, 6, 10, 12],
    "[6,8,10,12] Pt3":    [6, 8, 10, 12],
}


def _ranks(facts, date_iso, houses, karaka, extra):
    ev = _dt.date.fromisoformat(date_iso)
    r = TR.build_timing_ranking(facts, houses, as_of=ev, karaka=(karaka or None),
                                extra_significations=extra) or {}
    w = r.get("windows") or []
    tgt = H._containing_ad(facts, ev)
    if not tgt or not w:
        return None
    full = next((i + 1 for i, x in enumerate(w) if H._same(x, *tgt)), None)
    inh = H._inhorizon_list(w, ev)
    ih = next((i + 1 for i, x in enumerate(inh) if H._same(x, *tgt)), None)
    if ih is None or not inh:
        return None
    return (ih / len(inh), ih, (full / len(w)) if full else 1.0)


def _summarise(rows, per_event, order, baseline_label):
    out = ["| config | N | mean-norm IH | MRR IH | mean-norm FULL | vs base b/w/s |",
           "|---|---|---|---|---|---|"]
    base_pe = per_event.get(baseline_label, {})
    for label in order:
        data = rows.get(label) or []
        if not data:
            continue
        n = len(data)
        mn = sum(d[0] for d in data) / n
        mrr = sum(1.0 / d[1] for d in data) / n
        mnf = sum(d[2] for d in data) / n
        pe = per_event.get(label, {})
        b = w = s = 0
        for kk, vv in pe.items():
            if kk in base_pe:
                if vv < base_pe[kk] - 1e-9:
                    b += 1
                elif vv > base_pe[kk] + 1e-9:
                    w += 1
                else:
                    s += 1
        cmp = "-" if label == baseline_label else f"{b}/{w}/{s}"
        out.append(f"| {label} | {n} | {mn:.3f} | {mrr:.3f} | {mnf:.3f} | {cmp} |")
    return out


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_HERE, "public_figures.json")
    entries = I.load_any(path)
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]

    # cache built charts/facts + D9 per entry (one build)
    built = []
    for e in aa:
        try:
            facts = C.build_facts(e); chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        d9 = VSF.merge_varga_significations(chart, ["D9"])
        evs = [ev for ev in e.dated_events() if ev.kind == _KIND]
        if evs:
            built.append((e, facts, d9, evs))

    # PART A: which SOURCED house set ranks best at D1-base (no karaka/varga)
    a_rows, a_pe = {}, {}
    for e, facts, d9, evs in built:
        for label, houses in HOUSE_SETS.items():
            for ev in evs:
                m = _ranks(facts, ev.date_iso, houses, None, None)
                if m is None:
                    continue
                a_rows.setdefault(label, []).append(m)
                a_pe.setdefault(label, {})[f"{e.adb_id}:{ev.date_iso}"] = m[0]

    # PART B: on the CORE [6,12] set, the Venus karaka + D9 varga levers
    core = HOUSE_SETS["[6,12] core"]
    b_cfgs = [
        ("[6,12] base", None, None),
        ("+Venus karaka", VENUS, None),
        ("+D9 navamsa", None, "D9"),
        ("+Venus+D9", VENUS, "D9"),
    ]
    b_rows, b_pe = {}, {}
    for e, facts, d9, evs in built:
        for label, k, varga in b_cfgs:
            extra = d9 if varga == "D9" else None
            for ev in evs:
                m = _ranks(facts, ev.date_iso, core, k, extra)
                if m is None:
                    continue
                b_rows.setdefault(label, []).append(m)
                b_pe.setdefault(label, {})[f"{e.adb_id}:{ev.date_iso}"] = m[0]

    n_events = sum(len(evs) for _, _, _, evs in built)
    out = ["# DIVORCE / SEPARATION levers by RANK MOVEMENT (S189)",
           f"# N={n_events} divorce events across {len(built)} charts -- SMALL; indicative.",
           "# mean-norm 0 best, MRR higher better. Houses: KP separation doctrine (6,12 core).",
           "",
           "## A. Source-defensible HOUSE SETS at D1-base (no karaka/varga)"]
    out += _summarise(a_rows, a_pe, list(HOUSE_SETS), "[6,12] core")
    out += ["", "## B. On the [6,12] core: Venus karaka + D9 navamsa levers"]
    out += _summarise(b_rows, b_pe, [c[0] for c in b_cfgs], "[6,12] base")

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_divorce_rank_ab.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
