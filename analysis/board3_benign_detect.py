#!/usr/bin/env python3
"""Board 3 (benign half): run the fused detector on MEASURED MGPUSim traces.

Questions answered, with no attacker involved:
  1. False positives: does the Chapter 5/8 fused detector raise an alarm on a
     real, executed matmul victim (instead of a synthetic legitimate workload)?
  2. Does live re-keying itself look suspicious? Each re-key forces a refill
     burst every k rounds, which could trip Layer C (rhythm) or the honeypot.

Inputs
  --poc   path to the Python PoC (folder holding config.py, detect/, evaluation/)
  --runs  folder with the live-rekey runs (<name>_matrix.csv), e.g.
          results/live-rekey/v2-affine-repeat8/runs
Outputs (in --out): board3_results.csv, board3_results.md, board3_scores.png,
          board3_spectrum.png

Mapping from measured data to detector input (stated in the report):
  * Trace T[r, s] = min(victim fills in set s during round r, 8). The detectors
    read a per-round, per-set activity level in 0..8 (8 ways), so fills are
    clipped at the associativity.
  * Layer A reads workload metadata: the matmul victim does not import graphics
    memory, so provenance = None (measured fact about the workload).
  * Layer B's macro vector is [sets_touched, compute, mem_traffic]. sets_touched
    is measured from T; compute and mem_traffic are NOT observable from the TLB
    and are set to the PoC's stipulated AI-training means (0.85, 0.60), exactly
    as the PoC itself does. Layer B is therefore partly modelled.
  * Honeypot: MGPUSim has no allocator steering, so the victim may land on dark
    sets. Both views are reported: 'raw' (no steering, as simulated) and
    'steered' (dark sets zeroed, i.e. the hypervisor keeps legit tenants off
    them, as the PoC design assumes).

Operating threshold: the PoC's own deployable point (FPR <= 5%) computed on the
PoC's synthetic dataset (seed 1234), so these real traces are judged by the
same alarm threshold the report uses.
"""
import argparse
import sys
from pathlib import Path

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--poc", type=Path, required=True)
    ap.add_argument("--runs", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("board3_out"))
    ap.add_argument("--n-seeds", type=int, default=24,
                    help="PoC dataset size per class used to fit Layer B and the threshold")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    sys.path.insert(0, str(args.poc.resolve()))
    import config  # noqa: E402
    from detect.fusion import fuse  # noqa: E402
    from detect.layer_a_provenance import provenance_score  # noqa: E402
    from detect.layer_c_rhythm import rhythm_score  # noqa: E402
    from evaluation.harness import build_dataset  # noqa: E402
    from evaluation.metrics import auc, operating_point  # noqa: E402

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    ways = config.L3_WAYS

    # 1. Rebuild the PoC dataset: fits Layer B on legit samples and gives the
    #    deployable threshold. Also a sanity check that the PoC still reproduces.
    ds = build_dataset(n_seeds=args.n_seeds)
    hp, macro = ds["hp_obj"], ds["macro_model"]
    poc_auc = auc(ds["label"], ds["fuse"])
    op = operating_point(ds["label"], ds["fuse"], max_fpr=0.05)
    thr = op["threshold"]
    legit = ds["label"] == 0
    poc_fpr = float((ds["fuse"][legit] >= thr).mean())
    print(f"PoC check: fused AUC={poc_auc:.3f}, threshold(FPR<=5%)={thr:.3f}, "
          f"TPR={op['tpr']:.3f}, legit FPR={poc_fpr:.3f}")
    print(f"honeypot dark sets: {hp.dark.tolist()}")

    # Synthetic legit score ranges, for comparison.
    syn = {}
    for v in ("ai", "rendering", "idle"):
        sel = ds["variant"] == v
        syn[v] = {k: float(np.mean(ds[k][sel])) for k in ("A", "B", "C", "honeypot", "fuse")}

    # 2. Score each measured run.
    names = ["idle", "static", "k64", "k32", "k16", "k8", "k4", "k2", "k1"]
    rows, spectra = [], {}
    for name in names:
        f = args.runs / f"{name}_matrix.csv"
        if not f.exists():
            print(f"missing {f}, skipped")
            continue
        fills = np.loadtxt(f, delimiter=",", dtype=np.int64, ndmin=2)
        T_raw = np.minimum(fills, ways).astype(np.int16)
        T_steer = T_raw.copy()
        T_steer[:, hp.dark] = 0
        meta = {"provenance": None, "pointer_chasing": False}
        for view, T in (("raw", T_raw), ("steered", T_steer)):
            mac = [float((T > 0).mean()), 0.85, 0.60]
            s = {"A": provenance_score(meta), "B": macro.score(mac),
                 "C": rhythm_score(T), "honeypot": hp.score(T)}
            s["fuse"] = fuse(s)
            rows.append({
                "run": name, "view": view,
                "k": 0 if name in ("idle", "static") else int(name[1:]),
                "rounds": T.shape[0],
                "sets_touched_frac": round(mac[0], 4),
                "dark_sets_hit": int((T_raw[:, hp.dark] > 0).any(axis=0).sum()),
                **{k: round(v, 4) for k, v in s.items()},
                "alarm": bool(s["fuse"] >= thr),
            })
        # Row-mean spectrum (what Layer C looks at).
        x = T_raw.sum(axis=1).astype(float)
        x = x - x.mean()
        spectra[name] = np.abs(np.fft.rfft(x)) ** 2 if x.size > 1 else np.zeros(1)

    df = pd.DataFrame(rows)
    df.to_csv(args.out / "board3_results.csv", index=False)

    # 3. Markdown report.
    md = ["# Board 3 (benign half): fused detector on measured MGPUSim traces", "",
          f"PoC sanity check (synthetic dataset, {args.n_seeds} seeds/class): fused AUC = "
          f"{poc_auc:.3f}; deployable threshold (FPR <= 5%) = **{thr:.3f}** "
          f"(TPR {op['tpr']:.3f}, legit FPR {poc_fpr:.3f}).",
          f"Honeypot dark sets (seed {config.SEED}): {hp.dark.tolist()}.", "",
          "Victim: 1024³ matmul ×8 (one tenant, no attacker). 'raw' = as simulated; "
          "'steered' = dark sets zeroed (the hypervisor keeps legit tenants off them).", "",
          "| run | k | view | rounds | sets touched | dark sets hit | A | B | C | honeypot | fused | alarm |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['run']} | {r['k']} | {r['view']} | {r['rounds']} | {r['sets_touched_frac']:.3f} | "
                  f"{r['dark_sets_hit']} | {r['A']:.2f} | {r['B']:.2f} | {r['C']:.2f} | "
                  f"{r['honeypot']:.3f} | {r['fuse']:.3f} | {'**ALARM**' if r['alarm'] else 'no'} |")
    md += ["", "Synthetic legitimate classes from the PoC (mean scores), for comparison:", "",
           "| class | A | B | C | honeypot | fused |", "|---|---|---|---|---|---|"]
    for v, s in syn.items():
        md.append(f"| {v} | {s['A']:.2f} | {s['B']:.2f} | {s['C']:.2f} | {s['honeypot']:.3f} | {s['fuse']:.3f} |")
    n_alarm_raw = int(df[(df.view == "raw") & (df.run != "idle")].alarm.sum())
    n_alarm_st = int(df[(df.view == "steered") & (df.run != "idle")].alarm.sum())
    n_runs = int(((df.view == "raw") & (df.run != "idle")).sum())
    md += ["", f"**False alarms:** {n_alarm_raw}/{n_runs} runs (raw), "
           f"{n_alarm_st}/{n_runs} runs (steered).",
           "", "Limits: one benign workload type; 75 rounds per trace (the PoC uses 500); "
           "Layer B compute/mem features are stipulated, not measured."]
    (args.out / "board3_results.md").write_text("\n".join(md) + "\n")

    # 4. Figures.
    order = [n for n in names if n in set(df.run)]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), sharey=True, constrained_layout=True)
    colors = {"A": "#8A8D94", "B": "#B9C8EC", "C": "#1F4FB8", "honeypot": "#B4500C", "fuse": "#15171C"}
    for ax, view in zip(axes, ("raw", "steered")):
        sub = df[df.view == view].set_index("run").loc[order]
        xs = np.arange(len(order))
        w = 0.16
        for i, key in enumerate(("A", "B", "C", "honeypot", "fuse")):
            ax.bar(xs + (i - 2) * w, sub[key], w, label=key if view == "raw" else None, color=colors[key])
        ax.axhline(thr, color="#B4500C", ls="--", lw=1.2)
        ax.text(len(order) - 0.6, thr + 0.02, f"alarm threshold {thr:.2f}", color="#B4500C",
                ha="right", fontsize=9)
        ax.set_xticks(xs)
        ax.set_xticklabels(order)
        ax.set_title(f"{view}: " + ("as simulated" if view == "raw" else "dark sets kept clear"))
        ax.set_ylim(0, 1)
        ax.grid(axis="y", alpha=.25)
    axes[0].set_ylabel("detector score")
    axes[0].legend(ncol=5, fontsize=9, loc="upper left")
    fig.suptitle("Fused detector on measured benign traces (1024³ matmul ×8)", fontsize=13)
    fig.savefig(args.out / "board3_scores.png", dpi=150, facecolor="white")

    fig2, ax2 = plt.subplots(figsize=(8, 4.2), constrained_layout=True)
    period = max(2, int(config.ROUNDS_PER_SLICE))
    for name, col in (("static", "#8A8D94"), ("k16", "#1F4FB8"), ("k8", "#B4500C")):
        if name in spectra:
            sp = spectra[name]
            n = (len(sp) - 1) * 2
            freq = np.arange(len(sp)) / max(n, 1)
            ax2.plot(freq[1:], sp[1:] / max(sp[1:].max(), 1e-9), label=name, color=col)
    ax2.axvline(1 / period, color="#15171C", ls=":", lw=1)
    ax2.text(1 / period + 0.005, 0.92, f"slice frequency (1/{period} rounds)", fontsize=9)
    ax2.set_xlabel("frequency (cycles per round)")
    ax2.set_ylabel("normalised power")
    ax2.set_title("What Layer C sees: row-sum spectrum of the measured traces")
    ax2.legend()
    fig2.savefig(args.out / "board3_spectrum.png", dpi=150, facecolor="white")

    print(df.to_string(index=False))
    print(f"false alarms: raw {n_alarm_raw}/{n_runs}, steered {n_alarm_st}/{n_runs}")


if __name__ == "__main__":
    main()
