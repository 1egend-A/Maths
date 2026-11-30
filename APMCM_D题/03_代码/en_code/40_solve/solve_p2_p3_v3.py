# -*- coding: utf-8 -*-
"""P2 / P3 delivery matrices v3: fix the Theta penalty caliber (1.0 -> 10.0);
everything else is line-for-line the same mathematics as v2.

Why v3 exists
-------------
The audit found that the Theta-block penalty in `qubo_surrogate.py` was 1.0
while both the documentation (progress report Sec. 4.3) and the selected D3
implementation (`d3_models.py::fit_bilinear` with `pen_off=10.0`, acting on
Theta and the one-hot block together) used 10.0. This is not a second
legitimate caliber, it is **the delivered code disagreeing with the model
that was selected**:

* out-of-fold rho (train -> val, (A,B) grouped): Theta_pen = 10 is higher on
  3/3 families (NO2 .8769/.8650, O3 .7833/.7738, FO2 .8870/.8770);
* the 8 variants of R06: La-Zr wins only in one combination, "full fit +
  Theta_pen = 1" (2/8), whereas La-Si wins 6/8 and always ranks 1-2; all
  4/4 combinations with Theta_pen = 10 return La-Si.

v2 is kept and not overwritten (so history stays reproducible); v3 is the
delivery caliber of the paper. Both solution sets are written to disk so that
the caliber-sensitivity section can quote them side by side.

Output
------
    state/team/qubo/q2_matrix_main_v3.npz
    state/team/qubo/q2_matrix_margin_v3.npz
    state/team/qubo/q3_matrix_v3.npz
    state/team/qubo/q2_solution_v3.json
    state/team/qubo/q3_solution_v3.json
    state/team/qubo/matrix_manifest_v3.json

Usage
-----
    <workspace>/.venvs/mmenv/Scripts/python.exe -X utf8 code/40_solve/solve_p2_p3_v3.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "30_models"))
import solve_p2_p3_v2 as base                     # noqa: E402  same mathematics, only the model caliber changes
from qubo_surrogate import QUBOSurrogate, load_descriptors  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
GRID = os.path.join(ROOT, "data", "processed", "grid_v1.parquet")
OUT = os.path.join(ROOT, "state", "team", "qubo")
PEN_THETA = 10.0
VERSION = "v3"
N_BOOT_Q2 = 500
N_BOOT_Q3 = 200


def sha256(path, n=16):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:n]


def fit(pen_theta):
    return QUBOSurrogate(alpha=1.0, pen_theta=pen_theta)


def _hardware_bits():
    """Read the usable bit widths from the official SDK pre-flight product; **do
    not hard-code a second copy of the numbers in this script**.

        Origin: after Theta_pen went from 1 to 10 the whole A matrix changed, the
        order-preserving width of Q2 moved from 7 to 8/11 (first-hit/sustained)
        and that of Q3 from 9 to 8. The numbers used to be written in two places
        and inevitably drifted whenever the caliber changed.
        Single source of truth = state/team/qubo/spqc_preflight_v3.json (the only
        place that uses kaiwu).
    """
    p = os.path.join(OUT, "spqc_preflight_v3.json")
    if not os.path.exists(p):
        return {"status": "pending_preflight", "hint": "run code/45_spqc/preflight.py --v3 first"}
    pf = json.load(open(p, encoding="utf-8"))
    hb = {"source": "state/team/qubo/spqc_preflight_v3.json",
          "caliber": "gauge; bits come in two grades, sustained order preservation and unshifted rounded gap; do not mix them"}
    for k in ("q2", "q3"):
        r = pf["instances"][k]["calibers"]["gauge"]
        hb[k] = {"A_absmax": round(r["A_absmax"], 4),
                 "delta2": round(r["full_precision_gap_top1_top2"], 6),
                 "first_bits": r["min_bits_preserving_argmin"],
                 "sustained_bits": r["min_bits_preserving_argmin_sustained"],
                 "gap_resolvable_bits": r.get("min_bits_resolvable_gap"),
                 "n_flip_bits_6to16": r["n_flip_bits"],
                 "official_adjust8_same": r["official_adjust8"].get("argmin_same")}
    return hb


def bootstrap_q2(lab, elements, cols, Z, ai, bi, v, ref_ij, n_boot=N_BOOT_Q2, seed=2026):
    """(A,B)-pair bootstrap: with one row per pair in the single NO2 family, row
    resampling is equivalent to pair resampling (uniqueness of the pairs is
    asserted).
    """
    rng = np.random.default_rng(seed)
    n = len(ai)
    assert len(set(zip(ai, bi))) == n, "duplicate (A,B) pairs in the NO2 family; row resampling is not equivalent"
    picks, ranks, freq = {}, [], 0
    for _ in range(n_boot):
        sel = rng.integers(0, n, n)
        m = fit(PEN_THETA)
        m.fit(pd.DataFrame({"A": [elements[i] for i in ai[sel]],
                            "B": [elements[i] for i in bi[sel]],
                            "X": "NO2", "V": v[sel]}), elements, cols, Z)
        q = m.qubo("NO2")
        F = q["c"] + q["u"][:, None] + q["v"][None, :] + q["W"]
        i, j = np.unravel_index(np.argmin(F), F.shape)
        picks[(int(i), int(j))] = picks.get((int(i), int(j)), 0) + 1
        if (i, j) == ref_ij:
            freq += 1
        ranks.append(int(np.sum(F < F[ref_ij[0], ref_ij[1]])) + 1)
    srt = sorted(picks.items(), key=lambda kv: -kv[1])
    cover = {}
    for th in (0.5, 0.8):
        acc, k = 0.0, 0
        for _, c in srt:
            acc += c / n_boot
            k += 1
            if acc >= th:
                break
        cover[f"set_size_for_{th}"] = k
    return {"n_boot": n_boot, "seed": seed, "freq_ref": freq / n_boot,
            "rank_median": float(np.median(ranks)),
            "rank_p95": float(np.percentile(ranks, 95)),
            "n_distinct_argmin": len(picks), "coverage": cover,
            "top8": [{"a": elements[i], "b": elements[j], "i": int(i), "j": int(j),
                      "freq": c / n_boot} for (i, j), c in srt[:8]]}


def bootstrap_q3(lab, elements, cols, Z, families, ref, n_boot=N_BOOT_Q3, seed=2026):
    """Resample rows separately within each of the three families (samples are
    independent inside a family) and take the global argmin of 3x52x52 each
    time.
    """
    rng = np.random.default_rng(seed)
    sub = {k: lab[lab["X"].astype(str) == k].reset_index(drop=True) for k in families}
    picks = {}
    for _ in range(n_boot):
        best = (np.inf, None)
        for k in families:
            d = sub[k]
            sel = rng.integers(0, len(d), len(d))
            m = fit(PEN_THETA)
            m.fit(d.iloc[sel].reset_index(drop=True), elements, cols, Z)
            q = m.qubo(k)
            F = q["c"] + q["u"][:, None] + q["v"][None, :] + q["W"]
            i, j = np.unravel_index(np.argmin(F), F.shape)
            if F[i, j] < best[0]:
                best = (float(F[i, j]), (k, int(i), int(j)))
        picks[best[1]] = picks.get(best[1], 0) + 1
    srt = sorted(picks.items(), key=lambda kv: -kv[1])
    cover = {}
    for th in (0.5, 0.8):
        acc, k = 0.0, 0
        for _, c in srt:
            acc += c / n_boot
            k += 1
            if acc >= th:
                break
        cover[f"set_size_for_{th}"] = k
    return {"n_boot": n_boot, "seed": seed, "freq_ref": picks.get(tuple(ref), 0) / n_boot,
            "n_distinct": len(picks), "coverage": cover,
            "top8": [{"x": k, "a": elements[i], "b": elements[j], "freq": c / n_boot}
                     for (k, i, j), c in srt[:8]]}


def main():
    t0 = time.time()
    g = pd.read_parquet(GRID)
    g["X"] = g["X"].astype(str)
    lab = g.dropna(subset=["V"]).reset_index(drop=True)
    elements, cols, Z, mu, sd = load_descriptors()
    idx = {e: i for i, e in enumerate(elements)}

    rep = {"schema": "apmcm-d/qubo-solution@3",
           "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "supersedes": "q2_solution_v2.json (Theta_pen=1); v2 kept as a caliber reference",
           "why_v3": "the Theta block penalty disagreed with the documented D3 choice (1.0 vs 10.0); after the fix the out-of-fold rho is higher in 3/3 families,"
                     "and the answer moves from La-Zr to La-Si (true value 0.0324, rank 1 on the labelled track)",
           "spec": {"descriptors": "T07_16 (12 numeric + 4 block one-hot, z-scored)",
                    "target": "g = log1p(V)", "alpha": 1.0,
                    "pen_theta": PEN_THETA, "pen_onehot": 10.0,
                    "fit_rows": int(len(lab)),
                    "fit_note": "P2/P3 specify training V-hat on 02+03, so all 15,225 rows",
                    "holdout_used": False},
           "convention": {"form": "E(x)=ΣQ_ii x_i + Σ_{i<j}Q_ij x_i x_j + offset",
                          "storage": "upper triangular only"}}

    models = {}
    for tag, eps in (("main", None), ("margin", 0.01)):
        m = fit(PEN_THETA)
        if eps is None:
            m.fit(lab, elements, cols, Z)
        else:
            lab2 = lab.copy()
            lab2["V"] = base.v_margin(lab, eps=eps)
            m.fit(lab2, elements, cols, Z)
        models[tag] = m

    mats, out = {}, {}
    # ---------------- P2
    no2 = lab[lab["X"] == "NO2"].reset_index(drop=True)
    ai = no2["A"].astype(str).map(idx).to_numpy()
    bi = no2["B"].astype(str).map(idx).to_numpy()
    v_no2 = no2["V"].to_numpy(float)
    for tag, m in models.items():
        q = m.qubo("NO2")
        W, u, v, c = q["W"], q["u"], q["v"], q["c"]
        lam_star, lam_detail = base.lam_crit_q2(W, u, v, c)
        lam = 2.0 * lam_star
        Q, off = base.build_q2_ut(W, u, v, c, lam)
        F = c + u[:, None] + v[None, :] + W
        i, j = np.unravel_index(np.argmin(F), F.shape)
        order = np.argsort(F, axis=None)
        g_best = float(F[i, j])
        gap200 = float(np.median(np.diff(np.sort(F, axis=None)[:200])))
        chk = base.manifold_check_ut(Q, off, W, u, v, c, lam=lam, kind="q2")
        assert chk["passed"], f"manifold reproduction failed {chk}"

        e_sw, sol_sw = base.sa_manifold(F, n_steps=20000, restarts=8, seed=2026)
        i_sw, j_sw = int(sol_sw[0]), int(sol_sw[1])
        e_sa, x_sa = base.sa(Q, off, n_steps=40000, restarts=16, seed=2026)
        a_sa, b_sa = int(np.argmax(x_sa[:52])), int(np.argmax(x_sa[52:]))
        feas = (x_sa[:52].sum() == 1) and (x_sa[52:].sum() == 1)

        # Candidate set: top-12 plus the ground truth of the measured tracks (valid
        # only for the 2,175 labelled rows)
        tv = pd.Series(v_no2).groupby([ai, bi]).min()
        cand = []
        for t in order[:12]:
            p, qq = np.unravel_index(t, F.shape)
            rec = {"a": elements[p], "b": elements[qq], "i": int(p), "j": int(qq),
                   "g": float(F[p, qq]), "V_hat": float(np.expm1(F[p, qq])),
                   "delta_g_vs_best": float(F[p, qq] - g_best)}
            key = (p, qq)
            if key in tv.index:
                rec["V_true"] = float(tv.loc[key])
                rec["true_rank_of_2175"] = int((tv < tv.loc[key]).sum() + 1)
                rec["track"] = "labeled"
            else:
                rec["V_true"] = None
                rec["track"] = "blind (holdout, no ground truth)"
            cand.append(rec)

        rep[f"p2_{tag}"] = {
            "x_family": "NO2", "lam": lam, "target": ("V" if tag == "main" else "V_eps(eps=0.01)"),
            "lam_critical": lam_detail, "lam_over_critical": 2.0,
            "exact": {"a": elements[i], "b": elements[j], "i": int(i), "j": int(j),
                      "g": g_best, "V_hat": float(np.expm1(g_best))},
            "sa_swap": {"a": elements[i_sw], "b": elements[j_sw], "g": float(F[i_sw, j_sw]),
                        "hit_exact": bool(i == i_sw and j == j_sw),
                        "delta_g": float(F[i_sw, j_sw] - g_best), "n_steps": 20000, "restarts": 8},
            "sa_bits": {"a": elements[a_sa], "b": elements[b_sa], "feasible_onehot": bool(feas),
                        "energy": e_sa, "hit_exact": bool(i == a_sa and j == b_sa),
                        "n_steps": 40000, "restarts": 16},
            "candidates": cand,
            "bitflip_barrier": {"lam": lam, "median_gap_between_top200_feasible": gap200,
                                "ratio_lam_over_gap": float(lam / gap200)},
            "coeff_stats": base.coeff_stats_ut(Q),
            "constraint": {"onehot_groups": 2, "target_sum": 1, "group_size": 52},
            "manifold_check": chk,
            "link_note": "the QUBO minimises g=log1p(V-hat); exp is strictly monotone, so the argmin is equivalent"}
        mats[f"q2_matrix_{tag}_{VERSION}.npz"] = (Q, off)
        out[f"p2_{tag}"] = (Q, off, i, j, g_best)
        print(f"[P2-{tag}] A={elements[i]} B={elements[j]} V_hat={np.expm1(g_best):.6f} "
              f"λ*={lam_star:.4f} λ={lam:.4f} swap={i_sw == i and j_sw == j} {chk['max_abs_dev']:.2e}")

    # ---------------- P3
    fam3 = ["O3", "NO2", "FO2"]
    blocks = []
    for k in fam3:
        q = models["main"].qubo(k)
        blocks.append({"x": k, "W": q["W"], "u": q["u"], "v": q["v"], "c": q["c"]})
    lam_star3, lam3_detail, binding = 0.0, {}, None
    for k, b in enumerate(blocks):
        ls, det = base.lam_crit_q2(b["W"], b["u"], b["v"], b["c"])
        lam3_detail[fam3[k]] = {"lam_star": ls, **det}
        if ls > lam_star3:
            lam_star3, binding = ls, fam3[k]
    lam3 = 2.0 * lam_star3
    lam3_detail["binding_family"] = binding
    Q3, off3 = base.build_q3_ut(blocks, lam3)
    chk3 = base.manifold_check_ut(Q3, off3, blocks, None, None, None, lam=lam3, kind="q3")
    assert chk3["passed"], f"Q3 manifold reproduction failed {chk3}"

    per_x, best, matsF = {}, (None, None, None, np.inf), []
    g_by_fam = {}
    for k, b in enumerate(blocks):
        Fk = b["c"] + b["u"][:, None] + b["v"][None, :] + b["W"]
        matsF.append(Fk)
        ii, jj = np.unravel_index(np.argmin(Fk), Fk.shape)
        per_x[fam3[k]] = {"a": elements[ii], "b": elements[jj], "i": int(ii), "j": int(jj),
                          "g": float(Fk[ii, jj]), "V_hat": float(np.expm1(Fk[ii, jj]))}
        g_by_fam[fam3[k]] = float(Fk[ii, jj])
        if Fk[ii, jj] < best[3]:
            best = (k, int(ii), int(jj), float(Fk[ii, jj]))
    e_sw3, sol3 = base.sa_manifold(matsF, n_steps=20000, restarts=8, seed=2027)
    e_sa3, x_sa3 = base.sa(Q3, off3, n_steps=60000, restarts=20, seed=2027)
    xk = int(np.argmax(x_sa3[2 * 3 * 52:]))
    a_sa3 = int(np.argmax(x_sa3[xk * 52:(xk + 1) * 52]))
    b_sa3 = int(np.argmax(x_sa3[3 * 52 + xk * 52: 3 * 52 + (xk + 1) * 52]))
    feas3 = (x_sa3[:156].sum() == 1 and x_sa3[156:312].sum() == 1 and x_sa3[312:].sum() == 1)
    rep["p3"] = {
        "lam": lam3, "lam_critical": lam3_detail, "lam_over_critical": 2.0,
        "n_vars": int(Q3.shape[0]),
        "exact": {"x": fam3[best[0]], "a": elements[best[1]], "b": elements[best[2]],
                  "g": best[3], "V_hat": float(np.expm1(best[3]))},
        "sa_swap": {"x": fam3[int(sol3[0])], "a": elements[int(sol3[1])], "b": elements[int(sol3[2])],
                    "hit_exact": bool((int(sol3[0]), int(sol3[1]), int(sol3[2])) == best[:3])},
        "sa_bits": {"x": fam3[xk], "a": elements[a_sa3], "b": elements[b_sa3],
                    "feasible_onehot": bool(feas3)},
        "per_x_best": per_x,
        "family_delta_g": {k: v - min(g_by_fam.values()) for k, v in g_by_fam.items()},
        "coeff_stats": base.coeff_stats_ut(Q3),
        "constraint": {"n_vars": 315, "blocks": 3, "onehot_per_block": 52},
        "manifold_check": chk3,
    }
    mats[f"q3_matrix_{VERSION}.npz"] = (Q3, off3)
    print(f"[P3] X={fam3[best[0]]} A={elements[best[1]]} B={elements[best[2]]} "
          f"V_hat={np.expm1(best[3]):.6f} λ*={lam_star3:.4f} family Delta_g="
          f"{ {k: round(v - min(g_by_fam.values()), 4) for k, v in g_by_fam.items()} }")

    # ---------------- bootstrap (v3 caliber)
    print("[boot] Q2 ...", flush=True)
    b2 = bootstrap_q2(lab, elements, cols, Z, ai, bi, v_no2, out["p2_main"][2:4])
    print(f"       freq(ref)={b2['freq_ref']:.3f} median={b2['rank_median']:.1f} "
          f"cover={b2['coverage']}", flush=True)
    print("[boot] Q3 ...", flush=True)
    b3 = bootstrap_q3(lab, elements, cols, Z, fam3, (fam3[best[0]], best[1], best[2]))
    print(f"       freq(ref)={b3['freq_ref']:.3f} cover={b3['coverage']}", flush=True)
    rep["p2_candidate_set"] = {
        "bootstrap": b2,
        "why": "bootstrap frequency < 0.5, so contract 5.3 requires a candidate set rather than a unique optimum",
        "candidates_top12": rep["p2_main"]["candidates"],
        "note": "V_true / true_rank_of_2175 apply only to the labelled track; the blind track has no ground truth"}
    rep["p3"]["bootstrap"] = b3

    # ---------------- Decision block (quoted directly in the paper)
    c0 = rep["p2_main"]["candidates"][0]
    c1 = rep["p2_main"]["candidates"][1]
    # Family identifiability: how many of the top-8 belong to the dominant family
    # and what their cumulative frequency is; computed on the fly, never hard-coded
    _fam0 = rep["p3"]["exact"]["x"]
    _occ = [t for t in b3.get("top8", []) if t["x"] == _fam0]
    rep["decision"] = {
        "p2_primary": {"pair": [c0["a"], c0["b"]], "g": c0["g"], "V_hat": c0["V_hat"],
                       "V_true": c0.get("V_true"), "true_rank_of_2175": c0.get("true_rank_of_2175")},
        "p2_alternatives": [{"pair": [c["a"], c["b"]], "delta_g": c["delta_g_vs_best"],
                             "V_true": c.get("V_true"), "track": c["track"]}
                            for c in rep["p2_main"]["candidates"][1:4]],
        "p2_strength": ("unique optimum" if b2["freq_ref"] >= 0.5 else
                        f"candidate set (ref frequency {b2['freq_ref']:.3f} < 0.5; "
                        f"covering 0.5 needs {b2['coverage']['set_size_for_0.5']} pairs)"),
        "p3_primary": rep["p3"]["exact"],
        "p3_note": (f"the ref frequency is that of the exact triplet; family {_fam0} occupies "
                    f"{len(_occ)} seats (cumulative {sum(t['freq'] for t in _occ):.3f})"),
        "p3_strength": (f"candidate set (ref frequency {b3['freq_ref']:.3f}; "
                        f"covering 0.5 needs {b3['coverage']['set_size_for_0.5']} pairs)"),
        "p3_family_identifiable": bool(max(rep["p3"]["family_delta_g"].values()) > 0.2),
        "hardware_bits": _hardware_bits(),
        "do_not_claim": ["P2 unique optimum", "absolute V-hat usable as a threshold", "merging the three-family recalls into one number",
                         "already run on SPQC hardware"]
    }

    # ---------------- Persist
    with open(os.path.join(OUT, f"q2_solution_{VERSION}.json"), "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in rep.items() if k != "p3"}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, f"q3_solution_{VERSION}.json"), "w", encoding="utf-8") as f:
        json.dump({"schema": rep["schema"], "p3": rep["p3"]}, f, ensure_ascii=False, indent=1)
    for name, (Q, off) in mats.items():
        np.savez_compressed(os.path.join(OUT, name), Q=Q, offset=off)

    man = {"schema": "apmcm-d/matrix-manifest@3",
           "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "supersedes": "matrix_manifest_v2.json",
           "caliber": {"pen_theta": PEN_THETA, "pen_onehot": 10.0, "fit_rows": int(len(lab)),
                       "model": "QUBOSurrogate rank16 d=16 log1p"},
           "files": {}}
    for name in list(mats) + [f"q2_solution_{VERSION}.json", f"q3_solution_{VERSION}.json"]:
        p = os.path.join(OUT, name)
        man["files"][name] = {"sha256_16": sha256(p), "bytes": os.path.getsize(p)}
    with open(os.path.join(OUT, f"matrix_manifest_{VERSION}.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=1)

    print(f"WROTE {OUT}  {time.time() - t0:.1f}s")
    print(json.dumps(rep["decision"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
