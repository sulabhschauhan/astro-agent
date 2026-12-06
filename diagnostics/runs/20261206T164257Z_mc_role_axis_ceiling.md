# MC role-axis ceiling measurement (S182 Phase 2a)

Generated: 2026-12-06T16:42:43.938996+00:00

Deterministic, no LLM/network. Chart: `data/career_payload_bphs.json` header. Measures each query's payload approx-tokens with the MC book OFF vs ON, against `HARD_CONTEXT_CEILING = 500,000` approx (~850,000 real; `APPROX_TO_REAL_RATIO`=1.7). Real input cap = 950,000.

DECISION THIS SERVES: confirm the ratification caveat (NO per-domain token budget) is safe at current scale -- i.e. no MC-on query overflows the single existing ceiling.

| scenario | roles | MC | approx | ~real | % ceiling | refused |
|---|---|---|---:|---:|---:|---|
| marriage reading (Ask default) | reading | off | 256,317 | 435,738 | 51.3% | False |
| marriage reading (Ask default) | reading | ON | 256,317 | 435,738 | 51.3% | False |
| marriage + compatibility (Guna Milan) | reading+compatibility | off | 256,317 | 435,738 | 51.3% | False |
| marriage + compatibility (Guna Milan) | reading+compatibility | ON | 272,975 | 464,057 | 54.6% | False |
| career+marriage+wealth reading | reading | off | 346,958 | 589,828 | 69.4% | False |
| career+marriage+wealth reading | reading | ON | 346,958 | 589,828 | 69.4% | False |
| travel + muhurta | reading+muhurta | off | 80,653 | 137,110 | 16.1% | False |
| travel + muhurta | reading+muhurta | ON | 92,011 | 156,418 | 18.4% | False |
| property + muhurta | reading+muhurta | off | 86,708 | 147,403 | 17.3% | False |
| property + muhurta | reading+muhurta | ON | 96,025 | 163,242 | 19.2% | False |

## Findings

- **Reading queries are byte-identical MC-off vs MC-on** (same approx-token total): a `reading`-role query never admits MC content. This is the load-bearing safety guarantee.

- MC adds tokens ONLY when the query's roles ask for it: **+16,658** for compatibility (marriage 51.3%->54.6% of ceiling), **+9–11k** for muhurta.

- Every scenario stays well under the 500,000 ceiling (max observed 69.4%, a pre-existing BPHS-only multi-domain *reading* load independent of MC). **No query approaches the ceiling, so Mechanism B (the per-domain token budget) is not needed at this scale** — the ratification caveat holds.

- REVISIT the budget only if a measured query actually nears the ceiling on one domain (the likely trigger: several more marriage-bearing books added at once, per the pilot's cumulative-risk finding).

