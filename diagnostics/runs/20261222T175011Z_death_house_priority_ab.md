# DEATH HOUSE-PRIORITY A/B (S190) -- honest plausible set, under l2
# houses flat=[2, 7, 8]  priority={2: 1.0, 7: 0.75, 8: 0.5}  (source: BPHS-1 p440/p439)
# events scored (base-flat): 72

| config | N | mean-norm | chance-mn | MRR | chance-MRR | false-silence |
|---|---|---|---|---|---|---|
| base-flat | 72 | 0.510 | 0.508 | 0.083 | 0.073 | 0 |
| base-priority | 72 | 0.499 | 0.508 | 0.080 | 0.073 | 0 |
| live-flat | 72 | 0.483 | 0.508 | 0.082 | 0.073 | 0 |
| live-priority | 72 | 0.477 | 0.508 | 0.083 | 0.073 | 0 |

### Bootstrap 95% CI of mean delta (ranker - chance) on plausible set
### CI<0 on mean-norm OR CI>0 on MRR => beats chance

| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base-flat | +0.002 [-0.065,+0.073] | +0.010 [-0.025,+0.055] | = chance (CI spans 0) |
| base-priority | -0.009 [-0.078,+0.062] | +0.007 [-0.021,+0.046] | = chance (CI spans 0) |
| live-flat | -0.024 [-0.096,+0.045] | +0.009 [-0.020,+0.046] | = chance (CI spans 0) |
| live-priority | -0.031 [-0.098,+0.038] | +0.010 [-0.019,+0.047] | = chance (CI spans 0) |

### PAIRED priority-vs-flat (per-event norm-rank; better=lower)
| comparison | better | worse | same | mean-norm delta |
|---|---|---|---|---|
| base (no karaka/varga) | 34 | 16 | 22 | -0.011 |
| live (+Saturn+D30) | 30 | 17 | 25 | -0.007 |
