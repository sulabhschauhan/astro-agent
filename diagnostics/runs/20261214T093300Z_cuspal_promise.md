# Cuspal sub-lord PROMISE/DENIAL -- measurement (MEASURE ONLY, $0)
# source: adb_charts (AA-rated public figures)
# PROMISED iff cuspal-sub-lord(primary house) signifies >=1 'house under
#   consideration' (KP Readers l.4133). DENIED otherwise.
# Q1 fidelity: a DENIAL on a REAL event is a FALSE NEGATIVE.
# Q2 value: base promise-rate across ALL (chart x matter); ~100% => non-discriminating.
# COORD CAVEAT: birthplaces are seeded CITY-CENTRE (diagnostics/runs/_geocode_cache.json),
#   ~what Nominatim returns for a city-string query. A cusp sub-lord within ~arcmin of a
#   segment boundary could differ from the live chart; immaterial to an AGGREGATE rate,
#   and 4 independent marriage denials across 4 charts are not plausibly all boundary flips.

## Q1 -- REAL EVENTS (did the gate PROMISE what actually happened?)
| person | kind | event date | cuspal sub-lord (primary) | signifies | support-hits | VERDICT |
|---|---|---|---|---|---|---|
| Marilyn Monroe | marriage | 1954-01-14 | 7->Ketu | 4,6,7,9,11 | 7,11 | PROMISED |
| Marilyn Monroe | marriage | 1956-06-29 | 7->Ketu | 4,6,7,9,11 | 7,11 | PROMISED |
| Marilyn Monroe | death | 1962-08-04 | 8->Mercury | 1,3,7,10,12 | 7 | PROMISED |
| Elvis Presley | career | 1956-04-21 | 10->Saturn | 1,3,5,6,10 | 6,10 | PROMISED |
| Elvis Presley | marriage | 1967-05-01 | 7->Mercury | 2,8,10 | 2 | PROMISED |
| Elvis Presley | death | 1977-08-16 | 8->Saturn | 1,3,5,6,10 | none | DENIED (false neg!) |
| Steve Jobs | career | 1976-04-01 | 10->Saturn | 3,5,6,7,8,10 | 6,10 | PROMISED |
| Steve Jobs | marriage | 1991-03-18 | 7->Sun | 1,4,6,12 | none | DENIED (false neg!) |
| Steve Jobs | death | 2011-10-05 | 8->Rahu | 3,4,8,10 | 8 | PROMISED |
| Barack Obama | marriage | 1992-10-03 | 7->Rahu | 1,3,6,7,10 | 7 | PROMISED |
| Barack Obama | career | 2008-11-04 | 10->Mercury | 1,5,6,8,12 | 6 | PROMISED |
| Muhammad Ali | career | 1960-09-05 | 10->Rahu | 2,4,6,7,11 | 2,6,11 | PROMISED |
| Muhammad Ali | career | 1964-02-25 | 10->Rahu | 2,4,6,7,11 | 2,6,11 | PROMISED |
| Muhammad Ali | marriage | 1964-08-14 | 7->Jupiter | 1,6,9,10 | none | DENIED (false neg!) |
| Muhammad Ali | death | 2016-06-03 | 8->Moon | 1,6 | none | DENIED (false neg!) |
| Marlon Brando | career | 1955-03-30 | 10->Moon | 4,5,8,9,11 | 11 | PROMISED |
| Marlon Brando | marriage | 1957-10-11 | 7->Moon | 4,5,8,9,11 | 11 | PROMISED |
| Marlon Brando | death | 2004-07-01 | 8->Mercury | 3,5,8,11 | 8 | PROMISED |
| Kurt Cobain | career | 1991-09-24 | 10->Saturn | 5,6,7 | 6 | PROMISED |
| Kurt Cobain | marriage | 1992-02-24 | 7->Moon | 8,10,11 | 11 | PROMISED |
| Kurt Cobain | death | 1994-04-05 | 8->Rahu | 2,3,4,7,8,9,10 | 2,7,8 | PROMISED |
| Whitney Houston | marriage | 1992-07-18 | 7->Venus | 3,4,5,6,7,8 | 7 | PROMISED |
| Whitney Houston | death | 2012-02-11 | 8->Mercury | 3,4,5,6,7,8 | 7,8 | PROMISED |
| Robin Williams | marriage | 1978-06-04 | 7->Jupiter | 3,6,9,10,12 | none | DENIED (false neg!) |
| Robin Williams | marriage | 1989-04-30 | 7->Jupiter | 3,6,9,10,12 | none | DENIED (false neg!) |
| Robin Williams | career | 1998-03-23 | 10->Rahu | 4,5,11 | 11 | PROMISED |
| Robin Williams | death | 2014-08-11 | 8->Mercury | 9,10,12 | none | DENIED (false neg!) |
| Bruce Lee | marriage | 1964-08-17 | 7->Rahu | 8,9,10,11 | 11 | PROMISED |
| Bruce Lee | death | 1973-07-20 | 8->Venus | 7,10,11,12 | 7 | PROMISED |

**Real-event PROMISE rate: 22/29 (76%)**  -- denials here are FALSE NEGATIVES (gate would wrongly suppress).
- career: 8/8 promised
- death: 6/9 promised
- marriage: 8/12 promised

## Q2 -- BASE PROMISE-RATE (all charts x all 3 matters -- is it discriminating?)
| person | marriage | career | death |
|---|---|---|---|
| Marilyn Monroe | P | P | P |
| Elvis Presley | P | P | D |
| Steve Jobs | D | P | P |
| Barack Obama | P | P | P |
| Muhammad Ali | D | P | D |
| Marlon Brando | P | P | P |
| Kurt Cobain | P | P | P |
| Whitney Houston | P | P | P |
| Robin Williams | D | P | D |
| Bruce Lee | P | P | P |

- marriage: 7/10 promised (70%)
- career: 10/10 promised (100%)
- death: 7/10 promised (70%)

**Overall base promise-rate: 24/30 (80%)** -- near 100% => the verdict is near-saturated (adds little); a meaningful DENIED minority => it carries info.

## CONCLUSION (computed from the rates above)
- FIDELITY: 7/29 real events are DENIED by the strict rule (24% false-negative) -- a HARD gate on this rule would wrongly suppress true matters (false silence, P-030).
- NON-DISCRIMINATION: career 10/10 promised (100%) -- saturated, the verdict carries no information for career.
- The SAME fixed rule is thus too strict for marriage/death (false negatives) AND vacuous for career (always promised): a single deterministic promise threshold cannot be right across domains (cf. the S187 ablation -- a uniform term does opposite things per domain). The pruning KP practitioners use to resolve this (ruling planets, chief-governor, the multi-hop 'connected with' chain, l.1914-1919) is INTERPRETIVE, which the S161 lock assigns to the corpus/interpreter, NOT deterministic code.
- RULING (Sulabh, S188): do NOT build this, in ANY form. A hard gate causes false silence (24%); a softened NON-GATING 'promise fact' is no better -- it would feed the interpreter (and thus the user) a verdict MEASURED to be wrong 24% of the time, CONTRADICTING the ranking's confident window for the very charts where the matter demonstrably happened. A signal proven 24% wrong is not shipped in softer clothes. Nothing is lost: the raw KP primitives (cusp_sub_lords, planet_significations) are ALREADY in the fact block and the promise DOCTRINE is ALREADY in the corpus, applied by the interpreter (S161) -- so expert-mode answers can reason about promise from genuine material without a deterministic verdict we cannot stand behind.
