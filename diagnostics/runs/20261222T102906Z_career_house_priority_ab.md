# CAREER HOUSE-PRIORITY / VARGA / KARAKA A/B (S192) -- ASCENSION subset only
# flat=[2, 6, 10, 11]  orderA={10: 1.0, 11: 0.75, 6: 0.5, 2: 0.25}  orderB={10: 1.0, 6: 0.75, 11: 0.5, 2: 0.25}  (KP promotion group, sourced)
# ascension events scored (base-flat): 18

| config | N | mean-norm | chance-mn | MRR | chance-MRR | false-silence |
|---|---|---|---|---|---|---|
| base-flat | 18 | 0.448 | 0.512 | 0.136 | 0.101 | 0 |
| orderA(10>11>6>2) | 18 | 0.482 | 0.512 | 0.081 | 0.101 | 0 |
| orderB(10>6>11>2) | 18 | 0.498 | 0.512 | 0.083 | 0.101 | 0 |
| +D10(flat) | 18 | 0.399 | 0.512 | 0.132 | 0.101 | 0 |
| +Sun karaka(flat) | 18 | 0.469 | 0.512 | 0.090 | 0.101 | 0 |
| +Saturn karaka(flat) | 18 | 0.404 | 0.512 | 0.172 | 0.101 | 0 |

### Bootstrap 95% CI of mean delta (ranker - chance); CI<0 mean-norm OR CI>0 MRR => beats chance

| config | mean-norm delta [95% CI] | MRR delta [95% CI] | verdict |
|---|---|---|---|
| base-flat | -0.064 [-0.177,+0.046] | +0.035 [-0.049,+0.163] | = chance (CI spans 0) |
| orderA(10>11>6>2) | -0.029 [-0.126,+0.064] | -0.020 [-0.057,+0.039] | = chance (CI spans 0) |
| orderB(10>6>11>2) | -0.014 [-0.121,+0.082] | -0.018 [-0.058,+0.039] | = chance (CI spans 0) |
| +D10(flat) | -0.112 [-0.223,+0.003] | +0.032 [-0.038,+0.149] | = chance (CI spans 0) |
| +Sun karaka(flat) | -0.042 [-0.158,+0.072] | -0.011 [-0.051,+0.050] | = chance (CI spans 0) |
| +Saturn karaka(flat) | -0.108 [-0.240,+0.029] | +0.071 [-0.011,+0.160] | = chance (CI spans 0) |

### PAIRED each config vs base-flat (per-event norm-rank; better=lower)
| comparison | better | worse | same | mean-norm delta |
|---|---|---|---|---|
| orderA(10>11>6>2) vs flat | 9 | 6 | 3 | +0.034 |
| orderB(10>6>11>2) vs flat | 7 | 6 | 5 | +0.050 |
| +D10(flat) vs flat | 7 | 6 | 5 | -0.049 |
| +Sun karaka(flat) vs flat | 2 | 14 | 2 | +0.021 |
| +Saturn karaka(flat) vs flat | 6 | 10 | 2 | -0.044 |
