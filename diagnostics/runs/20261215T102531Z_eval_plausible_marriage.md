# SUCCESS-MEASURE AUDIT -- rank true window among AGE-PLAUSIBLE windows (S189)
# base = D1 significators only; live = + karaka/varga per house_roles.

## MARRIAGE  (plausible age 16-75)
- events scored: 88; avg windows/life FULL=82, PLAUSIBLE=40 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 88 | 0.541 | 0.513 | 0.086 | 0.107 |  <== honest set
| base | full | 88 | 0.531 | 0.506 | 0.051 | 0.063 |
| base | inh | 88 | 0.658 | 0.623 | 0.479 | 0.507 |
| live | plaus | 88 | 0.514 | 0.513 | 0.081 | 0.107 |  <== honest set
| live | full | 88 | 0.505 | 0.506 | 0.049 | 0.063 |
| live | inh | 88 | 0.620 | 0.623 | 0.513 | 0.507 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | +0.028 [-0.030,+0.089] | -0.021 [-0.044,+0.007] | = chance (CI spans 0) |
| live | +0.001 [-0.054,+0.057] | -0.026 [-0.045,+0.003] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

