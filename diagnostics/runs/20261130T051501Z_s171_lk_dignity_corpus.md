# S171 Lal Kitab dignity/states meaning corpus -- run 20261130T050359Z

Branch wip/interpretive-pilot, head 79924de.

## 1. Pre-check: PASS
- both new files present; 5 [[seg:]] markers (exalted, debilitated, neutral, blind, pious); no prior bak_S171.
- CLAUDE.md and SESSION_LOG.md carry uncommitted edits not made in this run; left untouched.

## 2. Harness + BEFORE capture
- S170 A/B did NOT use scripts/replay_capture.py or expert_pilot.py; it used a headless Streamlit AppTest driver (scratchpad) writing diagnostics/qa_capture. Reused here: default chart, expert mode, birth time approximate.
- Set "new" (Q1-Q3 from this task): diagnostics/qa_capture/20261130T050435Z.md
- Set "s170" (S170 fixed set, fresh session): diagnostics/qa_capture/20261130T050538Z.md

## 3. Dry run (exit 0)
```
corpus: 5 segments, 374 approx-tokens, 2893 chars
unit 'lal_kitab_dignity_states' tagged with life-area domains: ['career', 'children', 'education', 'enemies_conflict', 'health', 'longevity', 'marriage', 'parents', 'property', 'siblings', 'spirituality', 'travel', 'wealth']
per_domain segment counts: {'career': 5, 'children': 5, 'education': 5, 'enemies_conflict': 5, 'health': 5, 'longevity': 5, 'marriage': 5, 'parents': 5, 'property': 5, 'siblings': 5, 'spirituality': 5, 'travel': 5, 'wealth': 5}
domain_tags.segment_count -> 5251

DRY RUN -- nothing written. Re-run with --apply to write (backs up to *.bak_S171 first).
```

## 4. Apply: PASS
- Wrote data/chapter_index_bphs.json.bak_S171 and data/domain_tags_bphs.json.bak_S171 (gitignored).
- units 112 -> 113, segments 5246 -> 5251; all pre-existing records unchanged.

## 5. pytest (full suite): PASS
- 5494 passed, 9 skipped, 2 xfailed, 1 warning in 327.47s. No failures; backups NOT restored.
- Side effect: the suite rewrote the run date in diagnostics/gate_rule_citations_report.md; reverted that file.

## 6. AFTER capture
- new: diagnostics/qa_capture/20261130T051228Z.md
- s170: diagnostics/qa_capture/20261130T051333Z.md

## 7. BEFORE / AFTER (one sample per question)
LK = a Lal Kitab dignity note in the answer. Pious/blind states surfaced in no answer (both negative on this chart).
"Corpus in" = new unit in the AFTER input, inferred from +1 whole unit and +480 approx tokens.

| Question | LK before | LK after | Labelled, not blended (after) | Corpus in | Planner inputs same |
|---|---|---|---|---|---|
| new Q1 planet strength | yes | yes | yes | NO | yes |
| new Q2 protection | yes | NO | n/a | yes | no (houses differ; llm_retry) |
| new Q3 career | no | yes | yes | yes | yes |
| s170 Q1 career strengths | yes | NO | n/a | yes | yes |
| s170 Q2 job change | no | no | n/a | yes | no (houses differ) |
| s170 Q3 father | no | no | n/a | yes | no (houses differ) |

Surfaced: before 3/6, after 2/6. Every LK note that did surface (before and after) was labelled and kept separate.

### Corpus did not reach new Q1
Planner routed it to domain planetary_nature. The ingest tags only the 13 life-area domains, so the unit was not selected
(identical 8820 approx / 32372 prompt tokens before and after). Its AFTER note therefore cannot come from the new corpus.
This also makes new Q1 a same-input repeat.

### No demonstrated effect on surfacing
With identical planner inputs and the corpus added, surfacing went no->yes (new Q3) and yes->no (s170 Q1).

### Fabrication check (Lal Kitab claims; other claims only spot-checked)
- new Q1 AFTER: none found. Dignity names and the house-vs-sign basis match the fact block.
- new Q3 AFTER: dignity names match. Not in the fact block: "It therefore offers a more cautious view of how smoothly
  work and responsibility may unfold". Judged a paraphrase of the new corpus ("poor or obstructed results in its
  significations"); linking it to work and responsibility is the model's own step. JUDGMENT CALL.
- BEFORE (no corpus) had ungrounded meanings: new Q2 "how easily discipline and practical support may feel available";
  s170 Q1 "how readily work brings rewards".
- No invented debt, state, or dignity in any answer. No remedy.
- new Q2 AFTER partnership claim is backed by the fact block (House 7: 18 SAV bindus; KP 7th cusp sub-lord listed),
  but it names KP with birth time Approximate (open S170 finding).

## Gate reading
pytest green; LK surfaced labelled in 2 AFTER answers; no invented finding. Corpus files left applied, pending review of the
judgment call above. NOT committed, NOT pushed.

## Commands after review
```
git add data/lal_kitab_dignity_states_corpus.txt \
        scripts/ingest_lal_kitab_dignity_states_corpus.py \
        data/chapter_index_bphs.json data/domain_tags_bphs.json
git commit -m "S171: Lal Kitab dignity/states meaning corpus (5 segs, Goswami pp.80-81/83/88) + ingest"
```
## Restore instead
```
cp data/chapter_index_bphs.json.bak_S171 data/chapter_index_bphs.json
cp data/domain_tags_bphs.json.bak_S171 data/domain_tags_bphs.json
```
