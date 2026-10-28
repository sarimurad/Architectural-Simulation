# Board 3a: detection rate on the architectural attacker

## Finding

On the clean architectural attacker the fused detector separates attack from benign
perfectly: **AUC = 1.000, TPR = 1.000 at 5% FPR, and an alarm on the first round**
(median latency 1 round at exact resolution; 5 rounds at `latency_rounds`' default
granularity of 5, which is its first evaluated prefix). It does so at the same deployable
threshold Board 3b used (0.391), with 0/38 benign false alarms (raw and steered views,
idle included). The attacker's fused score is 0.500 with no provenance signal (A = 0) and
0.650 with it (A = 1), against a benign maximum of 0.364. This is the **easy case**. The
MGPUSim attacker is a clean sweep: it primes and probes all 256 sets, 8 ways each, every
round, with no jitter, no dark-set evasion and no macro-stealth. The alarm comes from the
honeypot (every dark set at full contention, score 1.0) and Layer B (measured set coverage
1.0; B stays at ~0.93–1.0 even with benign-looking stipulated telemetry, so the fused score
stays ≥ 0.486). It does **not** come from Layer C. The architectural attacker's access
timeline is flat, with the same level every round, so Layer C scores 0: MGPUSim runs the
tenants concurrently and has no vGPU time slicing for the attacker to lock onto. The
architectural model therefore validates detection against the clean attacker only. The
report's hard results, the adaptive attacker (jitter + dark-set evasion + macro-stealth)
that evades the software detector, stay behavioural-simulation only, because the
architectural attacker is not adaptive. These numbers do not validate detection against it.

## Method

| | source | n |
|---|---|---|
| label 0 (benign) | victim-fill matrices: `live-rekey/v2-affine-repeat8/runs/*_matrix.csv` and `live-rekey-probe/runs/*_victim_fills.csv`, T = min(fills, 8), raw and steered views | 19 traces × 2 views (primary set) |
| label 1 (attack) | attacker access footprint, spec option 2: T[r,s] = 8 for all 256 sets and every active round of each probe run (75–79 rounds) | 8 traces |

Option 2 is not an approximation here. `liverekeyprobe/main.go` calls `Prime` (which walks
all ways, `akita/mem/vm/tlb/tlb_probe.go`) and `Contention` on one 8-way eviction set per
set in every round, so the attacker's per-set access level is 8 everywhere. Adding the
co-resident victim does not change it (min(8 + v, 8) = 8). The 8 traces differ only in
length, so they are not independent seeds.

Detector and threshold: `analysis/board3a_attack_detect.py`, reusing the PoC's
`detect/` layers and `evaluation/metrics.py` (`auc`, `operating_point`, `latency_rounds`).
Layer B's compute/mem inputs are stipulated as in the PoC: benign = AI-training
(0.85, 0.60), attacker = the PoC's clean `atk` class (0.14, 0.88).

## Caveats found while running it

1. **Short traces fool Layer C.** The `v1-linear-repeat1` traces (11–12 rounds, below one
   20-round slice period) give C ≈ 1 for the benign victim, because the ±1-bin window
   around the slice frequency and its harmonics covers nearly the whole spectrum. All 14
   of their raw+steered scores alarm (fused 0.418–0.457). They are excluded from the
   primary set (rule: 8 to 39 rounds), and the `all` rows in `board3a_metrics.csv`
   include them: AUC stays 1.000 and TPR at 5% FPR stays 1.000, but FPR at the PoC
   threshold is 0.269.
2. **Fill-based defender (sensitivity).** The benign class is fills (misses), while the
   spec's label 1 is accesses. A defender that counts only fills would see the attacker's
   re-prime refills, which equal the probe contention matrix. Scored that way, the
   attacker averages 0.393 fused (C = 0.61, honeypot ≈ 0): AUC 1.000 against the primary
   set (separated mainly by Layer B), but only 2/8 cross the PoC threshold. Its latency
   numbers are not meaningful because short prefixes hit caveat 1. So the headline holds
   for an access-counting defender, and it is marginal for a fill-counting one.
3. **PoC version.** Two copies of the PoC exist. Only `Graduation-Project-main` (the
   calibrated, harder dataset: AUC 0.935, threshold 0.391) reproduces
   `results/board3-benign/board3_results.csv` byte-for-byte, so it is the one used. The
   other copy (`GP_PoC-main/gpu-tlb-defense-poc`) gives threshold 0.164, and under it
   Board 3b would alarm on 8/8 benign runs.

## Reproduce

```bash
.venv/bin/pip install scikit-learn   # PoC dependency (Layer B, metrics)
.venv/bin/python analysis/board3a_attack_detect.py --poc <Graduation-Project-main> \
  --benign-runs results/live-rekey/v1-linear-repeat1/runs results/live-rekey/v2-affine-repeat8/runs \
  --probe-runs results/live-rekey-probe/runs --out results/board3a
```

Outputs: `board3a_scores.csv` (per-trace labelled layer and fused scores),
`board3a_metrics.csv`/`.json` (AUC, TPR at 5% FPR, TPR/FPR at the PoC threshold,
latency), `board3a_results.md`, `board3a_roc.png`.
