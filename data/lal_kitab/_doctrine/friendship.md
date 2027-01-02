# Lal Kitab — permanent friend / enemy / neutral scheme (capture for the H10 enmity branch)

**STATUS: DRAFT — pending Sulabh sign-off.** Captured S201 by reading the PDF
directly (not OCR — the OCR dropped row 4's planet name and truncated rows).
Source: Goswami/Vashisth "Lal Kitab", chapter "Houses and Planets", printed
**pp.70–72** (PDF pp.89–91; offset +19 confirmed — printed-71 header sits on PDF 90).

This unblocks `states.py::is_blind`'s DEFERRED enmity branch (def 27): House 10
vitiated by "mutually inimical planets placed there". Do NOT build until the
symmetric-vs-either decision below is ratified.

---

## A. The authoritative table — item 12, "Mutual Friendship and Enmity of Planets" (p.71)

Columns as printed: **Sl.No | Planet | Even/Equivalent | Friends | Enemies**.
Transcribed as-seen (parenthetical eclipse/dormancy notes kept verbatim):

| # | Planet | Even/Equivalent (neutral) | Friends | Enemies |
|---|---|---|---|---|
| 1 | Jupiter | Rahu, Ketu and Saturn | Sun, Mars, Moon | Venus, Mercury |
| 2 | Sun | Mercury (would become dormant with Sun) | Jupiter, Mars, Moon | Venus, Saturn, Rahu *(Full eclipse with Rahu, partial eclipse with Ketu)* |
| 3 | Moon | Venus, Saturn, Mars, Jupiter | Sun, Mercury | *(Full eclipse with Ketu, Partial eclipse with Rahu)* — i.e. Ketu, Rahu |
| 4 | **Venus** | Mars, Jupiter | Saturn, Mercury, Ketu | Sun, Moon, Rahu |
| 5 | Mars | Venus, Saturn, Rahu (Rahu dormant with Mars) | Sun, Moon, Jupiter | Mercury, Ketu |
| 6 | Mercury | Saturn, Ketu, Mars, Jupiter | Sun, Venus, Rahu | Moon |
| 7 | Saturn | Ketu, Jupiter | Mercury, Venus, Rahu | Moon |
| 8 | Rahu | Jupiter, Moon (Moon partially fades with Rahu) | Mercury, Saturn, Ketu | Sun, Venus, Mars |
| 9 | Ketu | Jupiter, Saturn, Mercury and Sun (Sun partially fades with Ketu) | Venus, Rahu | Moon, Mars |

(Row 4 = **Venus** — the OCR had dropped this name; confirmed from the PDF.)

### Notes printed under the table (pp.71–72, verbatim) — these establish ASYMMETRY
- **(i)** "Moon and Venus are even/equivalent, but Moon is inimical to Venus. Mars
  is even with Saturn, but Saturn is inimical to Mars, Jupiter is even with Venus,
  but Venus is inimical to Jupiter, Moon and Mercury are friends, but Moon is
  inimical to Mercury."
- **(ii)** "Jupiter is 'silent' with Rahu but will not disappear. But if Rahu or
  Jupiter are in H.No.2, Rahu would be subordinate to Jupiter."
- **(iii)** "Though Mercury is the enemy of Jupiter and Moon is inimical to Mercury,
  but in H.Nos. 2 and 4 Mercury or Moon … would be fully helpful (instead of being
  inimical) for financial matters."

**The relationship is NOT symmetric.** The Notes exist specifically to state cases
where one planet treats another as even/friend while the other treats it as enemy.

---

## B. The simplified cycles (cross-reference only — items 9 & 10, p.70)

A shorthand single-chain, less complete than the table. Recorded for provenance;
the TABLE (§A) is authoritative for the H10 test.

- **9. Enemy Party:** "Sun is enemy of Saturn, Venus of Sun, Jupiter of Venus,
  Mercury of Jupiter, Moon of Mercury, Ketu of Moon; Mars negative of Ketu; and
  Rahu is enemy of all."
- **10. Friendly Party:** "Moon is a friend of Sun, Jupiter of Moon, Mars (positive)
  of Jupiter, Rahu of Mars (positive), Mercury of Rahu, Saturn of Mercury, Venus of
  Saturn, Ketu is a friend of Venus."

---

## C. The rule this serves — item 27, "Blind Planets" (p.80, verbatim)

> "If H. No. 10 is being vitiated due to **mutual enmity of posited planets** or
> debilitated planets, then that horoscope would comprise of blind planets and all
> planets, including Saturn itself even posited in exaltation Hs., would give results
> like the blind (for details see Saturn in H. No. 10)."

`states.py` already implements the "…or debilitated planets" arm (a debilitated
planet in H10). The OPEN arm is **"mutual enmity of posited planets"** in H10.

---

## D. THE DECISION NEEDED — what does "mutual enmity" mean? (for sign-off)

The book says "**mutual** enmity", which literally reads as RECIPROCAL (both
planets list the other as enemy). But §A's table is strongly asymmetric, so the
two readings differ a lot.

**Symmetric reading** (both directions list the other as enemy) — the only pairs
that qualify from §A are:
- Sun ↔ Venus
- Sun ↔ Rahu
- Moon ↔ Ketu
- Venus ↔ Rahu
- Mars ↔ Ketu

**Either-direction reading** (one side lists the other) — many more pairs qualify
(e.g. Jupiter–Venus, Jupiter–Mercury, Sun–Saturn, Moon–Rahu, Mars–Mercury …).

**Recommendation: SYMMETRIC.** Reasons: (1) the word "mutual" means reciprocal;
(2) "blind chart" is a strong chart-wide claim, so fail-to-zero (fewer false
positives) is the safe default; (3) the Notes (§A) show the book itself treats
one-directional relations as NOT true enmity (it downgrades them to even/helpful).
The render already says a False `blind` is not authoritative, so a conservative
symmetric test cannot create a false "not blind".

Open sub-question for sign-off: do the **eclipse** relations (node↔luminary, e.g.
Sun–Ketu "partial eclipse", Moon–Rahu "partial") count as enmity for this test?
Recommendation: count only the **full-enemy-column** entries, NOT the partial-eclipse
parentheticals, for the same fail-to-zero reason. (Under this, Moon's enemies are
the nodes by eclipse; if eclipse is excluded, Moon has no §A enemy and the Moon–Ketu
symmetric pair drops — so this sub-decision matters. Flagged.)

---

## E. Build plan AFTER sign-off (not yet built)
1. Add an LK friend/enemy/neutral map (from §A table) as `_LK_RELATIONS` in a leaf
   module (parameters-in-code); encode enemies per planet exactly as §A.
2. `states.is_blind`: add the enmity arm — two planets posited in H10 that are
   enemies under the ratified rule (symmetric or either) → blind=True; flip
   `enmity_branch_checked` to True. Keep the existing debilitated-planet arm.
3. Validate the fired cases against the book's own worked examples before shipping
   (per the spec's §2 caution). No timing use. Tag any new doctrine to precise
   domains (health/eyes), never `*`.

## F. Incidental confirmations (no action — recorded so they aren't re-derived)
- **Def 28 Half-Blind** (p.80): "if a chart has fourth Sun and seventh Saturn" —
  confirmed it is ONE example with no general rule → do-not-build stands.
- **Def 30 Companion** (p.80): "Sun's fixed H. is No.5 and that of Saturn is No.10"
  — confirms the Sun-fixed-house = 5 figure behind the H5-vs-H1 contradiction →
  do-not-build stands.
- **Item 13 Periods of Planets** (p.72): a planetary-ages table (Days / Average Yr /
  Life Yr / Main Period / Transit) — relevant later to the sleeping Table-B ages (§4).
