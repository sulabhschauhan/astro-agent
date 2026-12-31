# S171 follow-up: planetary_nature reachability -- STOPPED at step 1 (2026-11-30T06:24Z)

## Outcome
STOP. Nothing restored, applied, tested, captured, staged, committed or pushed.

## Step 1: FAIL
Expected `domains: *, planetary_nature` on all 5 [[seg:]] lines. On disk:

    9:[[seg: lk_dignity_exalted | domains: *]]
    16:[[seg: lk_dignity_debilitated | domains: *]]
    23:[[seg: lk_dignity_neutral | domains: *]]
    31:[[seg: lk_state_blind | domains: *]]
    39:[[seg: lk_state_pious | domains: *]]

- `planetary_nature` appears 0 times in the corpus file and 0 times in the ingest script.
- Corpus file: 2893 bytes, last modified 2026-11-30 10:03:33 +0400 (06:03:33Z), which is
  after the earlier S171 run. Its text is IDENTICAL to the text that run applied.
  So a save happened, but it carried no change (cause not established).
- `planetary_nature` IS in domain_vocabulary, so the intended tag should not trip the
  "not in vocabulary" abort.

## Steps 2-6: NOT RUN
Re-ingesting the file as it stands would reproduce the earlier JSONs, and Q1 could not
reach the unit.

## State
Branch wip/interpretive-pilot, HEAD 79924de.
- data/chapter_index_bphs.json, data/domain_tags_bphs.json: modified (earlier S171
  apply, without planetary_nature), uncommitted.
- Corpus + ingest script: untracked.
- CLAUDE.md, SESSION_LOG.md: unrelated edits, untouched, unstaged.
- Earlier S171 report: diagnostics/runs/20261130T051501Z_s171_lk_dignity_corpus.md

## Fix, then rerun from step 1
    sed -i '/^\[\[seg:/ s/domains: \*\]\]/domains: *, planetary_nature]]/' data/lal_kitab_dignity_states_corpus.txt
    grep -n '\[\[seg:' data/lal_kitab_dignity_states_corpus.txt
