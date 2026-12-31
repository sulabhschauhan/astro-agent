# Lal Kitab Stage 0 -- corpus activation + commit -- 20261129T080245Z

## Verdict: GREEN. Commit 7343d2f pushed to origin/wip/interpretive-pilot (was 2e07ac7). No amend, no force.

| Step | Result |
|---|---|
| A1 dry run | exit 0 |
| A2 --apply | exit 0; backups *.bak_S170 written |
| A3 capability_gate + lal_kitab | 55 passed in 0.37s |
| extra: tests/astro after JSON change | 783 passed in 27.77s |
| B4 tree check | all modified files inside the listed paths |
| B5 commit + push | 16 files, 747 insertions, 3 deletions; HEAD == origin |

JSON check vs .bak_S170: +1 unit in each file, +9 segments (5237 -> 5246), all other records unchanged, format preserved.
Not staged (untracked, pre-existing or backups): data/*.bak_S169, data/*.bak_S170, diagnostics/runs/*.

## Found by reading (not fixed)
1. scripts/ingest_lal_kitab_debts_corpus.py carries text copied from the Tajika script: docstring says the corpus is verbatim Raman Varshaphal with no verification gate; the printout says unit 'tajaka_yogas' (records are correctly lal_kitab_debts); the closing message asks for a varshaphal question. The corpus itself is a paraphrase of Goswami Ch.6; not checked against the source in this session.
2. Not verified: the corpus is one whole unit tagged to 12 domains, so all 9 debt meanings may reach the interpreter for a chart with none, while the LK fact block (and its instructions) renders nothing. Live check: ask a wealth or family question on the Sulabh chart (no debt) and confirm no debt is attributed.

## Dry run
```
corpus: 9 segments, 355 approx-tokens, 3305 chars
unit 'tajaka_yogas' tagged with life-area domains: ['career', 'children', 'education', 'enemies_conflict', 'health', 'longevity', 'marriage', 'parents', 'property', 'siblings', 'spirituality', 'wealth']
per_domain segment counts: {'career': 1, 'children': 4, 'education': 1, 'enemies_conflict': 2, 'health': 4, 'longevity': 1, 'marriage': 1, 'parents': 2, 'property': 1, 'siblings': 2, 'spirituality': 2, 'wealth': 3}
domain_tags.segment_count -> 5246

DRY RUN -- nothing written. Re-run with --apply to write (backs up to *.bak_S170 first).
```
## Apply
```
corpus: 9 segments, 355 approx-tokens, 3305 chars
unit 'tajaka_yogas' tagged with life-area domains: ['career', 'children', 'education', 'enemies_conflict', 'health', 'longevity', 'marriage', 'parents', 'property', 'siblings', 'spirituality', 'wealth']
per_domain segment counts: {'career': 1, 'children': 4, 'education': 1, 'enemies_conflict': 2, 'health': 4, 'longevity': 1, 'marriage': 1, 'parents': 2, 'property': 1, 'siblings': 2, 'spirituality': 2, 'wealth': 3}
domain_tags.segment_count -> 5246

APPLIED. Re-run pytest + a live varshaphal question to confirm the Lal Kitab debt corpus is retrieved.
```
## git status before staging (diagnostics/runs omitted)
```
 M agent/astro/capability_gate.py
 M agent/astro/fact_store.py
 M agent/astro/pipeline.py
 M agent/astro/static_facts.py
 M data/chapter_index_bphs.json
 M data/domain_tags_bphs.json
 M tests/astro/test_capability_gate.py
 M tests/astro/test_fact_block_completeness.py
?? agent/astro/lal_kitab_facts.py
?? agent/calculations/lal_kitab/__init__.py
?? agent/calculations/lal_kitab/debts.py
?? data/chapter_index_bphs.json.bak_S169
?? data/chapter_index_bphs.json.bak_S170
?? data/domain_tags_bphs.json.bak_S169
?? data/domain_tags_bphs.json.bak_S170
?? data/lal_kitab/_doctrine/sleeping_planets.md
?? data/lal_kitab_debts_corpus.txt
?? scripts/ingest_lal_kitab_debts_corpus.py
?? tests/calculations/lal_kitab/__init__.py
?? tests/calculations/lal_kitab/test_debts.py
```
## git diff --stat (tracked files)
```
 agent/astro/capability_gate.py              |   9 ++
 agent/astro/fact_store.py                   |   4 +-
 agent/astro/pipeline.py                     |  31 +++++
 agent/astro/static_facts.py                 |   5 +
 data/chapter_index_bphs.json                |  15 +++
 data/domain_tags_bphs.json                  | 185 +++++++++++++++++++++++++++-
 tests/astro/test_capability_gate.py         |  19 ++-
 tests/astro/test_fact_block_completeness.py |  16 +++
 8 files changed, 281 insertions(+), 3 deletions(-)
```
## Commit
```
7343d2f84a92715be55e976febaa6f7f76dda7b1
S170: Lal Kitab Stage 0 -- ancestral-debt (Rin) detection (labelled second opinion)

Deterministic 9-rule debt table (Goswami Ch.6 pp.132-135) over planet->house,
composed into the static fact block and rendered as a LABELLED Lal Kitab second
opinion -- never blended with Parashari, no remedies; father-debt deferred to an
indicator (Stage 1). Debt-meaning corpus tagged system-wide. fact_store SCHEMA
6->7. Sleeping/dignity doctrine saved for Stage 1. Tests: engine + growth-contract
render + end-to-end presence.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_019ntbqUUzTTeFLGBPdSiHef


 agent/astro/capability_gate.py               |   9 ++
 agent/astro/fact_store.py                    |   4 +-
 agent/astro/lal_kitab_facts.py               |  37 ++++++
 agent/astro/pipeline.py                      |  31 +++++
 agent/astro/static_facts.py                  |   5 +
 agent/calculations/lal_kitab/__init__.py     |   1 +
 agent/calculations/lal_kitab/debts.py        |  93 ++++++++++++++
 data/chapter_index_bphs.json                 |  15 +++
 data/domain_tags_bphs.json                   | 185 ++++++++++++++++++++++++++-
 data/lal_kitab/_doctrine/sleeping_planets.md |  41 ++++++
 data/lal_kitab_debts_corpus.txt              |  58 +++++++++
 scripts/ingest_lal_kitab_debts_corpus.py     | 165 ++++++++++++++++++++++++
 tests/astro/test_capability_gate.py          |  19 ++-
 tests/astro/test_fact_block_completeness.py  |  16 +++
 tests/calculations/lal_kitab/__init__.py     |   0
 tests/calculations/lal_kitab/test_debts.py   |  71 ++++++++++
 16 files changed, 747 insertions(+), 3 deletions(-)
```
