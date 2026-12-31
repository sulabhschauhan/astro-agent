# Interpreter multi-lens rule -- commit run

## Committed 455dd8d, pushed to origin/wip/interpretive-pilot (was ae97c91). No amend, no force.

- Files committed: agent/astro/interpreter.py only (26 insertions, 11 deletions).
- pytest tests/astro/ -q: 791 passed in 16.66s
- A/B captures (one chart, one sample per question): before 20261129T160558Z, after 20261129T161009Z.

## Open findings from the A/B (the commit message's 'no fabrication' does not reflect #1)
1. Q1 attached a meaning to LK 'debilitated-by-house: Venus' (workplace relationships, comfort, collaborative income). The fact block lists the label only; the only LK unit found tagged in the corpus is lal_kitab_debts.
2. KP surfaced in Q1 and Q2 with birth time 'Approximate'. include_kp (pipeline.py:1301-1303) filters corpus payload; KP significators and the timing ranking remain in the fact block, so the prompt's no-KP fallback does not apply.
3. Planner houses differed between before and after for Q2 and Q3, so inputs were not identical.
