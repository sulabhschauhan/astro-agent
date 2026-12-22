"""
agent/astro/timing_ranker.py
Deterministic timing-window ranker (S144; role-weighted targets S145).

WHY: the interpreter, handed dasha + KP-significator + transit facts, ranked
them inconsistently (3 live runs -> 3 different top picks) and used
significators as post-hoc justification for whichever window it drifted to.
A timing pick must be DETERMINISTIC and derived, not narrated. This module
computes a convergence score per antardasha in Python; the interpreter's job
shrinks to EXPLAINING the top window, not choosing it.

DOMAIN-NEUTRAL: the ranker knows nothing about "marriage" / "career" /
"children". It scores each sub-period against a TARGET-HOUSE SET passed in by
the caller (the planner already emits it, e.g. [7,2,11] for marriage,
[10,6,2,11] for career). One function, every life area; a life area we never
coded works as long as the planner supplies its houses.

S145 -- ROLE-WEIGHTED TARGETS. `target_houses` may now be either:
  * a set/list of ints  -> every house weight 1.0 (UNCHANGED pre-S145 behaviour), or
  * a dict {house: weight} -> houses scored by weight, so an obstacle/negation
    house handed in at weight 0.0 contributes nothing.
The weights come from agent.astro.house_roles (marriage-only today); the ranker
stays domain-neutral and merely honours whatever weights it is given. With all
weights 1.0 the scoring is byte-identical to S144. A house at weight 0.0 is
"dropped": it is still a valid target (so a lord may still match it) but adds
nothing to the score and is not reported as a hit. The math is fully additive,
so a future negative weight (a penalising house) needs no code change here.

THE SIGNALS (all already computed elsewhere; this only scores them):
  1. significator convergence -- does the ANTARDASHA lord signify a target
     house (KP, agent.calculations.kp.significator_engine)?  [+W_SIG * weight each]
  2. mahadasha theme -- does the MD lord signify a POSITIVE-weight target house?  [+W_MD]
  3. transit corroboration -- does transiting Saturn CONTACT a positive-weight
     target house during the sub-period?  [+W_ACT]

WEIGHTS (THRESHOLD DISCIPLINE -- justified independently of any chart's
"right" answer; NEVER tune these so a particular window wins):
  W_SIG 1.0  -- each target house the AD lord signifies is a first-order KP
                timing signal; count-based (now weight-scaled), so a lord
                touching two promotion houses outranks one touching a single one.
  W_MD  0.5  -- the MD sets the standing theme; corroboration, not the driver.
                Half-weight so it never overrides the AD-level signal, and it
                is constant within one MD so it cannot distort intra-MD order.
  W_ACT 1.0  -- a slow-planet transit contacting a target house is the
                classical dasha-transit cross-check; on par with one
                significator hit.
  (W_RET, a standalone Saturn-RETURN bonus, was REMOVED S187. It was dual-
  invalidated: (1) measured net-harmful on an AA-rated N=10 Astro-Databank
  back-test -- removing it improved or tied EVERY event category (marriage/
  career/death) with no new misses (scripts/probe_saturn_ablation.py); (2)
  unsourced -- it fired on Saturn over its OWN NATAL house (the WESTERN return,
  a maturation marker), which classical Vedic gochara does not make an event
  trigger, and BPHS/KP make Saturn's transit SUBORDINATE to the dasha ("what is
  not indicated in the natal chart cannot materialize", KP Readers). Do NOT
  re-add a Saturn-return term without a source basis. Detail -> SESSION_LOG S187.
  Reshaping the WHOLE transit sub-model to be subordinate/gated is Tier 2.)

TRANSIT SCOPE: Saturn AND Jupiter. Saturn carries the 3rd/7th/10th aspects;
Jupiter (the natural marriage/children benefic) carries its 5th/7th/9th aspects
as a positive activation (W_JUP). Both come from build_transit_facts's
per-antardasha snapshot. Other transiting bodies are not yet scored (Tier 2
would add the KP timers Sun/Moon/Rahu/Ketu and subordinate transit to the dasha).

Python 3.11.
"""
from __future__ import annotations

import datetime as _dt
import logging

logger = logging.getLogger(__name__)

W_SIG = 1.0
W_MD = 0.5
W_ACT = 1.0
# W_RET (Saturn-return bonus) REMOVED S187 -- dual-invalidated (net-harmful on the
# AA N=10 back-test + unsourced Western concept subordinate to the dasha). See the
# module docstring. Do not re-add without a source basis.
W_JUP = 1.0    # Jupiter transit (the natural marriage/children benefic) contacting a
               # target house -- a first-order positive activation, symmetric to
               # Saturn's W_ACT. No return concept (Jupiter's 12-yr cycle is not
               # emphasized the way a Saturn return is). SCOPE: benefic-contact only.
               #
               # S145 DECISION (Task 2b -- Jupiter-transit depth): DEFERRED, by
               # design, not oversight. Jupiter stays CONTACT-only (5th/7th/9th
               # aspects). No Jupiter return/phase bonus is added because:
               #   - classical weight: the Jupiter return (~12 yr) is not a
               #     milestone trigger the way the ~29.5-yr Saturn return is; giving
               #     it a W_RET-style bonus would overstate a common, recurring event;
               #   - discipline: a new weight is a tuning knob, and there is one
               #     marriage ground-truth chart -- adding it now would tune on N=1.
               # TUNING NOTE: revisit ONLY with >1 reference chart where a Jupiter
               # phase demonstrably improves ranking; add as a separate weight with
               # its own justification, never by inflating W_JUP.


# KP SIGNIFICATOR-HIERARCHY WEIGHTS (S161 -- the real Stage 1). The ranker's
# significator term used to score every signified target house flat (W_SIG each).
# KP doctrine ranks HOW a planet signifies a house, strongest to weakest (K.S.
# Krishnamurti, KP Reader II -- the ORDER is cited in significator_engine.py, which
# already computes the tier):
#     tier 1  star_of_occupant  (strongest)
#     tier 2  occupant
#     tier 3  star_of_owner
#     tier 4  owner             (weakest)
#     tier None  node-agency    (contested -- KP Reader IV gives no closed ordering)
# These weights are an ORDINAL MODEL of that order, NOT a cited quantity (the texts
# rank, they do not quantify). THRESHOLD DISCIPLINE:
#   JUSTIFICATION -- tier 1 anchored at 1.0 so a strongest-tier signification scores
#     EXACTLY as the pre-S161 flat model did; weaker tiers only scale DOWN, so no
#     score inflates. Equal 0.25 steps are the minimal model of a known rank with
#     unknown gaps. Derived from doctrine FIRST, never fitted to any chart's events.
#   SCOPE GUARD -- multiplier in [0.25, 1.0], monotonic. Node-agency (None) is
#     FLOORED at the weakest classical tier (0.25) so a contested route can never
#     outrank a real significator. Absent tier info -> 1.0 = byte-identical to flat.
#   TUNING NOTE -- the STEP SPACING is the one free parameter; change it only on a
#     multi-chart back-test, never on Sulabh's events. The ORDER is not tunable
#     (it is doctrine).
_TIER_WEIGHT = {1: 1.0, 2: 0.75, 3: 0.5, 4: 0.25}
_TIER_WEIGHT_NODE = 0.25     # tier None (node agency): floored at the weakest tier
_TIER_WEIGHT_FLAT = 1.0      # no tier info for this house: flat (pre-S161 behaviour)


def _sig_weight(tier_map, house: int) -> float:
    """KP-hierarchy multiplier for signifying `house`, given a planet's
    {house: tier} map (or an empty/None map). A house NOT in the map -> flat 1.0
    (so the whole thing is byte-identical to the pre-S161 model when no tiers are
    supplied). A house present with tier None (node agency) -> the node floor."""
    if not tier_map or house not in tier_map:
        return _TIER_WEIGHT_FLAT
    tier = tier_map[house]
    if tier is None:
        return _TIER_WEIGHT_NODE
    return _TIER_WEIGHT.get(tier, _TIER_WEIGHT_FLAT)


# SHADBALA CAPACITY MULTIPLIER (S186 -- the dasha-lord-strength layer).
# WHY: the significator term above answers DIRECTION (which target houses the
# acting lord signifies, and how strongly it signifies them -- KP hierarchy).
# It does NOT answer CAPACITY: classical dasha doctrine (BPHS Ch.27; "a planet
# strong in Shadbala gives the full results of its dasha, a weak one meagre
# results") says a period delivers in proportion to the acting lord's strength.
# This scales ONLY the significator term by the acting (antardasha) lord's
# Shadbala ratio = total_rupa / required_rupa, so a weak lord that merely TOUCHES
# a target house no longer outranks a strong lord on the same house count.
#
# WHY THE RATIO, NOT ISHTA/KASHTA PHALA (measured S186, both charts): Ishta Phala
# is a benefic-TENDENCY measure (sqrt(uchcha*chesta)); our engine already derives
# direction/benefic-ness from the KP significator, so Ishta double-counts it and
# mis-demotes a strong FUNCTIONAL benefic that sits far from its exaltation
# (e.g. a strong 10th-lord low on uchcha). The six-fold TOTAL ratio is pure
# capacity -- the correct complement to a direction engine -- and is the only
# measure that satisfied both ground-truth charts without deterioration.
#
# THRESHOLD DISCIPLINE:
#   JUSTIFICATION -- centred at 1.0 = the classical "meets required strength"
#     point (ratio = total/required), so a lord at exactly its required Shadbala
#     leaves the score BYTE-IDENTICAL to the pre-S186 model. The DIRECTION
#     (stronger -> up, weaker -> down, monotonic) is doctrine, not a fit.
#   SCOPE GUARD -- clamped to [_STRENGTH_LO, _STRENGTH_HI] so one factor can
#     never dominate the additive score; a planet with no Shadbala entry (the two
#     nodes Rahu/Ketu -- Shadbala is defined for the 7 classical grahas only) ->
#     NEUTRAL 1.0, never penalised. Absent/empty strength map -> all 1.0 =
#     byte-identical (the default, which every pre-S186 caller and test keeps).
#   TUNING NOTE -- the CLAMP BOUNDS are the one free parameter; widen/narrow them
#     only on a multi-chart back-test (probe_timing_backtest_baseline.py), never
#     to make a particular window win. The centre (1.0) and monotonicity are not
#     tunable (they are doctrine).
_STRENGTH_LO = 0.5
_STRENGTH_HI = 1.5


# KARAKA-AS-TIMER (S188 -- the missing third pillar, source-vetted).
# WHY: the significator term scores a planet by the TARGET HOUSES it signifies
# (reckoned from the lagna) -- but classical doctrine judges a matter from THREE
# pillars: the bhava, the bhava LORD, and the KARAKA (natural significator planet).
# We used only the first two. The ADB diagnostic (diagnostics/adb/) showed the
# failure this causes: on marriage/death/children the true window signified FEWER
# target houses than a rival (breadth beat the primary indicator) -- most starkly,
# a native's real marriage in his VENUS-Venus period ranked LOW because Venus
# signified only the 7th (house-count 1), out-scored by a planet touching 2+11.
# SOURCE (verified):
#   - Phaladeepika (Mantreswara) Adhyaya X, Sloka 14 (data/progress/Phaladeepika
#     2nd Ed. 1950 ... .json #144): marriage is declared in the DASA-PERIOD of the
#     stronger of {the 7th-lord's rasi/navamsa lords} and {VENUS, the Moon} -- i.e.
#     Venus (kalatra karaka) is a co-equal MARRIAGE TIMER, independent of house count.
#   - BPHS-1 (R.Santhanam #~1228): "the 5th from Jupiter, the 7th from Venus, and
#     the 8th & 12th from Saturn stand for offspring, spouse and death respectively"
#     -> Jupiter = putra (children) karaka, Venus = kalatra (spouse), Saturn = ayu
#     (death) karaka; "the lord is equally important" (co-equal pillar).
# So a window whose ACTING (antardasha) lord IS the matter's karaka is a first-order
# timing signal, and the MD lord being the karaka is corroboration (mirrors W_MD).
#
# DOMAIN-NEUTRALITY PRESERVED: the ranker still knows nothing about "marriage"; the
# caller passes the karaka PLANET(S) for the matter (Venus / Jupiter / Saturn),
# exactly as it passes target_houses. The domain->karaka map lives in the caller.
# DEFAULT-OFF: karaka=None -> these terms never fire -> BYTE-IDENTICAL to pre-S188
# (every current caller, incl. the live pipeline, passes no karaka), so production
# answers are unchanged until the karaka is deliberately wired + re-measured.
# THRESHOLD DISCIPLINE:
#   JUSTIFICATION -- W_KARAKA_AD = 1.0 = ONE first-order signal, the same anchor as
#     W_SIG (a primary significator hit) and W_ACT; Phaladeepika makes the karaka's
#     dasa co-equal with the bhava-lord-related dasa, not subordinate. W_KARAKA_MD =
#     0.5 mirrors W_MD (the MD is the standing theme, corroboration). The ORDERING
#     (karaka matters; AD-karaka > MD-karaka) is doctrine; the magnitudes reuse the
#     model's existing anchors rather than introducing a new fitted scale.
#   SCOPE GUARD -- additive, bounded by the number of karakas (usually 1). Never
#     fitted to any single event; tuned (if at all) only on the multi-chart ADB
#     scorecard (diagnostics/adb/run_adb_scorecard.py), never on one chart.
#   TUNING NOTE -- capacity-scaling the karaka term by its Shadbala (a weak karaka
#     delivers less, per S186 + Phaladeepika's "whichever is STRONGER") is a
#     candidate refinement, deliberately deferred until the flat term is measured.
W_KARAKA_AD = 1.0
W_KARAKA_MD = 0.5


def _strength_mult(strength_map, lord) -> float:
    """Capacity multiplier for the acting lord from its Shadbala ratio.

    `strength_map` is {planet_name: ratio} or None. A lord absent from the map
    (the nodes, or no Shadbala supplied at all) -> 1.0 (NEUTRAL, never penalised),
    which also makes the default (None) byte-identical to the pre-S186 ranker.
    The ratio is clamped to [_STRENGTH_LO, _STRENGTH_HI]."""
    if not strength_map or lord not in strength_map:
        return 1.0
    ratio = strength_map.get(lord)
    try:
        r = float(ratio)
    except (TypeError, ValueError):
        return 1.0
    return max(_STRENGTH_LO, min(_STRENGTH_HI, r))


# ISHTA/KASHTA QUALITY TAG (S186 -- a DESCRIPTOR, never a rank lever).
# Ishta/Kashta Phala (net = ishta - kashta, BPHS Ch.27) is the acting lord's
# benefic-vs-malefic TENDENCY -- the lived "gainful vs draining" texture of a
# period. It is DELIBERATELY NOT in the score: scoring by it inverts a strong-
# but-strained window below a weak-but-benefic one (measured S186, both ground-
# truth charts). So it rides ALONGSIDE each window as a qualitative label the
# interpreter may convey, and it NEVER changes the order (which stays capacity-
# driven via the Shadbala ratio).
#   THRESHOLD DISCIPLINE: the +/-15 band is a DESCRIPTOR cut, not a score gate --
#   it only chooses the wording of a label that carries no ranking weight, so it
#   cannot reorder or drop a window. net is on the JHora [0,60]-each scale, so
#   +/-15 is a quarter-scale lean; widen/narrow it freely, it is cosmetic. A lord
#   with no Ishta (the two nodes) -> no tag.
_QUALITY_GAINFUL = 15.0
_QUALITY_STRAINED = -15.0


def _quality_tag(net_map, lord) -> str | None:
    """A gainful/strained/mixed label from the acting lord's Ishta-Kashta net,
    or None when no Ishta is available (nodes / absent map). PURE METADATA --
    the caller must never let it touch a score."""
    if not net_map or lord not in net_map:
        return None
    try:
        net = float(net_map[lord])
    except (TypeError, ValueError):
        return None
    if net >= _QUALITY_GAINFUL:
        return "gainful"
    if net <= _QUALITY_STRAINED:
        return "strained"
    return "mixed"


# THRESHOLD (S158, ruled by Sulabh): a timing answer LEADS with the strongest
# converging window inside this many years from now, not the lifetime peak.
#   JUSTIFICATION -- product ruling, not a fit to any chart: "when will X improve"
#     must answer in a horizon the user can act on; a 20-years-out peak buried the
#     near-term window (the June-2045 lead that motivated this). FIVE years is
#     Sulabh's call.
#   SCOPE GUARD -- SELECTION / PRESENTATION only. It changes which window the
#     answer LEADS with; it never touches a score, drops a window, or reorders the
#     full ranking, and the lifetime peak is still computed and surfaced. NO score
#     threshold is introduced (the handover's "no new score threshold").
#   TUNING NOTE -- a UX horizon; change only on a product re-ruling, never to make
#     a particular window lead. A user-named period overrides it (handled by the
#     interpreter, which sees the question; the ranker does not).
FIVE_YEAR_HORIZON_YEARS = 5

# The dasha tree stores window dates in this human format, e.g. "28 Jan 2018"
# (NOT ISO), so the five-year overlap test must PARSE, never string-compare.
_WINDOW_DATE_FMT = "%d %b %Y"


def _parse_window_date(s):
    """Parse a dasha-window date ('28 Jan 2018') to a date; None on anything
    unparseable, so a malformed row is merely ineligible for the five-year pick
    rather than fatal -- the ranking itself never depends on this."""
    if not isinstance(s, str):
        return None
    try:
        return _dt.datetime.strptime(s.strip(), _WINDOW_DATE_FMT).date()
    except (ValueError, TypeError):
        return None


def _plus_years(d, years: int):
    """d + `years`, folding 29 Feb onto 28 Feb in a non-leap target year."""
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(month=2, day=28, year=d.year + years)


def _overlaps_horizon(window: dict, as_of, horizon_end) -> bool:
    """True if [window.start, window.end] overlaps [as_of, horizon_end]. A window
    with an unparseable START is ineligible; an unparseable/absent END is treated
    as open-ended, so a currently-running window is never missed."""
    start = _parse_window_date(window.get("start"))
    if start is None or start > horizon_end:
        return False
    end = _parse_window_date(window.get("end"))
    return end is None or end >= as_of


def _peak_window(candidates):
    """Highest score; CHRONOLOGICALLY earliest on a tie (handover: equal-score
    ties lead with the earlier window). Parsing the start here, rather than
    leaning on rank_windows' lexicographic start sort, is what makes the tie-break
    truly chronological. An unparseable start sorts last so a real date wins.

    RETAINED for back-compat; the live selection now uses _peak_windows (plural)
    so a tie is surfaced in full rather than silently collapsed to this one pick.
    """
    if not candidates:
        return None
    return min(candidates, key=lambda w: (
        -float(w.get("score", 0) or 0),
        _parse_window_date(w.get("start")) or _dt.date.max,
    ))


def _peak_windows(candidates):
    """ALL windows sharing the highest score, CHRONOLOGICALLY ordered (handover T1:
    equal-score ties are presented together and the user decides -- a single pick
    hid three co-equal windows in the Q4 probe). Score equality is exact: every
    score is round(...,2) of 0.5-multiples, so float==float is safe here. An
    unparseable start sorts last so real dates order first. Empty list on no
    candidates.

    _peak_windows(c)[0] == _peak_window(c) for any c, so the singular keys built
    from this stay byte-identical to the pre-change values."""
    if not candidates:
        return []
    top = max(float(w.get("score", 0) or 0) for w in candidates)
    tied = [w for w in candidates if float(w.get("score", 0) or 0) == top]
    tied.sort(key=lambda w: _parse_window_date(w.get("start")) or _dt.date.max)
    return tied


def _normalise_targets(target_houses) -> dict[int, float]:
    """Accept a set/list of houses OR a {house: weight} dict; return {house: weight}.

    A set/list yields weight 1.0 per house -- the pre-S145 contract, byte-identical
    in scoring. A dict is taken as-is (ints, float weights). This is the ONLY place
    the two input shapes are reconciled, so every downstream calculation is
    weight-based and the set path is just "all weights are 1.0".
    """
    if isinstance(target_houses, dict):
        return {int(h): float(w) for h, w in target_houses.items()}
    return {int(h): 1.0 for h in (target_houses or ())}


def _saturn_contact_houses(house_from_lagna: int) -> set[int]:
    """Houses Saturn (at `house_from_lagna`) contacts: its own house plus its
    3rd, 7th and 10th aspects. House arithmetic is 1-based, wrapping mod 12."""
    h = ((house_from_lagna - 1) % 12) + 1
    return {h,
            ((h - 1 + 2) % 12) + 1,   # 3rd aspect
            ((h - 1 + 6) % 12) + 1,   # 7th aspect (universal)
            ((h - 1 + 9) % 12) + 1}   # 10th aspect


def _jupiter_contact_houses(house_from_lagna: int) -> set[int]:
    """Houses Jupiter (at `house_from_lagna`) contacts: its own house plus its
    5th, 7th and 9th aspects (Jupiter's special aspects)."""
    h = ((house_from_lagna - 1) % 12) + 1
    return {h,
            ((h - 1 + 4) % 12) + 1,   # 5th aspect
            ((h - 1 + 6) % 12) + 1,   # 7th aspect (universal)
            ((h - 1 + 8) % 12) + 1}   # 9th aspect


def rank_windows(
    mahadasha_tree: list[dict],
    significators: dict[str, tuple[int, ...] | list[int]],
    transit_periods: dict[str, dict],
    target_houses: set[int] | list[int] | dict[int, float],
    natal_saturn_house: int | None,
    *,
    signator_tiers: dict[str, dict[int, int | None]] | None = None,
    planet_strength: dict[str, float] | None = None,
    planet_net: dict[str, float] | None = None,
    karaka: set[str] | list[str] | None = None,
    extra_significations: dict[str, dict[int, int]] | None = None,
) -> list[dict]:
    """Score every antardasha by convergence toward `target_houses`.

    `target_houses` is a set/list (each house weight 1.0) or a {house: weight}
    dict (S145 role weights). Returns a list of scored windows, highest score
    first. Each item:
        {md_lord, ad_lord, start, end, phase, score,
         sig_hits: [houses], md_supports: bool, transit_hits: [houses],
         jupiter_hits: [houses], why: str}
    Reported *_hits list only POSITIVE-weight houses (the ones that scored).
    Pure and deterministic; never raises for ordinary malformed rows (skips
    them). `natal_saturn_house` is accepted for signature stability (and the
    planned Tier-2 transit redesign, which will use natal positions) but NO
    LONGER affects scoring -- the Saturn-RETURN bonus was removed S187.
    """
    weights = _normalise_targets(target_houses)
    targets = set(weights)                       # every house is still a valid match
    positive = {h for h, w in weights.items() if w > 0}
    karaka_set = {str(k) for k in karaka} if karaka else set()   # S188; empty = off

    # S188 -- VARGA SIGNIFICATORS merged into the EXISTING significator set (no new
    # weight). `extra_significations` is {planet: {house: tier}} from the matter's
    # divisional chart (e.g. D9 for marriage). A planet's signified houses become the
    # UNION of its D1 houses and its varga houses; the tier per house is the STRONGEST
    # of the two (lower number = stronger). Default None -> byte-identical (the ranker
    # scores exactly the D1 significators, as every pre-S188 caller gets).
    if extra_significations:
        _sig_merged: dict = {}
        _tier_merged: dict = {}
        _d1_tiers = signator_tiers or {}
        _planets = set(significators) | set(extra_significations)
        for _p in _planets:
            _d1_houses = {int(h) for h in (significators.get(_p) or ())}
            _vx = extra_significations.get(_p) or {}
            _vhouses = {int(h) for h in _vx}
            _sig_merged[_p] = tuple(sorted(_d1_houses | _vhouses))
            _tiers = dict(_d1_tiers.get(_p) or {})
            for _h, _vt in _vx.items():
                _h = int(_h)
                # A house ALREADY signified in D1 keeps its D1 tier -- the varga must
                # never DOWNGRADE it (a D1 house absent from the tier map scores flat
                # 1.0, stronger than any varga tier) and we don't double-count. The
                # varga only ADDS houses D1 lacked, so a planet's score is monotonic
                # (never reduced) when the varga is merged in.
                if _h not in _d1_houses:
                    _tiers[_h] = _vt
            _tier_merged[_p] = _tiers
        significators = _sig_merged
        signator_tiers = _tier_merged

    out: list[dict] = []
    for node in mahadasha_tree or []:
        if not isinstance(node, dict):
            continue
        md = node.get("mahadasha") or {}
        md_lord = md.get("lord")
        phase = node.get("phase")
        md_sig = {int(h) for h in (significators.get(md_lord) or ())}
        md_supports = bool(md_sig & positive)

        for ad in node.get("antardashas") or []:
            if not isinstance(ad, dict):
                continue
            ad_lord = ad.get("lord")
            start = ad.get("start")
            if not ad_lord or not start:
                continue

            sig_all = {int(h) for h in (significators.get(ad_lord) or ())} & targets
            sig_hits = sorted(h for h in sig_all if weights[h] > 0)   # reported hits
            # KP-hierarchy weighting (S161): each signified house contributes its
            # role weight scaled by the acting lord's KP tier for that house. With
            # no tier map this is sum(weights[h]) -- byte-identical to pre-S161.
            tier_map = (signator_tiers or {}).get(ad_lord) or {}
            # S186: scale the significator (DIRECTION) term by the acting lord's
            # Shadbala CAPACITY. Default (no map / node) -> 1.0 = byte-identical.
            strength = _strength_mult(planet_strength, ad_lord)
            # S189 DE-BREADTH: aggregate the per-house connection terms with l2
            # (root-sum-of-squares), NOT the additive SUM. The old sum rewarded a lord
            # for the COUNT of target houses it signified (breadth) -- a lord touching
            # 2+7+11 beat the lord genuinely triggering the 7th -- which measured as a
            # significant ANTI-signal on the AA back-test (the true window was
            # systematically buried; corr(house-count, rank) = -0.46). l2 keeps the
            # sensible shape "two strong connections beat one, scattered weak ones do
            # not": it preserves the subset order {7,2,11}>{7,2}>{7,11}>{7}>{2,11}>{2}>
            # {11} at equal tiers, lets a strong lower-house cross a weak principal, and
            # dampens breadth. p=2 is a fixed CONVENTION (not fitted). max (p=inf) was
            # tested first and REJECTED as degenerate: it discards genuine multi-strength
            # and falls back to chronological order (tie-tops infancy windows). Measured
            # before wiring on the full AA sample: removed marriage's anti-signal,
            # improved death, zero false-silence, no significant regression. No flag --
            # l2 IS the behaviour. (SESSION_LOG S189.)
            _terms = [weights[h] * _sig_weight(tier_map, h) for h in sig_all]
            sig_score = W_SIG * strength * ((sum(t * t for t in _terms)) ** 0.5
                                            if _terms else 0.0)

            t = transit_periods.get(f"{ad_lord}|{start}") or {}
            hl = t.get("saturn_house_from_lagna")
            transit_hits: list[int] = []
            if isinstance(hl, int):
                contact = _saturn_contact_houses(hl) & targets
                transit_hits = sorted(h for h in contact if weights[h] > 0)

            jl = t.get("jupiter_house_from_lagna")
            jupiter_hits: list[int] = []
            if isinstance(jl, int):
                jcontact = _jupiter_contact_houses(jl) & targets
                jupiter_hits = sorted(h for h in jcontact if weights[h] > 0)

            # KARAKA-AS-TIMER (S188): the acting lord being the matter's karaka is a
            # first-order timing signal; the MD being the karaka is corroboration.
            # Default-off (empty karaka_set) -> both terms 0 -> byte-identical.
            karaka_ad = bool(ad_lord in karaka_set)
            karaka_md = bool(md_lord in karaka_set)

            score = (sig_score
                     + (W_MD if md_supports else 0.0)
                     + (W_ACT if transit_hits else 0.0)
                     + (W_JUP if jupiter_hits else 0.0)
                     + (W_KARAKA_AD if karaka_ad else 0.0)
                     + (W_KARAKA_MD if karaka_md else 0.0))
            if score <= 0:
                continue  # a window with no signal toward the target is not a candidate

            why_bits = []
            if sig_hits:
                why_bits.append(f"{ad_lord} signifies {','.join(map(str, sig_hits))}")
            if md_supports:
                why_bits.append(f"under {md_lord} MD (also a significator)")
            if transit_hits:
                why_bits.append(f"Saturn transit contacts {','.join(map(str, transit_hits))}")
            if jupiter_hits:
                why_bits.append(f"Jupiter transit contacts {','.join(map(str, jupiter_hits))}")
            if karaka_ad:
                why_bits.append(f"{ad_lord} is the matter's karaka (dasa of the natural "
                                f"significator -- a prime timing trigger)")
            if karaka_md:
                why_bits.append(f"under {md_lord} MD (the matter's karaka)")
            if sig_hits and abs(strength - 1.0) >= 0.01:
                why_bits.append(
                    f"{ad_lord} Shadbala capacity x{strength:.2f} "
                    f"({'strong' if strength > 1.0 else 'weak'} deliverer)")
            # QUALITY TAG (S186): Ishta/Kashta of the acting lord -- gainful vs
            # strained TEXTURE. Metadata only; computed AFTER score, added to no
            # term, so it can never reorder. None for nodes / absent Ishta.
            quality = _quality_tag(planet_net, ad_lord)
            if quality in ("gainful", "strained"):
                why_bits.append(f"period texture: {quality} "
                                f"(Ishta/Kashta of {ad_lord})")

            out.append({
                "md_lord": md_lord, "ad_lord": ad_lord,
                "start": start, "end": ad.get("end"), "phase": phase,
                "score": round(score, 2),
                "sig_hits": sig_hits, "md_supports": md_supports,
                "transit_hits": transit_hits,
                "jupiter_hits": jupiter_hits,
                "karaka_ad": karaka_ad, "karaka_md": karaka_md,
                "quality": quality,
                "why": "; ".join(why_bits),
            })

    out.sort(key=lambda w: (-w["score"], w["start"]))
    return out


def build_timing_ranking(
    chart_facts: dict,
    target_houses: set[int] | list[int] | dict[int, float],
    *,
    as_of=None,
    karaka: set[str] | list[str] | None = None,
    extra_significations: dict[str, dict[int, int]] | None = None,
) -> dict:
    """Fail-soft composer: pull the ranker's inputs out of chart_facts and rank.

    `target_houses` is a set/list (pre-S145) or a {house: weight} dict (S145).
    Returns {"target_houses": [...positive-weight houses...], "windows": [...]}
    or {} if the required facts are absent / malformed (ranking is corroboration,
    never load-bearing). The reported target_houses list shows only the houses
    that actually count toward the score (weight > 0), so the interpreter is told
    "houses 2,7,11", not the zeroed obstacle house the planner also emitted.
    """
    try:
        weights = _normalise_targets(target_houses)
        if not weights:
            return {}
        display = sorted(h for h, w in weights.items() if w > 0)
        tree = ((chart_facts.get("dasha_periods") or {}).get("mahadasha_tree")) or []
        kp = (chart_facts.get("kp_planet_significations") or {})
        sigs = kp.get("planet_significations") or {}
        # KP-hierarchy tiers (S161). Absent on an older/malformed fact block -> the
        # ranker weights flat (byte-identical). Present -> the significator term is
        # weighted by KP strength tier.
        tiers = kp.get("planet_signification_tiers")
        periods = ((chart_facts.get("transits") or {}).get("periods")) or {}
        if not tree or not sigs:
            return {}  # no dasha tree or no significators -> nothing to converge

        sat = ((chart_facts.get("planet_positions") or {}).get("Saturn") or {})
        natal_saturn_house = sat.get("house") if isinstance(sat.get("house"), int) else None

        # Shadbala CAPACITY (S186). {planet: total/required ratio} for the 7
        # classical grahas; nodes have no Shadbala -> omitted -> neutral in the
        # ranker. Absent/malformed shadbala -> empty map -> byte-identical to the
        # pre-S186 ranker (capacity scaling simply does not apply).
        planet_strength = {}
        planet_net = {}
        for _p, _v in (((chart_facts.get("shadbala") or {}).get("planets")) or {}).items():
            if isinstance(_v, dict) and isinstance(_v.get("ratio"), (int, float)):
                planet_strength[_p] = float(_v["ratio"])
            # S186 quality tag: Ishta/Kashta net (added by shadbala_facts). Absent
            # on an older fact block -> no tag, ranking unchanged.
            if isinstance(_v, dict) and isinstance(_v.get("net"), (int, float)):
                planet_net[_p] = float(_v["net"])

        windows = rank_windows(tree, sigs, periods, weights, natal_saturn_house,
                               signator_tiers=tiers,
                               planet_strength=planet_strength or None,
                               planet_net=planet_net or None,
                               karaka=karaka,
                               extra_significations=extra_significations)
        if not windows:
            return {}
        # FIVE-YEAR LEAD (S158). The strongest window overlapping the next five
        # years is what the answer LEADS with; the lifetime peak is surfaced as
        # one line. Both are selected by score, chronological-earliest on a tie.
        # This filters an existing list -- no extra computation, no score
        # threshold. `as_of` defaults to today; tests pass it for determinism.
        _as_of = as_of or _dt.date.today()
        _horizon_end = _plus_years(_as_of, FIVE_YEAR_HORIZON_YEARS)
        in_horizon = [w for w in windows
                      if _overlaps_horizon(w, _as_of, _horizon_end)]
        # T1: surface EVERY top-scoring window, not one. The singular keys are kept
        # (= the chronologically-earliest of each tie) so back-compat callers and the
        # pre-change tests are byte-identical; the plural keys carry the full tie.
        five_year_windows = _peak_windows(in_horizon)
        lifetime_peaks = _peak_windows(windows)
        return {
            "target_houses": display,
            "windows": windows,
            "as_of": _as_of.isoformat(),
            "horizon_end": _horizon_end.isoformat(),
            "five_year_window": five_year_windows[0] if five_year_windows else None,
            "five_year_windows": five_year_windows,
            "lifetime_peak": lifetime_peaks[0] if lifetime_peaks else None,
            "lifetime_peaks": lifetime_peaks,
        }
    except Exception as e:  # noqa: BLE001 -- ranking must never break an answer
        logger.warning("timing_ranker.build_timing_ranking failed: %s: %s",
                       type(e).__name__, e)
        return {}


def _wid(w) -> tuple:
    """Identity of a window for same-window comparison."""
    return (w.get("md_lord"), w.get("ad_lord"), w.get("start"))


def render_ranking(ranking: dict, limit: int = 6) -> str:
    """Render the ranking as a fact-block section. Empty string if no ranking.

    S158: the answer LEADS with the next-five-years window; the lifetime peak is
    one line. The full ranking is still listed for context. The ranker SELECTS
    (Sulabh's ruling: the fix is in the ranker, not the prompt); the interpreter
    only EXPLAINS.
    """
    windows = (ranking or {}).get("windows") or []
    if not windows:
        return ""
    targets = ranking.get("target_houses") or []
    five_list = ranking.get("five_year_windows") or []
    peak_list = ranking.get("lifetime_peaks") or []
    horizon_end = ranking.get("horizon_end")

    def _one(w) -> str:
        ph = f" [{w['phase']}]" if w.get("phase") else ""
        return (f"{w['md_lord']}-{w['ad_lord']} ({w['start']} to {w['end']})"
                f"{ph} -- score {w['score']}: {w['why']}")

    lines = [
        "",
        f"COMPUTED TIMING RANKING (deterministic convergence for houses "
        f"{','.join(map(str, targets))} -- KP significators of the acting lords "
        f"plus Saturn/Jupiter-transit corroboration; higher = stronger multi-system "
        f"agreement). Treat this as a computed FACT: EXPLAIN the windows in plain "
        f"terms; do NOT re-order them from your own priors.",
        "",
        "HOW TO LEAD THE ANSWER:",
    ]
    if five_list:
        if len(five_list) == 1:
            lines.append(
                f"  - LEAD with the NEXT-FIVE-YEARS window (the strongest converging "
                f"period through {horizon_end}): {_one(five_list[0])}")
        else:
            # T1: equal-score ties are presented as co-equal, never collapsed to one.
            lines.append(
                f"  - {len(five_list)} windows TIE at the top score "
                f"{five_list[0]['score']} within the next five years (through "
                f"{horizon_end}). They are EQUALLY ranked: name ALL of them and let "
                f"the user weigh them -- do NOT single out one as 'the' answer:")
            for w in five_list:
                lines.append(f"      * {_one(w)}")
        # Lifetime peak(s): show only the ones not already in the five-year set.
        five_ids = {_wid(w) for w in five_list}
        later = [p for p in peak_list if _wid(p) not in five_ids]
        if not later:
            lines.append(
                "  - The five-year window(s) include the lifetime peak -- no "
                "separate later-window line is needed.")
        elif len(later) == 1:
            lines.append(
                f"  - Then give the LIFETIME PEAK as ONE line: {_one(later[0])}. If "
                f"the five-year window(s) score CLEARLY below this peak, say so "
                f"plainly and name the peak as the stronger-but-later window.")
        else:
            lines.append(
                f"  - {len(later)} windows TIE as the LIFETIME PEAK (score "
                f"{later[0]['score']}). If they score CLEARLY above the five-year "
                f"window(s), name them ALL as the stronger-but-later options:")
            for w in later:
                lines.append(f"      * {_one(w)}")
    else:
        if len(peak_list) <= 1:
            p = peak_list[0] if peak_list else None
            lines.append(
                f"  - No converging window falls within the next five years (through "
                f"{horizon_end}). Say that plainly, then give the strongest upcoming "
                f"window: {_one(p) if p else '(none scored)'}.")
        else:
            lines.append(
                f"  - No converging window falls within the next five years (through "
                f"{horizon_end}). Say that plainly, then give the {len(peak_list)} "
                f"strongest windows, which TIE at score {peak_list[0]['score']} -- "
                f"name them ALL:")
            for w in peak_list:
                lines.append(f"      * {_one(w)}")
    lines.append(
        "  - If the user named a SPECIFIC period ('next two years', 'in my 40s'), "
        "lead with the window matching THAT period instead of the five-year one(s).")
    lines.append("")
    lines.append("Full ranking (context; do NOT re-order):")
    for i, w in enumerate(windows[:limit], 1):
        lines.append(f"  {i}. {_one(w)}")
    return "\n".join(lines)
