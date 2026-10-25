# GPU TLB Side Channel: Architectural Simulation (ENCS5300)

This folder holds the modified **Akita** and **MGPUSim** simulators. They show a cross-tenant TLB side channel and the keyed re-mapping defense on a cycle-level GPU model. The results come from Chapter 7 of the ENCS5300 report (sections 7.5 to 7.8).

```
ENCS5300/
├── akita/                 # simulation framework; the TLB changes are here (mem/vm/tlb/)
├── mgpusim/               # GPU simulator; GPU config and experiment runners (samples/)
├── run_experiments.sh     # runs every experiment and saves the logs to results/
└── results/               # logs from the verification run (October 2026)
    ├── faithful/          # current branch: GF(2) hash, 64 KB pages, 1 MB regions
    ├── page-granular/     # older commits: modulo index, 4 KB pages
    └── live-rekey/        # live key rotation sweep (live-rekey branches), see its README
```

| Repo | Branch | Based on | Our fork | Original authors |
|---|---|---|---|---|
| akita | `phaseTwo` (same commit as `gpu-tlb-sidechannel`, `e0420c1c`) | sarchlab/akita tag `v3.0.0` | github.com/sarimurad/akita | github.com/MohammedSadeh/akita |
| mgpusim | `phaseTwo` (same commit as `gpu-tlb-sidechannel`, `15ec117a`) | sarchlab/mgpusim branch `v3` (`3a072b56`) | github.com/sarimurad/mgpusim | github.com/MohammedSadeh/mgpusim |

---

## 1. Setup

You only need Go. There is no CUDA, ROCm or GPU dependency. The code runs on Linux, WSL and macOS (including Apple silicon).

```bash
# Go 1.22 or newer (verified with go1.27.1 on WSL2)
#   Linux/WSL: download from https://go.dev/dl/ and add go/bin to PATH
#   macOS:     brew install go
go version

# akita/ and mgpusim/ MUST be siblings: mgpusim/go.mod contains
#   replace github.com/sarchlab/akita/v3 => ../akita
mkdir ENCS5300 && cd ENCS5300
git clone https://github.com/sarimurad/akita.git
git clone https://github.com/sarimurad/mgpusim.git
git -C akita   checkout phaseTwo
git -C mgpusim checkout phaseTwo
grep akita mgpusim/go.mod      # must show the replace line above
```

The first `go build` downloads the dependencies, which takes a minute or two.

## 2. Test the framework

```bash
cd akita && go test ./mem/vm/tlb/...
# ok  github.com/sarchlab/akita/v3/mem/vm/tlb
# ok  github.com/sarchlab/akita/v3/mem/vm/tlb/internal
```

These tests cover the GF(2) set-index hash (`hash_test.go`), the 1 MB region sets (`internal/region_set_test.go`), and the existing TLB specs.

Then run the simulator once as a smoke test:

```bash
cd mgpusim/samples/matrixmultiplication
go build && ./matrixmultiplication -timing -x=512 -y=512 -z=512
# >>> L2TLB evict: valid=0 invalid=4 crossPID=0 subFill=527  (sets=256 ways=8)
```

If you see the `>>> L2TLB evict:` line, the modified TLB is in use.

## 3. Run the experiments

### Option A: the script

```bash
./run_experiments.sh quick           # ~2 min: smoke test + Prime+Probe idle control
./run_experiments.sh faithful        # all current-branch experiments (report 7.6–7.8)
./run_experiments.sh page-granular   # older-commit experiments (report 7.5, 7.6 first rows)
./run_experiments.sh all
```

Each run writes `results/<config>/<name>.log` and prints its `>>>` lines. For `page-granular`, the script checks out the older commits as git worktrees in `.pg/`, so your main checkout is never changed.

### Option B: by hand

Run `go build` in a sample folder after **any** change to Akita or to `samples/runner/`.

**Counters.** Every run prints this line at exit:
`>>> L2TLB evict: valid=… invalid=… crossPID=… subFill=…`

| Counter | Meaning |
|---|---|
| `valid` | A live entry was evicted to make room (real LRU eviction) |
| `invalid` | An empty way was filled (cold fill) |
| `crossPID` | The evicted entry belonged to a different process than the one filling |
| `subFill` | A 64 KB sub-entry was filled inside a 1 MB region that already had a way (no eviction) |

**1. Capacity eviction** (page-granular config, see section 5)
```bash
cd mgpusim/samples/matrixmultiplication && go build
./matrixmultiplication -timing -x=1024 -y=1024 -z=1024
./matrixmultiplication -timing -x=2048 -y=1024 -z=1024
./matrixmultiplication -timing -x=4096 -y=1024 -z=1024
```

**2. Cross-tenant contention.** Run the control first: with one tenant, `crossPID` must be 0.
```bash
cd mgpusim/samples/twotenant && go build
./twotenant -timing -single -x=2048 -y=1024 -z=1024
./twotenant -timing -x=2048 -y=1024 -z=1024
```

**3. Prime+Probe recovery.** The attacker primes all 256 sets, the victim runs, then the attacker probes.
```bash
cd mgpusim/samples/primeprobe && go build
./primeprobe -timing -idle -rounds=1 -out=idle.csv               # control: CSV must be all zeros
./primeprobe -timing -rounds=1 -x=1024 -y=1024 -z=1024
./primeprobe -timing -rounds=1 -x=4096 -y=2048 -z=2048
```
The result is `raw-contention=N` in the `>>> rekeys=…` line. N is the number of attacker ways evicted across all sets, which the report calls "sets recovered" (contention is 1 per set, see section 6).

**4. Keyed prevention bound**
```bash
for R in 0 1 4 16 64; do
  ./primeprobe -timing -x=1024 -y=1024 -z=1024 -rekeys=$R | grep rekeys
done
```
`-rekeys` does **not** re-key during the run. It divides the measured contention by R + 1 (see section 6). All five runs simulate the same thing.

### Run times

Measured on WSL2 (8 threads, 3.7 GB RAM). Each run uses about one core and 0.3 to 0.65 GB of RAM, so two can run in parallel.

| Run | Time |
|---|---|
| 512³ smoke test | ~1.3 min |
| Prime+Probe idle control | < 1 s |
| Prime+Probe / re-key, victim 1024³ | ~17 min each |
| Capacity x=1024 / 2048 / 4096 (page-granular) | 17 / 34 / 66 min |
| twotenant single / two, 2048×1024×1024 (faithful) | 32 / 72 min |
| twotenant single / two, 2048×1024×1024 (page-granular) | 34 / 67 min |
| Prime+Probe, victim 4096×2048×2048 | PP_BIG_TIME |

Don't hide stderr when you loop over runs. A hung run looks the same as a silent one.

## 4. Results: report vs. this run

I re-ran every experiment from report Chapter 7 (handover section 9) on 2026‑10‑17. All runs are deterministic, and **every number matches the report exactly.**

| Experiment | Config | Run | Report | This run | Match | Log |
|---|---|---|---|---|---|---|
| Capacity eviction | Page-granular | x=1024 (y=z=1024) | valid 35, cold 2048 | valid 35, invalid 2048 | ✅ | [cap_1024](results/page-granular/cap_1024.log) |
| Capacity eviction | Page-granular | x=2048 | valid 2,820, cold 2048 | valid 2820, invalid 2048 | ✅ | [cap_2048](results/page-granular/cap_2048.log) |
| Capacity eviction | Page-granular | x=4096 | valid 10,688, cold 2048 | valid 10688, invalid 2048 | ✅ | [cap_4096](results/page-granular/cap_4096.log) |
| Cross-tenant | Page-granular | one tenant 2048×1024×1024 | crossPID 0 | crossPID 0 (valid 2820) | ✅ | [tt_single](results/page-granular/tt_single.log) |
| Cross-tenant | Page-granular | two tenants 2048×1024×1024 | crossPID 23,848, valid 44,679 | crossPID 23848, valid 44679 | ✅ | [tt_two](results/page-granular/tt_two.log) |
| Cross-tenant | Faithful | single tenant 512³ | valid 0, invalid 4, subFill 527 | valid 0, invalid 4, subFill 527 | ✅ | [mm512](results/faithful/mm512.log) |
| Cross-tenant | Faithful | single tenant 2048×1024×1024 | *(not in report)* | valid 0, invalid 14, crossPID 0 | n/a | [tt_single](results/faithful/tt_single.log) |
| Cross-tenant | Faithful | two tenants 2048×1024×1024 | valid 0, invalid 28, crossPID 0 | valid 0, invalid 28, crossPID 0 | ✅ | [tt_two](results/faithful/tt_two.log) |
| Prime+Probe | Faithful | idle control | 0 sets | 256/256 sets read 0 | ✅ | [pp_idle](results/faithful/pp_idle.log), [idle.csv](results/faithful/idle.csv) |
| Prime+Probe | Faithful | victim 1024³ | 10 sets = crossPID 10 | raw-contention 10, crossPID 10 | ✅ | [pp_vic](results/faithful/pp_vic.log) |
| Prime+Probe | Faithful | victim 4096×2048×2048 | 50 sets = crossPID 50 | PP_BIG_RESULT | PP_BIG_MATCH | [pp_vic_big](results/faithful/pp_vic_big.log) |
| Keyed bound | Faithful | R = 0 | 10.0 (measured) | 10.0 | ✅ | [rk_0](results/faithful/rk_0.log) |
| Keyed bound | Faithful | R = 1 | 5.0 (computed) | 5.0 | ✅ | [rk_1](results/faithful/rk_1.log) |
| Keyed bound | Faithful | R = 4 | 2.0 | 2.0 | ✅ | [rk_4](results/faithful/rk_4.log) |
| Keyed bound | Faithful | R = 16 | 0.6 | 0.6 | ✅ | [rk_16](results/faithful/rk_16.log) |
| Keyed bound | Faithful | R = 64 | 0.2 | 0.2 | ✅ | [rk_64](results/faithful/rk_64.log) |

How to read these:
- **Faithful, two tenants ≈ 0 is expected.** With 1 MB per entry, the TLB covers 256 × 8 × 1 MB = 2 GB. Two benign workloads using tens of MB never collide 8 deep in one set. The channel only appears when an attacker builds eviction sets on purpose, which is what Prime+Probe does.
- **The single-tenant 2048 run (invalid 14) is half of the two-tenant run (invalid 28),** as it should be: each tenant cold-fills its own regions.
- **The page-granular single-tenant run has the same valid count (2,820) as capacity x=2048,** because both run the same workload under the same configuration.

## 5. Which configuration produced which row

| Configuration | Set index | Page size | Entry holds | Commits |
|---|---|---|---|---|
| **Page-granular** | MGPUSim default modulo | 4 KB | one page per way | akita `908c5459` + mgpusim `cf4eb3f5` |
| **Faithful** (branch head) | Published GF(2) hash over VA[46:20] (+ XOR key) | 64 KB | one 1 MB region of 16 sub-entries | akita `e0420c1c` + mgpusim `15ec117a` |

The branch head only reproduces the faithful rows. To get the page-granular rows by hand:

```bash
git -C akita   worktree add --detach ../pg/akita   908c5459   # cross-PID counter, before the GF(2) hash (823c174d)
git -C mgpusim worktree add --detach ../pg/mgpusim cf4eb3f5   # 256x8 geometry, 16-way L1, cross-PID print, twotenant
cd ../pg/mgpusim/samples/matrixmultiplication && go build      # ../pg/akita is picked up by the replace line
```

The worktrees must also be siblings (`pg/akita` next to `pg/mgpusim`). Use git for this, not file copies. Copying `r9nanobuilder.go` variants by hand once led to two runs of the same configuration being compared as if they were different.

## 6. Known gaps and differences from the handover

- **`primeprobe -out` only writes a CSV in `-idle` mode.** With a victim, the per-set matrix is never filled or written, so `vic.csv` is not produced. The result is only the printed `raw-contention` total. (`summarize()` in `samples/primeprobe/main.go` is also never called.)
- **No "sets recovered" line is printed.** Read `raw-contention=N` instead. N equals the number of sets because a benign contiguous victim evicts one attacker way per touched set.
- **`-rekeys` is a computed bound, not a measurement.** The key is set once with `Rekey(0)` before the victim runs, and the printed value is `raw / (R + 1)`. Live re-keying needs round-structured stepping of the engine, because `r.Run()` runs the whole victim and then calls `atexit.Exit(0)`.
- **`subFill` (527 at 512³) is higher than the number of 64 KB pages touched (~60).** This is most likely duplicate fetches, because the miss buffer coalesces on exact address. It does not change which translations are resident.
- **The attacker is modelled at translation level.** It reads residency directly instead of timing a page walk, and probing never calls `Visit`, so LRU order is not disturbed.
- **MGPUSim models an AMD GCN3 GPU.** The TLB geometry is set to the NVIDIA reference (last level 256 × 8, L1 16-way). Compare results as baseline vs. modified, not as NVIDIA cycle counts. MGPUSim's `L2TLB` plays the role of the reference `L3-uTLB`.

## 7. Where the code is

**Akita, `mem/vm/tlb/`**

| File | What it does |
|---|---|
| `tlb.go` | GF(2) set index with XOR key and `Rekey(key)`; counters `EvictValid`, `EvictInvalid`, `EvictCrossPID`, `SubEntryFill`; region-aware fills |
| `builder.go` | `WithLog2RegionSize(n)` turns on region entries (0 = one page per way) |
| `internal/set.go` | `PageAt(wayID)` so eviction accounting can see the victim |
| `internal/region_set.go` | `RegionSet`: each way holds one 1 MB region of sixteen 64 KB sub-entries |
| `tlb_probe.go` | Attacker API: `BuildEvictionSet`, `Prime`, `ProbeResident`, `Contention`, `SetIDOf`, `NumSets`, `NumWays` |
| `hash_test.go`, `internal/region_set_test.go` | Tests for the hash and the region set |

**MGPUSim**

| File | What it does |
|---|---|
| `go.mod` | `replace github.com/sarchlab/akita/v3 => ../akita` |
| `samples/runner/r9nanobuilder.go` | Last level 256 × 8, 64 KB pages, `WithLog2RegionSize(20)`, prints the `>>> L2TLB evict` line at exit |
| `samples/runner/shaderarray.go` | L1 TLBs 16-way with 64 KB pages |
| `samples/runner/runner.go` | `Platform()` getter so runners can reach the TLB |
| `samples/twotenant/main.go` | Two matrix-multiply tenants on GPU 1; `-single` = control |
| `samples/primeprobe/main.go` | Prime+Probe attacker; `-idle` = control; `-rekeys` = analytical bound |

To see all changes: `git -C akita diff v3.0.0` and `git -C mgpusim diff 3a072b56`.

## 8. Gotchas

- **`r.Run()` never returns.** It ends with `atexit.Exit(0)`. Register any post-run code with `atexit.Register` *before* calling `r.Run()`.
- **Don't call `r.Engine().Run()` directly.** It bypasses the driver, so no kernels are dispatched and every counter reads 0.
- **Adding a method to the `Set` interface breaks the mock.** Update `mock_internal_test.go` and any spec that scripts its calls.
- **Use matrix multiply, not FIR, for capacity experiments.** A streaming workload touches each page once, so evictions never turn into re-misses.
- **zsh expands globs.** Quote patterns: `grep -rn "WithNumSets" --include="*.go" .`
