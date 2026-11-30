# -*- coding: utf-8 -*-
"""T10-b: (A,B)-pair bootstrap for P3, adding the stability evidence that P2
already had.

Background: T12 ran 500 (A,B)-pair bootstraps for P2 and measured a selection
frequency of only 0.258 for (La,Zr), which is why P2 was downgraded from
"the unique optimum" to "a candidate set" (contract Sec. 5.3). P3 had no
corresponding evidence, creating the asymmetry "P2 has a strength grading,
P3 does not" - one of the openings a reviewer is most likely to attack.

Method: resample the training set by (A,B) **pair** (the 7 X-family samples
of a pair enter and leave together, which prevents cross-family leakage),
refit the rank-16 surrogate of the three families (O3/NO2/FO2) each time,
enumerate 3x52x52 to take the global argmin, and collect the selection
frequency and rank distribution of (O3, Ca, Te) plus the coverage curve of
the candidate set.

Output: state/team/metrics/p3_bootstrap_v1.json
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "30_models"))
from qubo_surrogate import QUBOSurrogate, load_descriptors  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
GRID = os.path.join(ROOT, "data", "processed", "grid_v1.parquet")
OUT = os.path.join(ROOT, "state", "team", "metrics")
FAMS = ["O3", "NO2", "FO2"]
N_BOOT = 200
SEED = 2026


def main():
    t0 = time.time()
    g = pd.read_parquet(GRID)
    lab = g.dropna(subset=["V"]).reset_index(drop=True)
    elements, cols, Z, mu, sd = load_descriptors()
    nE = len(elements)

    # Baseline: full fit + 3 x 52 x 52 enumeration
    def fit_and_enum(df):
        best = (np.inf, None)
        for k in FAMS:
            sub = df[df["X"] == k]
            if len(sub) < 50 or sub["V"].nunique() < 5:
                continue
            m = QUBOSurrogate(pen_theta=1.0, alpha=1.0)
            m.fit(sub, elements, cols, Z)
            q = m.qubo(k)
            F = q["c"] + q["u"][:, None] + q["v"][None, :] + q["W"]
            ii, jj = np.unravel_index(np.argmin(F), F.shape)
            if F[ii, jj] < best[0]:
                best = (float(F[ii, jj]), (k, int(ii), int(jj)))
        return best[1]

    base = fit_and_enum(lab)
    print(f"[base] P3 argmin = {base[0]} {elements[base[1]]}-{elements[base[2]]}")

    # Build a group index over (A,B) pairs
    key = lab["A"].astype(str) + "|" + lab["B"].astype(str)
    groups = key.unique()
    idx_by_group = {gname: np.flatnonzero(key.to_numpy() == gname) for gname in groups}
    print(f"[boot] n_pairs = {len(groups)}  n_rows = {len(lab)}")

    rng = np.random.default_rng(SEED)
    counter, rank_of_base = {}, []
    for b in range(N_BOOT):
        pick = rng.choice(groups, size=len(groups), replace=True)
        rows = np.concatenate([idx_by_group[p] for p in pick])
        dfb = lab.iloc[rows].reset_index(drop=True)
        # Enumerate family by family to obtain the full 3 x 52 x 52 ordering of this
        # replicate, used to compute the rank of base
        mats = {}
        for k in FAMS:
            sub = dfb[dfb["X"] == k]
            if len(sub) < 50 or sub["V"].nunique() < 5:
                continue
            m = QUBOSurrogate(pen_theta=1.0, alpha=1.0)
            m.fit(sub, elements, cols, Z)
            q = m.qubo(k)
            mats[k] = q["c"] + q["u"][:, None] + q["v"][None, :] + q["W"]
        if len(mats) < 3:
            continue
        flat = np.concatenate([mats[k].ravel() for k in FAMS])
        order = np.argsort(flat)
        # Global argmin
        t = order[0]
        offs = 0
        for k in FAMS:
            sz = nE * nE
            if t < offs + sz:
                tt = t - offs
                ii, jj = divmod(int(tt), nE)
                counter[(k, ii, jj)] = counter.get((k, ii, jj), 0) + 1
                break
            offs += sz
        # Rank of base
        bk, bi, bj = base
        pos = FAMS.index(bk) * (nE * nE) + bi * nE + bj
        rank_of_base.append(int(np.searchsorted(flat[order], flat[pos], side="left")) + 1)
        if (b + 1) % 50 == 0:
            print(f"  {b+1}/{N_BOOT}  {time.time()-t0:.1f}s")

    n_done = sum(counter.values())
    top = sorted(counter.items(), key=lambda kv: -kv[1])[:8]
    freq = [{"x": k, "a": elements[i], "b": elements[j], "i": i, "j": j,
             "freq": round(c / n_done, 4)} for (k, i, j), c in top]
    for f in freq:
        if f["freq"] >= 0.0:
            pass
    cum, cov = 0.0, {}
    for n, f in enumerate(freq, 1):
        cum += f["freq"]
        cov[n] = round(cum, 4)
    need50 = next((n for n, c in cov.items() if c >= 0.5), None)
    need80 = next((n for n, c in cov.items() if c >= 0.8), None)
    base_freq = next((f["freq"] for f in freq if (f["x"], f["i"], f["j"]) == base), 0.0)

    rep = {
        "schema": "apmcm-d/bootstrap@1", "task": "T10b",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "method": "resample by (A,B) pair (all 7 families of a pair enter and leave together); each replicate refits the rank-16 surrogate on 3 families and enumerates 3x52x52",
        "n_boot_requested": N_BOOT, "n_boot_done": int(n_done), "seed": SEED,
        "n_pairs": int(len(groups)), "n_rows": int(len(lab)),
        "baseline": {"x": base[0], "a": elements[base[1]], "b": elements[base[2]],
                     "i": base[1], "j": base[2]},
        "freq_baseline": base_freq,
        "rank_stats_of_baseline": {
            "median": float(np.median(rank_of_base)),
            "p05": float(np.percentile(rank_of_base, 5)),
            "p95": float(np.percentile(rank_of_base, 95)),
            "mean": float(np.mean(rank_of_base)),
            "n": len(rank_of_base)},
        "argmin_freq_top8": freq,
        "coverage_cum": cov,
        "set_size_for_0.5": need50, "set_size_for_0.8": need80,
        "n_distinct_argmin": int(len(counter)),
        "decision": ("a unique optimum may be reported" if (base_freq >= 0.5) else "a candidate set must be reported (contract Sec. 5.3)"),
        "elapsed_s": round(time.time() - t0, 1),
    }
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, "p3_bootstrap_v1.json")
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)
    print("WROTE", p)
    print(f"freq(base)={base_freq}  rank median={np.median(rank_of_base)}  "
          f"set50={need50} set80={need80}  distinct={len(counter)}  {rep['elapsed_s']}s")


if __name__ == "__main__":
    main()
