# -*- coding: utf-8 -*-
"""SPQC pre-flight: use the **official Kaiwu SDK** to convert the delivery
matrix into the form the machine accepts, and decide whether 8 bits preserve
the ordering.

Why a separate branch (instead of reusing the three existing bit-width
analyses)
--------------------------------------------------------------------------
Three bit-width analyses already existed, each with a different caliber:
  * `metrics/robustness_v1.json::quant`      - lambda-encoded caliber,
                                               |A|max = 268.44 -> 16 / 8 bits
  * `qubo/independent_recheck_v1.json::C3`   - self-built Ising conversion,
                                               |A|max = 36.84 -> 16 / 7 bits
  * `workstreams/W2_surrogate/d4_pipeline.py` - m x m subset caliber,
                                               0.60 / 8.77
None of the three can answer "can the machine run it", because **none of
them is based on an A matrix produced by the official SDK**. What actually
decides the outcome on hardware is the A given by
`kw.qubo_matrix_to_ising_matrix(Q)` and the A after
`kw.adjust_ising_matrix_precision(A, 8)`; this script makes those two steps
the single authoritative caliber.

Criteria (fixed in advance)
--------------------------
* P1 our A and the official A must be **equal in absolute value entry by
  entry** (an overall sign flip is allowed; the SDK uses the negative
  convention); otherwise the whole result is void, because a mismatch means
  the conversion calibers disagree and the bit widths below are meaningless.
* P2 at full precision the argmin of the feasible-set enumeration must equal
  the registered answer (Q2: (22,51) = La-Zr; Q3: O3/Ca-Te).
* P3 "does width b preserve the ordering" = after scaling by
  scale = |A|max / (2^(b-1) - 1) and rounding, the argmin over the feasible
  set is unchanged.
* P4 "usable width" = the smallest b such that the ordering is preserved
  **from b all the way to 16 bits** (a persistence requirement). The
  first-hit width of P3 overstates hardware usability: measured, order
  preservation is not monotone in the width and shows isolated unstable
  bands (Q2 holds at 13/14 bits and flips at 15; Q3 holds at 12, flips at
  13, holds at 14, flips again at 15).

Product: `state/team/qubo/spqc_preflight_v1.json`
Usage:
    <workspace>/_envs/apmcm/Scripts/python.exe -X utf8 code/45_spqc/preflight.py
    (must be _envs/apmcm - kaiwu is installed only there)
"""
from __future__ import annotations

import json
import os
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
QUBO = os.path.join(ROOT, "state", "team", "qubo")
OUT = os.path.join(QUBO, "spqc_preflight_v1.json")
REG = {"q2": [22, 51], "q3": None}      # Q3 comes from matrix enumeration, see below


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S+08:00")


def ising_ours(Q, gauge: bool):
    """Standard QUBO -> Ising -> SPQC A (h_i = l_i/2 + sum_j w_ij/4;
    A_ij = w_ij/8; A_i,aux = h_i/2).

        Beware of two things, both of which **fail silently**:
        1. **h must not contain the diagonal.** Building
           `Wsym = Q + triu(Q,1).T` (diagonal included) and summing it by row
           adds an extra l_i/4 to h - that was the defect of the old
           `independent_recheck.py` (fixed in this round).
        2. **The gauge must be shifted per one-hot block**, and the block
           boundaries are not "first half / second half": Q2 is 52 + 52, Q3 is
           52x6 + 3 (three p blocks, three q blocks, one x block). Splitting at
           n//2 mixes the p and q blocks of Q3 and makes |A|max larger after the
           shift, not smaller.
    """
    n = Q.shape[0]
    l = np.diag(Q).copy()
    W = np.triu(Q, 1)                      # canonical upper triangle: W_ij is the coefficient of x_i x_j
    h = l / 2.0 + (W.sum(1) + W.sum(0)) / 4.0
    if gauge:
        for a, b in block_bounds(n):
            h[a:b] -= h[a:b].mean()
    A = np.zeros((n + 1, n + 1))
    A[:n, :n] = (W / 4.0 + (W / 4.0).T) / 2.0     # w/8 on both sides
    A[:n, n] = h / 2.0
    A[n, :n] = h / 2.0
    return A, h, W


def block_bounds(n: int):
    """One-hot block boundaries: Q2 -> [0,52), [52,104); Q3 -> six 52-blocks plus
    the x block of the three families.
    """
    if n == 104:
        return [(0, 52), (52, 104)]
    if n == 315:
        K, m = 3, 52
        out = [(k * m, (k + 1) * m) for k in range(K)]
        out += [(K * m + k * m, K * m + (k + 1) * m) for k in range(K)]
        out += [(2 * K * m, 2 * K * m + K)]
        return out
    return [(0, n)]


def feasible_spins(n: int, kind: str):
    """Feasible-spin matrix (one feasible state per row, last entry aux = +1)."""
    if kind == "q2":
        m = n // 2
        S = -np.ones((m * m, n + 1))
        S[:, n] = 1.0
        for i in range(m):
            for j in range(m):
                S[i * m + j, i] = 1.0
                S[i * m + j, m + j] = 1.0
        labels = [(i, j) for i in range(m) for j in range(m)]
        return S, labels
    if kind == "q3":
        # Layout (identical to code/40_solve/solve_p2_p3_v2.py::build_q3_ut):
        #   p_{k,i} = k*m + i        (0..155)
        #   q_{k,j} = K*m + k*m + j  (156..311)
        #   x_k     = 2*K*m + k      (312..314)
        K = 3
        m = (n - K) // (2 * K)
        S = -np.ones((K * m * m, n + 1))
        S[:, n] = 1.0
        labels = []
        for k in range(K):
            for i in range(m):
                for j in range(m):
                    r = (k * m + i) * m + j
                    S[r, k * m + i] = 1.0
                    S[r, K * m + k * m + j] = 1.0
                    S[r, 2 * K * m + k] = 1.0
                    labels.append((k, i, j))
        return S, labels
    raise ValueError(kind)


def quantize(A, bits: int):
    amax = float(np.abs(A).max())
    qmax = 2 ** (bits - 1) - 1
    scale = amax / qmax if amax > 0 else 1.0
    return np.round(A / scale) * scale, scale


def analyse(tag: str, path: str, kind: str, elems):
    d = np.load(path)
    Q = np.asarray(d["Q"], float)
    n = Q.shape[0]
    S, labels = feasible_spins(n, kind)
    out = {"file": os.path.relpath(path, ROOT).replace("\\", "/"), "n_variables": n,
           "n_feasible_states": int(S.shape[0]), "calibers": {}}

    # Official A (comparable only under no_gauge; the SDK sign convention is negative)
    import kaiwu as kw
    A_sdk, bias = kw.qubo_matrix_to_ising_matrix(Q)
    A_sdk = np.asarray(A_sdk, float)
    out["sdk"] = {"version": getattr(kw, "__version__", "?"), "ising_shape": list(A_sdk.shape),
                  "bias": float(bias)}

    for cal in ("no_gauge", "gauge"):
        A, h, W = ising_ours(Q, gauge=(cal == "gauge"))
        rec = {"A_absmax": float(np.abs(A).max()),
               "h_absmax": float(np.abs(h).max()),
               "sdk_absdiff_vs_ours": (float(np.abs(np.abs(A) - np.abs(A_sdk)).max())
                                       if cal == "no_gauge" else None),
               "official_bit_width": {str(b): kw.calculate_ising_matrix_bit_width(A, b)
                                      for b in (8,)},
               "official_min_diff": float(kw.get_min_diff(A))}
        # Full-precision argmin
        e_full = np.einsum("mi,ij,mj->m", S, A, S)
        k0 = int(np.argmin(e_full))
        rec["full_precision_argmin"] = (list(labels[k0]) if kind == "q3" else
                                        [int(labels[k0][0]), int(labels[k0][1])])
        rec["full_precision_e"] = float(e_full[k0])
        # The full-precision runner-up gap delta2 and the number of tied states.
        # This is the denominator (epsilon / delta2) on the vertical axis of fig9,
        # and it also quantifies how ill-conditioned the instance itself is: the
        # smaller delta2, the more easily any rounding flips the answer.
        es = np.sort(e_full)
        rec["full_precision_gap_top1_top2"] = float(es[1] - es[0])
        rec["full_precision_n_ties_1e9"] = int(np.sum(es - es[0] <= 1e-9))
        # Per-bit-width order preservation
        bits_tbl = {}
        need = None
        for b in range(6, 17):
            Aq, sc = quantize(A, b)
            e_q = np.einsum("mi,ij,mj->m", S, Aq, S)
            kq = int(np.argmin(e_q))
            ok = (kq == k0)
            # * "Does argmin agree" is a binary coin flip, not robustness: once the
            #   quantisation error is of order delta2 the winner is decided by rounding
            #   noise and may coincide with k0 only by luck (measured: Q2 "passes" at 6
            #   bits yet flips at 7). Looking at max|dE| over all states is far too
            #   conservative (it grows linearly in n and would estimate 14 bits).
            #   What actually matters is **how far the gap moved**:
            #   gap_shift = (post-quantisation top1-top2 gap) - (full-precision delta2);
            #   once it crosses delta2 the former top two have been swapped by rounding
            #   noise.
            gq = float(np.sort(e_q)[1] - np.sort(e_q)[0])
            d2 = rec["full_precision_gap_top1_top2"]
            gshift = gq - d2
            bits_tbl[str(b)] = {"scale": sc, "argmin_same": bool(ok),
                                "gap_shift": gshift,
                                "gap_intact": bool(abs(gshift) < d2),
                                "top1_top2_gap_quantized": gq}
            if ok and need is None:
                need = b
        rec["min_bits_preserving_argmin"] = need
        # Resolvable bit width = the smallest b such that |gap_shift| < delta2 holds
        # for every width from b up to 16.
        resolv = None
        for b in range(16, 5, -1):
            if bits_tbl[str(b)]["gap_intact"]:
                resolv = b
            else:
                break
        rec["min_bits_resolvable_gap"] = resolv
        # * The "first-hit bit width" is not enough: order preservation is **not
        #   monotone** in the bit width (measured: Q2 holds at 13/14 bits and flips
        #   again at 15; Q3 holds at 12, flips at 13, holds at 14, flips at 15). The
        #   hardware accepts only one width, so the usable criterion must be
        #   "order preserved from b all the way up to the maximum width".
        #   First-hit width = optimistic value (overstates hardware usability);
        #   sustained width = conservative value (adopted here).
        sustained = None
        for b in range(16, 5, -1):
            if bits_tbl.get(str(b), {}).get("argmin_same"):
                sustained = b
            else:
                break
        rec["min_bits_preserving_argmin_sustained"] = sustained
        rec["n_flip_bits"] = int(sum(1 for v in bits_tbl.values() if not v["argmin_same"]))
        # Is the per-coefficient criterion (epsilon < delta2 / 2) sufficient? Take
        #   the lowest epsilon / delta2 at which a flip still occurs.
        #   The textbook criterion calls epsilon / delta2 < 0.5 safe; measured, that
        #   value is far below 0.5, so the criterion is insufficient. The reason is
        #   that the Ising energy error is a sum over O(n) terms, not the rounding of
        #   a single coefficient.
        _r = [v["scale"] / 2.0 / rec["full_precision_gap_top1_top2"]
              for v in bits_tbl.values() if not v["argmin_same"]]
        rec["min_ratio_at_flip"] = float(min(_r)) if _r else None
        rec["bits_sweep"] = bits_tbl
        # The matrix adjusted to the official 8-bit precision (this is the form the hardware actually receives)
        try:
            A8 = np.asarray(kw.adjust_ising_matrix_precision(A, 8), float)
            e8 = np.einsum("mi,ij,mj->m", S, A8, S)
            k8 = int(np.argmin(e8))
            rec["official_adjust8"] = {"argmin_same": bool(k8 == k0),
                                       "argmin": (list(labels[k8]) if kind == "q3" else
                                                  [int(labels[k8][0]), int(labels[k8][1])]),
                                       "absmax": float(np.abs(A8).max()),
                                       "n_unique_abs": int(len(np.unique(np.abs(A8))))}
        except Exception as e:                                  # noqa: BLE001
            rec["official_adjust8"] = {"error": f"{type(e).__name__}: {e}"}
        out["calibers"][cal] = rec
    return out


def expected_pair(sol_path: str, col: str):
    """Read the element symbols of the registered pair from the v3 solution file and
    map them back to indices using the solver's alphabetical order.

        No literal (22,40) here: after Theta_pen moved from 1 to 10 the answer
        changed from La-Zr to La-Si and the indices changed with it. Taking the
        answer from the product makes the criterion follow the caliber
        automatically.
    """
    import pandas as pd
    els = pd.read_csv(os.path.join(ROOT, "data", "processed", "elements_v1.csv"))
    order = sorted(els["element"].astype(str).tolist())
    rec = json.load(open(sol_path, encoding="utf-8"))
    a, b = rec["p2_main"]["exact"]["a"], rec["p2_main"]["exact"]["b"]
    return [order.index(a), order.index(b)], f"{a}-{b}"


def main() -> int:
    t0 = time.time()
    els = None
    q2p = os.path.join(QUBO, "q2_matrix_main_v2.npz")
    q3p = os.path.join(QUBO, "q3_matrix_v2.npz")
    outp, tag, exp, exp_name = OUT, "v2", [22, 51], "La-Zr"
    if "--v3" in os.sys.argv[1:]:
        q2p = os.path.join(QUBO, "q2_matrix_main_v3.npz")
        q3p = os.path.join(QUBO, "q3_matrix_v3.npz")
        outp = os.path.join(QUBO, "spqc_preflight_v3.json")
        tag = "v3"
        exp, exp_name = expected_pair(os.path.join(QUBO, "q2_solution_v3.json"), "p2_main")
    rec = {"schema": "apmcm-d/spqc-preflight@1", "created_at": now(), "matrix_set": tag,
           "purpose": "build the hardware-caliber Ising/quantised matrix with the official Kaiwu SDK and decide whether 8 bits preserve order",
           "criteria": {
               "P1": "P1: our A equals the official A elementwise in absolute value (a global sign flip is allowed)",
               "P2": "P2: the full-precision feasible argmin equals the registered answer",
               "P3": "P3: b-bit order preservation = argmin unchanged after rounded scaling (first-hit bits, optimistic)",
               "P4": "P4: usable bits = the smallest b from which every width up to 16 preserves order (sustained bits, adopted here)"},
           "instances": {}}
    rec["instances"]["q2"] = analyse("q2", q2p, "q2", els)
    rec["instances"]["q3"] = analyse("q3", q3p, "q3", els)

    p1 = all(abs(v["calibers"]["no_gauge"]["sdk_absdiff_vs_ours"]) < 1e-9
             for v in rec["instances"].values())
    p2 = (rec["instances"]["q2"]["calibers"]["no_gauge"]["full_precision_argmin"] == list(exp))
    rec["verdict"] = {"P1_ising_conversion_matches_sdk": bool(p1),
                      "P2_full_precision_argmin_registered": bool(p2),
                      "registered_pair": exp_name,
                      "note": f"P2 checks the registered pair only for Q2 {exp_name}; the Q3 registered solution and caliber sensitivity are in Sec. 5.6"}
    rec["elapsed_s"] = round(time.time() - t0, 2)
    with open(outp, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    for k, v in rec["instances"].items():
        for cal, r in v["calibers"].items():
            print(f"{k} {cal:9s} |A|max={r['A_absmax']:.4f} sdk|Δ|={r['sdk_absdiff_vs_ours']} "
                  f"first-hit={r['min_bits_preserving_argmin']} sustained={r['min_bits_preserving_argmin_sustained']} "
                  f"resolvable={r.get('min_bits_resolvable_gap')} "
                  f"argmin={r['full_precision_argmin']} "
                  f"gap_top1_top2={r['full_precision_gap_top1_top2']:.6g} "
                  f"official8_same={r['official_adjust8'].get('argmin_same')}")
    print("verdict:", json.dumps(rec["verdict"], ensure_ascii=False))
    print("OUT =", outp)
    return 0 if p1 and p2 else 1


if __name__ == "__main__":
    raise SystemExit(main())
