# -*- coding: utf-8 -*-
"""T07 core: a QUBO-native bilinear surrogate model.

Model (one parameter set per X family k):
    z_e = (phi_e - mu) / sigma              # element descriptors, z-scored
    g(a,b|k) = c_k + sum_i u_{ki} a_i + sum_j v_{kj} b_j
               + sum_ij W_{kij} a_i b_j
    W_k = Z Theta_k Z^T                     # physical structure: 52x52
                                            # generated from d x d params
    u_k = alpha_k + A_oh,k*1 + Z theta_k    # free element offsets +
                                            # descriptor linear terms
    V_hat = expm1(g)                        # monotone link: argmin g ==
                                            # argmin V_hat

Why it is designed this way (not an arbitrary choice):
1. A QUBO only admits quadratic forms; defining V_hat as a bilinear form on
   the one-hot vectors makes it writable as a QUBO **by construction**, so
   there is no "train a black box and then approximate it" step and hence no
   approximation error.
2. W = Z Theta Z^T compresses 2704 free parameters down to d^2 (d ~ 16 ->
   256) and generalises across elements through their physical properties;
   only 52 + 52 free one-hot offsets remain, to absorb the element
   specificity that the descriptors do not cover.
3. The target is log1p(V): V is heavy tailed (median 22, maximum 109) and
   residuals in the log domain are closer to a relative error; exp is
   strictly monotone, so minimising g and minimising V_hat give the same
   argmin (the paper must state this).

The interface contract is in state/team/data_contract.md Sec. 5: predict()
and qubo() must agree pointwise to 1e-9.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ELEM_CSV = os.path.join(ROOT, "data", "processed", "elements_v1.csv")


# ---------------------------------------------------------------- descriptors
DROP_NUMERIC = {"block", "group", "atomic_number"}  # ordinal coding / too large a scale: not in the linear basis
BLOCKS = ["s", "p", "d", "f"]


def load_descriptors(path: str = ELEM_CSV):
    e = pd.read_csv(path)
    e["element"] = e["element"].astype(str)
    e = e.sort_values("element").reset_index(drop=True)
    num = [c for c in e.columns if c not in {"element", "block"} and c not in DROP_NUMERIC]
    num = [c for c in num if not c.endswith("_missing")]
    Z = e[num].to_numpy(float)
    # Use one-hot for block (ordinal coding would impose a spurious non-uniform metric)
    blk = pd.get_dummies(e["block"].astype(int), prefix="blk").reindex(
        columns=[f"blk_{i}" for i in (1, 2, 3, 4)], fill_value=0).to_numpy(float)
    Z = np.hstack([Z, blk])
    cols = num + [f"blk_{i}" for i in (1, 2, 3, 4)]
    mu, sd = Z.mean(0), Z.std(0)
    sd[sd == 0] = 1.0
    return e["element"].tolist(), cols, (Z - mu) / sd, mu, sd


# ---------------------------------------------------------------- model
@dataclass
class QUBOSurrogate:
    alpha: float = 1.0
    # Note (checked 2026-11-26): the tail weighting w = 1/(1+V)^gamma is **not**
    # implemented by this class. The caller computes w first and passes it in
    # through fit(..., weights=w) -> fit_family(sample_weight=w); the weighting
    # is genuinely applied.
    # A `gamma: float = 0.0` field used to live here. It was never read anywhere
    # in the class and invited the misreading that setting gamma "takes effect".
    # It has been removed; gamma now appears only as a sweep-grid label in the
    # output JSON.
    target: str = "log1p"
    # Ridge penalty multiplier of Theta (the interaction block).
    # **the two calibers must be chosen explicitly**:
    #   1.0  = the T07 historical caliber (outputs/results/t07_* and the v2
    #          matrices); kept so that old results stay reproducible;
    #   10.0 = the documentation / D3 design caliber (pen_off acts on Theta and
    #          on the one-hot block at the same time); the delivered v3 uses this.
    # Measured (train -> val, identical (A,B) split): with Theta_pen = 10 the
    # out-of-fold rho is higher on 3/3 families:
    #   NO2 .8769 vs .8650 / O3 .7833 vs .7738 / FO2 .8870 vs .8770
    # and the only one of the 8 variants that returns La-Zr is
    # "full fit + Theta_pen = 1", see outputs/reports/r06_*.
    # ! Default = delivered caliber 10.0. Changed from 1.0 to 10.0 on 2026-11-26
    #   (executing Sec. 9 F-1 of the audit report):
    #   if the default stayed at 1.0, any new script that **forgets the argument**
    #   silently inherits the retired v2 caliber; the other way round (default
    #   10.0 plus old scripts writing 1.0 explicitly) a forgotten argument only
    #   yields the current caliber, which is the cheaper mistake.
    #   All 30 legacy call sites pin `pen_theta=1.0` explicitly
    #   (`_scratch/pin_pen_theta.py` locates them with ast rather than by text
    #   substitution, so docstrings stay intact), and
    #   `code/30_models/check_pen_theta_explicit.py` guards the invariant.
    pen_theta: float = 10.0
    elements: list = field(default_factory=list)
    cols: list = field(default_factory=list)
    Z: np.ndarray | None = None
    # Per family: theta (d,d), linA (d,), linB (d,), offA (52,), offB (52,), c
    fams: dict = field(default_factory=dict)

    # ---- Internal
    def _design(self, A_idx, B_idx, fam):
        zA, zB = self.Z[A_idx], self.Z[B_idx]
        n, d = len(A_idx), self.Z.shape[1]
        blocks = [np.ones((n, 1)), zA, zB, (zA[:, :, None] * zB[:, None, :]).reshape(n, d * d)]
        ohA = np.zeros((n, 52)); ohA[np.arange(n), A_idx] = 1.0
        ohB = np.zeros((n, 52)); ohB[np.arange(n), B_idx] = 1.0
        blocks += [ohA, ohB]
        return np.hstack(blocks)

    def _y(self, v):
        return np.log1p(v) if self.target == "log1p" else v

    # ---- Fit
    def fit_family(self, A_idx, B_idx, v, sample_weight=None):
        X = self._design(A_idx, B_idx, None)
        y = self._y(v)
        w = np.ones(len(y)) if sample_weight is None else sample_weight
        sw = np.sqrt(w)
        Xw, yw = X * sw[:, None], y * sw
        d = self.Z.shape[1]
        # Block-wise ridge: the structured block and the one-hot block are
        # regularised separately (the one-hot block needs more shrinkage)
        pen = np.ones(X.shape[1])
        pen[0] = 0.0
        pen[1 + 2 * d: 1 + 2 * d + d * d] = self.pen_theta
        pen[1 + 2 * d + d * d:] = 10.0
        A = Xw.T @ Xw + self.alpha * np.diag(pen)
        b = Xw.T @ yw
        coef = np.linalg.solve(A, b)
        p = 0
        c = float(coef[0]); p = 1
        linA = coef[p:p + d]; p += d
        linB = coef[p:p + d]; p += d
        theta = coef[p:p + d * d].reshape(d, d); p += d * d
        offA = coef[p:p + 52]; p += 52
        offB = coef[p:p + 52]; p += 52
        return {"c": c, "linA": linA, "linB": linB, "theta": theta,
                "offA": offA, "offB": offB}

    def fit(self, df: pd.DataFrame, elements, cols, Z, fam=None, weights=None):
        self.elements, self.cols, self.Z = list(elements), list(cols), Z
        idx = {e: i for i, e in enumerate(elements)}
        ai = df["A"].astype(str).map(idx).to_numpy()
        bi = df["B"].astype(str).map(idx).to_numpy()
        v = df["V"].to_numpy(float)
        w = None if weights is None else np.asarray(weights, float)
        fams = [fam] if fam is not None else sorted(df["X"].astype(str).unique())
        for k in fams:
            m = (df["X"].astype(str) == k).to_numpy()
            self.fams[k] = self.fit_family(ai[m], bi[m], v[m], None if w is None else w[m])
        return self

    # ---- Predict
    def _g(self, df, fam):
        idx = {e: i for i, e in enumerate(self.elements)}
        ai = df["A"].astype(str).map(idx).to_numpy()
        bi = df["B"].astype(str).map(idx).to_numpy()
        p = self.fams[fam]
        zA, zB = self.Z[ai], self.Z[bi]
        g = (p["c"] + zA @ p["linA"] + zB @ p["linB"]
             + np.einsum("ni,ij,nj->n", zA, p["theta"], zB)
             + p["offA"][ai] + p["offB"][bi])
        return g

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        out = np.empty(len(df))
        for k in df["X"].astype(str).unique():
            m = (df["X"].astype(str) == k).to_numpy()
            g = self._g(df[m], k)
            out[m] = np.expm1(g) if self.target == "log1p" else g
        return np.maximum(out, 0.0)

    # ---- QUBO coefficients (contract Sec. 5)
    def qubo(self, fam: str) -> dict:
        p = self.fams[fam]
        W = self.Z @ p["theta"] @ self.Z.T
        u = p["offA"] + self.Z @ p["linA"]
        v = p["offB"] + self.Z @ p["linB"]
        return {"W": W, "u": u, "v": v, "c": p["c"],
                "vars": {"a": list(self.elements), "b": list(self.elements)},
                "link": self.target}

    def qubo_value(self, fam: str, a_idx: int, b_idx: int) -> float:
        p = self.fams[fam]
        zA, zB = self.Z[a_idx], self.Z[b_idx]
        return float(p["c"] + zA @ p["linA"] + zB @ p["linB"]
                     + zA @ p["theta"] @ zB + p["offA"][a_idx] + p["offB"][b_idx])

    def qubo_to_v(self, fam: str, a_idx: int, b_idx: int) -> float:
        g = self.qubo_value(fam, a_idx, b_idx)
        return float(np.expm1(g) if self.target == "log1p" else g)
