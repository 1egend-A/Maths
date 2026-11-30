# -*- coding: utf-8 -*-
"""D1 data audit: verify sha256, grid completeness, the (A,B) grouped split,
the recomputation of V and the rarity distribution.

Output: state/team/audit_v1.json (machine-readable) plus a stdout summary.
Nothing under data/raw is modified; the audit is read-only.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "2026 APMCM Problem D", "date")
OUT = os.path.join(ROOT, "state", "team")
os.makedirs(OUT, exist_ok=True)

FILES = {
    "train": "02_castelli_train.csv",
    "val": "03_castelli_val.csv",
    "holdout": "04_castelli_test_holdout.csv",
    "no_physics": "06_castelli_no_physics.csv",
    "q2_pool": "07_castelli_q2_pool.csv",
    "q3_pool": "08_castelli_q3_pool.csv",
    "q2_blind": "11_castelli_q2_pool_blind.csv",
    "q3_blind": "12_castelli_q3_pool_blind.csv",
}


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def recompute_v(df: pd.DataFrame) -> pd.DataFrame:
    """Recompute V term by term from the problem statement and compare it with the
    given column, in order to validate the caliber.
    """
    e, gap, vbm, cbm = df["e_form"], df["gap"], df["vbm"], df["cbm"]
    out = pd.DataFrame(index=df.index)
    out["v_form"] = (np.maximum(0.0, (e - 0.21) / 0.5)) ** 2
    out["v_gap_low"] = (np.maximum(0.0, (1.4 - gap) / 0.5)) ** 2
    out["v_gap_high"] = (np.maximum(0.0, (gap - 3.1) / 0.5)) ** 2
    out["v_vbm"] = (np.maximum(0.0, (5.73 - vbm) / 0.5)) ** 2
    out["v_cbm"] = (np.maximum(0.0, (cbm - 4.50) / 0.5)) ** 2
    out["V"] = out.sum(axis=1)
    return out


def main() -> int:
    report: dict = {"schema": "apmcm-d/audit@1", "raw_dir": RAW, "files": {}, "checks": {}}

    # ---------- 0. sha256 ----------
    pub = json.load(open(os.path.join(RAW, "sha256_public.json"), encoding="utf-8"))
    report["sha256_public_raw"] = pub
    dfs = {k: pd.read_csv(os.path.join(RAW, v)) for k, v in FILES.items()}
    for k, v in FILES.items():
        h = sha256(os.path.join(RAW, v))
        report["files"][k] = {"name": v, "rows": int(len(dfs[k])), "cols": list(dfs[k].columns),
                              "sha256": h, "bytes": os.path.getsize(os.path.join(RAW, v))}

    # ---------- 1. Grid completeness ----------
    full = dfs["no_physics"]
    # * Caliber fix (2026-11-26): the id universe of the full grid is 0..18927,
    #   not any single one of 06/07/08. File 06 is only train U val (15,225 rows);
    #   taking it as the universe makes the "holdout = complement" check fail
    #   spuriously.
    full_ids = set(range(18928))
    grid = 52 * 52 * 7
    trip = full.groupby(["A", "B", "X"]).size()
    report["checks"]["grid"] = {
        "n_A": int(full["A"].nunique()), "n_B": int(full["B"].nunique()), "n_X": int(full["X"].nunique()),
        "product": int(grid), "rows": int(len(full)),
        "unique_triples": int(len(trip)), "max_dupe": int(trip.max()),
        "id_min": int(full["id"].min()), "id_max": int(full["id"].max()),
        "xA_same_set": bool(set(full["A"]) == set(full["B"])),
        "a_eq_b_rows": int(full["a_eq_b"].sum()),
        "a_eq_b_consistent": bool(((full["A"] == full["B"]).astype(int) == full["a_eq_b"]).all()),
    }

    # ---------- 2. Split caliber ----------
    pairs = {k: set(zip(dfs[k]["A"], dfs[k]["B"])) for k in ("train", "val", "holdout")}
    report["checks"]["split"] = {
        "pairs": {k: len(v) for k, v in pairs.items()},
        "pair_overlap": {
            "train_val": len(pairs["train"] & pairs["val"]),
            "train_holdout": len(pairs["train"] & pairs["holdout"]),
            "val_holdout": len(pairs["val"] & pairs["holdout"]),
        },
        "rows_per_split": {k: int(len(dfs[k])) for k in ("train", "val", "holdout")},
        "rows_sum": int(sum(len(dfs[k]) for k in ("train", "val", "holdout"))),
        "ids_disjoint": {
            "train_val": len(set(dfs["train"]["id"]) & set(dfs["val"]["id"])),
            "train_holdout": len(set(dfs["train"]["id"]) & set(dfs["holdout"]["id"])),
            "val_holdout": len(set(dfs["val"]["id"]) & set(dfs["holdout"]["id"])),
        },
        "no_physics_eq_train_union_val": bool(
            set(dfs["no_physics"]["id"]) == set(dfs["train"]["id"]) | set(dfs["val"]["id"])),
        "holdout_eq_complement": bool(set(dfs["holdout"]["id"]) == full_ids - set(dfs["no_physics"]["id"])),
        "pool_q2_eq_all_NO2": bool(
            len(dfs["q2_pool"]) == 52 * 52
            and set(dfs["q2_pool"]["X"]) == {"NO2"}
            and dfs["q2_pool"][["A", "B"]].drop_duplicates().shape[0] == 52 * 52),
        "pool_q3_eq_all_three": bool(
            len(dfs["q3_pool"]) == 3 * 52 * 52
            and set(dfs["q3_pool"]["X"]) == {"O3", "NO2", "FO2"}
            and dfs["q3_pool"][["A", "B", "X"]].drop_duplicates().shape[0] == 3 * 52 * 52),
        "q2_blind_eq_pool_intersect_holdout": bool(
            set(dfs["q2_blind"]["id"]) == set(dfs["q2_pool"]["id"]) & set(dfs["holdout"]["id"])),
        "q3_blind_eq_pool_intersect_holdout": bool(
            set(dfs["q3_blind"]["id"]) == set(dfs["q3_pool"]["id"]) & set(dfs["holdout"]["id"])),
    }

    # ---------- 3. Missing / dtypes / duplicates ----------
    nan_report = {}
    for k in ("train", "val"):
        nan_report[k] = {c: int(dfs[k][c].isna().sum()) for c in dfs[k].columns}
    report["checks"]["missing"] = nan_report
    report["checks"]["duplicates"] = {k: int(dfs[k].duplicated(subset=["id"]).sum()) for k in dfs}

    # ---------- 4. V recomputation ----------
    lv = {}
    for k in ("train", "val"):
        d = dfs[k]
        rc = recompute_v(d)
        given = d[["v_form", "v_gap_low", "v_gap_high", "v_vbm", "v_cbm", "V"]]
        diff = (rc - given).abs()
        lv[k] = {
            "max_abs_diff_V": float(diff["V"].max()),
            "p99_abs_diff_V": float(diff["V"].quantile(0.99)),
            "n_V_mismatch_gt_1e-4": int((diff["V"] > 1e-4).sum()),
            "max_abs_diff_each": {c: float(diff[c].max()) for c in diff.columns},
        }
    report["checks"]["V_recompute"] = lv

    # ---------- 5. Rarity / distribution ----------
    dist = {}
    for k in ("train", "val"):
        V = dfs[k]["V"]
        dist[k] = {
            "n": int(len(V)), "V0": int((V == 0).sum()),
            "V_lt_0.1": int((V < 0.1).sum()), "V_lt_0.5": int((V < 0.5).sum()),
            "V_lt_1": int((V < 1).sum()), "V_lt_2": int((V < 2).sum()),
            "V_lt_5": int((V < 5).sum()),
            "V_min": float(V.min()), "V_q01": float(V.quantile(0.01)),
            "V_median": float(V.median()), "V_mean": float(V.mean()), "V_max": float(V.max()),
        }
    # Joint feasibility of the four physical quantities (independent of V, verified separately)
    d_all = pd.concat([dfs["train"], dfs["val"]])
    feas = ((d_all["e_form"] < 0.21) & (d_all["gap"] > 1.4) & (d_all["gap"] < 3.1)
            & (d_all["vbm"] > 5.73) & (d_all["cbm"] < 4.50))
    near = ((d_all["e_form"] < 0.21) & (d_all["gap"] > 1.0) & (d_all["gap"] < 3.5)
            & (d_all["vbm"] > 5.2) & (d_all["cbm"] < 5.0))
    report["checks"]["rarity"] = {
        "train_val": dist,
        "train_val_physics_feasible_count": int(feas.sum()),
        "train_val_near_feasible_relaxed_count": int(near.sum()),
        "x_family_counts": d_all.groupby("X").size().to_dict(),
        "gap_zero_fraction": float((d_all["gap"] == 0).mean()),
        "gap_zero_rows": int((d_all["gap"] == 0).sum()),
        "V_lt_0.5_by_X": d_all[d_all["V"] < 0.5].groupby("X").size().to_dict(),
        "V_lt_1_by_X": d_all[d_all["V"] < 1].groupby("X").size().to_dict(),
    }
    # Extremes of each physical quantity, for feature and dimension checks
    report["checks"]["ranges"] = {
        c: {"min": float(d_all[c].min()), "max": float(d_all[c].max()),
            "mean": float(d_all[c].mean()), "std": float(d_all[c].std())}
        for c in ["a_lat", "volume", "e_form", "gap", "vbm", "cbm", "mu_b", "fermi_level", "fermi_width"]
        if c in d_all.columns
    }
    # Sample count inside the target window (per condition; shows where the rarity comes from)
    report["checks"]["condition_counts"] = {
        "e_form_lt_0.21": int((d_all["e_form"] < 0.21).sum()),
        "gap_in_1.4_3.1": int(((d_all["gap"] > 1.4) & (d_all["gap"] < 3.1)).sum()),
        "vbm_gt_5.73": int((d_all["vbm"] > 5.73).sum()),
        "cbm_lt_4.50": int((d_all["cbm"] < 4.50).sum()),
    }
    # Distribution of the within-pair minimum of V: the selection unit of Q2/Q3 is the (A,B) pair, and that is the key caliber
    pair_min = d_all.groupby(["A", "B"])["V"].min()
    report["checks"]["pair_level"] = {
        "n_pairs": int(len(pair_min)),
        "pair_min_V_median": float(pair_min.median()),
        "pair_min_V_lt_1": int((pair_min < 1).sum()),
        "pair_min_V_lt_5": int((pair_min < 5).sum()),
        "pair_min_V_min": float(pair_min.min()),
    }
    # Element inventory
    report["elements"] = sorted(set(full["A"]))
    report["x_families"] = sorted(set(full["X"]))

    path = os.path.join(OUT, "audit_v1.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)

    print(json.dumps({k: report["checks"][k] for k in
                      ("grid", "split", "V_recompute", "rarity", "condition_counts", "pair_level")},
                     ensure_ascii=False, indent=1)[:6000])
    print("\nWROTE", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
