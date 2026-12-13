# Saturn-ablation back-test (does Saturn weighting help or hurt?)
# data: adb_charts.  Offline, $0, NO OpenAI.  MEASURE ONLY -- no code change.
# strict#1 = true window is the TOP in-horizon window (beats chance => signal).
# disc@3  = top-3 among in-horizon N>3 events (the non-trivial subset).
# med.norm = median normalized in-horizon rank (0 best, 1 worst). DROP = scored 0.

## ALL events
| variant | strict #1 | disc@3 (N>3) | med.norm | DROP |
|---|---|---|---|---|
| baseline (live) | 10/29 (34%) vs 26% chance | 11/18 (61%) vs 66% | 0.60 | 0 |
| no Saturn RETURN | 11/29 (38%) vs 26% chance | 13/18 (72%) vs 66% | 0.60 | 0 |
| no Saturn transit+ret | 10/29 (34%) vs 28% chance | 11/17 (65%) vs 66% | 0.67 | 2 |
| significator-only | 11/29 (38%) vs 40% chance | 10/11 (91%) vs 66% | 0.50 | 5 |

## DEATH only
| variant | strict #1 | disc@3 (N>3) | med.norm | DROP |
|---|---|---|---|---|
| baseline (live) | 4/9 (44%) vs 27% chance | 4/5 (80%) vs 66% | 0.50 | 0 |
| no Saturn RETURN | 4/9 (44%) vs 27% chance | 4/5 (80%) vs 66% | 0.50 | 0 |
| no Saturn transit+ret | 3/9 (33%) vs 28% chance | 2/4 (50%) vs 63% | 0.67 | 0 |
| significator-only | 3/9 (33%) vs 40% chance | 1/2 (50%) vs 59% | 0.75 | 1 |

## MARRIAGE only
| variant | strict #1 | disc@3 (N>3) | med.norm | DROP |
|---|---|---|---|---|
| baseline (live) | 4/12 (33%) vs 27% chance | 4/7 (57%) vs 69% | 0.67 | 0 |
| no Saturn RETURN | 5/12 (42%) vs 27% chance | 5/7 (71%) vs 69% | 0.67 | 0 |
| no Saturn transit+ret | 6/12 (50%) vs 31% chance | 6/7 (86%) vs 69% | 0.50 | 2 |
| significator-only | 7/12 (58%) vs 50% chance | 4/4 (100%) vs 71% | 0.33 | 3 |

## CAREER only
| variant | strict #1 | disc@3 (N>3) | med.norm | DROP |
|---|---|---|---|---|
| baseline (live) | 2/8 (25%) vs 24% chance | 3/6 (50%) vs 64% | 0.88 | 0 |
| no Saturn RETURN | 2/8 (25%) vs 24% chance | 4/6 (67%) vs 64% | 0.75 | 0 |
| no Saturn transit+ret | 1/8 (12%) vs 24% chance | 3/6 (50%) vs 64% | 0.75 | 0 |
| significator-only | 1/8 (12%) vs 26% chance | 5/5 (100%) vs 64% | 0.67 | 1 |

