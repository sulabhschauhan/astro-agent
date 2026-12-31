# SUCCESS-MEASURE AUDIT -- rank true window among AGE-PLAUSIBLE windows (S189)
# base = D1 significators only; live = + karaka/varga per house_roles.

## MARRIAGE  (plausible age 16-75)
- events scored: 88; avg windows/life FULL=82, PLAUSIBLE=40 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 88 | 0.546 | 0.513 | 0.095 | 0.107 |  <== honest set
| base | full | 88 | 0.538 | 0.506 | 0.063 | 0.063 |
| base | inh | 88 | 0.668 | 0.623 | 0.471 | 0.507 |
| live | plaus | 88 | 0.531 | 0.513 | 0.069 | 0.107 |  <== honest set
| live | full | 88 | 0.520 | 0.506 | 0.039 | 0.063 |
| live | inh | 88 | 0.642 | 0.623 | 0.493 | 0.507 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | +0.033 [-0.025,+0.090] | -0.012 [-0.042,+0.025] | = chance (CI spans 0) |
| live | +0.018 [-0.036,+0.075] | -0.038 [-0.049,-0.026] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

