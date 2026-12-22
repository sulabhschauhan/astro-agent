"""
diagnostics/adb/foursteps_desaturation_probe.py   (S193, measure-only)

FOUR-STEP-THEORY / strong-significator ELIMINATION probe -- the source-backed
de-saturation lever S192 pointed at.

BACKGROUND (S192): the KP significator engine is SATURATED -- the acting-period
AD-lord signifies the event-domain houses at ~the base rate of a RANDOM period
(measured lift -0.03), so the binary "does the lord signify the domain" carries
no directional signal; discrimination lives only in the fine-weighting layer.
The vetted, source-named de-saturation candidate is to ELIMINATE WEAK
significators and keep only STRONG ones:
  - Four-Step Theory (Sunil Gondhalekar): "weak significators are not used even
    if linked to the houses" -- the core rule CUTS weak tiers.
  - Ruling Planets (K.S. Krishnamurti): filter significators to the RP subset.
We currently keep ALL significations and only tier-WEIGHT them (S161). This
probe operationalises "prune to the strong tiers" as a tier cutoff K: keep a
(planet, house) signification iff its KP tier <= K.

Tiers (KP Reader II, strongest->weakest): 1 star_of_occupant, 2 occupant,
3 star_of_owner, 4 owner. Node-agency routes inherit tier 2/4 (S189). K=4 keeps
everything = the live baseline (control). K=1 is the most aggressive cut.

THREE MEASUREMENTS, measure-only, BEFORE any wiring:
  1. SATURATION -- does event AD-lord hit-rate pull ABOVE the random base-rate
     once weak significations are cut? (de-saturation => lift rises above ~0)
  2. FALSE-SILENCE -- how many true event-windows lose ALL domain signification
     under pruning? This is narrowing's failure mode (P-030): over-pruning drops
     a real significator and a true window vanishes. A wired change needs ZERO
     ADDED false-silence vs baseline -- watch it like a hawk.
  3. RANKING (marriage + death, honest plausible set, bootstrap CI): does pruning
     LOWER mean-norm vs no-prune without adding false-silence? Base config (D1
     significators only, no karaka/varga) so the pruning effect is ISOLATED.

WIRE ONLY IF discrimination rises with ZERO added false-silence.

    python diagnostics/adb/foursteps_desaturation_probe.py

(No real birth data; public figures only, AA/A Rodden, cross-checked.)
"""
from __future__ import annotations

import collections
import datetime as _dt
import os
import random
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
for p in (_ROOT, _HERE, os.path.join(_ROOT, "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

import adb_ingest as I  # type: ignore
import adb_chart as C  # type: ignore
import probe_timing_backtest_adb as H  # type: ignore
import eval_plausible as EP  # type: ignore  (PLAUSIBLE_AGE, honest-set bounds)
from agent.astro import timing_ranker as TR  # noqa: E402

DH = I.DOMAIN_HOUSES
KS = (4, 3, 2, 1)                 # 4 = no-prune control; 1 = most aggressive
RANK_KINDS = ("marriage", "death")


def _prune(sigs: dict, tiers: dict, K: int):
    """Keep only (planet, house) significations with KP tier <= K.

    Returns (pruned_significations {p: (houses,)}, pruned_tiers {p: {h: tier}}).
    A house present in the flat sig list but with NO tier entry is KEPT
    (ungradeable -> fail-safe, don't drop what you can't grade). A house whose
    tier is explicitly None (a contested node route -- should not occur
    post-S189) is treated as weakest and dropped for every K<=4."""
    psig, ptier = {}, {}
    for p, houses in sigs.items():
        tmap = tiers.get(p) or {}
        keep = []
        for h in houses:
            h = int(h)
            if h not in tmap:
                keep.append(h)                 # ungradeable -> keep (fail-safe)
                continue
            t = tmap[h]
            if t is not None and t <= K:
                keep.append(h)
        if keep:
            psig[p] = tuple(sorted(keep))
            ptier[p] = {h: tmap[h] for h in keep if h in tmap}
    return psig, ptier


def _pruned_facts(facts: dict, K: int) -> dict:
    """A shallow copy of facts with kp_planet_significations pruned to tier<=K.
    Every other fact key (dasha tree, transits, shadbala, positions) is shared
    read-only, so the ranker sees an otherwise-identical chart."""
    kp = facts.get("kp_planet_significations") or {}
    ps, pt = _prune(kp.get("planet_significations") or {},
                    kp.get("planet_signification_tiers") or {}, K)
    nf = dict(facts)
    nf["kp_planet_significations"] = {"planet_significations": ps,
                                      "planet_signification_tiers": pt}
    return nf


def _sigset(sigs: dict, p) -> set:
    return {int(h) for h in (sigs.get(p) or ())}


def _boot_delta(deltas, B=5000):
    """(mean, lo, hi) 95% CI of the mean of per-event deltas, bootstrap."""
    if not deltas:
        return None
    n = len(deltas)
    means = []
    for _ in range(B):
        means.append(sum(deltas[random.randrange(n)] for _ in range(n)) / n)
    means.sort()
    return (sum(deltas) / n, means[int(0.025 * B)], means[int(0.975 * B)])


def main() -> int:
    random.seed(20260101)          # deterministic bootstrap
    entries = I.load_any(os.path.join(_HERE, "public_figures.json"))
    aa = [e for e in entries if e.rodden.upper() in {"AA", "A"} and not e.time_unknown]

    # --- accumulators ---
    # saturation: per (K, domain) -> lists of 0/1 (event hit) and floats (base rate)
    ev_hit = collections.defaultdict(lambda: collections.defaultdict(list))
    base_rate = collections.defaultdict(lambda: collections.defaultdict(list))
    fsilence_sat = collections.defaultdict(lambda: collections.defaultdict(int))
    # ranking: per (K, kind) -> list of (norm_rank, chance_norm); plus dropped count
    rank_rows = collections.defaultdict(lambda: collections.defaultdict(list))
    rank_drop = collections.defaultdict(lambda: collections.defaultdict(int))
    n_charts = 0

    for e in aa:
        if not e.dob_iso or not e.dated_events():
            continue
        try:
            facts = C.build_facts(e); chart = C.build_chart(e)
        except Exception:  # noqa: BLE001
            continue
        if not C.cross_check(e, chart)["ok"]:
            continue
        n_charts += 1
        kp = facts.get("kp_planet_significations") or {}
        base_sigs = kp.get("planet_significations") or {}
        base_tiers = kp.get("planet_signification_tiers") or {}
        tree = (facts.get("dasha_periods") or {}).get("mahadasha_tree") or []
        all_ad = [ad["lord"] for node in tree for ad in (node.get("antardashas") or [])
                  if ad.get("lord")]

        # pre-prune once per K (reused across this chart's events)
        pruned = {K: _prune(base_sigs, base_tiers, K)[0] for K in KS}
        by = _dt.date.fromisoformat(e.dob_iso)

        for ev in e.dated_events():
            dom = ev.kind
            if dom not in DH:
                continue
            houses = set(DH[dom])
            evd = _dt.date.fromisoformat(ev.date_iso)
            tgt = H._containing_ad(facts, evd)
            if not tgt:
                continue
            md, ad, start_s = tgt

            # (1)+(2) SATURATION + false-silence under each K
            for K in KS:
                ps = pruned[K]
                hit = 1 if _sigset(ps, ad) & houses else 0
                ev_hit[K][dom].append(hit)
                if hit == 0:
                    fsilence_sat[K][dom] += 1    # true window has no domain sig => scores 0
                if all_ad:
                    base_rate[K][dom].append(
                        sum(1 for L in all_ad if _sigset(ps, L) & houses) / len(all_ad))

            # (3) RANKING on the honest plausible set (marriage + death only)
            if dom in RANK_KINDS:
                lo_age, hi_age = EP.PLAUSIBLE_AGE[dom]
                lo = _dt.date(by.year + lo_age, by.month, min(by.day, 28))
                hi = _dt.date(by.year + hi_age, by.month, min(by.day, 28))
                for K in KS:
                    r = TR.build_timing_ranking(_pruned_facts(facts, K), DH[dom],
                                                as_of=evd) or {}
                    windows = r.get("windows") or []
                    if not windows:
                        rank_drop[K][dom] += 1
                        continue
                    if not any(H._same(w, md, ad, start_s) for w in windows):
                        rank_drop[K][dom] += 1    # true window scored 0 / absent
                    plaus = [w for w in windows if EP._overlaps(w, lo, hi)]
                    rk, n = EP._rank_in(plaus, md, ad, start_s)
                    if rk is None or n == 0:
                        continue
                    cm, _ = EP._chance(n)
                    rank_rows[K][dom].append((rk / n, cm))

    # ---------------- report ----------------
    out = ["# FOUR-STEP STRONG-SIGNIFICATOR ELIMINATION PROBE (measure-only, S193)",
           f"# charts used (AA/A, cross-checked): {n_charts}. Prune = keep KP tier<=K.",
           f"# K=4 is the live no-prune control; K=1 is the most aggressive cut.", ""]

    # (1) saturation table
    out += ["## 1. SATURATION -- event AD-lord hit-rate vs random base-rate (lift = ev-base)",
            "## de-saturation would show lift rising ABOVE ~0 as K tightens.", "",
            "| K | domain | N | event hit | base (random) | lift |",
            "|---|---|---|---|---|---|"]
    doms = sorted({d for K in KS for d in ev_hit[K]})
    for K in KS:
        tot_ev, tot_bs = [], []
        for dom in doms:
            n = len(ev_hit[K][dom])
            if not n:
                continue
            ev = sum(ev_hit[K][dom]) / n
            bs = (sum(base_rate[K][dom]) / len(base_rate[K][dom])
                  if base_rate[K][dom] else float("nan"))
            tot_ev += ev_hit[K][dom]; tot_bs += base_rate[K][dom]
            tag = "  (control)" if K == 4 else ""
            out.append(f"| {K} | {dom} | {n} | {ev:.2f} | {bs:.2f} | {ev-bs:+.2f} |{tag}")
        if tot_ev:
            ev = sum(tot_ev) / len(tot_ev); bs = sum(tot_bs) / len(tot_bs)
            out.append(f"| {K} | **ALL** | {len(tot_ev)} | {ev:.2f} | {bs:.2f} "
                       f"| **{ev-bs:+.2f}** |")
    out.append("")

    # (2) false-silence (saturation side -- every domain)
    out += ["## 2. FALSE-SILENCE -- true event-windows with NO surviving domain signification",
            "## (would score 0 in the ranker). K=4 is the floor; any INCREASE at K<4 is",
            "## pruning destroying a real signal -- the fail bar.", "",
            "| K | " + " | ".join(doms) + " | TOTAL |", "|---|" + "---|" * (len(doms) + 1)]
    for K in KS:
        cells = [str(fsilence_sat[K][d]) for d in doms]
        tot = sum(fsilence_sat[K][d] for d in doms)
        tag = "  <= floor" if K == 4 else ""
        out.append(f"| {K} | " + " | ".join(cells) + f" | {tot}{tag} |")
    out.append("")

    # (3) ranking on the plausible set, marriage + death
    out += ["## 3. RANKING on the honest PLAUSIBLE set (base config: D1 sigs only, "
            "no karaka/varga)",
            "## mean-norm LOWER = better; chance is the random-window baseline. "
            "delta = ranker-chance (want <0).",
            "## FALSE-SILENCE here = true window dropped from the ranking entirely.", "",
            "| K | kind | N | ranker mean-norm | chance mean-norm | delta [95% CI] | "
            "false-silence | verdict |",
            "|---|---|---|---|---|---|---|---|"]
    for kind in RANK_KINDS:
        for K in KS:
            rows = rank_rows[K][kind]
            if not rows:
                continue
            n = len(rows)
            mn = sum(r[0] for r in rows) / n
            cmn = sum(r[1] for r in rows) / n
            deltas = [r[0] - r[1] for r in rows]
            b = _boot_delta(deltas)
            beats = b and b[2] < 0
            ctl = "  (control)" if K == 4 else ""
            verdict = "BEATS chance" if beats else "= chance (CI spans 0)"
            out.append(f"| {K} | {kind} | {n} | {mn:.3f} | {cmn:.3f} | "
                       f"{b[0]:+.3f} [{b[1]:+.3f},{b[2]:+.3f}] | {rank_drop[K][kind]} "
                       f"| {verdict}{ctl} |")
    out.append("")
    out += ["# READ: wire a cutoff K ONLY IF (a) its saturation lift rises clearly above",
            "#   the K=4 control AND (b) its ranking mean-norm drops below the K=4 control",
            "#   AND (c) false-silence does NOT rise above the K=4 floor in EITHER table.",
            "#   If tightening K only adds false-silence without raising lift -> saturation",
            "#   is structural; narrowing is not the lever. (S189: fidelity, not chance-beating.)"]

    text = "\n".join(out)
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    runs = os.path.join(_ROOT, "diagnostics", "runs")
    os.makedirs(runs, exist_ok=True)
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(runs, f"{ts}_foursteps_desaturation_probe.md"), "w",
              encoding="utf-8") as fh:
        fh.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
