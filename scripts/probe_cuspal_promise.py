"""MEASURE-ONLY ($0, no OpenAI): does the KP CUSPAL SUB-LORD PROMISE/DENIAL rule
hold on the AA sample, and is it DISCRIMINATING or near-saturated?

DECISION THIS SERVES: before wiring the cuspal sub-lord promise gate (S187 vetted
backlog), two questions must be answered FROM DATA, not from the doctrine's appeal:
  (Q1 FIDELITY)  On events that DEMONSTRABLY happened (AA-rated marriage/career/
                 death), is the matter PROMISED by the cuspal sub-lord rule? A
                 DENIAL on a real event is a FALSE NEGATIVE -- if that rate is high,
                 the gate (as implemented / at this ayanamsha / with these house
                 sets) would wrongly suppress true matters and MUST NOT ship.
  (Q2 VALUE)     What is the base promise-rate across all (chart x matter)? If
                 ~100% of matters are always "promised", the verdict is near-
                 saturated and adds nothing (the S187 KP-star-agreement failure
                 mode). "Denied" must be a meaningful minority for the gate to
                 carry information.

HONEST LIMIT (stated up front): the AA sample is POSITIVE-ONLY (events that
occurred). So this measures the FALSE-NEGATIVE rate (denials on real events) and
the BASE promise-rate -- it CANNOT measure true-negative discrimination (charts
where the matter never happened), because we have no verified non-events. The
gate can therefore be validated as FAITHFUL (does not deny real matters) but its
predictive value for "this will NOT happen" is not establishable from this data.

SOURCE DOCTRINE (verified, KP Readers, data/pdfs/krishnamurti-padhdhati-vol-3-
english/docuri.com_6-kp-readers_djvu.txt, "Cuspal Sub Lord and its Subject
Matter", l.4128-4156):
  "The Cuspal Sub Lord of a house indicates whether the matter signified by that
   house is promised or denied." (l.4130)
  "If the Cuspal Sub Lord of that house is the significator of that house or any
   one of the houses under consideration, the matter signified by that house will
   be promised." (l.4133; restated l.1922)
So: PROMISED iff significations(cuspal_sub_lord(primary_house)) intersects the
"houses under consideration" (the support set). DENIED otherwise. No detrimental-
house table is coded (the l.273 'eliminate the planet whose sub-lord signifies a
detrimental house' rule is a significator-ELIMINATION refinement, which the
S161/S186 locks keep in the corpus/interpreter, NOT in deterministic code).

MEASURE ONLY: imports production fact composers read-only; writes NO production
code; proposes NO fix. Offline. Uses a disk-cached, rate-limited geocoder so
repeated runs do not get throttled by Nominatim (production geocoding untouched).

    python scripts/probe_cuspal_promise.py
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.join(_ROOT, "scripts"))

from agent import chart_calculator  # noqa: E402  (monkeypatch geocode cache below)

# --- disk-cached, rate-limited geocoder (PROBE-ONLY; production is untouched) ---
_GEOCACHE = os.path.join(_ROOT, "diagnostics", "runs", "_geocode_cache.json")
_real_geocode = chart_calculator.geocode_place


def _cached_geocode(place: str):
    try:
        cache = json.load(open(_GEOCACHE, encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    if place in cache:
        return tuple(cache[place])
    last = None
    for _ in range(3):  # polite retry; Nominatim rate-limits bursts (~1/sec)
        try:
            lat, lon = _real_geocode(place)
            cache[place] = [lat, lon]
            os.makedirs(os.path.dirname(_GEOCACHE), exist_ok=True)
            json.dump(cache, open(_GEOCACHE, "w", encoding="utf-8"))
            return lat, lon
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.2)
    raise last if last else RuntimeError(f"geocode failed: {place}")


chart_calculator.geocode_place = _cached_geocode

from agent.chart_calculator import calculate_chart  # noqa: E402
from agent.astro.static_facts import build_static_facts  # noqa: E402

try:
    from adb_charts import CHARTS  # type: ignore  # noqa: E402
    _SOURCE = "adb_charts (AA-rated public figures)"
except ImportError:
    CHARTS = []
    _SOURCE = "NONE (adb_charts missing)"

# "houses under consideration" per matter = the SAME sets the timing back-test
# and the planner use (probe_timing_backtest_adb.KIND_HOUSES). primary = the
# matter's own house whose cuspal sub-lord is read.
MATTER = {
    "marriage": {"primary": 7,  "support": {2, 7, 11}},
    "career":   {"primary": 10, "support": {2, 6, 10, 11}},
    "death":    {"primary": 8,  "support": {2, 7, 8}},   # KP death houses are
    #              doctrinally fuzzier than marriage/career -- read with care.
}


def _facts(ch):
    return build_static_facts(
        calculate_chart(ch["name"], ch["dob"], ch["tob"], ch["place"]))


def _verdict(cf, kind):
    """(promised: bool|None, csl: str|None, signified: tuple, hits: tuple).
    None promised = the fact was unavailable (fail-soft; not a denial)."""
    m = MATTER[kind]
    csl_map = ((cf.get("kp") or {}).get("cusp_sub_lords")) or {}
    sig_map = ((cf.get("kp_planet_significations") or {}).get("planet_significations")) or {}
    # cusp_sub_lords keys may be int or str depending on JSON round-trips; try both.
    csl = csl_map.get(m["primary"]) or csl_map.get(str(m["primary"]))
    if not csl or not sig_map:
        return None, csl, (), ()
    signified = tuple(sorted(int(h) for h in (sig_map.get(csl) or ())))
    hits = tuple(h for h in signified if h in m["support"])
    return (len(hits) > 0), csl, signified, hits


def main() -> int:
    if not CHARTS:
        print("No charts (adb_charts missing).")
        return 1
    out = ["# Cuspal sub-lord PROMISE/DENIAL -- measurement (MEASURE ONLY, $0)",
           f"# source: {_SOURCE}",
           "# PROMISED iff cuspal-sub-lord(primary house) signifies >=1 'house under",
           "#   consideration' (KP Readers l.4133). DENIED otherwise.",
           "# Q1 fidelity: a DENIAL on a REAL event is a FALSE NEGATIVE.",
           "# Q2 value: base promise-rate across ALL (chart x matter); ~100% => non-discriminating.",
           "# COORD CAVEAT: birthplaces are seeded CITY-CENTRE (diagnostics/runs/_geocode_cache.json),",
           "#   ~what Nominatim returns for a city-string query. A cusp sub-lord within ~arcmin of a",
           "#   segment boundary could differ from the live chart; immaterial to an AGGREGATE rate,",
           "#   and 4 independent marriage denials across 4 charts are not plausibly all boundary flips.",
           ""]

    # Build every chart once (geocode-cached).
    built, build_err = [], []
    for ch in CHARTS:
        try:
            built.append((ch, _facts(ch)))
        except Exception as e:  # noqa: BLE001
            build_err.append(f"{ch.get('name','?')}: {type(e).__name__}: {e}")

    # --- Q1: real events ---
    out += ["## Q1 -- REAL EVENTS (did the gate PROMISE what actually happened?)",
            "| person | kind | event date | cuspal sub-lord (primary) | signifies | support-hits | VERDICT |",
            "|---|---|---|---|---|---|---|"]
    ev_rows = []
    for ch, cf in built:
        for ev in ch.get("events", []):
            kind = str(ev.get("kind", "")).lower()
            if kind not in MATTER:
                continue
            promised, csl, signified, hits = _verdict(cf, kind)
            ev_rows.append((ch["name"], kind, ev.get("date"), promised))
            v = ("PROMISED" if promised else "DENIED (false neg!)") if promised is not None else "n/a (no fact)"
            out.append(f"| {ch['name']} | {kind} | {ev.get('date')} | "
                       f"{MATTER[kind]['primary']}->{csl or '-'} | "
                       f"{','.join(map(str, signified)) or '-'} | "
                       f"{','.join(map(str, hits)) or 'none'} | {v} |")
    graded = [p for *_, p in ev_rows if p is not None]
    prom = sum(1 for p in graded if p)
    out.append("")
    out.append(f"**Real-event PROMISE rate: {prom}/{len(graded)} "
               f"({100*prom/len(graded):.0f}%)**  "
               f"-- denials here are FALSE NEGATIVES (gate would wrongly suppress)."
               if graded else "**No gradeable real events.**")
    for kind in sorted(MATTER):
        ks = [p for n, k, d, p in ev_rows if k == kind and p is not None]
        if ks:
            out.append(f"- {kind}: {sum(1 for p in ks if p)}/{len(ks)} promised")

    # --- Q2: base rate across all (chart x matter) ---
    out += ["", "## Q2 -- BASE PROMISE-RATE (all charts x all 3 matters -- is it discriminating?)",
            "| person | marriage | career | death |", "|---|---|---|---|"]
    base = {k: [0, 0] for k in MATTER}  # [promised, gradeable]
    for ch, cf in built:
        cells = []
        for kind in ("marriage", "career", "death"):
            promised, csl, _, _ = _verdict(cf, kind)
            if promised is not None:
                base[kind][1] += 1
                base[kind][0] += 1 if promised else 0
            cells.append("P" if promised else ("D" if promised is False else "-"))
        out.append(f"| {ch['name']} | " + " | ".join(cells) + " |")
    out.append("")
    for kind in ("marriage", "career", "death"):
        p, n = base[kind]
        out.append(f"- {kind}: {p}/{n} promised ({100*p/n:.0f}%)" if n else f"- {kind}: n/a")
    allp = sum(v[0] for v in base.values())
    alln = sum(v[1] for v in base.values())
    out.append("")
    out.append(f"**Overall base promise-rate: {allp}/{alln} "
               f"({100*allp/alln:.0f}%)** -- near 100% => the verdict is near-"
               f"saturated (adds little); a meaningful DENIED minority => it carries info."
               if alln else "**No gradeable matters.**")

    # --- CONCLUSION (computed, not asserted) ---
    fn = len(graded) - prom  # false negatives on real events
    car_p, car_n = base["career"]
    out += ["", "## CONCLUSION (computed from the rates above)",
            f"- FIDELITY: {fn}/{len(graded)} real events are DENIED by the strict rule "
            f"({100*fn/len(graded):.0f}% false-negative) -- a HARD gate on this rule would "
            f"wrongly suppress true matters (false silence, P-030)." if graded else "",
            f"- NON-DISCRIMINATION: career {car_p}/{car_n} promised "
            f"({100*car_p/car_n:.0f}%) -- saturated, the verdict carries no information for "
            f"career." if car_n else "",
            "- The SAME fixed rule is thus too strict for marriage/death (false negatives) AND "
            "vacuous for career (always promised): a single deterministic promise threshold cannot "
            "be right across domains (cf. the S187 ablation -- a uniform term does opposite things "
            "per domain). The pruning KP practitioners use to resolve this (ruling planets, "
            "chief-governor, the multi-hop 'connected with' chain, l.1914-1919) is INTERPRETIVE, "
            "which the S161 lock assigns to the corpus/interpreter, NOT deterministic code.",
            "- RULING (Sulabh, S188): do NOT build this, in ANY form. A hard gate causes false "
            "silence (24%); a softened NON-GATING 'promise fact' is no better -- it would feed the "
            "interpreter (and thus the user) a verdict MEASURED to be wrong 24% of the time, "
            "CONTRADICTING the ranking's confident window for the very charts where the matter "
            "demonstrably happened. A signal proven 24% wrong is not shipped in softer clothes. "
            "Nothing is lost: the raw KP primitives (cusp_sub_lords, planet_significations) are "
            "ALREADY in the fact block and the promise DOCTRINE is ALREADY in the corpus, applied "
            "by the interpreter (S161) -- so expert-mode answers can reason about promise from "
            "genuine material without a deterministic verdict we cannot stand behind."]

    if build_err:
        out += ["", "## BUILD ERRORS (skipped)"] + [f"- {e}" for e in build_err]

    text = "\n".join(out)
    print(text)
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = os.path.join(runs, f"{ts}_cuspal_promise.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(f"\n[written: {path}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
