# Lal Kitab — Sleeping / Dormant planet doctrine (Stage 1)

**STATUS: VERIFIED vs the book (printed pp.115-117, PDF pp.~134-136), S201.**
Read directly from the PDF. Table A fully confirmed (H8 resolved = Moon); Table B
verified with two corrections to the earlier draft (flagged below). NOT YET BUILT —
this is the capture artifact for sign-off; it + CHART-II (`aspects.md`) are the
"dormant planet / house" feature.

Source: Goswami/Vashisth "Lal Kitab", 1952 ed., chapter "12 Fixed Houses",
section **"Dormant Fixed Houses or Dormant Planets in Fixed Houses"** (pp.115-117).

## What makes a house / planet DORMANT — the definitions (p.116, verbatim)
> "If there is no planet in a house and no aspect of any planet falls on that house,
> it is called a dormant house. Similarly an unaspected planet is in dormant
> position. A dormant planet or a house which despite having everything, will not
> give any benefic effect."

Key rules from the same prose (pp.116-117):
- **Dormant house = blank AND not aspected** → needs the LK aspect layer (CHART-II,
  `aspects.md`) to decide "not aspected". **Dormant planet = unaspected planet.**
- A planet in its OWN house (e.g. Venus in H7, Mars in H3) is **always awake**.
- Prior side = H1-6, latter side = H7-12. If the prior side has no planet, the
  latter side is dormant; if the latter side is blank, the prior side is dormant.
- A dormant planet/house's effect does NOT pass to the next house.

## Table A — dormant HOUSE → the planet that awakens it (p.116)
Double-confirmed: the book gives it as prose ("Jupiter awakens H.Nos. 9,11 and Moon
does Nos. 2, 4 and 8. … Mars awakens the 1st … Ketu does so in the 12th.") AND as a
table. Both agree.

| House | Awakener |
|---|---|
| 1 | Mars |
| 2 | Moon |
| 3 | Mercury |
| 4 | Moon |
| 5 | Sun |
| 6 | Rahu |
| 7 | Venus |
| **8** | **Moon** ← RESOLVED (draft OCR "Morn" = Moon, NOT Mars) |
| 9 | Jupiter |
| 10 | Saturn |
| 11 | Jupiter |
| 12 | Ketu |

## Table B — "When would a Dormant Planet become Active on Its Own" (p.117, VERIFIED)
Columns as printed: Planet | Becomes active | At what age | Age at the time of malefic
effect. A dormant planet awakens EITHER with its trigger-event OR after its general
age; if it self-awakens without effort, the malefic-effect ages apply.

| Planet | Becomes active (trigger) | At what age | Malefic-effect age |
|---|---|---|---|
| Jupiter | start of own business | After 16 yr | **6th or 22nd yr** ← corrected (draft's "11th" was spurious) |
| Sun | Govt service / link with Govt | After 22 yr | 2nd or 24th yr |
| Moon | education | After 24 yr | 1st or 25th yr |
| Venus | marriage | After 25 yr | 3rd or 28th yr |
| Mars | relationship with a woman | After 28 yr | 6th or 34th yr |
| Mercury | business, sister/daughter's marriage | After 34 yr | **2nd or 35th yr** ← confirmed (OCR had dropped "35") |
| Saturn | relationship with a house (H.) | After 36 yr | 6th or 42nd yr |
| Rahu | relationship with in-laws | After 42 yr | 2nd or 48th yr |
| Ketu | birth of offspring | After 48 yr | 3rd or 51st yr |

("At what age" = the planet's general/average age, matching the item-13 "Periods of
Planets" Average-Yr column, p.72.)

Mitigation rule (p.117, verbatim): "There would be no malefic effect of a planet if
the relative of the concerned planet, which awakens a dormant house, is alive."

## Corrections vs the earlier (unverified) draft
1. **Table A H8 = Moon** (was flagged "Moon vs Mars"). Resolved both ways (prose + table).
2. **Jupiter malefic-age = "6th or 22nd"** (draft had an extra "11th" — removed).
3. **Mercury malefic-age = "2nd or 35th"** (OCR had dropped the second number; confirmed).
Everything else in the draft was correct.

## BUILD HAZARDS (respect at build time)
- **Table B gives AGES → they read like timing.** The dormancy facts must NEVER feed
  `timing_ranker` (S187) and must be framed DESCRIPTIVELY ("this planet is dormant
  and tends to awaken with <event>"), never as a predicted "when".
- The "not aspected" test depends on **CHART-II** (`aspects.md`) — decide how an
  eclipse (E) / domain-split (W/P/C) cell counts as "aspected" when that is built.
- Dormant-planet dignity side (Table B subject) may also need the LK dignity /
  Pakka-Ghar layer; confirm the minimal inputs at build.
- Parameters-in-code; MEANING is corpus doctrine; tag to PRECISE domains, never `*`.
