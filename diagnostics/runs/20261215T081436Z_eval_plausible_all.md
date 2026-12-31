# SUCCESS-MEASURE AUDIT -- rank true window among AGE-PLAUSIBLE windows (S189)
# base = D1 significators only; live = + karaka/varga per house_roles.

## MARRIAGE  (plausible age 16-75)
- events scored: 88; avg windows/life FULL=82, PLAUSIBLE=40 (the filter removes the rest)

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
| base | +0.033 [-0.027,+0.092] | -0.012 [-0.042,+0.025] | = chance (CI spans 0) |
| live | +0.018 [-0.038,+0.074] | -0.038 [-0.049,-0.026] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## DIVORCE  (plausible age 18-80)
- events scored: 14; avg windows/life FULL=62, PLAUSIBLE=40 (the filter removes the rest)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 14 | 0.509 | 0.513 | 0.137 | 0.107 |  <== honest set
| base | full | 14 | 0.510 | 0.508 | 0.117 | 0.079 |
| base | inh | 14 | 0.590 | 0.623 | 0.493 | 0.509 |
| live | plaus | 14 | 0.509 | 0.513 | 0.137 | 0.107 |  <== honest set
| live | full | 14 | 0.510 | 0.508 | 0.117 | 0.079 |
| live | inh | 14 | 0.590 | 0.623 | 0.493 | 0.509 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | -0.004 [-0.152,+0.143] | +0.029 [-0.059,+0.181] | = chance (CI spans 0) |
| live | -0.004 [-0.154,+0.147] | +0.029 [-0.059,+0.175] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## CHILDREN  (plausible age 16-60)
- events scored: 53; avg windows/life FULL=87, PLAUSIBLE=31 (the filter removes the rest)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 53 | 0.563 | 0.516 | 0.088 | 0.131 |  <== honest set
| base | full | 53 | 0.556 | 0.506 | 0.039 | 0.060 |
| base | inh | 53 | 0.609 | 0.632 | 0.545 | 0.527 |
| live | plaus | 53 | 0.563 | 0.516 | 0.088 | 0.131 |  <== honest set
| live | full | 53 | 0.556 | 0.506 | 0.039 | 0.060 |
| live | inh | 53 | 0.609 | 0.632 | 0.545 | 0.527 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | +0.046 [-0.025,+0.119] | -0.043 [-0.062,-0.019] | = chance (CI spans 0) |
| live | +0.046 [-0.026,+0.117] | -0.043 [-0.062,-0.019] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## DEATH  (plausible age 0-105)
- events scored: 34; avg windows/life FULL=94, PLAUSIBLE=65 (the filter removes the rest)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 34 | 0.493 | 0.508 | 0.080 | 0.073 |  <== honest set
| base | full | 34 | 0.487 | 0.506 | 0.052 | 0.056 |
| base | inh | 34 | 0.639 | 0.640 | 0.544 | 0.545 |
| live | plaus | 34 | 0.459 | 0.508 | 0.066 | 0.073 |  <== honest set
| live | full | 34 | 0.456 | 0.506 | 0.047 | 0.056 |
| live | inh | 34 | 0.659 | 0.640 | 0.509 | 0.545 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | -0.014 [-0.109,+0.080] | +0.007 [-0.033,+0.070] | = chance (CI spans 0) |
| live | -0.049 [-0.138,+0.045] | -0.007 [-0.028,+0.019] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

