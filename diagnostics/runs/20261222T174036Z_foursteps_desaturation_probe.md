# FOUR-STEP STRONG-SIGNIFICATOR ELIMINATION PROBE (measure-only, S193)
# charts used (AA/A, cross-checked): 92. Prune = keep KP tier<=K.
# K=4 is the live no-prune control; K=1 is the most aggressive cut.

## 1. SATURATION -- event AD-lord hit-rate vs random base-rate (lift = ev-base)
## de-saturation would show lift rising ABOVE ~0 as K tightens.

| K | domain | N | event hit | base (random) | lift |
|---|---|---|---|---|---|
| 4 | career | 60 | 0.88 | 0.88 | +0.01 |  (control)
| 4 | children | 53 | 0.75 | 0.83 | -0.08 |  (control)
| 4 | death | 58 | 0.78 | 0.77 | +0.01 |  (control)
| 4 | divorce | 14 | 0.57 | 0.60 | -0.02 |  (control)
| 4 | education | 2 | 1.00 | 0.89 | +0.11 |  (control)
| 4 | health | 2 | 1.00 | 0.83 | +0.17 |  (control)
| 4 | legal | 5 | 0.60 | 0.73 | -0.13 |  (control)
| 4 | marriage | 109 | 0.78 | 0.82 | -0.04 |  (control)
| 4 | **ALL** | 303 | 0.79 | 0.81 | **-0.03** |
| 3 | career | 60 | 0.78 | 0.79 | -0.01 |
| 3 | children | 53 | 0.55 | 0.67 | -0.13 |
| 3 | death | 58 | 0.50 | 0.63 | -0.13 |
| 3 | divorce | 14 | 0.50 | 0.43 | +0.07 |
| 3 | education | 2 | 1.00 | 0.72 | +0.28 |
| 3 | health | 2 | 1.00 | 0.56 | +0.44 |
| 3 | legal | 5 | 0.60 | 0.62 | -0.02 |
| 3 | marriage | 109 | 0.67 | 0.69 | -0.02 |
| 3 | **ALL** | 303 | 0.63 | 0.68 | **-0.05** |
| 2 | career | 60 | 0.55 | 0.63 | -0.08 |
| 2 | children | 53 | 0.40 | 0.52 | -0.12 |
| 2 | death | 58 | 0.41 | 0.48 | -0.07 |
| 2 | divorce | 14 | 0.29 | 0.26 | +0.02 |
| 2 | education | 2 | 0.50 | 0.28 | +0.22 |
| 2 | health | 2 | 0.00 | 0.22 | -0.22 |
| 2 | legal | 5 | 0.40 | 0.36 | +0.04 |
| 2 | marriage | 109 | 0.51 | 0.55 | -0.04 |
| 2 | **ALL** | 303 | 0.47 | 0.53 | **-0.06** |
| 1 | career | 60 | 0.37 | 0.38 | -0.01 |
| 1 | children | 53 | 0.23 | 0.28 | -0.05 |
| 1 | death | 58 | 0.28 | 0.30 | -0.03 |
| 1 | divorce | 14 | 0.14 | 0.13 | +0.02 |
| 1 | education | 2 | 0.50 | 0.22 | +0.28 |
| 1 | health | 2 | 0.00 | 0.06 | -0.06 |
| 1 | legal | 5 | 0.20 | 0.16 | +0.04 |
| 1 | marriage | 109 | 0.31 | 0.32 | -0.01 |
| 1 | **ALL** | 303 | 0.29 | 0.31 | **-0.02** |

## 2. FALSE-SILENCE -- true event-windows with NO surviving domain signification
## (would score 0 in the ranker). K=4 is the floor; any INCREASE at K<4 is
## pruning destroying a real signal -- the fail bar.

| K | career | children | death | divorce | education | health | legal | marriage | TOTAL |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 7 | 13 | 13 | 6 | 0 | 0 | 2 | 24 | 65  <= floor |
| 3 | 13 | 24 | 29 | 7 | 0 | 0 | 2 | 36 | 111 |
| 2 | 27 | 32 | 34 | 10 | 1 | 2 | 3 | 53 | 162 |
| 1 | 38 | 41 | 42 | 12 | 1 | 2 | 4 | 75 | 215 |

## 3. RANKING on the honest PLAUSIBLE set (base config: D1 sigs only, no karaka/varga)
## mean-norm LOWER = better; chance is the random-window baseline. delta = ranker-chance (want <0).
## FALSE-SILENCE here = true window dropped from the ranking entirely.

| K | kind | N | ranker mean-norm | chance mean-norm | delta [95% CI] | false-silence | verdict |
|---|---|---|---|---|---|---|---|
| 4 | marriage | 109 | 0.520 | 0.513 | +0.007 [-0.044,+0.058] | 0 | = chance (CI spans 0)  (control) |
| 3 | marriage | 108 | 0.515 | 0.513 | +0.002 [-0.047,+0.053] | 1 | = chance (CI spans 0) |
| 2 | marriage | 108 | 0.516 | 0.513 | +0.003 [-0.047,+0.055] | 1 | = chance (CI spans 0) |
| 1 | marriage | 108 | 0.500 | 0.513 | -0.013 [-0.069,+0.042] | 1 | = chance (CI spans 0) |
| 4 | death | 58 | 0.524 | 0.508 | +0.016 [-0.063,+0.093] | 0 | = chance (CI spans 0)  (control) |
| 3 | death | 58 | 0.539 | 0.508 | +0.031 [-0.048,+0.110] | 0 | = chance (CI spans 0) |
| 2 | death | 58 | 0.536 | 0.508 | +0.028 [-0.051,+0.106] | 0 | = chance (CI spans 0) |
| 1 | death | 58 | 0.525 | 0.508 | +0.017 [-0.059,+0.094] | 0 | = chance (CI spans 0) |

# READ: wire a cutoff K ONLY IF (a) its saturation lift rises clearly above
#   the K=4 control AND (b) its ranking mean-norm drops below the K=4 control
#   AND (c) false-silence does NOT rise above the K=4 floor in EITHER table.
#   If tightening K only adds false-silence without raising lift -> saturation
#   is structural; narrowing is not the lever. (S189: fidelity, not chance-beating.)
