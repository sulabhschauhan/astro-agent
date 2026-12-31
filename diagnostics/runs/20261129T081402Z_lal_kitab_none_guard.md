# Lal Kitab -- 'detected: NONE' fabrication guard -- 20261129T081402Z

## Verdict: GREEN. Commit 5557f38 pushed to origin/wip/interpretive-pilot (was 7343d2f). No amend, no force.

| Step | Result |
|---|---|
| 1 capability_gate + lal_kitab | 56 passed in 0.82s |
| 2 tests/astro (no snapshot break) | 784 passed in 27.95s |
| 3 tree check, commit, push | only the 3 files modified; HEAD == origin |

Tests check the rendered text only. Whether the model obeys the NONE line needs the live run.

## Found by reading (not fixed)
1. pipeline.py renders 'Detected on this chart: NONE' whenever the lal_kitab dict is non-empty, ignoring its 'errors' list. detect_debts records a missing placement in errors and carries on, so a partial check would also read as NONE.
2. debts.py comment says three enemy-sets are flagged _ocr_check for human verification; only the Sun (Personal Debt) rule carries the flag. The render does not surface it.
3. The ingest script docstring still says the corpus is verbatim Raman Varshaphal with no verification gate (printouts are fixed).

## git status before staging (diagnostics/runs omitted)
```
 M agent/astro/pipeline.py
 M scripts/ingest_lal_kitab_debts_corpus.py
 M tests/astro/test_capability_gate.py
?? data/chapter_index_bphs.json.bak_S169
?? data/chapter_index_bphs.json.bak_S170
?? data/domain_tags_bphs.json.bak_S169
?? data/domain_tags_bphs.json.bak_S170
```
## git diff --stat
```
 agent/astro/pipeline.py                  | 36 ++++++++++++++++++++------------
 scripts/ingest_lal_kitab_debts_corpus.py |  6 +++---
 tests/astro/test_capability_gate.py      | 13 ++++++++++++
 3 files changed, 39 insertions(+), 16 deletions(-)
```
