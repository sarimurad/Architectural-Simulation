#!/usr/bin/env python3
"""Board 3a (attack half): detection rate of the fused detector on the
architectural (MGPUSim) Prime+Probe attacker.

Classes the detector must separate (spec: BOARD3A_SPEC.md):
  label 0  benign: hypervisor-side victim-fill matrices (<name>_matrix.csv in the
           live-rekey runs, plus <name>_victim_fills.csv of the probe runs). These
           are the victim's fills, never the attacker's probe matrices.
  label 1  attack: the attacker's ACCESS footprint on the shared TLB. In
           liverekeyprobe/main.go the attacker calls Prime() and Contention() on
           one 8-way eviction set for every one of the 256 sets in every round
           (tlb_probe.go: Prime walks all ways of the set). So its per-round,
           per-set access level is 8 in every set: T[r, s] = 8 for r < active
           rounds (spec option 2). Co-residence with the victim does not change
           it: min(8 + victim, 8) = 8.

Detector inputs, mapped as in Board 3b:
  * Layer A reads workload metadata. MGPUSim's attacker imports no graphics
    memory, so provenance is not observed: A = 0 is the headline (conservative).
    A = 1 (the PoC threat model, attacker imports + pointer-chases) is reported
    alongside.
  * Layer B macro vector = [sets_touched (measured), compute, mem_traffic]; the
    last two are stipulated, as in the PoC: benign = AI-training (0.85, 0.60),
    attacker = the PoC's clean 'atk' class (0.14, 0.88), no macro-stealth.
  * Layer C and the honeypot read T directly.

Sensitivity (not the spec's label 1): a FILL-based defender counts only misses,
the same quantity the benign matrices are. The attacker's fills per round are
exactly its re-prime refills, i.e. the probe contention matrix (<name>_matrix.csv
of the probe runs). Scored too, and labelled as a sensitivity check.

Benign sets: 'primary' drops traces of 8 to 2*ROUNDS_PER_SLICE-1 rounds (the
v1-linear-repeat1 runs, 11-12 rounds). Below two slice periods Layer C's +/-1-bin
window around the slice frequency and its harmonics covers nearly the whole
spectrum, so C ~ 1 for any workload. 'all' keeps them and is reported too.

Threshold: the PoC's deployable point (FPR <= 5%) on its synthetic dataset, the
same one Board 3b used, plus the operating point refit on the measured set.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

BENIGN_NAMES = ["idle", "static", "k64", "k32", "k16", "k8", "k4", "k2", "k1"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--poc", type=Path, required=True)
    ap.add_argument("--benign-runs", type=Path, nargs="+", required=True,
                    help="live-rekey run folders holding <name>_matrix.csv (victim fills)")
    ap.add_argument("--probe-runs", type=Path, required=True,
                    help="live-rekey-probe run folder (<name>_rNN_summary.json, victim fills, probe matrix)")
    ap.add_argument("--out", type=Path, default=Path("results/board3a"))
    ap.add_argument("--n-seeds", type=int, default=24)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    sys.path.insert(0, str(args.poc.resolve()))
    import config  # noqa: E402
    from detect.fusion import fuse  # noqa: E402
    from detect.layer_a_provenance import provenance_score  # noqa: E402
    from detect.layer_c_rhythm import rhythm_score  # noqa: E402
    from evaluation.harness import build_dataset  # noqa: E402
    from evaluation.metrics import auc, latency_rounds, operating_point, roc  # noqa: E402

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    ways = config.L3_WAYS
    n_sets = config.L3_NUM_SETS

    # 1. PoC dataset: fits Layer B on legit samples, gives the deployable threshold.
    ds = build_dataset(n_seeds=args.n_seeds)
    hp, macro = ds["hp_obj"], ds["macro_model"]
    poc_auc = auc(ds["label"], ds["fuse"])
    poc_op = operating_point(ds["label"], ds["fuse"], max_fpr=0.05)
    thr = poc_op["threshold"]
    print(f"PoC check: fused AUC={poc_auc:.3f}, threshold(FPR<=5%)={thr:.3f}, TPR={poc_op['tpr']:.3f}")

    BENIGN_MAC = (0.85, 0.60)
    ATK_MAC = (0.14, 0.88)

    def score(T, a_flag, mac_tail):
        meta = ({"provenance": "gfx->compute-import", "pointer_chasing": True} if a_flag
                else {"provenance": None, "pointer_chasing": False})
        s = {"A": provenance_score(meta),
             "B": macro.score([float((T > 0).mean()), *mac_tail]),
             "C": rhythm_score(T), "honeypot": hp.score(T)}
        s["fuse"] = fuse(s)
        return s

    rows, atk_traces, fill_traces = [], [], []

    c_min = 2 * max(2, int(config.ROUNDS_PER_SLICE))

    def add(label, cls, source, run, view, T, s):
        rows.append({"label": label, "class": cls, "source": source, "run": run, "view": view,
                     "rounds": T.shape[0], "short_for_C": bool(8 <= T.shape[0] < c_min), "sets_touched_frac": round(float((T > 0).mean()), 4),
                     "dark_sets_hit": int((T[:, hp.dark] > 0).any(axis=0).sum()),
                     **{k: round(v, 4) for k, v in s.items()}, "alarm": bool(s["fuse"] >= thr)})

    # 2. Benign (label 0): victim fills, raw and steered views (as in Board 3b).
    benign_files = [(d.parent.name, n, d / f"{n}_matrix.csv") for d in args.benign_runs for n in BENIGN_NAMES]
    probe_sums = sorted(args.probe_runs.glob("*_summary.json"))
    benign_files += [("probe-victim-fills", p.name[:-len("_summary.json")],
                      args.probe_runs / p.name.replace("_summary.json", "_victim_fills.csv")) for p in probe_sums]
    for source, name, f in benign_files:
        if not f.exists():
            print(f"missing {f}, skipped")
            continue
        fills = np.loadtxt(f, delimiter=",", dtype=np.int64, ndmin=2)
        T_raw = np.minimum(fills, ways).astype(np.int16)
        T_steer = T_raw.copy()
        T_steer[:, hp.dark] = 0
        for view, T in (("raw", T_raw), ("steered", T_steer)):
            add(0, "benign", source, name, view, T, score(T, False, BENIGN_MAC))

    # 3. Attack (label 1): one access-footprint trace per probe run, length = its
    #    active rounds. Sensitivity: the attacker's fill footprint (probe matrix).
    for p in probe_sums:
        summ = json.loads(p.read_text())
        name = p.name[:-len("_summary.json")]
        if summ["idle"] or summ["active_rounds"] == 0:
            continue
        T = np.full((summ["active_rounds"], n_sets), ways, dtype=np.int16)
        atk_traces.append(T)
        for a_flag in (False, True):
            add(1, "attack-access", "derived (spec option 2)", name, f"A={int(a_flag)}", T,
                score(T, a_flag, ATK_MAC))
        P = np.loadtxt(args.probe_runs / f"{name}_matrix.csv", delimiter=",", dtype=np.int64, ndmin=2)
        P = np.minimum(P, ways).astype(np.int16)
        fill_traces.append(P)
        add(1, "attack-fills (sensitivity)", "probe contention matrix", name, "A=0", P,
            score(P, False, ATK_MAC))

    df = pd.DataFrame(rows)
    df.to_csv(args.out / "board3a_scores.csv", index=False)

    # 4. Metrics per labeled set: benign view x attacker variant.
    def prefix_fn(a_flag):
        return lambda T: score(T, a_flag, ATK_MAC)["fuse"]

    variants = [("access, A=0 (headline)", "attack-access", "A=0", atk_traces, False),
                ("access, A=1", "attack-access", "A=1", atk_traces, True),
                ("fills, A=0 (sensitivity)", "attack-fills (sensitivity)", "A=0", fill_traces, False)]
    met, rocs = [], {}
    for bset, bview in [(b, v) for b in ("primary", "all") for v in ("raw", "steered")]:
        neg = df[(df.label == 0) & (df.view == bview)]
        if bset == "primary":
            neg = neg[~neg.short_for_C]
        for vname, cls, aview, traces, a_flag in variants:
            pos = df[(df["class"] == cls) & (df.view == aview)]
            y = np.r_[np.zeros(len(neg)), np.ones(len(pos))]
            sc = np.r_[neg.fuse.values, pos.fuse.values]
            op = operating_point(y, sc, max_fpr=0.05)
            lat5 = latency_rounds(prefix_fn(a_flag), traces, thr)
            lat1 = latency_rounds(prefix_fn(a_flag), traces, thr, step=1, min_rounds=1)
            never = [l for l, t in zip(lat1, traces) if l == t.shape[0] and prefix_fn(a_flag)(t) < thr]
            met.append({"benign_set": bset, "benign_view": bview, "attacker": vname, "n_benign": len(neg), "n_attack": len(pos),
                        "auc": round(auc(y, sc), 4),
                        "tpr_at_5fpr": round(op["tpr"], 4), "fpr_at_op": round(op["fpr"], 4),
                        "thr_at_op": round(op["threshold"], 4),
                        "tpr_at_poc_thr": round(float((pos.fuse >= thr).mean()), 4),
                        "fpr_at_poc_thr": round(float((neg.fuse >= thr).mean()), 4),
                        "latency_median_step5": float(np.median(lat5)),
                        "latency_median_step1": float(np.median(lat1)),
                        "latency_max_step1": int(np.max(lat1)),
                        "never_alarmed": len(never)})
            rocs[(bset, bview, vname)] = roc(y, sc)
    mdf = pd.DataFrame(met)
    mdf.to_csv(args.out / "board3a_metrics.csv", index=False)
    (args.out / "board3a_metrics.json").write_text(json.dumps(
        {"poc_auc": poc_auc, "poc_threshold": thr, "poc_tpr": poc_op["tpr"], "metrics": met}, indent=2))

    # 5. Markdown.
    def layer_means(sel):
        return {k: float(sel[k].mean()) for k in ("A", "B", "C", "honeypot", "fuse")}
    md = ["# Board 3a (attack half): fused detector on the architectural attacker", "",
          f"PoC (synthetic, {args.n_seeds} seeds/class): fused AUC = {poc_auc:.3f}; deployable threshold "
          f"(FPR <= 5%) = **{thr:.3f}**, the same threshold as Board 3b.",
          f"Honeypot dark sets: {hp.dark.tolist()}.", "",
          "Label 0 = victim-fill matrices (live-rekey v1 + v2, probe-run victim fills). "
          "Label 1 = attacker access footprint, T[r,s] = 8 for every set and active round "
          "(spec option 2; matches `Prime` on all 256 eviction sets each round in liverekeyprobe).", "",
          "## Metrics", "",
          f"Primary benign set excludes traces of 8-{c_min - 1} rounds (v1-linear-repeat1, 11-12 rounds), "
          "where Layer C is ~1 for any workload; 'all' includes them.", "",
          "| benign set | benign view | attacker | n0 | n1 | AUC | TPR @5% FPR | TPR @ PoC thr | FPR @ PoC thr | latency (step 5) | latency (step 1) |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in met:
        md.append(f"| {m['benign_set']} | {m['benign_view']} | {m['attacker']} | {m['n_benign']} | {m['n_attack']} | {m['auc']:.3f} | "
                  f"{m['tpr_at_5fpr']:.3f} | {m['tpr_at_poc_thr']:.3f} | {m['fpr_at_poc_thr']:.3f} | "
                  f"{m['latency_median_step5']:.0f} | {m['latency_median_step1']:.0f} |")
    md += ["", "Latency = median rounds until the fused prefix score first reaches the PoC threshold "
           "(`metrics.latency_rounds`; step 5 is its default granularity, step 1 the exact round).", "",
           "## Mean layer scores", "", "| class | view | A | B | C | honeypot | fused |", "|---|---|---|---|---|---|---|"]
    for (cls, view), sel in df.groupby(["class", "view"]):
        s = layer_means(sel)
        md.append(f"| {cls} | {view} | {s['A']:.2f} | {s['B']:.2f} | {s['C']:.2f} | {s['honeypot']:.3f} | {s['fuse']:.3f} |")
    ben = df[df.label == 0]
    prim = ben[~ben.short_for_C]
    md += ["", f"Benign false alarms at the PoC threshold: {int(prim.alarm.sum())}/{len(prim)} primary "
           f"(raw + steered, idle included); {int(ben.alarm.sum())}/{len(ben)} with the short v1 traces, "
           f"all of which are short ones ({int(ben[ben.short_for_C].alarm.sum())}/{int(ben.short_for_C.sum())}).",
           "", "The fills sensitivity latency is not meaningful: short prefixes hit the same Layer C "
           "artifact, so its early crossings are not evidence of detection."]
    (args.out / "board3a_results.md").write_text("\n".join(md) + "\n")

    # 6. Figures: ROC (measured vs PoC synthetic) and per-trace fused scores.
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(13, 5), constrained_layout=True)
    pf, pt, _ = roc(ds["label"], ds["fuse"])
    ax.plot(pf, pt, color="#8A8D94", lw=2, ls="--",
            label=f"PoC synthetic, incl. adaptive attacker (AUC {poc_auc:.3f})")
    # Headline drawn last and wider so the identical-shape sensitivity curve cannot hide it.
    styles = {"fills, A=0 (sensitivity)": ("#B4500C", ":", 2, 2),
              "access, A=0 (headline)": ("#1F4FB8", "-", 4, 3)}
    for vname, (col, ls, lw, z) in styles.items():
        f_, t_, _ = rocs[("primary", "raw", vname)]
        a = mdf[(mdf.benign_set == "primary") & (mdf.benign_view == "raw") & (mdf.attacker == vname)].auc.iloc[0]
        ax.plot(f_, t_, color=col, lw=lw, ls=ls, zorder=z, label=f"measured, {vname} (AUC {a:.3f})")
    ax.axvline(0.05, color="#15171C", lw=1, ls=":")
    ax.text(0.06, 0.04, "5% FPR", fontsize=9, color="#15171C")
    ax.set_xlim(-0.01, 1.01); ax.set_ylim(-0.01, 1.02)
    ax.set_xlabel("false-positive rate"); ax.set_ylabel("true-positive rate")
    ax.set_title("ROC: benign victim fills (primary, raw) vs attacker")
    ax.legend(fontsize=8.5, loc="lower right"); ax.grid(alpha=.25)

    ben_p = df[(df.label == 0) & ~df.short_for_C]
    groups = [("benign raw", ben_p[ben_p.view == "raw"], "#8A8D94", "o"),
              ("benign steered", ben_p[ben_p.view == "steered"], "#8A8D94", "^"),
              ("attack access A=0", df[(df["class"] == "attack-access") & (df.view == "A=0")], "#1F4FB8", "o"),
              ("attack access A=1", df[(df["class"] == "attack-access") & (df.view == "A=1")], "#1F4FB8", "^"),
              ("attack fills (sens.)", df[df["class"] == "attack-fills (sensitivity)"], "#B4500C", "s")]
    rng = np.random.default_rng(0)
    for i, (lab, sel, col, mk) in enumerate(groups):
        ax2.scatter(i + rng.uniform(-0.15, 0.15, len(sel)), sel.fuse, color=col, marker=mk, s=40,
                    edgecolor="white", linewidth=0.8, zorder=3)
    ax2.axhline(thr, color="#B4500C", ls="--", lw=1.2)
    ax2.text(1.5, thr + 0.015, f"alarm threshold {thr:.3f}", color="#B4500C", ha="center", fontsize=9)
    ax2.set_xticks(range(len(groups))); ax2.set_xticklabels([g[0] for g in groups], fontsize=9)
    ax2.set_ylim(0, 1); ax2.set_ylabel("fused score"); ax2.grid(axis="y", alpha=.25)
    ax2.set_title("Fused score per trace")
    fig.suptitle("Board 3a: fused detector on the clean architectural attacker (MGPUSim)", fontsize=13)
    fig.savefig(args.out / "board3a_roc.png", dpi=150, facecolor="white")

    print(df.groupby(["class", "view"])[["A", "B", "C", "honeypot", "fuse"]].mean().round(3).to_string())
    print(mdf.to_string(index=False))


if __name__ == "__main__":
    main()
