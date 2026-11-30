# -*- coding: utf-8 -*-
"""P1 delivery upgrade: HGB (HistGradientBoosting) replaces the encodable
bilinear model, version = v2.

**Why the replacement is allowed**: P1 only asks for a V prediction plus a
ranking on 04 and explicitly permits any ML model; the requirement that the
model be writable as a 52x52 quadratic form belongs to P2/P3 and must not be
imposed on P1. (Conclusion of audit report Sec. 3 and optimisation list
Sec. 3.1; the probe measured rho +0.045 and RMSE -21%.)

Caliber (strictly aligned with predict_p1.py::v1, so the two can be compared
item by item)
  * only labelled rows with split in {train, val} are used; the V column of
    holdout (04) is never read (it does not exist in the first place).
  * one model per family (7 families).
  * hyper-parameter selection: **fit on train, score on val** (the problem
    says "02 trains / 03 selects"), never looking at 04 and never using OOF.
  * reported metric: GroupKFold5 OOF over 02 U 03 (grouped by (A,B) pair).
  * final model: refit on every labelled row of the family, then one forward
    pass over the full 18,928-row grid.
  * both arms run together: A2 = encodable bilinear (the v1 model), A3 = HGB,
    side by side in one JSON, which rules out caliber drift.

Output (no v1 file is ever overwritten)
  state/team/predictions/hgb_surrogate@v2.parquet   v_hat over the full grid
  state/team/predictions/p1_holdout@v2.parquet      the 3,703-row delivery
  state/team/metrics/p1_prediction_v2.json          per-family metrics of
                                                   both arms + selection log
  state/team/predictions/p1_holdout@v2.csv          id,A,B,X,v_hat,rank
                                                   (human-readable)

Usage: python code/40_solve/predict_p1_hgb.py [--quick]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.isotonic import IsotonicRegression
from sklearn.model_selection import GroupKFold

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "30_models"))
from qubo_surrogate import QUBOSurrogate, load_descriptors  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
GRID = os.path.join(ROOT, "data", "processed", "grid_v1.parquet")
PRED = os.path.join(ROOT, "state", "team", "predictions")
MET = os.path.join(ROOT, "state", "team", "metrics")
VERSION = "v2"

# ---- Hyper-parameter grid (scored on val = 03; 4 settings covering both
# the under-fitting and the over-fitting end)
HP_GRID = [
    dict(max_iter=250, learning_rate=0.08, max_leaf_nodes=15, min_samples_leaf=20, l2_regularization=1.0),
    dict(max_iter=150, learning_rate=0.08, max_leaf_nodes=15, min_samples_leaf=20, l2_regularization=1.0),
    dict(max_iter=400, learning_rate=0.06, max_leaf_nodes=31, min_samples_leaf=15, l2_regularization=2.0),
    dict(max_iter=250, learning_rate=0.05, max_leaf_nodes=7, min_samples_leaf=40, l2_regularization=5.0),
]


def atomic_write_bytes(path: str, data: bytes):
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def atomic_write_json(path: str, obj):
    atomic_write_bytes(path, json.dumps(obj, ensure_ascii=False, indent=1).encode("utf-8"))


def build_design(sub: pd.DataFrame, elements, Z: np.ndarray) -> np.ndarray:
    """Replicates T07_16: zA(16) + zB(16) + zA x zB(256) + one-hot A(52)
    + one-hot B(52) + intercept = 393 columns.
    """
    idx = {e: i for i, e in enumerate(elements)}
    ai = sub["A"].map(idx).to_numpy()
    bi = sub["B"].map(idx).to_numpy()
    zA, zB = Z[ai], Z[bi]
    outer = (zA[:, :, None] * zB[:, None, :]).reshape(len(sub), -1)
    ohA = np.zeros((len(sub), 52)); ohB = np.zeros((len(sub), 52))
    ohA[np.arange(len(sub)), ai] = 1.0
    ohB[np.arange(len(sub)), bi] = 1.0
    return np.hstack([np.ones((len(sub), 1)), zA, zB, outer, ohA, ohB])


def metrics(y: np.ndarray, pred: np.ndarray, k_near: int = 24) -> dict:
    """Same caliber as the v1/prediction report: rho, rmse, rmse_log, top-k
    near-positive hits, recall@50.

        Plus tail_rho: the Spearman correlation on the subsets V < 5 and V < 2.
        This is the direct criterion for whether the near-zero region can be
        resolved, and the only test of whether the L2 limitation (the bilinear
        surrogate reaches rho ~ 0.03 for V < 2) is alleviated by HGB.
    """
    from scipy.stats import spearmanr
    rho = float(spearmanr(y, pred).statistic)
    rmse = float(np.sqrt(np.mean((y - pred) ** 2)))
    rmse_log = float(np.sqrt(np.mean((np.log1p(np.maximum(pred, 0)) - np.log1p(y)) ** 2)))
    k = min(k_near, len(y))
    hit24 = len(set(np.argsort(y)[:k]) & set(np.argsort(pred)[:k])) / k
    # recall@50 (V < 1 as the near-positive caliber, aligned with recall@50_Vlt1 of v1)
    pos = np.where(y < 1.0)[0]
    if len(pos):
        top50 = set(np.argsort(pred)[:50])
        rec50 = len(top50 & set(pos.tolist())) / len(pos)
    else:
        rec50 = float("nan")
    tails = {}
    for thr in (5.0, 2.0):
        m = y < thr
        tails[f"n_Vlt{int(thr)}"] = int(m.sum())
        tails[f"tail_rho_Vlt{int(thr)}"] = (
            float(spearmanr(y[m], pred[m]).statistic) if m.sum() >= 8 else float("nan"))
    return {"rho": rho, "rmse": rmse, "rmse_log": rmse_log,
            "topk_hit": float(hit24), "n_near_pos": int(len(pos)),
            "recall_at_50_Vlt1": float(rec50), **tails}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="run only the first hyperparameter group (self-test)")
    args = ap.parse_args()
    t0 = time.time()

    g = pd.read_parquet(GRID)
    lab = g.dropna(subset=["V"]).reset_index(drop=True)
    elements, cols, Z, mu, sd = load_descriptors()

    full = g[["id", "A", "B", "X", "split"]].copy()
    full["v_hat"] = np.nan

    rep = {
        "schema": "apmcm-d/pred@2",
        "version": VERSION,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
        "why_v2": ("P1 allows any ML method; 'must be a 52x52 quadratic form' is a P2/P3 constraint."
                   "P1 uses HGB; the bilinear arm is kept as the encodable surrogate for P2/P3."),
        "caliber": {
            "fit_rows": "all labelled rows of 02+03: 15,225 (train 11,256 + val 3,969)",
            "holdout": "3,703 rows of 04: forward pass only, never used for fitting, selection or calibration",
            "hp_selection": "fit on train(02), score on val(03) to pick hyperparameters; no OOF, 04 untouched",
            "oof": "GroupKFold(5) on 02+03 grouped by (A,B); fold-wise predictions concatenated for metrics",
            "descriptors": "T07_16 (12 numeric + 4 block one-hot, z-scored) + one-hot A/B, 393 columns",
            "target": "log1p(V); inverse expm1 (monotone, preserves the ranking)",
        },
        "families": {},
        "holdout_rows": int((g["split"] == "holdout").sum()),
    }

    hp_grid = HP_GRID[:1] if args.quick else HP_GRID
    oof_store = {}

    for fam in sorted(g["X"].astype(str).unique()):
        sub = lab[lab["X"].astype(str) == fam].reset_index(drop=True)
        y = sub["V"].to_numpy(float)
        grp = (sub["A"].astype(str) + "|" + sub["B"].astype(str)).to_numpy()
        is_tr = (sub["split"] == "train").to_numpy()
        is_va = (sub["split"] == "val").to_numpy()
        Xd = build_design(sub, elements, Z)

        # ---------- 1) Model selection: fit on train, score on val
        best_hp, best_key, trials = None, None, []
        for hp in hp_grid:
            m = HistGradientBoostingRegressor(random_state=0, **hp)
            m.fit(Xd[is_tr], np.log1p(y[is_tr]))
            pv = np.expm1(m.predict(Xd[is_va]))
            mv = metrics(y[is_va], pv)
            trials.append({"hp": hp, "val": {k: mv[k] for k in ("rho", "rmse", "topk_hit", "recall_at_50_Vlt1")}})
            key = (-mv["rho"], mv["rmse"])          # higher rho first, then lower rmse
            if best_key is None or key < best_key:
                best_key, best_hp = key, hp
        # Bilinear control under the same protocol (the v1 recipe: alpha = 1.0, no selection)
        mb = QUBOSurrogate(pen_theta=1.0, alpha=1.0)
        mb.fit(sub[is_tr].reset_index(drop=True), elements, cols, Z, fam=fam)
        mv_b = metrics(y[is_va], mb.predict(sub[is_va].reset_index(drop=True)))

        # ---------- 2) OOF (02 U 03, grouped 5-fold): both arms
        oof_h = np.zeros(len(sub)); oof_b = np.zeros(len(sub))
        for tr, te in GroupKFold(n_splits=5).split(sub, y, grp):
            m = HistGradientBoostingRegressor(random_state=0, **best_hp)
            m.fit(Xd[tr], np.log1p(y[tr]))
            oof_h[te] = np.expm1(m.predict(Xd[te]))
            mb2 = QUBOSurrogate(pen_theta=1.0, alpha=1.0)
            mb2.fit(sub.iloc[tr], elements, cols, Z, fam=fam)
            oof_b[te] = mb2.predict(sub.iloc[te])
        oof_store[fam] = {"y": y, "hgb": oof_h, "bilinear": oof_b}

        # ---------- 3) Final model: refit on every labelled row of the family, then
        # forward over the full grid
        mf = HistGradientBoostingRegressor(random_state=0, **best_hp)
        mf.fit(Xd, np.log1p(y))
        msk = (full["X"].astype(str) == fam).to_numpy()
        p = np.expm1(mf.predict(build_design(full.loc[msk], elements, Z)))
        full.loc[msk, "v_hat"] = p

        # Calibration is diagnostic only (v1 showed that tail ties break the ranking; unused)
        iso = IsotonicRegression(out_of_bounds="clip", increasing=True)
        iso.fit(oof_h, y)
        rep["families"][fam] = {
            "n_labeled": int(len(sub)),
            "n_train": int(is_tr.sum()), "n_val": int(is_va.sum()),
            "n_total": int(msk.sum()),
            "hp_selected": best_hp,
            "hp_trials": trials,
            "val_bilinear": {k: mv_b[k] for k in ("rho", "rmse", "topk_hit", "recall_at_50_Vlt1")},
            "oof_hgb": metrics(y, oof_h),
            "oof_bilinear": metrics(y, oof_b),
            "v_hat_min_all": float(np.min(p)),
            "calib_diagnostic": {
                "iso_min": float(np.min(iso.predict(oof_h))),
                "n_ties_at_min": int(np.sum(iso.predict(oof_h) == np.min(iso.predict(oof_h)))),
                "status": "diagnostic only: the sparse tail makes isotonic ties that break the ranking; not used for delivery",
            },
        }
        r1, r0 = metrics(y, oof_h)["rho"], metrics(y, oof_b)["rho"]
        print(f"[{fam}] n={len(sub):5d}  OOF rho: HGB {r1:.4f} vs bilinear {r0:.4f}  "
              f"(Δ{r1 - r0:+.4f})  hp={best_hp}")

    # ---------- Aggregate (median / mean, same caliber as the probe)
    agg = {"hgb": [], "bilinear": []}
    for fam, d in oof_store.items():
        for arm in agg:
            agg[arm].append(metrics(d["y"], d[arm]))
    rep["summary_oof"] = {}
    for arm, rows in agg.items():
        df = pd.DataFrame(rows)
        rep["summary_oof"][arm] = {
            "median": {c: float(df[c].median()) for c in ("rho", "rmse", "topk_hit", "recall_at_50_Vlt1")},
            "mean": {c: float(df[c].mean()) for c in ("rho", "rmse", "topk_hit", "recall_at_50_Vlt1")},
            "min_rho": float(df["rho"].min()), "max_rho": float(df["rho"].max()),
        }

    # ---------- Deliver
    if full["v_hat"].isna().any():
        raise SystemExit(f"ERROR: {int(full['v_hat'].isna().sum())} rows not predicted")
    full["rank_all"] = full["v_hat"].rank(method="first")
    ho = full[full["split"] == "holdout"].copy()
    ho["rank_holdout"] = ho["v_hat"].rank(method="first")
    ho = ho.sort_values("v_hat").reset_index(drop=True)

    if len(ho) != 3703:
        raise SystemExit(f"ERROR: holdout rows {len(ho)} != 3703")
    if ho["id"].duplicated().any():
        raise SystemExit("ERROR: duplicate holdout ids")

    os.makedirs(PRED, exist_ok=True)
    os.makedirs(MET, exist_ok=True)

    p_all = os.path.join(PRED, f"hgb_surrogate@{VERSION}.parquet")
    full[["id", "A", "B", "X", "split", "v_hat", "rank_all"]].to_parquet(p_all + ".tmp", index=False)
    os.replace(p_all + ".tmp", p_all)

    p_ho = os.path.join(PRED, f"p1_holdout@{VERSION}.parquet")
    ho[["id", "A", "B", "X", "v_hat", "rank_holdout"]].to_parquet(p_ho + ".tmp", index=False)
    os.replace(p_ho + ".tmp", p_ho)

    p_csv = os.path.join(PRED, f"p1_holdout@{VERSION}.csv")
    atomic_write_bytes(p_csv, ho[["id", "A", "B", "X", "v_hat", "rank_holdout"]]
                       .to_csv(index=False, float_format="%.6f").encode("utf-8"))

    rep["holdout"] = {
        "n": int(len(ho)), "v_hat_min": float(ho["v_hat"].min()),
        "v_hat_q01": float(ho["v_hat"].quantile(0.01)),
        "v_hat_median": float(ho["v_hat"].median()),
        "top20": ho.head(20)[["id", "A", "B", "X", "v_hat"]].to_dict("records"),
    }
    rep["elapsed_s"] = round(time.time() - t0, 1)
    rep["outputs"] = {"full_grid": os.path.relpath(p_all, ROOT),
                      "holdout_parquet": os.path.relpath(p_ho, ROOT),
                      "holdout_csv": os.path.relpath(p_csv, ROOT)}
    atomic_write_json(os.path.join(MET, f"p1_prediction_{VERSION}.json"), rep)

    print("\n=== OOF summary (median over 7 families) ===")
    for arm in ("hgb", "bilinear"):
        m = rep["summary_oof"][arm]["median"]
        print(f"  {arm:9s} rho={m['rho']:.4f} rmse={m['rmse']:.4f} "
              f"top24={m['topk_hit']:.4f} rec50={m['recall_at_50_Vlt1']:.4f}")
    h, b = rep["summary_oof"]["hgb"]["median"], rep["summary_oof"]["bilinear"]["median"]
    print(f"  Delta (HGB - bilinear): rho {h['rho'] - b['rho']:+.4f}  "
          f"rmse {h['rmse'] - b['rmse']:+.4f} ({(h['rmse'] / b['rmse'] - 1) * 100:+.1f}%)  "
          f"top24 {h['topk_hit'] - b['topk_hit']:+.4f} "
          f"({h['topk_hit'] / b['topk_hit']:.2f}×)")
    print(f"\nelapsed {rep['elapsed_s']} s")
    print("WROTE", rep["outputs"])


if __name__ == "__main__":
    main()
