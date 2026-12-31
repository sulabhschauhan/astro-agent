# S171 Phase 1 nits: trace_rollup commit + push (20261130T083411Z)

## pytest (full suite)
5503 passed, 9 skipped, 2 xfailed, 1 warning in 196.55s. tests/astro/test_trace_rollup.py: 4/4 passed.
diagnostics/gate_rule_citations_report.md: run date rewritten by tests; reverted.

## Check
6 match + 2 untagged + 2 yoga -> untagged 20.0% of kept (yoga now in denominator).

## Remaining (not changed)
- render() does not print the kept_yoga_tag count, so the shown categories do not add up to kept.
- Rollup not yet run on a real trace record.

## git log --oneline -2
```
82b3344 S171 Phase 1 nits: kept_yoga_tag in denominator + correct writer name in comment
5115cf1 S171 Phase 1 fix: read domain_filter['counts'] (was top-level → 0 on real data); correct over-claim comment; UTC --days
```
## git status --short
```
 M CLAUDE.md
 M SESSION_LOG.md
?? diagnostics/runs/20261112T145712Z.md
?? diagnostics/runs/20261112T145712Z_prev_latest.md
?? diagnostics/runs/20261112T173002Z_offline_baseline.md
?? diagnostics/runs/20261113T031044Z_paid_run.md
?? diagnostics/runs/20261113T174901Z_paid_run.md
?? diagnostics/runs/20261113T181341Z_q4_timing_probe.md
?? diagnostics/runs/20261114T113850Z_param_compat_probe.md
?? diagnostics/runs/20261114T180718Z_timing_backtest_baseline.md
?? diagnostics/runs/20261115T074057Z_timing_backtest_flat_vs_tiered.md
?? diagnostics/runs/20261115T183723Z_prev_latest.md
?? diagnostics/runs/20261121T174407Z_prev_latest.md
?? diagnostics/runs/20261128T174447Z_lal_kitab_stage0.md
?? diagnostics/runs/20261128T191431Z_lal_kitab_schema7.md
?? diagnostics/runs/20261129T080245Z_lal_kitab_stage0_commit.md
?? diagnostics/runs/20261129T081402Z_lal_kitab_none_guard.md
?? diagnostics/runs/20261129T093710Z_lal_kitab_polish.md
?? diagnostics/runs/20261129T121724Z_lal_kitab_stage1a.md
?? diagnostics/runs/20261129T122509Z_lal_kitab_stage1a_commit.md
?? diagnostics/runs/20261129T133858Z_lal_kitab_stage1b.md
?? diagnostics/runs/20261129T140508Z_lal_kitab_stage1c_commit.md
?? diagnostics/runs/20261129T143331Z_lal_kitab_stage1c_polish.md
?? diagnostics/runs/20261129T144459Z_lal_kitab_render_consolidation.md
?? diagnostics/runs/20261129T145458Z_fact_store_schema8.md
?? diagnostics/runs/20261129T164536Z_interpreter_lens_rule.md
?? diagnostics/runs/20261129T165639Z_s170_session_close.md
?? diagnostics/runs/20261130T051501Z_s171_lk_dignity_corpus.md
?? diagnostics/runs/20261130T062434Z_s171_reachability_stop.md
?? diagnostics/runs/20261130T064205Z_s171_reachability_commit.md
?? diagnostics/runs/20261130T070140Z_s171_push.md
?? diagnostics/runs/20261130T071410Z_s171_trace_sink_commit.md
?? diagnostics/runs/20261130T072021Z_s171_trace_docstring.md
?? diagnostics/runs/20261130T073040Z_s171_trace_rollup_commit.md
?? diagnostics/runs/20261130T075302Z_s171_trace_rollup_fix.md
```
## sync with origin (ahead  behind)
```
0	0
```
