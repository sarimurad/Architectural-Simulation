# Board 3 (benign half): fused detector on measured MGPUSim traces

PoC sanity check (synthetic dataset, 24 seeds/class): fused AUC = 0.935; deployable threshold (FPR <= 5%) = **0.391** (TPR 0.722, legit FPR 0.042).
Honeypot dark sets (seed 1234): [26, 43, 66, 95, 234, 243, 244, 247].

Victim: 1024³ matmul ×8 (one tenant, no attacker). 'raw' = as simulated; 'steered' = dark sets zeroed (the hypervisor keeps legit tenants off them).

| run | k | view | rounds | sets touched | dark sets hit | A | B | C | honeypot | fused | alarm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| idle | 0 | raw | 1 | 0.000 | 0 | 0.00 | 0.53 | 0.00 | 0.000 | 0.106 | no |
| idle | 0 | steered | 1 | 0.000 | 0 | 0.00 | 0.53 | 0.00 | 0.000 | 0.106 | no |
| static | 0 | raw | 75 | 0.001 | 0 | 0.00 | 0.53 | 0.33 | 0.000 | 0.222 | no |
| static | 0 | steered | 75 | 0.001 | 0 | 0.00 | 0.53 | 0.33 | 0.000 | 0.222 | no |
| k64 | 64 | raw | 75 | 0.002 | 1 | 0.00 | 0.53 | 0.18 | 0.002 | 0.170 | no |
| k64 | 64 | steered | 75 | 0.002 | 1 | 0.00 | 0.53 | 0.19 | 0.000 | 0.172 | no |
| k32 | 32 | raw | 75 | 0.003 | 1 | 0.00 | 0.53 | 0.34 | 0.002 | 0.227 | no |
| k32 | 32 | steered | 75 | 0.003 | 1 | 0.00 | 0.53 | 0.34 | 0.000 | 0.226 | no |
| k16 | 16 | raw | 75 | 0.005 | 2 | 0.00 | 0.53 | 0.55 | 0.005 | 0.302 | no |
| k16 | 16 | steered | 75 | 0.005 | 2 | 0.00 | 0.53 | 0.55 | 0.000 | 0.298 | no |
| k8 | 8 | raw | 75 | 0.009 | 4 | 0.00 | 0.53 | 0.55 | 0.014 | 0.302 | no |
| k8 | 8 | steered | 75 | 0.008 | 4 | 0.00 | 0.53 | 0.53 | 0.000 | 0.292 | no |
| k4 | 4 | raw | 76 | 0.013 | 4 | 0.00 | 0.53 | 0.32 | 0.011 | 0.222 | no |
| k4 | 4 | steered | 76 | 0.013 | 4 | 0.00 | 0.53 | 0.33 | 0.000 | 0.223 | no |
| k2 | 2 | raw | 76 | 0.016 | 6 | 0.00 | 0.53 | 0.32 | 0.015 | 0.223 | no |
| k2 | 2 | steered | 76 | 0.016 | 6 | 0.00 | 0.53 | 0.33 | 0.000 | 0.221 | no |
| k1 | 1 | raw | 79 | 0.021 | 7 | 0.00 | 0.53 | 0.65 | 0.021 | 0.339 | no |
| k1 | 1 | steered | 79 | 0.020 | 7 | 0.00 | 0.53 | 0.56 | 0.000 | 0.303 | no |

Synthetic legitimate classes from the PoC (mean scores), for comparison:

| class | A | B | C | honeypot | fused |
|---|---|---|---|---|---|
| ai | 0.00 | 0.31 | 0.23 | 0.018 | 0.147 |
| rendering | 0.00 | 0.40 | 0.21 | 0.018 | 0.158 |
| idle | 0.00 | 0.34 | 0.04 | 0.018 | 0.088 |

**False alarms:** 0/8 runs (raw), 0/8 runs (steered).

Limits: one benign workload type; 75 rounds per trace (the PoC uses 500); Layer B compute/mem features are stipulated, not measured.
