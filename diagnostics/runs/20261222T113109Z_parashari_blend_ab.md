# PARĀŚARI-ADDS-SIGNAL BLEND A/B (S192 experiment)
# Does adding a Parāśari (occ+lord+aspect) channel where KP is silent help?
# Validated on marriage+death; plausible-set mean-norm (lower=better) + MRR + paired.

## MARRIAGE -- events 109, plausible age (16, 75)
| config | N | mean-norm | chance-mn | MRR | false-silence |
|---|---|---|---|---|---|
| live | 109 | 0.487 | 0.513 | 0.100 | 0 |
| live+Par weak(t4) | 109 | 0.493 | 0.513 | 0.107 | 0 |
| live+Par graded(occ2/own3/asp4) | 109 | 0.486 | 0.513 | 0.108 | 0 |
| live+Par strong(t2) | 109 | 0.485 | 0.513 | 0.105 | 0 |

| config | paired vs live b/w/s | mean-norm delta | boot 95% CI |
|---|---|---|---|
| live+Par weak(t4) | 15/23/71 | +0.006 | +0.006 [-0.004,+0.015] |
| live+Par graded(occ2/own3/asp4) | 21/28/60 | -0.001 | -0.001 [-0.016,+0.012] |
| live+Par strong(t2) | 32/38/39 | -0.002 | -0.002 [-0.024,+0.020] |

## DEATH -- events 58, plausible age (0, 105)
| config | N | mean-norm | chance-mn | MRR | false-silence |
|---|---|---|---|---|---|
| live | 58 | 0.471 | 0.508 | 0.071 | 0 |
| live+Par weak(t4) | 58 | 0.460 | 0.508 | 0.071 | 0 |
| live+Par graded(occ2/own3/asp4) | 58 | 0.465 | 0.508 | 0.070 | 0 |
| live+Par strong(t2) | 58 | 0.473 | 0.508 | 0.071 | 0 |

| config | paired vs live b/w/s | mean-norm delta | boot 95% CI |
|---|---|---|---|
| live+Par weak(t4) | 18/20/20 | -0.011 | -0.011 [-0.032,+0.008] |
| live+Par graded(occ2/own3/asp4) | 16/25/17 | -0.006 | -0.006 [-0.032,+0.017] |
| live+Par strong(t2) | 18/33/7 | +0.002 | +0.002 [-0.030,+0.031] |
