# BPHS over-select audit (S184) — does chapter tagging over-select like MC's marriage chapter?

Backlog item `4a1fcd3` (raised S183): MC's "marriage" role had swept a whole
chapter that was ~85% muhurta/horary. Does BPHS chapter-level domain tagging
over-select the same way, diluting Q&A payloads?

Measured on the committed `data/domain_tags_bphs.json` (5251 segments, 113
units, 721,233 tokens) + the selection mechanism in
`planner.filter_segments_by_domain` (a segment is KEPT on fail-safe when
untagged/unfittable/unknown-id, DROPPED only when tagged-but-non-matching).

## Findings

1. **BPHS proper is clean — the MC pattern does NOT replicate.** 91.1% of
   segments (656,832 tok) carry domain tags and are domain-filterable. BPHS's
   own untagged ride-along is tiny (frontmatter + bphs1_ch25 384 tok + bphs2_ch97
   245 tok). No BPHS chapter is wholesale-tagged to one domain it is mostly
   unrelated to.

2. **The over-inclusion is KP, and it is the already-accepted LIVE FINDING #2.**
   KP = 474,146 tok (66% of corpus). KP general-reference chapters (kp_reader_2,
   kp_progeny_romance, kp_friendship_love_marriage) are tagged across many/all 16
   domains (KP significator content genuinely spans all houses), so the domain
   filter barely narrows KP. Kept tokens for a single-domain query, KP share:
     - marriage: 289,273 kept (KP 84%)   | BPHS-only path (birth-time unsure): 45,098
     - children: 212,248 kept (KP 78%)   | 46,260
     - health:   209,137 kept (KP 72%)   | 57,689
     - career:   191,303 kept (KP 67%)   | 62,254
   This is the S172-accepted ~595k over-inclusion (no context-safe lever),
   NOT a new defect.

3. **The one true flood of this class was already fixed (S167).** The marriage
   book flooding `longevity` was root-caused to build_kp_units.HOUSE_TO_DOMAIN and
   corrected. The fix HOLDS: longevity's top contributor is now kp_longevity_hariharan;
   every domain's top KP contributor is topically plausible (marriage->marriage,
   progeny->children, longevity->longevity). No new topically-wrong flood found.

4. **~16.8% of the corpus is fail-safe ride-along** (8.9% untagged + 7.8%
   unfittable), kept on EVERY query regardless of domain, dominated by KP chapters
   (24-50% untagged: kp_dynamics 50%, kp_friendship_love_marriage 46%, kp_reader_2
   24%, kp_nakshatra_padhathi 20%) + frontmatter. This is the single "zero-loss
   shrink" lever S172 named.

## Impact on answer quality (the bar Sulabh set)

Not currently. The one case that provably degraded an answer (longevity) is
fixed. The general KP breadth is the accepted S172 cost — relation-filter +
interpreter absorb it; the only live harm is the all-13-domain ceiling overflow
(LIVE FINDING #2, parked). Normal single/few-domain questions stay within budget.

## Action points (all low urgency)

1. BPHS proper: NO ACTION. Over-select worry closed for BPHS; tagging is clean.
2. KP over-inclusion: stays ACCEPTED (S172). Do NOT blanket-narrow (S124/S140).
   Tighten only per-flood, with evidence, via the S167 pattern (precise
   HOUSE_TO_DOMAIN + lexical grounding), and only if a specific domain's answers
   are shown shallow/polluted.
3. OPTIONAL zero-loss shrink (only if ceiling pressure bites): tag the ~17%
   fail-safe-untagged segments (esp. the 24-50%-untagged KP chapters) so they stop
   riding along on off-topic queries. Helps only the LIVE FINDING #2 overflow case.
4. WATCH (not actioned): technique_method is the largest tag (1867 segs) but
   methodology questions are planner-out-of-scope, so those largely drop on real
   queries unless multi-tagged.

## Conclusion

The backlog hypothesis is largely answered NEGATIVE for BPHS and already-known
for KP. No code change is warranted on answer-quality grounds today. The MC
section-level sub-tagging technique is NOT needed for BPHS. Section sub-tagging
of KP general-reference chapters would reduce payload size but is a size/ceiling
optimisation (LIVE FINDING #2 territory), not an answer-quality fix, and is
subject to the S124/S140 "never narrow for its own sake" discipline.
