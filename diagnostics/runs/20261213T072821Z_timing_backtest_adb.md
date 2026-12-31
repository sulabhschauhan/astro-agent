# Timing-ranker multi-chart back-test (ADB harness)
# data source: PLACEHOLDER (SULABH, baseline-probe events).  Offline, $0, NO OpenAI.
# HIT = true window in top-3 IN-HORIZON ranks (as_of=event date, +5y).
# A 'did the ranker surface it' bar, NOT a truth claim. DROP = scored 0.
# house map: {'marriage': [7, 2, 11], 'career': [2, 10, 6, 11], 'death': [8, 2, 7]}

## SUMMARY

| person | kind | date | true window | score | full-rank/N | in-horizon-rank/N | tie | HIT | in-horizon #1 |
|---|---|---|---|---|---|---|---|---|---|
| Sulabh | marriage | 2019-12-01 | Mercury-Rahu 28 Jan 2018 | 4.25 | 1/53 | 1/3 | 1 | HIT | Mercury-Rahu 28 Jan 2018 (4.25) |
| Sulabh | career | 2012-02-01 | Mercury-Venus 26 Dec 2011 | 3.25 | 9/53 | 1/4 | 4 | HIT | Mercury-Venus 26 Dec 2011 (3.25) |

**Overall hit-rate: 2/2 (100%)**
- career: 1/1 HIT (0 DROP)
- marriage: 1/1 HIT (0 DROP)
