# DEATH HOUSE-PRIORITY A/B (S190) -- honest plausible set, under l2
# houses flat=[2, 7, 8]  priority={2: 1.0, 7: 0.75, 8: 0.5}  (source: BPHS-1 p440/p439)
# events scored (base-flat): 58

| config | N | mean-norm | chance-mn | MRR | chance-MRR | false-silence |
|---|---|---|---|---|---|---|
| base-flat | 58 | 0.524 | 0.508 | 0.088 | 0.073 | 0 |
| base-priority | 58 | 0.507 | 0.508 | 0.086 | 0.073 | 0 |
| live-flat | 58 | 0.488 | 0.508 | 0.068 | 0.073 | 0 |
| live-priority | 58 | 0.477 | 0.508 | 0.069 | 0.073 | 0 |

### Bootstrap 95% CI of mean delta (ranker - chance) on plausible set
### CI<0 on mean-norm OR CI>0 on MRR => beats chance

| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base-flat | +0.016 [-0.063,+0.097] | +0.014 [-0.026,+0.069] | = chance (CI spans 0) |
| base-priority | -0.001 [-0.083,+0.081] | +0.012 [-0.023,+0.058] | = chance (CI spans 0) |
| live-flat | -0.020 [-0.094,+0.057] | -0.005 [-0.026,+0.020] | = chance (CI spans 0) |
| live-priority | -0.031 [-0.107,+0.047] | -0.004 [-0.026,+0.021] | = chance (CI spans 0) |

### PAIRED priority-vs-flat (per-event norm-rank; better=lower)
| comparison | better | worse | same | mean-norm delta |
|---|---|---|---|---|
| base (no karaka/varga) | 27 | 11 | 20 | -0.017 |
| live (+Saturn+D30) | 26 | 12 | 20 | -0.011 |
