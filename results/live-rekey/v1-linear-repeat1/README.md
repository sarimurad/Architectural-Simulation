# Live key rotation (Board 01)

Results of `mgpusim/samples/liverekey` on the `live-rekey` branches
(akita `8d761936`, mgpusim `live-rekey`). Victim: 1024³ matrix multiply on GPU 1,
round = 177,984 cycles (177.984 µs at 1 GHz), seed 1234. Sweep run 2026-10-23.

```
live-rekey/
├── baseline/   # Step 1: Chapter 7 primeprobe re-run on the patched Akita
├── runs/       # one run per setting: <name>.log, _matrix.csv, _epochs.csv, _summary.json
└── analysis/   # liverekey_results.md/.csv, liverekey_tradeoff.png, <name>.npz
```

Regenerate with `mgpusim/samples/liverekey/run_sweep.sh` (writes here by default).

## What is measured

The matrices are **hypervisor-side victim fills per L2 TLB set** (from
`FillsByPIDSet`), one row per round. They are **not** attacker probe contention,
so the "Recoverable" column of Table 7.4 is still analytical. Full table and
checks: [analysis/liverekey_results.md](analysis/liverekey_results.md).

| k | Rotations | Fills | Aligned recovery (fills) | Cosine vs static | Extra walks | Sim time change |
|---|---|---|---|---|---|---|
| 0 (static) | 0 | 2083 | 1.000 | 1.000 | 0 % | 0 % |
| 1 | 10 | 6257 | 0.364 | 0.066 | +200.4 % | +2.50 % |
| 2 | 4 | 4589 | 0.377 | 0.215 | +120.3 % | −0.29 % |
| 4 | 2 | 3528 | 0.533 | 0.364 | +69.4 % | +1.80 % |
| 8 | 1 | 2903 | 1.086 | 0.860 | +39.4 % | +0.39 % |
| 16 | 0 | 2083 | 1.000 | 1.000 | 0 % | 0 % |
| 32 | 0 | 2083 | 1.000 | 1.000 | 0 % | 0 % |

## Acceptance checks

| Check | Result |
|---|---|
| `go test ./mem/vm/tlb/...` (incl. Ginkgo suite) | PASS |
| Idle control matrix all zero | PASS (real run; the TLB never ticks, so 1 zero row) |
| Static run reproduces Table 7.3 (`raw-contention=10`) | PASS for Chapter 7 `primeprobe` on the patched Akita ([baseline/vic1024.log](../baseline/vic1024.log)). Not applicable to `liverekey`: its `raw_total` is victim fills |
| Per-round accounting | PASS: row sums equal the victim's total fills in every run. Cross-PID check not applicable (no attacker tenant) |
| Rotations = floor(active rounds / k) | PASS, all runs |
| Flushed entries > 0 at every re-key | PASS, all runs |
| Deterministic | PASS (identical CSVs on a repeated 256³ run) |

## Caveats

- **k = 16 and 32 never re-key.** The 1024³ victim is active for only 9–10
  rounds, so these runs are identical to the static run. Testing k ≥ 16 needs a
  longer victim or shorter rounds.
- **Region 0 never moves.** The keyed map is linear over VA[46:20] with no
  constant term, so the first 1 MB region maps to set 0 under every key. At
  256³ the whole victim sits in region 0 and re-keying has no effect.
- **k = 8 aligned recovery is above 1.** Re-keying adds fills (39 % more), and
  some of them land in F0 sets again, so this ratio is not a fraction of the
  static signal.
- Sim time changes are within ±2.5 % and not monotonic in k.
