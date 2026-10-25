# Live re-key results

**Measured.** Every value in the first table comes from a simulator run
(victim 1024x1024x1024 matrix multiply, kernel repeated 8x, 73 active rounds in the static run).
The matrices are hypervisor-side victim fills per L2 TLB set, not attacker
probe contention, so `aligned_recovery_fills` is the share of the victim's fills
that still land in the static-run footprint F0. It is not the same quantity as
the "Recoverable" column of Table 7.4. `aligned_share` is the bounded
version: the fraction of that run's own fills still inside F0.

| rekey_every | active_rounds | rotations | raw_total_fills | aligned_share | aligned_recovery_fills | fingerprint_cosine | extra_walks_pct | sim_time_change_pct | flushed_entries |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 73 | 0 | 2104 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 0 |
| 1 | 77 | 77 | 50009 | 0.0572 | 1.3603 | 0.1487 | 2276.8536 | 6.1801 | 427 |
| 2 | 74 | 37 | 36188 | 0.0458 | 0.7871 | 0.1022 | 1619.9620 | 2.2830 | 250 |
| 4 | 74 | 18 | 28072 | 0.0866 | 1.1559 | 0.2234 | 1234.2205 | 2.2969 | 152 |
| 8 | 73 | 9 | 18493 | 0.1645 | 1.4463 | 0.3746 | 778.9449 | 1.0760 | 89 |
| **16** | **73** | **4** | **10426** | **0.2492** | **1.2348** | **0.4959** | **395.5323** | **1.0658** | **40** |
| 32 | 73 | 2 | 6266 | 0.3339 | 0.9943 | 0.5773 | 197.8137 | 0.9789 | 20 |
| 64 | 73 | 1 | 4185 | 0.5027 | 1.0000 | 0.7073 | 98.9068 | 0.0199 | 10 |

Bold row: k = 16, the report's operating point.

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
| k1 | rotations == floor(active/k) (77 vs 77) | PASS |
| k1 | rekeyed rows == rotations (77 vs 77) | PASS |
| k1 | flushed > 0 at every re-key while victim active (77 flushed, 0 with no fills since last re-key, of 77) | PASS |
| k2 | accounting (row sums == victim fills) | PASS |
| k2 | rotations == floor(active/k) (37 vs 37) | PASS |
| k2 | rekeyed rows == rotations (37 vs 37) | PASS |
| k2 | flushed > 0 at every re-key while victim active (37 flushed, 0 with no fills since last re-key, of 37) | PASS |
| k4 | accounting (row sums == victim fills) | PASS |
| k4 | rotations == floor(active/k) (18 vs 18) | PASS |
| k4 | rekeyed rows == rotations (18 vs 18) | PASS |
| k4 | flushed > 0 at every re-key while victim active (18 flushed, 0 with no fills since last re-key, of 18) | PASS |
| k8 | accounting (row sums == victim fills) | PASS |
| k8 | rotations == floor(active/k) (9 vs 9) | PASS |
| k8 | rekeyed rows == rotations (9 vs 9) | PASS |
| k8 | flushed > 0 at every re-key while victim active (9 flushed, 0 with no fills since last re-key, of 9) | PASS |
| k16 | accounting (row sums == victim fills) | PASS |
| k16 | rotations == floor(active/k) (4 vs 4) | PASS |
| k16 | rekeyed rows == rotations (4 vs 4) | PASS |
| k16 | flushed > 0 at every re-key while victim active (4 flushed, 0 with no fills since last re-key, of 4) | PASS |
| k32 | accounting (row sums == victim fills) | PASS |
| k32 | rotations == floor(active/k) (2 vs 2) | PASS |
| k32 | rekeyed rows == rotations (2 vs 2) | PASS |
| k32 | flushed > 0 at every re-key while victim active (2 flushed, 0 with no fills since last re-key, of 2) | PASS |
| k64 | accounting (row sums == victim fills) | PASS |
| k64 | rotations == floor(active/k) (1 vs 1) | PASS |
| k64 | rekeyed rows == rotations (1 vs 1) | PASS |
| k64 | flushed > 0 at every re-key while victim active (1 flushed, 0 with no fills since last re-key, of 1) | PASS |
