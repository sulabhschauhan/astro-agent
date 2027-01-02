# Lal Kitab — CHART-II Mutual-Aspect strength table (capture for dormancy; Stage 1)

**STATUS: TRANSCRIPTION VERIFIED vs the book (printed p.131, PDF p.150), S201.**
Codes DECODED from the book's own legend. Two minor numeric flags remain (below).
NOT YET BUILT — this is the capture artifact for Sulabh's sign-off; it feeds the
LK "not aspected" dormancy test (§4) and aspect-conditioned strength.

Source: Goswami/Vashisth "Lal Kitab", 1952 ed., **CHART-II — "Artificial Influence
of Outward (Mutual Aspect): Aspect of Planets and Strength of Each Aspected
Planet"** (printed p.131). A companion **CHART-I "…(inward/natural)…" is on printed
p.69** (not captured here; CHART-II is the one the spec targets for dormancy).

## The matrix — ROW = aspecting planet ("In Position or Aspect"), COLUMN = aspected planet
Each cell is a stacked **upper/lower** pair, transcribed here as `upper/lower`.
Re-read cell-by-cell from the PDF; every cell matches the earlier draft (the draft's
NUMBERS were right — only its code interpretation was wrong, see legend).

| aspecting \ aspected | Jupiter | Sun | Moon | Venus | Mars | Mercury | Saturn | Rahu | Ketu |
|---|---|---|---|---|---|---|---|---|---|
| Jupiter | – | 2 | 1/2 | 3-3/4 ⚠ | 2/1 | 2/1 | 3/1 | 2/1 | 5/6 |
| Sun | 2/3 | " (ditto) | 3/4 | 3/4 | 2/1 | 1/2 | **W2/3 P1/2 C1/2** | **E** | 1/2 |
| Moon | 2/1 | 2/1 | – | 2/1 | 2/2 | 2/1 | 1/3 | 1/2 | **E** |
| Venus | 1/2 | 3/4 | 1/2 | • (self) | 4/3 | 2/2 | 1/3 | 2/1 | 2/1 |
| Mars | 2/1 | 2 | 2/1 | 1/3 | 1/3 [Mars (-)] | 2/1 | 4/3 | 0/1 | 1/2 |
| Mercury | 1/2 | 2/1 | 1/2 | 2/2 | 2/2 | • (self) | 5/4 | 2/1 | 1/4 |
| Saturn | 5/4 | **W2/3 P1/2 C1/3** | 1/3 | 4/3 | 1/3 | 4/5 | – | 2/1 | 1/2 |
| Rahu | 0/1 | **E** | 1/2 | 1/2 | 2/2 | 2/1 | 2/1 | • (self) | 2/2 |
| Ketu | 2/1 | 1/2 | **E** | 2/1 | 1/2 | 3/4 | 2/1 | 2/2 | – |

Diagonal (self) cells are N/A: printed as "–" or "•".

## The book's note (verbatim, p.131)
> "Note: The orientation of friendship or enmity will be the quantum of good or
> bad. In terms of mean value the figures of upper portion represents the quantum
> of effect of aspected planet and lower means aspecting planets. Complete figures
> means the strength of aspected planet."

Reading of a cell `U/L` (aspecting R, aspected C):
- **U** = quantum of effect on the **aspected** planet (the column planet).
- **L** = quantum of effect on the **aspecting** planet (the row planet).
- The **whole** figure = strength of the aspected planet.
- **Sign (good vs bad)** is NOT in the number — it is set by whether R and C are
  **friends or enemies** (per the LK friendship scheme / CHART-I). So CHART-II
  supplies MAGNITUDE; the friendship relation (captured in `friendship.md`, §A)
  supplies the good/bad SIGN.

## The codes — DECODED from the book's own legend (p.131)
> W — Wealth · P — Parents/in-laws · C — Comfort · E — Eclipse

- **`W../P../C..` cells (Sun↔Saturn only):** a per-DOMAIN breakdown of the effect —
  Wealth / Parents-in-laws / Comfort, each its own upper/lower pair. E.g. Saturn
  aspecting Sun = W 2/3, P 1/2, C 1/3. **This supersedes the draft's WRONG guess of
  "Waxing/Paksha/Combust".**
- **`E` cells (Sun↔Rahu, Moon↔Ketu):** **Eclipse** — confirmed by the book's own
  definition elsewhere ("Solar eclipse means Sun × Rahu; Lunar eclipse means
  Moon × Ketu", p.~72/§Age). These node-luminary pairs give an eclipse effect
  rather than a numeric strength.
- **`Mars (-)` on the Mars→Mars (self) cell:** a "Mars negative" annotation (the
  malefic form of Mars); kept verbatim.

## Residual flags for the sign-off gate (minor, low-stakes)
1. **`3-3/4`** (Jupiter aspecting Venus): the only non-standard numeric cell. Best
   read = upper 3 / lower 3/4 (a fractional lower), but could be a misprint for
   "3/4". Needs a book-eye; low impact (one cell, Jupiter→Venus).
2. **Bold emphasis:** some cells render bold in the scan (various, esp. the Saturn
   column + the E/WPC cells). Meaning undetermined — likely scan/print variation OR
   a friend-orientation marker; it does NOT change any numeric value. Do not assign
   it meaning unless the dormancy build proves it load-bearing (fail-to-zero).

## Build linkage (AFTER sign-off — not built)
- CHART-II is the aspect-MAGNITUDE source; the friendship scheme (`friendship.md` §A)
  is the good/bad SIGN source; together they drive the "not aspected → dormant"
  test (§4 sleeping/dormant planets).
- E (eclipse) and the W/P/C domain split are special cells — the dormancy test will
  need a rule for how an eclipse cell / a domain-split cell counts as "aspected".
  Decide at build time from §4's needs; do not pre-encode a guess.
- Parameters-in-code (the matrix); MEANING stays corpus doctrine. No timing use.
  Tag resulting doctrine to precise domains, never `*`.
