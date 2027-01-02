# -*- coding: utf-8 -*-
"""Gate utility analysis added after the pre-registration (addendum v3).

Two questions, both on the A-share panels already produced by run_empirical*.py:

1) Pass-set overlap: among the 480 factor--window cells of the full A-share
   universe (W=22), how do the cells passing four criteria at p<0.05 overlap?

2) Out-of-sample value of the gate: split the eight 22-month blocks into
   screening blocks 1--4 (2012-01..2019-04) and validation blocks 5--8
   (2019-05..2026-08).  A factor passes a gate if any screening block has
   p<0.05 under that criterion.  Compare the validation-period directional
   mean IC of pass vs fail factors (permutation test), and test whether the
   gate adds information beyond the screening-period |mean IC| (OLS with HC1).

Reads : 03_结果/empirical/factor_block_all_W22.csv, factor_block22.csv
Writes: 03_结果/empirical/gate_overlap_cells.csv
        03_结果/empirical/gate_split_factor.csv
        03_结果/empirical/gate_split_summary.csv
        03_结果/empirical/gate_utility.json
"""
import json
import os

import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
RES = os.path.join(ROOT, "03_结果", "empirical")

CRITERIA = [
    ("p_binom", "exact_binom"),
    ("p_weff", "weff"),
    ("p_block", "block"),
    ("p_t", "t_test"),
]
SEED = 20270101
NPERM = 20000


def overlap_cells(df):
    idx = {k: set(df.index[df[k] < 0.05]) for k, _ in CRITERIA}
    rows = []
    names = [k for k, _ in CRITERIA]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            inter = len(idx[a] & idx[b])
            uni = len(idx[a] | idx[b])
            rows.append(dict(crit_a=a, crit_b=b, n_a=len(idx[a]), n_b=len(idx[b]),
                             inter=inter, union=uni, jaccard=round(inter / uni, 3)))
    return pd.DataFrame(rows), idx


def split_gate(df):
    scr = df[df["block"] <= 4]
    val = df[df["block"] >= 5]
    g = scr.groupby("factor")
    s = pd.DataFrame({
        "screen_mean_ic": g["mean_ic"].mean(),
        "screen_mean_cwc": g["cwc"].mean(),
        "screen_min_pbinom": g["p_binom"].min(),
        "screen_min_pweff": g["p_weff"].min(),
        "screen_min_pblock": g["p_block"].min(),
        "screen_min_pt": g["p_t"].min(),
        "screen_mean_abs_t": g["t"].apply(lambda x: np.abs(x).mean()),
    })
    v = val.groupby("factor")["mean_ic"].mean().rename("val_mean_ic")
    x = s.join(v)
    x["screen_abs_ic"] = x["screen_mean_ic"].abs()
    x["dir_val_ic"] = np.sign(x["screen_mean_ic"]) * x["val_mean_ic"]
    x["abs_val_ic"] = x["val_mean_ic"].abs()
    return x


def hc1_ols(y, X):
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    n, k = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ X.T @ y
    e = y - X @ b
    meat = X.T @ (X * (e ** 2)[:, None])
    cov = XtX_inv @ meat @ XtX_inv * n / (n - k)
    return b, np.sqrt(np.diag(cov))


def perm_test(y, mask, rng, n=NPERM):
    y = np.asarray(y, float)
    m = np.asarray(mask, bool)
    obs = y[m].mean() - y[~m].mean()
    cnt = 0
    for _ in range(n):
        p = rng.permutation(m)
        if abs(y[p].mean() - y[~p].mean()) >= abs(obs):
            cnt += 1
    return obs, (cnt + 1) / (n + 1)


def perm_test_family(y, mask, fam, rng, n=NPERM):
    """v11: family-stratified permutation -- permute pass/fail labels within
    each factor family (keeps each family's pass count fixed), relaxing the
    exchangeability assumption across correlated families (review P1-4)."""
    y = np.asarray(y, float)
    m = np.asarray(mask, bool)
    fam = np.asarray(fam)
    obs = y[m].mean() - y[~m].mean()
    cnt = 0
    for _ in range(n):
        pm = m.copy()
        for f in np.unique(fam):
            ix = np.where(fam == f)[0]
            pm[ix] = rng.permutation(m[ix])
        if abs(y[pm].mean() - y[~pm].mean()) >= abs(obs):
            cnt += 1
    return (cnt + 1) / (n + 1)


def summarise(x, panel, fam=None):
    rng = np.random.default_rng(SEED)
    rng_fam = np.random.default_rng(SEED + 1)  # v11: separate stream, keeps old numbers identical
    rows = []
    crit_map = [("exact_binom", "screen_min_pbinom"), ("weff", "screen_min_pweff"),
                ("block", "screen_min_pblock"), ("t_test", "screen_min_pt")]
    for name, col in crit_map:
        m = x[col] < 0.05
        k = int(m.sum())
        oos_pass = float(x.loc[m, "dir_val_ic"].mean()) if k else np.nan
        oos_fail = float(x.loc[~m, "dir_val_ic"].mean()) if k < len(x) else np.nan
        diff, pval = perm_test(x["dir_val_ic"].values, m.values, rng)
        if fam is not None:
            pval_fam = perm_test_family(x["dir_val_ic"].values, m.values, fam, rng_fam)
        else:
            pval_fam = np.nan
        # incremental regression: dir_val ~ 1 + |screen_ic| + gate
        X = np.column_stack([np.ones(len(x)), x["screen_abs_ic"].values, m.astype(float)])
        b, se = hc1_ols(x["dir_val_ic"].values, X)
        rho_score, _ = stats.spearmanr(x["screen_abs_ic"].values, x["dir_val_ic"].values)
        rows.append(dict(panel=panel, criterion=name, k_pass=k,
                         oos_pass=round(oos_pass, 4), oos_fail=round(oos_fail, 4),
                         diff=round(diff, 4), perm_p=round(pval, 5),
                         perm_p_family=(round(pval_fam, 5) if fam is not None else None),
                         gamma_incremental=round(float(b[2]), 4),
                         gamma_se=round(float(se[2]), 4),
                         gamma_t=round(float(b[2] / se[2]), 2)))
    return rows


def main():
    main_df = pd.read_csv(os.path.join(RES, "factor_block_all_W22.csv"))
    top_df = pd.read_csv(os.path.join(RES, "factor_block22.csv"))

    ov, idx = overlap_cells(main_df)
    ov.to_csv(os.path.join(RES, "gate_overlap_cells.csv"), index=False)

    xm = split_gate(main_df)
    xt = split_gate(top_df)
    xm.round(4).to_csv(os.path.join(RES, "gate_split_factor.csv"), index_label="factor")

    fam_map = pd.read_csv(os.path.join(RES, "factor_summary.csv"),
                          encoding="utf-8-sig").set_index("factor")["family"]
    fam_m = xm.index.map(fam_map).values
    fam_t = xt.index.map(fam_map).values
    rows = summarise(xm, "full_A", fam_m) + summarise(xt, "top1000", fam_t)
    sm = pd.DataFrame(rows)
    sm.to_csv(os.path.join(RES, "gate_split_summary.csv"), index=False)

    allnames = [k for k, _ in CRITERIA]
    union = set().union(*[idx[k] for k in allnames])
    inter = set.intersection(*[idx[k] for k in allnames])
    rho_screen_val = stats.spearmanr(xm["screen_abs_ic"], xm["dir_val_ic"])
    rho_cwc_val = stats.spearmanr(xm["screen_mean_cwc"], xm["dir_val_ic"])
    out = dict(
        seed=SEED, n_perm=NPERM,
        full_A_W22_cells=dict(n_cells=int(len(main_df)),
                              pass_counts={k: len(idx[k]) for k in allnames},
                              union_any=len(union), all_four=len(inter)),
        overlap_rows=ov.to_dict(orient="records"),
        split_gate=sm.to_dict(orient="records"),
        spearman_screen_absIC_vs_OOS=dict(rho=round(float(rho_screen_val.statistic), 3),
                                          p=float(rho_screen_val.pvalue)),
        spearman_screen_CWC_vs_OOS=dict(rho=round(float(rho_cwc_val.statistic), 3),
                                        p=float(rho_cwc_val.pvalue)),
    )
    with open(os.path.join(RES, "gate_utility.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
