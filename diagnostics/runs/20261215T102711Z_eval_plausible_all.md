# SUCCESS-MEASURE AUDIT -- rank true window among AGE-PLAUSIBLE windows (S189)
# base = D1 significators only; live = + karaka/varga per house_roles.

## MARRIAGE  (plausible age 16-75)
- events scored: 88; avg windows/life FULL=82, PLAUSIBLE=40 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 88 | 0.546 | 0.513 | 0.083 | 0.107 |  <== honest set
| base | full | 88 | 0.537 | 0.506 | 0.049 | 0.063 |
| base | inh | 88 | 0.662 | 0.623 | 0.480 | 0.507 |
| live | plaus | 88 | 0.520 | 0.513 | 0.080 | 0.107 |  <== honest set
| live | full | 88 | 0.511 | 0.506 | 0.049 | 0.063 |
| live | inh | 88 | 0.631 | 0.623 | 0.500 | 0.507 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | +0.033 [-0.026,+0.090] | -0.024 [-0.047,+0.004] | = chance (CI spans 0) |
| live | +0.007 [-0.048,+0.063] | -0.027 [-0.046,+0.000] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## DIVORCE  (plausible age 18-80)
- events scored: 14; avg windows/life FULL=62, PLAUSIBLE=40 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 14 | 0.504 | 0.513 | 0.139 | 0.107 |  <== honest set
| base | full | 14 | 0.507 | 0.508 | 0.121 | 0.079 |
| base | inh | 14 | 0.590 | 0.623 | 0.493 | 0.509 |
| live | plaus | 14 | 0.504 | 0.513 | 0.139 | 0.107 |  <== honest set
| live | full | 14 | 0.507 | 0.508 | 0.121 | 0.079 |
| live | inh | 14 | 0.590 | 0.623 | 0.493 | 0.509 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | -0.009 [-0.157,+0.145] | +0.032 [-0.060,+0.178] | = chance (CI spans 0) |
| live | -0.009 [-0.160,+0.139] | +0.032 [-0.059,+0.179] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## CHILDREN  (plausible age 16-60)
- events scored: 53; avg windows/life FULL=87, PLAUSIBLE=31 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 53 | 0.566 | 0.516 | 0.087 | 0.131 |  <== honest set
| base | full | 53 | 0.548 | 0.506 | 0.040 | 0.060 |
| base | inh | 53 | 0.607 | 0.632 | 0.547 | 0.527 |
| live | plaus | 53 | 0.566 | 0.516 | 0.087 | 0.131 |  <== honest set
| live | full | 53 | 0.548 | 0.506 | 0.040 | 0.060 |
| live | inh | 53 | 0.607 | 0.632 | 0.547 | 0.527 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | +0.049 [-0.022,+0.121] | -0.044 [-0.063,-0.019] | = chance (CI spans 0) |
| live | +0.049 [-0.025,+0.119] | -0.044 [-0.063,-0.020] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

## DEATH  (plausible age 0-105)
- events scored: 34; avg windows/life FULL=94, PLAUSIBLE=65 (the filter removes the rest)
- FALSE-SILENCE (true window dropped from ranking): base=0, live=0  (must stay 0 for a wired change)

| config | set | N | ranker mean-norm | chance mean-norm | ranker MRR | chance MRR |
|---|---|---|---|---|---|---|
| base | plaus | 34 | 0.488 | 0.508 | 0.086 | 0.073 |  <== honest set
| base | full | 34 | 0.482 | 0.506 | 0.058 | 0.056 |
| base | inh | 34 | 0.645 | 0.640 | 0.518 | 0.545 |
| live | plaus | 34 | 0.443 | 0.508 | 0.076 | 0.073 |  <== honest set
| live | full | 34 | 0.440 | 0.506 | 0.060 | 0.056 |
| live | inh | 34 | 0.656 | 0.640 | 0.494 | 0.545 |

### Significance on the PLAUSIBLE set (bootstrap 95% CI of mean delta = ranker - chance; CI<0 on mean-norm OR CI>0 on MRR => beats chance)
| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base | -0.020 [-0.112,+0.072] | +0.013 [-0.035,+0.082] | = chance (CI spans 0) |
| live | -0.065 [-0.157,+0.031] | +0.003 [-0.027,+0.041] | = chance (CI spans 0) |

# READ: ranker mean-norm < chance mean-norm (and ranker MRR > chance MRR)
#   => real signal. On the PLAUSIBLE set is the honest test.

