# Lal Kitab — transcription spec for the source-gated Stage-1 items

Purpose: every substantive open Lal Kitab build is blocked on ONE thing — a
clean, human-verified transcription from the book (our OCR of these tables is
ambiguous or garbled). This file says EXACTLY what to read off which page and
which cells are ambiguous, so the capture is usable on the first pass and the
later build is a pure restate (no guessing — Validation-Source / "fail to zero,
never to wrong").

Source throughout: Pt. Beni Madhav Goswami & Pt. Laxmi Kant Vashisth, "Lal Kitab
(Red Book of Astrology)", 1952 ed. Transcribe as-seen; mark anything you cannot
read with `??`. Do NOT normalise or "fix" a cell — note the ambiguity instead.

Priority order (highest value-per-effort first): (1) book-checks, (2) LK
friend/enemy table, (3) CHART-II aspect table, (4) sleeping tables. Items 3→4 are
the biggest LK signal but also the highest fail-to-wrong risk, so they need the
most careful capture.

---

## 1. BOOK-CHECKS — verify three live findings (no new table; pure correctness)

These already drive real output today; if the OCR was wrong, a live debt/
father-debt/dignity verdict is wrong right now. Just confirm each against the
page and report "matches" or the correction.

- **Sun / Personal Debt enemy set — p.132.** `debts.py` reads the Sun row as
  trigger house {5}, enemies {Venus, Rahu, Ketu} (flagged `_ocr_check`; the 1952
  print OCR'd ambiguously as "Venus or Sun Rahu-Ketu"). Confirm: which planets,
  conjunct in H5, complete the Sun's Personal Debt?
- **Father-debt qualifiers — pp.136-137.** `father_debt.py` models the "as evil"
  qualifier (2nd-degree Jupiter/Saturn rows) and "alone or more than one" (Venus
  row) PERMISSIVELY (any listed enemy in a listed house triggers). Confirm the
  exact wording, and especially the Jupiter 2nd-degree OR-block cells
  (`_SECOND_DEGREE["Jupiter"]`).
- **Dignity rule-(f) — p.105 vs the Note on p.88.** `dignity.py` uses exalt→debil
  = 7th-from-exalt, and the four no-dignity houses (H2 no-debil, H5 none, H8
  no-exalt, H11 none). Confirm the rule statement and the no-dignity houses.

Impact of acting on these: correctness only — may change an existing finding, no
new answer surface, no payload growth.

---

## 2. LK FRIEND / ENEMY / NEUTRAL table — unblocks the blind enmity branch

`states.py::is_blind` has a DEFERRED branch: House 10 is also vitiated by
"mutually inimical planets placed there" (def 27). We only test the
debilitated-planet branch today; the enmity branch needs Lal Kitab's OWN
friendship scheme (it is NOT the Parashari naisargika friendship we already
compute — LK has its own permanent relations, often tied to the Pakka Ghar /
fixed-house system).

Capture:
- The book's location (chapter/page) of the LK permanent friend/enemy/neutral
  scheme.
- For each of the 9 planets (Sun..Saturn + Rahu, Ketu): its FRIENDS, ENEMIES,
  and NEUTRALS as the book lists them. Note if the scheme is stated as pairs
  ("X and Y are mutual enemies") rather than per-planet lists.
- Whether "mutual enemy" for the H10 test means a SYMMETRIC pair (both list the
  other as enemy) or EITHER-direction — the book's exact wording decides the
  test.

Impact of building after capture: LOW structural risk — it only lets the
affirmative `blind=True` fire on more charts (the render already says a False
blind is not authoritative, so it cannot create a false "not blind"). BUT
"blind chart" is a strong chart-wide claim → validate the fired cases against
the book's own worked examples before shipping.

---

## 3. CHART-II "Artificial Influence of Outward (Mutual Aspect)" strength table

Source: CHART-II, page ~131. A draft scan transcription is in `aspects.md` but is
UNVERIFIED — every cell must be checked before it drives code. This is the
highest fail-to-wrong risk in LK (wrong strengths → wrong dormancy → wrong
second-opinion findings on many charts), so capture it carefully.

Layout to confirm: ROW = aspecting planet ("In Position or Aspect"), COLUMN =
aspected planet; each cell is an upper/lower pair. The book's note (transcribe
verbatim): "the figures of upper portion represent the quantum of effect of the
ASPECTED planet and lower means ASPECTING planets. Complete figures mean the
strength of the aspected planet."

Cells/codes that MUST be decoded from the chapter text (not guessed):
- **`W.. P.. C..` triple** (Sun↔Saturn cells) — a conditional; likely
  Waxing/Paksha/Combust states. Give the full decode + what each value is.
- **`E` code** (Sun↔Rahu, Moon↔Ketu) — a special code for a node with a
  luminary (likely eclipse/enmity). Decode it.
- **Orientation check** on the ambiguous numeric cells: Jupiter→Sun "2",
  Mars→Sun "2", "3-3/4", "5/6", "0/1" — confirm numerator/denominator and
  whether a bare whole number means both equal.
- **Diagonal (self) cells**: `"` (Sun-Sun), `•` (Venus, Mercury) — confirm these
  are "--"/not-applicable.
- Confirm the "Mars (-)" annotation on the Mars-Mars cell.

Impact of building after a CLEAN capture: this is the gateway to dormancy (§4).
It does not change Parashari output (LK stays a labelled second opinion), but it
adds answer surface → tag the resulting doctrine to PRECISE domains, not `*`
(the dignity/state segs are already `*`-tagged and surface on every question;
more `*` doctrine grows the accepted ~595k payload ceiling and lengthens every
answer).

---

## 4. SLEEPING / DORMANT planets — verify the two tables (draft in `sleeping_planets.md`)

Depends on §3 (the "not aspected" dormancy test) + dignity. Verify:
- **Table A cell H8**: OCR "Morn" — is the awakener Moon or Mars?
- **Table B malefic-effect-age column** (OCR-noisy): confirm each "Nth or Mth
  yr" cell per planet.
- Confirm Table B's activation ages and triggers (own-business/Govt/education/
  marriage/woman/business/house/in-laws/offspring).

Build hazards to respect (not capture items, but record so they aren't lost):
- Table B gives AGES → they read like timing. The dormancy facts must NEVER feed
  `timing_ranker` (S187) and must be framed descriptively, not as a "when".
- Dormancy MEANING needs its own corpus doctrine segments (tagged to precise
  domains).

---

## What is NOT a transcription task (do not capture for these)

- **Half-Blind (def 28)** and **Companion (def 30)**: blocked on the SOURCE
  itself (half-blind has one example and no general rule; companion has an
  internal fixed-house contradiction, Sun H5 vs H1). These need the doctrine
  resolved, not just re-read. Do not build on a generalisation.
- **Vol II per-planet-per-house result catalogue**: deliberately scoped OUT
  (product decision) — bulky, low differentiation, and a blanket ingest would
  grow payload + answer length. Reopen only as an explicit product decision,
  and then tag per-house to precise domains.
