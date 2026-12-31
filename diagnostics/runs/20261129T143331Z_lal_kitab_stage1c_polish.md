# Lal Kitab Stage 1c polish -- complete-check render guard -- commit run

## Verdict: GREEN. Committed 6c6f391, pushed to origin/wip/interpretive-pilot (was 36453b9). No amend, no force.

- pytest tests/astro/test_capability_gate.py tests/calculations/lal_kitab -q: 74 passed in 0.28s
- pytest tests/astro/ -q: 788 passed in 20.07s
- Full repo suite and live model run: not run.
- Files committed: agent/astro/pipeline.py, tests/astro/test_capability_gate.py (64 insertions, 34 deletions).

## Notes (from reading the code; not reproduced)
1. The INCOMPLETE line renders only when errors exist AND no debt fired. With debts AND errors, the debts are listed, Stage-1 lines are suppressed, and no INCOMPLETE line appears. The commit message states this more broadly.
2. Still open from the prior run: father_debt verdict 'none' renders no line.
