# WHITE-BOX: marriage ranking -- does BREADTH (house count) bury the trigger?
# 88 marriage events, base config (no karaka/varga).

- mean target-houses signified by the TRUE window's AD lord:  1.08
- mean target-houses signified by the TOP-ranked window's lord: 2.12
- TOP window signifies MORE houses than the true window: 57/88 (65%)
- corr(house-count, normalized-rank) over all plausible windows: -0.457  (negative = more houses -> better rank = BREADTH BIAS)

## Worked examples (true window is buried; what out-ranks it)

### Clinton, Hillary  married 1975-10-11 -- true window ranked #17 of 44 plausible
  TRUE: Mercury-Rahu score=2.5 sig_hits=[]  (under Mercury MD (also a significator); Saturn transit contacts 2,11; Jupiter transit contacts 2)
  #1:  Mercury-Moon score=3.48 sig_hits=[11]
  #2:  Moon-Mars score=3.11 sig_hits=[2, 7]
  #3:  Mercury-Mars score=3.11 sig_hits=[2, 7]

### Nixon, Richard  married 1940-06-21 -- true window ranked #17 of 33 plausible
  TRUE: Jupiter-Saturn score=2.33 sig_hits=[7]  (Saturn signifies 7; Saturn transit contacts 2; Jupiter transit contacts 7,11; Saturn Shadbala capacity x1.34 (strong deliverer); period texture: strained (Ishta/Kashta of Saturn))
  #1:  Rahu-Venus score=3.75 sig_hits=[7]
  #2:  Saturn-Venus score=3.75 sig_hits=[7]
  #3:  Jupiter-Venus score=3.25 sig_hits=[7]

### Carter, Jimmy  married 1946-07-07 -- true window ranked #17 of 34 plausible
  TRUE: Saturn-Ketu score=2.5 sig_hits=[]  (under Saturn MD (also a significator); Saturn transit contacts 11; Jupiter transit contacts 7)
  #1:  Saturn-Sun score=4.69 sig_hits=[2, 11]
  #2:  Ketu-Sun score=4.19 sig_hits=[2, 11]
  #3:  Saturn-Moon score=4.02 sig_hits=[2, 7, 11]
