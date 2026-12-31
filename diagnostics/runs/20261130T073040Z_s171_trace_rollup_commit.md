# S171 Phase 1: trace_rollup commit + push (20261130T073040Z)

## pytest (full suite)
5503 passed, 9 skipped, 2 xfailed, 1 warning in 215.09s. tests/astro/test_trace_rollup.py: 4/4 passed.
diagnostics/gate_rule_citations_report.md: run date rewritten by tests; reverted.

## DEFECT in the committed script (green tests do not catch it)
Segment sourcing reads ZERO on real pipeline output.
- planner.py:804 writes domain_filter = {planned_domains, counts: {kept_domain_match, ...}, ...}
- trace_log.py:129 passes that object through unchanged.
- trace_rollup.py aggregate() reads kept_* from the TOP level of domain_filter.
- The test fixtures use the flat shape, so they pass.
Repro with the counts of capture 20261130T063619Z (30 match / 1 failsafe / 27 dropped):
all four counts 0, failsafe_untagged_pct_of_kept 0.0 -- reads as "well tagged".
Fix: in aggregate(), df = (r.get("domain_filter") or {}).get("counts") or {}
and change the fixtures to the nested shape. NOT applied (not requested).

## Other limits
- Even fixed, this metric would not have flagged the planetary_nature miss: that unit
  was never selected, so it entered no segment counter. The code comment says otherwise.
- --days compares local date.today() with UTC-dated filenames; at UTC+4, --days 1
  skips the current file between 00:00 and 04:00 local.
- Expert-mode capture 20261130T063619Z: usage has no cost field and verifiability is
  null, so cost and caught-miss would be empty for such runs.
- No diagnostics/trace directory exists yet: no real trace record has been rolled up.

## git log --oneline -2
```
f1378f0 S171 Phase 1: trace_rollup.py — routing/under-tagging/cost/caught-miss rollup over the trace sink
677916c S171: trace_log privacy docstring — pseudonymous chart_id + question is free text, not 'PII-free'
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
```
## sync with origin (ahead  behind)
```
0	0
```
