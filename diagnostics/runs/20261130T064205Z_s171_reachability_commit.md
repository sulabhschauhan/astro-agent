# S171: Lal Kitab dignity/states corpus, planetary_nature reach -- COMMITTED d2a367f (not pushed)

## 1. Tag edit: PASS
All 5 [[seg:]] lines read `domains: *, planetary_nature]]`; diff against the pre-edit
copy shows only those 5 lines changed.

## 2. Restore: PASS
Both JSONs checked out to HEAD (segment_count 5246, unit absent).

## 3. Ingest: PASS
Dry run: 5 segments, 374 approx-tokens, 2983 chars, union 14 domains incl.
planetary_nature, 5 segs per domain, segment_count -> 5251, no abort.
--apply: both *.bak_S171 written. numstat: chapter_index 15/0, domain_tags 200/1.

## 4. Reachability: PASS
Capture: diagnostics/qa_capture/20261130T063619Z.md
Baseline: diagnostics/qa_capture/20261130T050435Z.md
Question: "How strong are my planets overall — are any weak or working against me?"
Default chart, expert mode, birth time Approximate.

| | baseline | now |
|---|---|---|
| prompt_tokens | 32372 | 33187 (+815) |
| approx_tokens | 8820 | 9305 (+485 = the unit's word count) |
| whole_units | 1 | 2 |

- Fact block identical; plan identical apart from the planner's reasoning text.
- The capture records unit_ids as null, so presence was confirmed by replaying
  Stages 2-3 offline on the captured plan + chart facts (include_kp=False):
  whole units = ['bphs1_ch2', 'lal_kitab_dignity_states'].
- The ANSWER carried NO Lal Kitab note (0 mentions), although the fact block has
  Lal Kitab lines. Both earlier runs of this question did surface one. One sample;
  cause not established. Surfacing was not part of this gate.
- This answer was NOT fabrication-checked.

## 5. pytest: PASS
5494 passed, 9 skipped, 2 xfailed, 1 warning in 270.46s.
Side effect: diagnostics/gate_rule_citations_report.md run date rewritten; reverted.

## 6. Commit: d2a367f on wip/interpretive-pilot, 1 ahead of origin, NOT pushed
4 files, 429 insertions, 1 deletion: corpus, ingest script, chapter_index_bphs.json,
domain_tags_bphs.json. CLAUDE.md and SESSION_LOG.md left modified and unstaged.
