# -*- coding: utf-8 -*-
"""Quality evaluation Sec. 5.4 / Sec. 8.2-1: leave-pair-out for the P2/P3 QUBO
argmin.

The objection raised by the evaluation report: the P2/P3 fit uses all 15,225
rows of 02 U 03, and both La-Si and Ca-Te are inside the training set, so the
so-called "ground-truth check" is an in-sample post-hoc comparison, not a
held-out validation. The cheapest remedy is to delete **all 7 rows** of that
(A,B) pair from the training set, refit, re-encode and re-enumerate, and then
see whether the argmin is still the same pair.

This script only addresses argmin stability (not the hardware side), with
four conditions:
  Q2: full (negative control, must reproduce La-Si / V_hat = 5.146092)
      drop(La,Si)    - the main solution is held out
      drop(La,Zr)    - the runner-up is held out (control: change the pair
                       and the argmin should return to La-Si)
  Q3: full (negative control, must reproduce O3/Ca-Te / V_hat = 4.022667)
      drop(Ca,Te)    - the main solution is held out
      drop(La,Si)    - the main solution of another family is held out
                       (should not affect the O3 conclusion)

Caliber: v3 (alpha=1.0, pen_theta=10.0, log1p, all labelled rows). The argmin
is taken on g, which is equivalent to V_hat.
Output: state/team/metrics/leave_pair_out_argmin_v1.json
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "code", "30_models"))
from qubo_surrogate import QUBOSurrogate, load_descriptors  # noqa: E402

GRID = os.path.join(ROOT, "data", "processed", "grid_v1.parquet")
Q2 = os.path.join(ROOT, "state", "team", "qubo", "q2_solution_v3.json")
Q3 = os.path.join(ROOT, "state", "team", "qubo", "q3_solution_v3.json")
OUT = os.path.join(ROOT, "state", "team", "metrics", "leave_pair_out_argmin_v1.json")

PEN_THETA = 10.0
FAM3 = ["O3", "NO2", "FO2"]


def fit(lab, elements, cols, Z):
    m = QUBOSurrogate(alpha=1.0, pen_theta=PEN_THETA)
    m.fit(lab, elements, cols, Z)
    return m


def argmin_fam(m, fam, elements):
    q = m.qubo(fam)
    F = q["c"] + q["u"][:, None] + q["v"][None, :] + q["W"]
    i, j = np.unravel_index(np.argmin(F), F.shape)
    flat = np.sort(F, axis=None)
    rank_of = {}
    return {
        "a": elements[i], "b": elements[j], "i": int(i), "j": int(j),
        "g": float(F[i, j]), "V_hat": float(np.expm1(F[i, j])),
        "top5": [{"a": elements[p], "b": elements[qq],
                  "g": float(F[p, qq]), "V_hat": float(np.expm1(F[p, qq]))}
                 for p, qq in [np.unravel_index(t, F.shape)
                               for t in np.argsort(F, axis=None)[:5]]],
        "_F": F,
    }


def rank_of_pair(F, i, j):
    return int((F < F[i, j]).sum() + 1)


def drop_pair(lab, a, b):
    m = (lab["A"].astype(str) == a) & (lab["B"].astype(str) == b)
    return lab.loc[~m].reset_index(drop=True), int(m.sum())


def main() -> int:
    t0 = time.time()
    g = pd.read_parquet(GRID)
    g["X"] = g["X"].astype(str)
    lab = g.dropna(subset=["V"]).reset_index(drop=True)
    elements, cols, Z, mu, sd = load_descriptors()
    assert set(lab["A"].astype(str)) <= set(elements)

    q2 = json.load(open(Q2, encoding="utf-8"))
    q3 = json.load(open(Q3, encoding="utf-8"))["p3"]
    ref2 = q2["p2_main"]["exact"]
    ref3 = q3["exact"]

    rep = {
        "schema": "apmcm-d/leave-pair-out-argmin@1",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "purpose": ("Answer to review report Sec. 5.4: the P2/P3 main solutions sit inside the training set, "
                    "so the truth check is in-sample. Here the whole pair is held out and refitted: does argmin still pick it?"),
        "caliber": {"alpha": 1.0, "pen_theta": PEN_THETA, "target": "log1p(V)",
                    "fit_rows_full": int(len(lab)),
                    "argmin_space": "the full 52x52 pool of g (equivalent to V_hat)"},
        "q2": {}, "q3": {}, "verdict": {},
    }

    # ---------------- Q2
    m_full = fit(lab, elements, cols, Z)
    a_full = argmin_fam(m_full, "NO2", elements)
    neg_ok2 = (abs(a_full["V_hat"] - ref2["V_hat"]) < 1e-9
               and a_full["a"] == ref2["a"] and a_full["b"] == ref2["b"])
    rep["q2"]["full"] = {k: v for k, v in a_full.items() if k != "_F"}
    rep["q2"]["full"]["matches_v3"] = bool(neg_ok2)
    # The original argmin has rank 1; after leaving the pair out, look at its rank again
    for tag, (a, b) in {
        "drop_main_La_Si": ("La", "Si"),
        "drop_alt_La_Zr": ("La", "Zr"),
    }.items():
        lab2, n_drop = drop_pair(lab, a, b)
        m = fit(lab2, elements, cols, Z)
        r = argmin_fam(m, "NO2", elements)
        rec = {k: v for k, v in r.items() if k != "_F"}
        rec["dropped_rows"] = n_drop
        rec["orig_pair"] = [a, b]
        rec["orig_pair_rank_after_drop"] = rank_of_pair(
            r["_F"], elements.index(a), elements.index(b))
        rec["argmin_changed_vs_full"] = bool(
            (r["a"], r["b"]) != (a_full["a"], a_full["b"]))
        rep["q2"][tag] = rec

    # ---------------- Q3
    per_full = {}
    for fam in FAM3:
        r = argmin_fam(m_full, fam, elements)
        per_full[fam] = {k: v for k, v in r.items() if k != "_F"}
    g_best = min(per_full[f]["g"] for f in FAM3)
    best_fam = min(FAM3, key=lambda f: per_full[f]["g"])
    neg_ok3 = (best_fam == ref3["x"] and per_full[best_fam]["a"] == ref3["a"]
               and per_full[best_fam]["b"] == ref3["b"]
               and abs(per_full[best_fam]["V_hat"] - ref3["V_hat"]) < 1e-9)
    rep["q3"]["full"] = {"per_x": per_full, "global_argmin_x": best_fam,
                         "matches_v3": bool(neg_ok3),
                         "delta_g": {f: per_full[f]["g"] - g_best for f in FAM3}}

    for tag, (a, b) in {
        "drop_main_Ca_Te": ("Ca", "Te"),
        "drop_other_La_Si": ("La", "Si"),
    }.items():
        lab2, n_drop = drop_pair(lab, a, b)
        m = fit(lab2, elements, cols, Z)
        per = {}
        for fam in FAM3:
            r = argmin_fam(m, fam, elements)
            per[fam] = {k: v for k, v in r.items() if k != "_F"}
        gb = min(per[f]["g"] for f in FAM3)
        bf = min(FAM3, key=lambda f: per[f]["g"])
        rep["q3"][tag] = {
            "dropped_rows": n_drop, "orig_pair": [a, b], "per_x": per,
            "global_argmin_x": bf,
            "global_argmin": [per[bf]["a"], per[bf]["b"]],
            "delta_g": {f: per[f]["g"] - gb for f in FAM3},
            "argmin_changed_vs_full": bool(
                (bf, per[bf]["a"], per[bf]["b"]) !=
                (best_fam, per_full[best_fam]["a"], per_full[best_fam]["b"])),
        }

    rep["verdict"] = {
        "q2_negative_control": "PASS" if neg_ok2 else "FAIL",
        "q3_negative_control": "PASS" if neg_ok3 else "FAIL",
        "q2_main_survives_drop": not rep["q2"]["drop_main_La_Si"]["argmin_changed_vs_full"],
        "q2_alt_drop_returns_main": (
            (rep["q2"]["drop_alt_La_Zr"]["a"], rep["q2"]["drop_alt_La_Zr"]["b"])
            == ("La", "Si")),
        "q3_main_survives_drop": not rep["q3"]["drop_main_Ca_Te"]["argmin_changed_vs_full"],
        "elapsed_s": round(time.time() - t0, 2),
    }

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)

    print("[lpo-argmin] saved", OUT)
    print(f"Q2 full: {a_full['a']}-{a_full['b']} V_hat={a_full['V_hat']:.6f} "
          f"matches_v3={neg_ok2}")
    for tag in ("drop_main_La_Si", "drop_alt_La_Zr"):
        r = rep["q2"][tag]
        print(f"  {tag}: {r['a']}-{r['b']} V_hat={r['V_hat']:.6f} "
              f"changed={r['argmin_changed_vs_full']} "
              f"orig_rank={r['orig_pair_rank_after_drop']} dropped={r['dropped_rows']}")
    print(f"Q3 full: {best_fam}/{per_full[best_fam]['a']}-{per_full[best_fam]['b']} "
          f"V_hat={per_full[best_fam]['V_hat']:.6f} matches_v3={neg_ok3}")
    for tag in ("drop_main_Ca_Te", "drop_other_La_Si"):
        r = rep["q3"][tag]
        print(f"  {tag}: {r['global_argmin_x']}/{r['global_argmin'][0]}-{r['global_argmin'][1]} "
              f"changed={r['argmin_changed_vs_full']} dropped={r['dropped_rows']}")
        print("     delta_g:", {k: round(v, 5) for k, v in r["delta_g"].items()})
    print("verdict:", rep["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
