# Lal Kitab — permanent friend / enemy / neutral scheme (capture for the H10 enmity branch)

**STATUS: RATIFIED + BUILT (S201).** Both ambiguities ratified by Sulabh
(Mercury clause; Saturn = Sun/Moon/Mars, Rahu dropped). The enmity arm is built in
`states.is_blind` (`_BLIND_COMBINATIONS`), fact_store SCHEMA 11->12. Captured S201 by reading the PDF
directly (not OCR — the OCR dropped row 4's planet name and truncated rows).
Source: Goswami/Vashisth "Lal Kitab", chapter "Houses and Planets", printed
**pp.70–72** (PDF pp.89–91). NOTE: the PDF/image→printed offset is NOT constant
(~+19 in the first ~230 pages, drifting to ~+6 deep in the book, e.g. image-593 =
printed-587) — always navigate by the PRINTED header number, never a fixed offset.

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

## D. WHAT "mutual enmity" MEANS — RESOLVED FROM THE SOURCE (not inferred)

An earlier draft proposed inferring "mutual enemy" from §A's table (symmetric vs
either-direction). That was a self-invented methodology and is WRONG here: the book
does NOT ask us to derive this from the friendship table. It gives an **explicit,
enumerated list of the qualifying "blind combinations"** in the "Kinds of
Horoscopes" section, and validates it in the Saturn-in-H10 chapter. Build from THAT.

Source 1 — "Kinds of Horoscopes", printed **p.208** (verbatim):
> "Mutual enemies in House No.10, make the chart blind **(a)**"
>
> **(a)** "With Jupiter Moon or Mars with Mercury; Venus if conjoined with Jupiter,
> Sun, Moon or Rahu; Saturn with Sun, Moon or Rahu; Rahu with Sun, Moon, Mars or
> Jupiter; Ketu with Sun or Moon or Mars make 'blind combinations'. … Feeding 10
> blind men at one time will dilute the poison of 10th house."

Source 2 — Saturn in H.No.10, "Malefic Effects", printed **p.574** (verbatim):
> "…if it is so, it will be extremely malefic. If Sun, Mars or Moon are with Saturn,
> all planets will become blind and make Saturn a malefic."

### The enumerated blind-combination pairs (both members conjoined in H10)
Read by SUBJECT planet + the co-planets the book names:
- **Venus** + {Jupiter, Sun, Moon, Rahu}        — clause 2, verbatim
- **Saturn** + {Sun, Moon, Mars}                — clause 3; p.208 prints "Rahu" but that
  is the outlier vs the book's own table + p.574 + external sources → Mars (see §D.2)
- **Rahu** + {Sun, Moon, Mars, Jupiter}         — clause 4, verbatim
- **Ketu** + {Sun, Moon, Mars}                  — clause 5, verbatim
- **Mercury** + {Jupiter, Moon, Mars}           — clause 1, CONFIRMED (Sulabh, S201)

Key consequences:
- This is a DISTINCT enumeration, broader/other than §A's item-12 table (e.g. §A's
  Saturn row lists only Moon as enemy, but the blind list has Saturn+Sun/Moon/Rahu/Mars).
  So do NOT derive this rule from §A.
- It FIRES the canonical textbook blind case **Sun+Saturn in H10** (Saturn clause).
  A symmetric-from-§A test would have MISSED it — the reason the self-invented
  approach was unsafe.

### Residual ambiguities — status
1. **Clause 1** "With Jupiter Moon or Mars with Mercury" → **RESOLVED (Sulabh
   confirmed S201): Mercury + {Jupiter, Moon, Mars}.**
2. **Saturn co-planet — Mars vs Rahu → RECOMMEND Mars (drop the p.208 "Rahu"),
   pending Sulabh's final ratify.** p.208 verbatim genuinely prints "Saturn with
   Sun, Moon or Rahu" (re-verified, not an OCR error), BUT four independent lines
   say the third enemy is MARS, not Rahu:
   - This book's OWN item-12 table (§A): Saturn's *Friends* include Rahu; Rahu's
     *Friends* include Saturn → Saturn–Rahu are MUTUAL FRIENDS, so they cannot form
     a "mutual-enemy" blind pair. Saturn's listed enemy is Moon (+ Sun via item-9).
   - This book's OWN Saturn-in-H10 reading (p.574, the def-27 cross-ref target):
     "If Sun, **Mars** or Moon are with Saturn, all planets will become blind."
   - External consensus (astrosage/vaastuinternational/astrobix LK): Saturn —
     Enemies = Sun, Moon, **Mars**; Friends = Mercury, Venus, Rahu.
   So the single p.208 "Rahu" is the outlier → read as a misprint for "Mars".
   Charter-safe (fail-to-zero): a friendly Saturn–Rahu pair should not raise a
   false "blind chart". **Chosen value: Saturn + {Sun, Moon, Mars}.**

---

## E. Build plan AFTER sign-off (not yet built)
1. Add `_BLIND_COMBINATIONS` (the §D enumerated pairs) as parameters-in-code in a
   leaf module — NOT derived from §A. Mercury clause CONFIRMED; Saturn=Sun/Moon/Mars
   pending Sulabh's final ratify (§D.2) — build all five subjects once Saturn is set.
2. `states.is_blind`: add the enmity arm — if BOTH members of any listed pair are
   posited in H10 → blind=True; flip `enmity_branch_checked` to True. Keep the
   existing debilitated-planet arm.
3. Validate the fired cases against the book's own worked example (the p.208 Cancer
   annual chart shows Rahu+Mars+Saturn and Sun+Mercury conjunctions — check the
   intended verdict) before shipping. No timing use. Tag new doctrine to precise
   domains (health/eyes), never `*`.
4. NOTE: §A's item-12 friendship table is retained here as the GENERAL LK friendship
   scheme (for any other rule that needs it), but it is NOT the basis for this H10 test.

## F. Incidental confirmations (no action — recorded so they aren't re-derived)
- **Def 28 Half-Blind** (p.80): "if a chart has fourth Sun and seventh Saturn" —
  confirmed it is ONE example with no general rule → do-not-build stands.
- **Def 30 Companion** (p.80): "Sun's fixed H. is No.5 and that of Saturn is No.10"
  — confirms the Sun-fixed-house = 5 figure behind the H5-vs-H1 contradiction →
  do-not-build stands.
- **Item 13 Periods of Planets** (p.72): a planetary-ages table (Days / Average Yr /
  Life Yr / Main Period / Transit) — relevant later to the sleeping Table-B ages (§4).
