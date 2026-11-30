# -*- coding: utf-8 -*-
"""D1 artefact build: merge the 8 raw files into grid_v1.parquet /
pools_v1.parquet.

Caliber: state/team/data_contract.md Sec. 3-4. data/raw is read-only, the
output goes to data/processed.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "2026 APMCM Problem D", "date")
PROC = os.path.join(ROOT, "data", "processed")
os.makedirs(PROC, exist_ok=True)

PHYS = ["a_lat", "volume", "e_form", "gap", "gap_is_direct", "vbm", "cbm", "mu_b",
        "fermi_level", "fermi_width"]
PEN = ["v_form", "v_gap_low", "v_gap_high", "v_vbm", "v_cbm"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    f = {k: pd.read_csv(os.path.join(RAW, v)) for k, v in {
        "train": "02_castelli_train.csv", "val": "03_castelli_val.csv",
        "holdout": "04_castelli_test_holdout.csv", "no_physics": "06_castelli_no_physics.csv",
        "q2": "07_castelli_q2_pool.csv", "q3": "08_castelli_q3_pool.csv",
        "q2b": "11_castelli_q2_pool_blind.csv", "q3b": "12_castelli_q3_pool_blind.csv"}.items()}

    # Primary-key skeleton: the full grid is 18,928 = 52 x 52 x 7.
    # * Caliber fix: 06 is only train U val (15,225); 07/08 cover only NO2 and
    #   three X families, so their union is just 16,812 and misses 529 x 4 = 2,116
    #   rows, namely the remaining four X families inside holdout.
    #   The universe must be 06 U 04 (15,225 + 3,703 = 18,928, verified).
    key = pd.concat([f["no_physics"][["id", "formula", "A", "B", "X", "a_eq_b"]],
                     f["holdout"][["id", "formula", "A", "B", "X", "a_eq_b"]]])
    key = key.drop_duplicates(subset=["id"]).sort_values("id").reset_index(drop=True)
    assert len(key) == 18928, len(key)
    assert key["id"].is_unique and key["id"].min() == 0 and key["id"].max() == 18927

    # Left-join the labels (holdout is NaN by construction)
    lab = pd.concat([f["train"], f["val"]], ignore_index=True)
    grid = key.merge(lab.drop(columns=["formula", "A", "B", "X", "a_eq_b"]), on="id", how="left")

    split = np.full(len(grid), "holdout", dtype=object)
    split[grid["id"].isin(f["train"]["id"]).values] = "train"
    split[grid["id"].isin(f["val"]["id"]).values] = "val"
    grid["split"] = split

    # Pool flag
    pools = key[["id"]].copy()
    for name, src in [("in_q2", "q2"), ("in_q3", "q3"), ("blind_q2", "q2b"), ("blind_q3", "q3b")]:
        pools[name] = pools["id"].isin(f[src]["id"]).values
    pools = pools.merge(key[["id", "A", "B", "X"]], on="id", how="left")

    # Dtype coercion (contract Sec. 2)
    for c in ["A", "B", "X"]:
        grid[c] = grid[c].astype("category")
        pools[c] = pools[c].astype("category")
    grid["a_eq_b"] = grid["a_eq_b"].astype("int8")
    grid["split"] = grid["split"].astype("category")
    for c in PHYS + PEN + ["V"]:
        if c in grid:
            grid[c] = grid[c].astype("float64")

    # Self-check: V recomputation, missing columns, label counts
    d = grid.dropna(subset=["V"])
    e, gap, vbm, cbm = d["e_form"], d["gap"], d["vbm"], d["cbm"]
    V = ((np.maximum(0, (e - 0.21) / .5)) ** 2 + (np.maximum(0, (1.4 - gap) / .5)) ** 2
         + (np.maximum(0, (gap - 3.1) / .5)) ** 2 + (np.maximum(0, (5.73 - vbm) / .5)) ** 2
         + (np.maximum(0, (cbm - 4.5) / .5)) ** 2)
    max_diff = float((V - d["V"]).abs().max())
    assert max_diff < 1e-4, max_diff
    assert int(grid["V"].notna().sum()) == 15225
    assert int((grid["split"] == "holdout").sum()) == 3703
    assert int((grid["V"] == 0).sum()) == 0  # zero positives in the labelled part, as the README states

    gp = os.path.join(PROC, "grid_v1.parquet")
    pp = os.path.join(PROC, "pools_v1.parquet")
    grid.to_parquet(gp, index=False)
    pools.to_parquet(pp, index=False)

    meta = {
        "schema": "apmcm-d/grid@1", "version": "v1", "created_at": datetime.now().isoformat(timespec="seconds"),
        "rows": int(len(grid)), "cols": list(grid.columns),
        "label_rows": int(grid["V"].notna().sum()), "holdout_rows": int((grid["split"] == "holdout").sum()),
        "V_recompute_max_abs_diff": max_diff,
        "inputs_sha256": {n: sha256(os.path.join(RAW, n)) for n in os.listdir(RAW) if n.endswith(".csv")},
        "pools": {c: int(pools[c].sum()) for c in ["in_q2", "in_q3", "blind_q2", "blind_q3"]},
        "notes": "gap=0 kept as metallic; A==B kept; holdout rows have NaN physical quantities and V (absent in the raw data)",
    }
    with open(os.path.join(PROC, "grid_v1.meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    print(json.dumps(meta, ensure_ascii=False, indent=1))
    print("WROTE", gp, pp)


if __name__ == "__main__":
    main()
