# Timing-ranker multi-chart back-test (ADB harness)
# data source: adb_charts.  Offline, $0, NO OpenAI.
# HIT = true window in top-3 IN-HORIZON ranks (as_of=event date, +5y).
# A 'did the ranker surface it' bar, NOT a truth claim. DROP = scored 0.
# house map: {'marriage': [7, 2, 11], 'career': [2, 10, 6, 11], 'death': [8, 2, 7]}

## SUMMARY

| person | kind | date | true window | score | full-rank/N | in-horizon-rank/N | tie | HIT | in-horizon #1 |
|---|---|---|---|---|---|---|---|---|---|
| Marilyn Monroe | marriage | 1954-01-14 | Jupiter-Saturn 3 Jan 1952 | 2.79 | 59/81 | 2/4 | 4 | HIT | Jupiter-Ketu 21 Oct 1956 (3.25) |
| Marilyn Monroe | marriage | 1956-06-29 | Jupiter-Mercury 16 Jul 1954 | 2.39 | 66/81 | 4/5 | 4 | miss | Jupiter-Moon 16 Mar 1961 (3.44) |
| Marilyn Monroe | death | 1962-08-04 | Jupiter-Mars 16 Jul 1962 | 4.81 | 2/80 | 1/3 | 8 | HIT | Jupiter-Mars 16 Jul 1962 (4.81) |
| Elvis Presley | career | 1956-04-21 | Jupiter-Mercury 10 Jun 1954 | 2.69 | 57/72 | 3/5 | 2 | HIT | Jupiter-Sun 22 Apr 1960 (4.2) |
| Elvis Presley | marriage | 1967-05-01 | Saturn-Saturn 10 Oct 1965 | 1.0 | 68/72 | 2/3 | 3 | HIT | Saturn-Ketu 23 Jun 1971 (2.0) |
| Elvis Presley | death | 1977-08-16 | Saturn-Moon 12 Sep 1976 | 2.05 | 55/72 | 3/4 | 2 | HIT | Saturn-Rahu 24 May 1979 (3.5) |
| Steve Jobs | career | 1976-04-01 | Ketu-Venus 18 Aug 1975 | 2.74 | 71/90 | 7/8 | 3 | miss | Ketu-Mars 24 Sep 1977 (3.9) |
| Steve Jobs | marriage | 1991-03-18 | Venus-Rahu 22 May 1989 | 1.0 | 81/88 | 3/3 | 10 | HIT | Venus-Saturn 21 Jan 1995 (2.35) |
| Steve Jobs | death | 2011-10-05 | Moon-Jupiter 20 Feb 2011 | 2.07 | 67/90 | 3/5 | 5 | HIT | Moon-Saturn 21 Jun 2012 (2.56) |
| Barack Obama | marriage | 1992-10-03 | Rahu-Venus 11 Feb 1990 | 3.58 | 1/62 | 1/5 | 3 | HIT | Rahu-Venus 11 Feb 1990 (3.58) |
| Barack Obama | career | 2008-11-04 | Jupiter-Moon 24 Nov 2007 | 2.5 | 46/63 | 4/4 | 9 | miss | Saturn-Saturn 25 Jul 2012 (4.0) |
| Muhammad Ali | career | 1960-09-05 | Rahu-Mercury 16 Dec 1959 | 2.3 | 71/81 | 3/3 | 4 | HIT | Rahu-Venus 23 Jul 1963 (3.24) |
| Muhammad Ali | career | 1964-02-25 | Rahu-Venus 23 Jul 1963 | 3.24 | 51/81 | 3/4 | 6 | HIT | Rahu-Moon 17 Jun 1967 (3.68) |
| Muhammad Ali | marriage | 1964-08-14 | Rahu-Venus 23 Jul 1963 | 3.49 | 9/77 | 1/4 | 2 | HIT | Rahu-Venus 23 Jul 1963 (3.49) |
| Muhammad Ali | death | 2016-06-03 | Mercury-Rahu 2 Jul 2014 | 3.75 | 10/81 | 1/3 | 1 | HIT | Mercury-Rahu 2 Jul 2014 (3.75) |
| Marlon Brando | career | 1955-03-30 | Venus-Jupiter 26 Oct 1953 | 3.29 | 41/99 | 2/3 | 7 | HIT | Venus-Saturn 26 Jun 1956 (3.54) |
| Marlon Brando | marriage | 1957-10-11 | Venus-Saturn 26 Jun 1956 | 2.54 | 55/99 | 2/3 | 6 | HIT | Venus-Mercury 27 Aug 1959 (2.69) |
| Marlon Brando | death | 2004-07-01 | Rahu-Mars 9 Aug 2003 | 3.54 | 8/99 | 1/4 | 3 | HIT | Rahu-Mars 9 Aug 2003 (3.54) |
| Kurt Cobain | career | 1991-09-24 | Saturn-Venus 14 Dec 1989 | 3.68 | 13/72 | 1/4 | 5 | HIT | Saturn-Venus 14 Dec 1989 (3.68) |
| Kurt Cobain | marriage | 1992-02-24 | Saturn-Venus 14 Dec 1989 | 1.39 | 67/72 | 5/5 | 1 | miss | Saturn-Rahu 5 Oct 1996 (3.75) |
| Kurt Cobain | death | 1994-04-05 | Saturn-Moon 26 Jan 1994 | 3.62 | 45/72 | 2/3 | 10 | HIT | Saturn-Rahu 5 Oct 1996 (4.5) |
| Whitney Houston | marriage | 1992-07-18 | Venus-Saturn 1 Jun 1991 | 4.36 | 1/81 | 1/3 | 4 | HIT | Venus-Saturn 1 Jun 1991 (4.36) |
| Whitney Houston | death | 2012-02-11 | Moon-Ketu 31 Oct 2011 | 2.0 | 76/81 | 6/7 | 3 | miss | Mars-Saturn 21 Dec 2016 (4.36) |
| Robin Williams | marriage | 1978-06-04 | Saturn-Mercury 10 Apr 1976 | 1.5 | 52/69 | 3/4 | 7 | HIT | Saturn-Sun 30 Mar 1983 (4.0) |
| Robin Williams | marriage | 1989-04-30 | Saturn-Rahu 19 Nov 1986 | 1.75 | 49/69 | 1/3 | 2 | HIT | Saturn-Rahu 19 Nov 1986 (1.75) |
| Robin Williams | career | 1998-03-23 | Mercury-Venus 1 Sep 1995 | 3.65 | 18/72 | 1/5 | 4 | HIT | Mercury-Venus 1 Sep 1995 (3.65) |
| Robin Williams | death | 2014-08-11 | Ketu-Saturn 3 Mar 2014 | 2.5 | 19/69 | 2/4 | 18 | HIT | Ketu-Mercury 11 Apr 2015 (2.5) |
| Bruce Lee | marriage | 1964-08-17 | Saturn-Mercury 13 Feb 1962 | 3.38 | 22/80 | 1/4 | 3 | HIT | Saturn-Mercury 13 Feb 1962 (3.38) |
| Bruce Lee | death | 1973-07-20 | Saturn-Rahu 22 Sep 1972 | 2.75 | 15/79 | 1/3 | 6 | HIT | Saturn-Rahu 22 Sep 1972 (2.75) |

**Overall hit-rate: 24/29 (83%)**
- career: 6/8 HIT (0 DROP)
- death: 8/9 HIT (0 DROP)
- marriage: 10/12 HIT (0 DROP)

## HONEST READS (guard against the small-N auto-hit)
- STRICT in-horizon #1 (true window is the top window shown): 11/29 (38%)  [chance 26%]
- TRIVIAL hits (in-horizon N<=3, so top-3 is automatic): 11/29 -- these inflate the headline.
- DISCRIMINATING subset (in-horizon N>3, top-3 is a real filter): 13/18 HIT (72%)  [chance 66%]
- MEDIAN normalized in-horizon rank (0=best window, 1=worst): 0.60
