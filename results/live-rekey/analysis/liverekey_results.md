# Live re-key results

**Measured.** Every value in the first table comes from a simulator run
(victim 1024³ matrix multiply unless the run logs say otherwise).
The matrices are hypervisor-side victim fills per L2 TLB set, not attacker
probe contention, so `aligned_recovery_fills` is the share of the victim's fills
that still land in the static-run footprint F0. It is not the same quantity as
the "Recoverable" column of Table 7.4.

| rekey_every | rotations | raw_total_fills | aligned_recovery_fills | fingerprint_cosine | extra_walks_pct | sim_time_change_pct | flushed_entries |
|---|---|---|---|---|---|---|---|
| 0 | 0 | 2083 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 0 |
| 1 | 10 | 6257 | 0.3644 | 0.0658 | 200.3841 | 2.4967 | 54 |
| 2 | 4 | 4589 | 0.3769 | 0.2153 | 120.3072 | -0.2866 | 25 |
| 4 | 2 | 3528 | 0.5334 | 0.3635 | 69.3711 | 1.8039 | 15 |
| 8 | 1 | 2903 | 1.0859 | 0.8600 | 39.3663 | 0.3893 | 10 |
| 16 | 0 | 2083 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 0 |
| 32 | 0 | 2083 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 0 |

**Analytical (Chapter 7, Table 7.4)**: raw / (R + 1) with raw = 10. Not measured.

| R (rekeys) | Recoverable (analytical) |
|---|---|
| 0 | 10.0 |
| 1 | 5.0 |
| 4 | 2.0 |
| 16 | 0.6 |
| 64 | 0.2 |

## Acceptance checks (from run outputs)

| Run | Check | Result |
|---|---|---|
| idle | matrix all zero | PASS |
| static | accounting (row sums == victim fills) | PASS |
| k1 | accounting (row sums == victim fills) | PASS |
| k1 | rotations == floor(active/k) (10 vs 10) | PASS |
| k1 | flushed > 0 at every re-key (10/10) | PASS |
| k2 | accounting (row sums == victim fills) | PASS |
| k2 | rotations == floor(active/k) (4 vs 4) | PASS |
| k2 | flushed > 0 at every re-key (4/4) | PASS |
| k4 | accounting (row sums == victim fills) | PASS |
| k4 | rotations == floor(active/k) (2 vs 2) | PASS |
| k4 | flushed > 0 at every re-key (2/2) | PASS |
| k8 | accounting (row sums == victim fills) | PASS |
| k8 | rotations == floor(active/k) (1 vs 1) | PASS |
| k8 | flushed > 0 at every re-key (1/1) | PASS |
| k16 | accounting (row sums == victim fills) | PASS |
| k16 | rotations == floor(active/k) (0 vs 0) | PASS |
| k16 | flushed > 0 at every re-key (0/0) | PASS |
| k32 | accounting (row sums == victim fills) | PASS |
| k32 | rotations == floor(active/k) (0 vs 0) | PASS |
| k32 | flushed > 0 at every re-key (0/0) | PASS |
