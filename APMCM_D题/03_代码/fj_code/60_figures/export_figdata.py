# -*- coding: utf-8 -*-
"""Export the drawing data of seven paper figures to CSV for the MATLAB scripts.

Division of labour (deliberate, so that two implementations cannot produce two numbers):
- computation in Python (this script): model fit, out-of-fold predictions, metric aggregation, all reusing the existing code and artifacts of T07/T08/T11.
- drawing in MATLAB (`code/60_figures/matlab/*.m`): reads only the CSV written here and computes no statistic of its own.

Output directory: data/processed/figdata/
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "30_models"))
from qubo_surrogate import QUBOSurrogate, load_descriptors  # noqa: E402
from sklearn.model_selection import GroupKFold  # noqa: E402

PROC = os.path.join(ROOT, "data", "processed")
MET = os.path.join(ROOT, "results", "metrics")
QUBO = os.path.join(ROOT, "results", "qubo")
OUT = os.path.join(PROC, "figdata")
os.makedirs(OUT, exist_ok=True)


def wn(name, arr):
    """Write a numeric CSV (no header, %.10g)."""
    p = os.path.join(OUT, name)
    np.savetxt(p, np.atleast_2d(arr), delimiter=",", fmt="%.10g")
    print(f"  {name:26s} {np.atleast_2d(arr).shape}")


def wt(name, lines):
    """Write a text CSV (one item per line, no header)."""
    p = os.path.join(OUT, name)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(str(x) for x in lines) + "\n")
    print(f"  {name:26s} ({len(lines)} lines)")


def main():
    g = pd.read_parquet(os.path.join(PROC, "grid_v1.parquet"))
    lab = g.dropna(subset=["V"]).reset_index(drop=True)
    elements, cols, Z, mu, sd = load_descriptors()

    print("[elements]")
    wt("elements.csv", elements)

    # ---------------- fig1
    print("[fig1]")
    v = lab["V"].to_numpy(float)
    wn("fig1a_logV.csv", np.log10(v + 1e-3))
    fam_counts = lab.groupby("X", observed=True).size()
    wt("fig1b_names.csv", [str(x) for x in fam_counts.index])
    wn("fig1b_counts.csv", fam_counts.to_numpy())
    thr = np.array([0.01, 0.1, 0.5, 1, 2, 5, 10])
    cnt = np.array([(v <= t).sum() for t in thr], dtype=float)
    wn("fig1c_ladder.csv", np.c_[thr, cnt])
    wn("fig1_meta.csv", [len(g), len(lab), g["V"].isna().sum()])

    # ---------------- fig2 (out of fold, GroupKFold by (A,B))
    print("[fig2] OOF refit ...")
    sp = []
    for fam in ["NO2", "O3", "FO2"]:
        sub = lab[lab["X"].astype(str) == fam].reset_index(drop=True)
        y = sub["V"].to_numpy(float)
        grp = (sub["A"].astype(str) + "|" + sub["B"].astype(str)).to_numpy()
        oof = np.zeros(len(sub))
        for tr, te in GroupKFold(n_splits=5).split(sub, y, grp):
            # theta_pen = 10 is the caliber of the delivered model (D3 selection, contract 5.1); the default 1.0 is the historical caliber,
            # and with the default the out-of-fold rho of fig2 falls into the .8644 band and contradicts the .8769 quoted in the text.
            m = QUBOSurrogate(alpha=1.0, pen_theta=10.0)
            m.fit(sub.iloc[tr], elements, cols, Z, fam=fam)
            oof[te] = m.predict(sub.iloc[te])
        wn(f"fig2_{fam.lower()}.csv", np.c_[y, oof])
        sp.append(pd.Series(oof).corr(pd.Series(y), method="spearman"))
        print(f"    {fam} n={len(sub)} spearman={sp[-1]:.4f}")
    wn("fig2_spearman.csv", sp)

    # ---------------- fig3
    print("[fig3]")
    bc = json.load(open(os.path.join(MET, "budget_curve_v1.json"), encoding="utf-8"))
    rows = bc["rows"]
    wn("fig3_budget.csv", np.array([[r["budget_labels"], r["recall@10"], r["recall@50"],
                                     r["recall@200"]] for r in rows], dtype=float))
    wn("fig3_scalars.csv", [bc["n_pool"], bc["reps"]])

    # ---------------- fig4
    print("[fig4]")
    al = json.load(open(os.path.join(MET, "active_learning_v1.json"), encoding="utf-8"))
    for arm in ("random", "surrogate"):
        cur = al["arms"][arm]["curve"]
        wn(f"fig4_{arm}.csv", np.array([[a["n_labels"], a["median_best_V"],
                                         a["q25"], a["q75"]] for a in cur], dtype=float))
    wn("fig4_scalars.csv", [al["arms"]["surrogate"]["pool_min_V"], al["seeds"]])

    # ---------------- fig5
    print("[fig5]")
    lpo = json.load(open(os.path.join(MET, "leave_pair_out_v1.json"), encoding="utf-8"))
    for fam in ["NO2", "O3", "FO2"]:
        r = sorted([t["rank_reg"] for t in lpo["targets"] if t["family"] == fam])
        if r:
            wn(f"fig5_{fam.lower()}.csv", np.array(r, dtype=float))
            print(f"    {fam} n={len(r)}")

    # ---------------- fig6 (v3 canonical upper-triangular matrix, contract 5.1)
    print("[fig6]")
    m = QUBOSurrogate(alpha=1.0, pen_theta=10.0)
    m.fit(lab, elements, cols, Z)
    q = m.qubo("NO2")
    wn("fig6_W.csv", q["W"])
    Qf = os.path.join(QUBO, "q2_matrix_main_v3.npz")
    Q = np.load(Qf)["Q"]
    wn("fig6_Q.csv", (Q != 0).astype(float))
    wn("fig6_scalars.csv", [Q.shape[0], (Q != 0).sum()])

    # ---------------- fig7
    print("[fig7]")
    pool = g[g["X"].astype(str) == "NO2"].reset_index(drop=True)
    vhat = m.predict(pool)
    A = pool["A"].astype(str).to_numpy()
    B = pool["B"].astype(str).to_numpy()
    M = np.full((52, 52), np.nan)
    for a_, b_, v_ in zip(A, B, vhat):
        M[elements.index(a_), elements.index(b_)] = v_
    wn("fig7_land.csv", np.log10(M + 1e-2))
    i, j = np.unravel_index(np.nanargmin(M), M.shape)
    wn("fig7_argmin.csv", [i, j, float(np.nanmin(M))])
    wt("fig7_labels.csv", [f"{elements[i]}-{elements[j]}"])
    print(f"    argmin i={i}({elements[i]}) j={j}({elements[j]}) Vhat={np.nanmin(M):.6f}")

    # ---------------- manifest
    man = {"schema": "apmcm-d/figdata@1",
           "purpose": "drawing data (computed on the Python side) for code/60_figures/matlab/*.m",
           "files": sorted(os.listdir(OUT)),
           "notes": ["fig1/fig1c use the 15,225 labelled rows only; the 3,703 holdout rows carry no V and stay out of the histogram",
                     "fig2 is the out-of-fold prediction of GroupKFold(5) by (A,B), not an in-sample fit;"
                     "it is not the same estimator as the headline rho of D3: fig2 runs 5 folds over all measured rows of one family, while D3 uses the three-way split (02 train / 03 select / 04 holdout) and reports fold 03 only, so the two cannot stand in for each other",
                     "the Q of fig6 is q2_matrix_main_v3.npz (canonical upper triangle, contract 5.1; theta_pen = 10);"
                     "v2/v1 are the old caliber (theta_pen = 1), see matrix_manifest_v2.json",
                     "the surrogates of fig2/fig6/fig7 all use theta_pen = 10, the caliber of the delivered model;"
                     "the default 1.0 would put the out-of-fold rho of fig2 in the .8644 band, inconsistent with the .8769 quoted in the text"]}
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=1)
    print("WROTE", OUT)


if __name__ == "__main__":
    main()
