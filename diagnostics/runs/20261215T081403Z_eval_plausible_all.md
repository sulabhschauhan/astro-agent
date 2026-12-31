# SUCCESS-MEASURE AUDIT -- rank true window among AGE-PLAUSIBLE windows (S189)
# base = D1 significators only; live = + karaka/varga per house_roles.

## MARRIAGE  (plausible age 16-75)
- events scored: 88; avg windows/life FULL=82, PLAUSIBLE=40 (the filter removes the rest)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 88 | 0.538 | 0.513 | 0.107 | 0.107 |  <== honest set
| base | full | 88 | 0.529 | 0.506 | 0.068 | 0.063 |
| base | inh | 88 | 0.656 | 0.623 | 0.484 | 0.507 |
| live | plaus | 88 | 0.518 | 0.513 | 0.073 | 0.107 |  <== honest set
| live | full | 88 | 0.507 | 0.506 | 0.042 | 0.063 |
| live | inh | 88 | 0.625 | 0.623 | 0.510 | 0.507 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | +0.025 [-0.034,+0.085] | -0.001 [-0.035,+0.043] | = chance (CI spans 0) |
| live | +0.005 [-0.051,+0.062] | -0.034 [-0.046,-0.020] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## DIVORCE  (plausible age 18-80)
- events scored: 14; avg windows/life FULL=61, PLAUSIBLE=40 (the filter removes the rest)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 14 | 0.506 | 0.513 | 0.138 | 0.108 |  <== honest set
| base | full | 14 | 0.505 | 0.509 | 0.118 | 0.079 |
| base | inh | 14 | 0.590 | 0.623 | 0.493 | 0.509 |
| live | plaus | 14 | 0.506 | 0.513 | 0.138 | 0.108 |  <== honest set
| live | full | 14 | 0.505 | 0.509 | 0.118 | 0.079 |
| live | inh | 14 | 0.590 | 0.623 | 0.493 | 0.509 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | -0.007 [-0.156,+0.148] | +0.030 [-0.059,+0.179] | = chance (CI spans 0) |
| live | -0.007 [-0.158,+0.149] | +0.030 [-0.059,+0.172] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## CHILDREN  (plausible age 16-60)
- events scored: 53; avg windows/life FULL=87, PLAUSIBLE=31 (the filter removes the rest)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 53 | 0.553 | 0.516 | 0.092 | 0.131 |  <== honest set
| base | full | 53 | 0.545 | 0.506 | 0.040 | 0.060 |
| base | inh | 53 | 0.601 | 0.632 | 0.553 | 0.527 |
| live | plaus | 53 | 0.553 | 0.516 | 0.092 | 0.131 |  <== honest set
| live | full | 53 | 0.545 | 0.506 | 0.040 | 0.060 |
| live | inh | 53 | 0.601 | 0.632 | 0.553 | 0.527 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | +0.036 [-0.036,+0.112] | -0.039 [-0.060,-0.014] | = chance (CI spans 0) |
| live | +0.036 [-0.036,+0.109] | -0.039 [-0.060,-0.014] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## DEATH  (plausible age 0-105)
- events scored: 34; avg windows/life FULL=94, PLAUSIBLE=65 (the filter removes the rest)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 34 | 0.503 | 0.508 | 0.078 | 0.073 |  <== honest set
| base | full | 34 | 0.497 | 0.506 | 0.050 | 0.056 |
| base | inh | 34 | 0.659 | 0.640 | 0.515 | 0.545 |
| live | plaus | 34 | 0.463 | 0.508 | 0.065 | 0.073 |  <== honest set
| live | full | 34 | 0.459 | 0.506 | 0.047 | 0.056 |
| live | inh | 34 | 0.677 | 0.640 | 0.501 | 0.545 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | -0.004 [-0.099,+0.089] | +0.005 [-0.035,+0.068] | = chance (CI spans 0) |
| live | -0.044 [-0.137,+0.049] | -0.008 [-0.030,+0.020] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

