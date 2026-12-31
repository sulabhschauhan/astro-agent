# SUCCESS-MEASURE AUDIT -- rank true window among AGE-PLAUSIBLE windows (S189)
# base = D1 significators only; live = + karaka/varga per house_roles.

## DEATH  (plausible age 0-105)
- events scored: 72; avg windows/life FULL=97, PLAUSIBLE=65 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 72 | 0.510 | 0.508 | 0.083 | 0.073 |  <== honest set
| base | full | 72 | 0.503 | 0.505 | 0.063 | 0.054 |
| base | inh | 72 | 0.645 | 0.637 | 0.531 | 0.538 |
| live | plaus | 72 | 0.480 | 0.508 | 0.081 | 0.073 |  <== honest set
| live | full | 72 | 0.473 | 0.505 | 0.067 | 0.054 |
| live | inh | 72 | 0.635 | 0.636 | 0.526 | 0.536 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | +0.002 [-0.063,+0.072] | +0.010 [-0.024,+0.054] | = chance (CI spans 0) |
| live | -0.027 [-0.096,+0.043] | +0.008 [-0.020,+0.046] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

