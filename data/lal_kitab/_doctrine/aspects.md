# Lal Kitab -- Mutual Aspect (Drishti) strength table (Stage 1, NOT YET BUILT)

Source: Goswami/Vashisth, "Lal Kitab (Red Book of Astrology)", 1952 ed.,
CHART-II "Artificial Influence of Outward (Mutual Aspect) -- Aspect of Planets
and Strength of Each Aspected Planet" (page ~131). Supplied by Sulabh (scan),
S-session 2026-11-29. PARKED for Stage 1 -- this feeds the LK "not aspected"
dormancy test and the aspect-conditioned strength that Stage 0 does not use.

**TRANSCRIPTION IS UNVERIFIED** -- read off a scan; every cell below must be
checked against the book before it drives any code. Flagged cells are marked.

## Matrix -- ROW = aspecting planet ("In Position or Aspect"), COLUMN = aspected planet

| aspecting \ aspected | Jupiter | Sun | Moon | Venus | Mars | Mercury | Saturn | Rahu | Ketu |
|---|---|---|---|---|---|---|---|---|---|
| Jupiter | -- | 2 ⚠ | 1/2 | 3-3/4 ⚠ | 2/1 | 2/1 | 3/1 | 2/1 | 5/6 ⚠ |
| Sun | 2/3 | " ⚠(ditto) | 3/4 | 3/4 | 2/1 | 1/2 | W2/3 P1/2 C1/2 ⚠ | E ⚠ | 1/2 |
| Moon | 2/1 | 2/1 | -- | 2/1 | 2/2 | 2/1 | 1/3 | 1/2 | E ⚠ |
| Venus | 1/2 | 3/4 | 1/2 | • | 4/3 | 2/2 | 1/3 | 2/1 | 2/1 |
| Mars | 2/1 | 2 ⚠ | 2/1 | 1/3 | 1/3 [Mars (-)] ⚠ | 2/1 | 4/3 | 0/1 ⚠ | 1/2 |
| Mercury | 1/2 | 2/1 | 1/2 | 2/2 | 2/2 | • | 5/4 | 2/1 | 1/4 |
| Saturn | 5/4 | W2/3 P1/2 C1/3 ⚠ | 1/3 | 4/3 | 1/3 | 4/5 | -- | 2/1 | 1/2 |
| Rahu | 0/1 ⚠ | E ⚠ | 1/2 | 1/2 | 2/2 | 2/1 | 2/1 | -- | 2/2 |
| Ketu | 2/1 | 1/2 | E ⚠ | 2/1 | 1/2 | 3/4 | 2/1 | 2/2 | -- |

## Book's note (verbatim intent)
"The orientation of friendship or enmity will be the quantum of good or bad. In
terms of mean value the figures of upper portion represent the quantum of effect
of the ASPECTED planet and lower means ASPECTING planets. Complete figures mean
the strength of the aspected planet."

## Flags to resolve before Stage 1 build (Validation-Source: verify vs book)
- `W.. P.. C..` cells (Sun<->Saturn): a conditional triple -- likely
  Waxing/Paksha/Combust (or similar) states. Decode from the chapter text, not guessed.
- `E` cells (Sun<->Rahu, Moon<->Ketu): a special code (likely eclipse/enmity for a
  node with a luminary). Decode from the chapter.
- `"` on the Sun-Sun diagonal, `•` on Venus/Mercury diagonals: diagonal (self) cells,
  read as "--"/not-applicable unless the chapter says otherwise.
- Whole-number `2` (Jupiter->Sun, Mars->Sun), `3-3/4`, `5/6`, `0/1`: transcribe-as-seen;
  confirm the numerator/denominator reading against the print.

## Stage-1 role
This table + the house-dignity table (still OCR-garbled, un-captured) + the
sleeping tables (data/lal_kitab/_doctrine/sleeping_planets.md) together are the
Stage-1 engine inputs: aspect -> "not aspected" dormancy test -> dormant house/
planet -> and the father-debt debilitation-confirm Stage 0 deferred.
