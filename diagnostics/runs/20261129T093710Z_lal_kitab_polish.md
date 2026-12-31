# Lal Kitab polish -- incomplete-check guard + doc corrections -- 20261129T093710Z

## Verdict: GREEN. Commit 8c32337 pushed to origin/wip/interpretive-pilot (was 5557f38). No amend, no force.

| Step | Result |
|---|---|
| 1 capability_gate + lal_kitab | 57 passed in 0.79s |
| 2 tests/astro | 785 passed in 48.36s |
| 3 tree check, commit, push | only the 4 files modified; HEAD == origin |

## Left over (not fixed)
1. scripts/ingest_lal_kitab_debts_corpus.py docstring lines 19-26 still name tajaka_yogas, .bak_S169 (code writes .bak_S170) and give usage commands that run the Tajika ingest script, including --apply.
2. The INCOMPLETE line renders only when no debt fired. With debts found AND errors present, the debts are listed with no note that the check was partial.

## git status before staging (diagnostics/runs omitted)
```
 M agent/astro/pipeline.py
 M agent/calculations/lal_kitab/debts.py
 M scripts/ingest_lal_kitab_debts_corpus.py
 M tests/astro/test_capability_gate.py
?? data/chapter_index_bphs.json.bak_S169
?? data/chapter_index_bphs.json.bak_S170
?? data/domain_tags_bphs.json.bak_S169
?? data/domain_tags_bphs.json.bak_S170
```
## git diff --stat
```
 agent/astro/pipeline.py                  |  6 ++++++
 agent/calculations/lal_kitab/debts.py    |  5 +++--
 scripts/ingest_lal_kitab_debts_corpus.py |  6 +++---
 tests/astro/test_capability_gate.py      | 12 ++++++++++++
 4 files changed, 24 insertions(+), 5 deletions(-)
```
