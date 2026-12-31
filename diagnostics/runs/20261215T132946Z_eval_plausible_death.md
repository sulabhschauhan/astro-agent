# SUCCESS-MEASURE AUDIT -- rank true window among AGE-PLAUSIBLE windows (S189)
# base = D1 significators only; live = + karaka/varga per house_roles.

## DEATH  (plausible age 0-105)
- events scored: 58; avg windows/life FULL=96, PLAUSIBLE=65 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 58 | 0.524 | 0.508 | 0.088 | 0.073 |  <== honest set
| base | full | 58 | 0.517 | 0.505 | 0.067 | 0.055 |
| base | inh | 58 | 0.641 | 0.639 | 0.544 | 0.542 |
| live | plaus | 58 | 0.488 | 0.508 | 0.068 | 0.073 |  <== honest set
| live | full | 58 | 0.482 | 0.505 | 0.053 | 0.055 |
| live | inh | 58 | 0.641 | 0.639 | 0.525 | 0.542 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | +0.016 [-0.060,+0.093] | +0.014 [-0.028,+0.068] | = chance (CI spans 0) |
| live | -0.020 [-0.097,+0.057] | -0.005 [-0.026,+0.020] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

