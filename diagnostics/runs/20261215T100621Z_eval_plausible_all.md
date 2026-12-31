# SUCCESS-MEASURE AUDIT -- rank true window among AGE-PLAUSIBLE windows (S189)
# base = D1 significators only; live = + karaka/varga per house_roles.

## MARRIAGE  (plausible age 16-75)
- events scored: 88; avg windows/life FULL=82, PLAUSIBLE=40 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 88 | 0.538 | 0.513 | 0.082 | 0.107 |  <== honest set
| base | full | 88 | 0.531 | 0.506 | 0.046 | 0.063 |
| base | inh | 88 | 0.649 | 0.623 | 0.475 | 0.507 |
| live | plaus | 88 | 0.509 | 0.513 | 0.096 | 0.107 |  <== honest set
| live | full | 88 | 0.502 | 0.506 | 0.062 | 0.063 |
| live | inh | 88 | 0.619 | 0.623 | 0.505 | 0.507 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | +0.026 [-0.032,+0.083] | -0.026 [-0.046,+0.003] | = chance (CI spans 0) |
| live | -0.004 [-0.060,+0.054] | -0.011 [-0.039,+0.023] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## DIVORCE  (plausible age 18-80)
- events scored: 14; avg windows/life FULL=61, PLAUSIBLE=40 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 14 | 0.509 | 0.513 | 0.140 | 0.108 |  <== honest set
| base | full | 14 | 0.507 | 0.509 | 0.122 | 0.079 |
| base | inh | 14 | 0.590 | 0.623 | 0.493 | 0.509 |
| live | plaus | 14 | 0.509 | 0.513 | 0.140 | 0.108 |  <== honest set
| live | full | 14 | 0.507 | 0.509 | 0.122 | 0.079 |
| live | inh | 14 | 0.590 | 0.623 | 0.493 | 0.509 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | -0.004 [-0.162,+0.151] | +0.032 [-0.059,+0.178] | = chance (CI spans 0) |
| live | -0.004 [-0.159,+0.153] | +0.032 [-0.060,+0.182] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## CHILDREN  (plausible age 16-60)
- events scored: 53; avg windows/life FULL=87, PLAUSIBLE=31 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 53 | 0.557 | 0.516 | 0.091 | 0.131 |  <== honest set
| base | full | 53 | 0.540 | 0.506 | 0.039 | 0.060 |
| base | inh | 53 | 0.602 | 0.632 | 0.550 | 0.527 |
| live | plaus | 53 | 0.557 | 0.516 | 0.091 | 0.131 |  <== honest set
| live | full | 53 | 0.540 | 0.506 | 0.039 | 0.060 |
| live | inh | 53 | 0.602 | 0.632 | 0.550 | 0.527 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | +0.041 [-0.034,+0.112] | -0.040 [-0.061,-0.015] | = chance (CI spans 0) |
| live | +0.041 [-0.033,+0.113] | -0.040 [-0.062,-0.015] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## DEATH  (plausible age 0-105)
- events scored: 34; avg windows/life FULL=94, PLAUSIBLE=65 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 34 | 0.492 | 0.508 | 0.050 | 0.073 |  <== honest set
| base | full | 34 | 0.485 | 0.506 | 0.035 | 0.056 |
| base | inh | 34 | 0.660 | 0.640 | 0.500 | 0.545 |
| live | plaus | 34 | 0.440 | 0.508 | 0.075 | 0.073 |  <== honest set
| live | full | 34 | 0.439 | 0.506 | 0.059 | 0.056 |
| live | inh | 34 | 0.648 | 0.640 | 0.523 | 0.545 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | -0.016 [-0.104,+0.074] | -0.024 [-0.037,-0.007] | = chance (CI spans 0) |
| live | -0.068 [-0.159,+0.026] | +0.002 [-0.028,+0.039] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

