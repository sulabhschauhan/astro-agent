# MARRIAGE lock-compliant fixes on the HONEST (plausible 16-75) measure (S189)
# base config (no karaka/varga). mean-norm 0 best; want ranker<chance & MRR>chance.

| config | N | ranker mn | chance mn | ranker MRR | chance MRR | mn delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|---|---|---|---|---|
| base flat [2,7,11] | 88 | 0.538 | 0.513 | 0.107 | 0.107 | +0.025[-0.037,+0.086] | -0.001[-0.035,+0.042] | = chance |
| 7th-primary {7:1,2:.5,11:.5} | 88 | 0.528 | 0.513 | 0.092 | 0.107 | +0.015[-0.043,+0.073] | -0.015[-0.040,+0.017] | = chance |
| 7th-only {7:1} | 72 | 0.497 | 0.516 | 0.136 | 0.127 | -0.018[-0.085,+0.050] | +0.009[-0.033,+0.063] | = chance |
| node-strong (flat, node wt 1.0) | 88 | 0.543 | 0.513 | 0.112 | 0.107 | +0.030[-0.029,+0.090] | +0.004[-0.034,+0.049] | = chance |
| 7primary + node-strong | 88 | 0.530 | 0.513 | 0.096 | 0.107 | +0.018[-0.039,+0.078] | -0.012[-0.041,+0.025] | = chance |
