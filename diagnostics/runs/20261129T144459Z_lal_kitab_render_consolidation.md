# Lal Kitab render consolidation -- commit run

## Verdict: GREEN. Committed e433ffe, pushed to origin/wip/interpretive-pilot (was 6c6f391). No amend, no force.

- pytest tests/astro/test_capability_gate.py -q: 57 passed in 0.26s
- pytest tests/astro/ -q: 791 passed in 20.28s
- Full repo suite and live model run: not run.
- Files committed: agent/astro/pipeline.py, tests/astro/test_capability_gate.py (122 insertions, 52 deletions).

## Open finding (reproduced by direct render; not fixed)
fact_store.SCHEMA_VERSION is still 7 (bumped at Stage 0, 7343d2f). Stage 1 added dignities/states/father_debt to lal_kitab without a bump.
A Stage-0-shaped blob (debts, father_debt_indicator, errors) now renders 'exalted-by-house: none; debilitated-by-house: none' and 'Pious chart (def 29): no.' -- negatives that were never computed.
Local data/fact_cache: 2 files, both schema 6 (ignored and rebuilt), 0 affected. Proposed fix: SCHEMA_VERSION 7 -> 8.
