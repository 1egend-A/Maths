# -*- coding: utf-8 -*-
"""Equivalence check of the two "views" of the intermediate data (T02 closing).

Background: the parallel copies each built their own intermediate data -
  view A (wb): data/processed/grid_v1.parquet (18,928 rows, tied labels,
               holdout as NaN)
  view B (qoder): data/processed/v1/{grid,labeled,holdout,pools}.parquet
               (normalised split)
The two must be **row-by-row equivalent on id**, otherwise downstream
stages compute different things. This script provides the machine criterion.

Output: state/team/views_equivalence_v1.json
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "data", "processed")
NUM = ["a_lat", "volume", "e_form", "gap", "gap_is_direct", "vbm", "cbm", "mu_b",
       "fermi_level", "fermi_width", "v_form", "v_gap_low", "v_gap_high", "v_vbm", "v_cbm", "V"]


def main():
    a = pd.read_parquet(os.path.join(P, "grid_v1.parquet"))
    b_grid = pd.read_parquet(os.path.join(P, "v1", "grid.parquet"))
    b_lab = pd.read_parquet(os.path.join(P, "v1", "labeled.parquet"))
    b_ho = pd.read_parquet(os.path.join(P, "v1", "holdout.parquet"))
    b_pool = pd.read_parquet(os.path.join(P, "v1", "pools.parquet"))
    a_pool = pd.read_parquet(os.path.join(P, "pools_v1.parquet"))

    rep = {"schema": "apmcm-d/views-equivalence@1", "checks": {}, "ok": True}

    def chk(name, cond, detail=None):
        rep["checks"][name] = {"pass": bool(cond), "detail": detail}
        if not cond:
            rep["ok"] = False

    # 1) Primary key
    chk("grid_id_set_equal", set(a["id"]) == set(b_grid["id"]), {"n": len(b_grid)})
    chk("grid_rows_18928", len(a) == len(b_grid) == 18928, [len(a), len(b_grid)])
    # 2) Static columns (composition)
    m = a[["id", "A", "B", "X", "a_eq_b"]].merge(
        b_grid[["id", "A", "B", "X", "a_eq_b"]], on="id", suffixes=("_a", "_b"))
    for c in ["A", "B", "X"]:
        chk(f"static_{c}_equal", bool((m[f"{c}_a"].astype(str) == m[f"{c}_b"].astype(str)).all()))
    chk("static_a_eq_b_equal", bool((m["a_eq_b_a"] == m["a_eq_b_b"]).all()))
    # 3) Label table
    chk("labeled_rows_15225", len(b_lab) == 15225, len(b_lab))
    chk("labeled_id_set_equal", set(b_lab["id"]) == set(a.dropna(subset=["V"])["id"]))
    ml = a.dropna(subset=["V"])[["id"] + NUM].merge(
        b_lab[["id"] + NUM], on="id", suffixes=("_a", "_b"))
    worst = {}
    for c in NUM:
        d = float(np.nanmax(np.abs(ml[f"{c}_a"] - ml[f"{c}_b"])))
        worst[c] = d
    chk("labeled_numeric_max_abs_diff_lt_1e-12", max(worst.values()) < 1e-12, worst)
    # 4) holdout
    chk("holdout_id_set_equal", set(b_ho["id"]) == set(a[a["split"] == "holdout"]["id"]))
    # 5) Pool
    chk("pools_rows_12932", len(b_pool) == 2704 + 8112 + 529 + 1587, len(b_pool))
    name_map = {"q2": "in_q2", "q3": "in_q3", "q2_blind": "blind_q2", "q3_blind": "blind_q3"}
    for k, v in name_map.items():
        sub = b_pool[b_pool["pool"] == k]
        chk(f"pool_{k}_equals_{v}", bool(set(sub["id"]) == set(a_pool.loc[a_pool[v], "id"])),
            {"n_pool_view": len(sub), "n_flag_view": int(a_pool[v].sum())})
    # 6) Manifest caliber re-check: compare caliber by caliber.
    #    The old criterion compared the single-caliber train (217) against the
    #    merged caliber labeled (294) and necessarily failed; the data were fine,
    #    the caliber was not.
    #    The new criterion requires the manifest to register every caliber and
    #    requires each of them to be hit by a recomputation from this repository.
    man = json.load(open(os.path.join(P, "v1", "manifest.json"), encoding="utf-8"))
    fc = man.get("flag_counts", {})
    need = ["a_eq_b_train", "a_eq_b_val", "a_eq_b_holdout", "a_eq_b_labeled", "a_eq_b_grid"]
    lacking = [k for k in need if k not in fc]
    chk("manifest_declares_per_scope_counts", not lacking,
        {"missing": lacking, "declared": [k for k in need if k in fc]})
    ho_ids = set(b_ho["id"])
    scope_pairs = [
        ("a_eq_b_train", (b_lab["split"] == "train", b_lab)),
        ("a_eq_b_val", (b_lab["split"] == "val", b_lab)),
        ("a_eq_b_holdout", (b_grid["id"].isin(ho_ids), b_grid)),
        ("a_eq_b_labeled", (b_lab["a_eq_b"].notna(), b_lab)),
        ("a_eq_b_grid", (b_grid["a_eq_b"].notna(), b_grid)),
    ]
    for key, (mask, tab) in scope_pairs:
        data_v = int((tab.loc[mask, "a_eq_b"] == 1).sum())
        man_v = fc.get(key)
        chk(key.replace("a_eq_b_", "manifest_a_eq_b_") + "_matches_data",
            man_v is not None and int(man_v) == data_v,
            {"manifest": man_v, "data": data_v, "rows_in_scope": int(mask.sum())})

    path = os.path.join(ROOT, "state", "team", "views_equivalence_v1.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    print("WROTE", path, "| OK =", rep["ok"])
    # The exit code must reflect the verdict: writing the criteria file
    # successfully but returning 0 while ok=false makes the gate misread green.
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
