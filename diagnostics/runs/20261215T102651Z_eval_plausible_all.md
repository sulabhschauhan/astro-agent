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
| base | +0.028 [-0.030,+0.088] | -0.021 [-0.044,+0.009] | = chance (CI spans 0) |
| live | +0.001 [-0.054,+0.057] | -0.026 [-0.045,+0.002] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## DIVORCE  (plausible age 18-80)
- events scored: 14; avg windows/life FULL=61, PLAUSIBLE=40 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 14 | 0.505 | 0.513 | 0.141 | 0.108 |  <== honest set
| base | full | 14 | 0.506 | 0.509 | 0.122 | 0.079 |
| base | inh | 14 | 0.590 | 0.623 | 0.493 | 0.509 |
| live | plaus | 14 | 0.505 | 0.513 | 0.141 | 0.108 |  <== honest set
| live | full | 14 | 0.506 | 0.509 | 0.122 | 0.079 |
| live | inh | 14 | 0.590 | 0.623 | 0.493 | 0.509 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | -0.008 [-0.164,+0.150] | +0.032 [-0.060,+0.181] | = chance (CI spans 0) |
| live | -0.008 [-0.160,+0.151] | +0.032 [-0.059,+0.179] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## CHILDREN  (plausible age 16-60)
- events scored: 53; avg windows/life FULL=87, PLAUSIBLE=31 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 53 | 0.557 | 0.516 | 0.089 | 0.131 |  <== honest set
| base | full | 53 | 0.541 | 0.506 | 0.040 | 0.060 |
| base | inh | 53 | 0.602 | 0.632 | 0.557 | 0.527 |
| live | plaus | 53 | 0.557 | 0.516 | 0.089 | 0.131 |  <== honest set
| live | full | 53 | 0.541 | 0.506 | 0.040 | 0.060 |
| live | inh | 53 | 0.602 | 0.632 | 0.557 | 0.527 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | +0.041 [-0.030,+0.114] | -0.042 [-0.062,-0.018] | = chance (CI spans 0) |
| live | +0.041 [-0.033,+0.112] | -0.042 [-0.062,-0.018] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## DEATH  (plausible age 0-105)
- events scored: 34; avg windows/life FULL=94, PLAUSIBLE=65 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 34 | 0.498 | 0.508 | 0.085 | 0.073 |  <== honest set
| base | full | 34 | 0.493 | 0.506 | 0.058 | 0.056 |
| base | inh | 34 | 0.655 | 0.640 | 0.514 | 0.545 |
| live | plaus | 34 | 0.447 | 0.508 | 0.075 | 0.073 |  <== honest set
| live | full | 34 | 0.444 | 0.506 | 0.060 | 0.056 |
| live | inh | 34 | 0.663 | 0.640 | 0.491 | 0.545 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | -0.010 [-0.106,+0.083] | +0.012 [-0.036,+0.082] | = chance (CI spans 0) |
| live | -0.061 [-0.149,+0.031] | +0.002 [-0.027,+0.040] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

