# Board 3a (attack half): fused detector on the architectural attacker

PoC (synthetic, 24 seeds/class): fused AUC = 0.935; deployable threshold (FPR <= 5%) = **0.391**, the same threshold as Board 3b.
Honeypot dark sets: [26, 43, 66, 95, 234, 243, 244, 247].

Label 0 = victim-fill matrices (live-rekey v1 + v2, probe-run victim fills). Label 1 = attacker access footprint, T[r,s] = 8 for every set and active round (spec option 2; matches `Prime` on all 256 eviction sets each round in liverekeyprobe).

## Metrics

Primary benign set excludes traces of 8-39 rounds (v1-linear-repeat1, 11-12 rounds), where Layer C is ~1 for any workload; 'all' includes them.

| benign set | benign view | attacker | n0 | n1 | AUC | TPR @5% FPR | TPR @ PoC thr | FPR @ PoC thr | latency (step 5) | latency (step 1) |
|---|---|---|---|---|---|---|---|---|---|---|
| primary | raw | access, A=0 (headline) | 19 | 8 | 1.000 | 1.000 | 1.000 | 0.000 | 5 | 1 |
| primary | raw | access, A=1 | 19 | 8 | 1.000 | 1.000 | 1.000 | 0.000 | 5 | 1 |
| primary | raw | fills, A=0 (sensitivity) | 19 | 8 | 1.000 | 1.000 | 0.250 | 0.000 | 10 | 8 |
| primary | steered | access, A=0 (headline) | 19 | 8 | 1.000 | 1.000 | 1.000 | 0.000 | 5 | 1 |
| primary | steered | access, A=1 | 19 | 8 | 1.000 | 1.000 | 1.000 | 0.000 | 5 | 1 |
| primary | steered | fills, A=0 (sensitivity) | 19 | 8 | 1.000 | 1.000 | 0.250 | 0.000 | 10 | 8 |
| all | raw | access, A=0 (headline) | 26 | 8 | 1.000 | 1.000 | 1.000 | 0.269 | 5 | 1 |
| all | raw | access, A=1 | 26 | 8 | 1.000 | 1.000 | 1.000 | 0.269 | 5 | 1 |
| all | raw | fills, A=0 (sensitivity) | 26 | 8 | 0.731 | 0.000 | 0.250 | 0.269 | 10 | 8 |
| all | steered | access, A=0 (headline) | 26 | 8 | 1.000 | 1.000 | 1.000 | 0.269 | 5 | 1 |
| all | steered | access, A=1 | 26 | 8 | 1.000 | 1.000 | 1.000 | 0.269 | 5 | 1 |
| all | steered | fills, A=0 (sensitivity) | 26 | 8 | 0.731 | 0.000 | 0.250 | 0.269 | 10 | 8 |

Latency = median rounds until the fused prefix score first reaches the PoC threshold (`metrics.latency_rounds`; step 5 is its default granularity, step 1 the exact round).

## Mean layer scores

| class | view | A | B | C | honeypot | fused |
|---|---|---|---|---|---|---|
| attack-access | A=0 | 0.00 | 1.00 | 0.00 | 1.000 | 0.500 |
| attack-access | A=1 | 1.00 | 1.00 | 0.00 | 1.000 | 0.650 |
| attack-fills (sensitivity) | A=0 | 0.00 | 0.89 | 0.61 | 0.002 | 0.393 |
| benign | raw | 0.00 | 0.53 | 0.59 | 0.007 | 0.315 |
| benign | steered | 0.00 | 0.53 | 0.59 | 0.000 | 0.311 |

Benign false alarms at the PoC threshold: 0/38 primary (raw + steered, idle included); 14/52 with the short v1 traces, all of which are short ones (14/14).

The fills sensitivity latency is not meaningful: short prefixes hit the same Layer C artifact, so its early crossings are not evidence of detection.
