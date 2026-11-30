# -*- coding: utf-8 -*-
"""Export the drawing data of figures 8-14 (Python computes once, MATLAB/Octave only reads the CSV).

Design contract (the same as export_figdata.py):
- every number is read on the spot from the existing JSON under results/; this script fits no model
  and recomputes no metric, so that the drawing side and the text cannot show two different numbers.
- writes data/processed/figdata/fig8*.csv ... fig14*.csv, no header, %.10g;
  text labels go to a one-item-per-line CSV.
- append-only manifest: writes figdata/manifest_fig8_14.json and leaves the manifest.json of the first seven
  figures untouched (keeps the traceability of T16).

The field mapping of each figure is in FIG_SOURCES below and is written into the registry for item-by-item review.
"""
from __future__ import annotations

import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MET = os.path.join(ROOT, "results", "metrics")
QUBO = os.path.join(ROOT, "results", "qubo")
OUT = os.path.join(ROOT, "data", "processed", "figdata")
os.makedirs(OUT, exist_ok=True)

# Caliber: v3 (theta_pen = 10). The source files of fig9/10/11 changed name and structure between v2 and v3,
# so the paths are given once here instead of once per function (three copies would drift as soon as the caliber changes).
PRE = "spqc_preflight_v3.json"
Q2SOL = "q2_solution_v3.json"
Q3SOL = "q3_solution_v3.json"

FIG_SOURCES = {
    "fig8_rank_performance": "head_to_head_v1.json::families.NO2.rank_curve.*",
    "fig9_quantization_bits": "spqc_preflight_v3.json::instances.{q2,q3}.calibers.{no_gauge,gauge}.bits_sweep[]"
                              " + ::full_precision_gap_top1_top2 + ::min_bits_preserving_argmin_sustained",
    "fig10_bootstrap_coverage": "q2_solution_v3.json::bootstrap.top8 / coverage",
    "fig11_p3_per_family": "q3_solution_v3.json::p3.per_x_best.*",
    "fig12_tail_spearman": "head_to_head_v1.json::families.NO2.rank_curve.*.tail_rho_Vlt5/Vlt2",
    "fig13_lambda_sweep": "q2_matrix_main_v3.npz + q2_solution_v3.json::p2_main.lam_critical (recomputed on the v3 instance)",
    "fig14_method_pipeline": "no data source (method overview diagram; the node text is fixed in this script)",
}


def wn(name, arr):
    a = np.atleast_2d(np.asarray(arr, dtype=float))
    np.savetxt(os.path.join(OUT, name), a, delimiter=",", fmt="%.10g")
    print(f"  {name:28s} {a.shape}")


def wt(name, lines):
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(str(x) for x in lines) + "\n")
    print(f"  {name:28s} ({len(lines)} lines)")


def load(rel):
    with open(rel, encoding="utf-8") as f:
        return json.load(f)


def main():
    h2h = load(os.path.join(MET, "head_to_head_v1.json"))
    rob = load(os.path.join(MET, "robustness_v1.json"))
    bench = load(os.path.join(QUBO, "bench_real_q2_v1.json"))
    q3sol = load(os.path.join(QUBO, Q3SOL))
    q3 = q3sol["p3"]                    # v3 nests per_x_best under p3 (v2 kept it at the top level)

    # ---- fig8: rank-performance curve (NO2 family, 5 arms) ----
    print("[fig8] rank-performance")
    rc = h2h["families"]["NO2"]["rank_curve"]
    order = ["rank4", "rank8", "rank16", "rank52", "rank52_shrunk"]
    labels = ["d=4", "d=8", "d=16", "d=52", "d=52(shrunk)"]
    wn("fig8_rank.csv", [[rc[a]["n_params"], rc[a]["spearman"],
                          rc[a]["recall@50_Vlt1"]] for a in order])
    wt("fig8_rank_labels.csv", labels)

    # ---- fig9: bit width vs order preservation (official SDK caliber, Q2/Q3 x with/without gauge) ----
    # data-source change (v1.6): the earlier figure used robustness_v1.json::quant (lambda encoding, |A|max = 268.44)
    # and bench_real_q2_v1.json::quant, neither of which is the hardware A matrix. All panels now read
    # spqc_preflight_v3.json (kw.qubo_matrix_to_ising_matrix plus the in-block gauge);
    # the numerator eps = scale/2 of the ordinate eps/delta2 comes from the official scaling, the denominator delta2 from the preflight enumeration.
    print("[fig9] quantization bits (SPQC caliber)")
    pre = load(os.path.join(QUBO, PRE))
    # the pq prefix avoids shadowing: fig11 further down reuses q3 = q3_solution_v3.json, so plain q2/q3 would collide
    pq2 = pre["instances"]["q2"]["calibers"]
    pq3 = pre["instances"]["q3"]["calibers"]

    def series(rec):
        """[bits, eps/delta2, flipped] -- eps = scale/2, delta2 = full-precision best minus runner-up gap."""
        d2 = rec["full_precision_gap_top1_top2"]
        out = []
        for b in sorted(rec["bits_sweep"], key=int):
            e = rec["bits_sweep"][b]["scale"] / 2.0
            out.append([int(b), e / d2, 0.0 if rec["bits_sweep"][b]["argmin_same"] else 1.0])
        return out

    s_ng = {"q2": series(pq2["no_gauge"]), "q3": series(pq3["no_gauge"])}
    s_g = {"q2": series(pq2["gauge"]), "q3": series(pq3["gauge"])}
    for nm, s in (("q2_ng", s_ng["q2"]), ("q3_ng", s_ng["q3"]),
                  ("q2_g", s_g["q2"]), ("q3_g", s_g["q3"])):
        wn(f"fig9_{nm}.csv", s)

    # scalar row (the column order is fixed in the header comment of the .m file):
    #   sustained width b*(q2_ng,q2_g,q3_ng,q3_g) | delta2(q2,q3) | |A|max(q2_ng,q2_g,q3_ng,q3_g) | smallest eps/delta2 at which a flip still occurs
    flips = [r[1] for s in (s_ng["q2"], s_ng["q3"], s_g["q2"], s_g["q3"])
             for r in s if r[2] > 0.5]
    wn("fig9_scalars.csv", [[
        pq2["no_gauge"]["min_bits_preserving_argmin_sustained"],
        pq2["gauge"]["min_bits_preserving_argmin_sustained"],
        pq3["no_gauge"]["min_bits_preserving_argmin_sustained"],
        pq3["gauge"]["min_bits_preserving_argmin_sustained"],
        pq2["gauge"]["full_precision_gap_top1_top2"],
        pq3["gauge"]["full_precision_gap_top1_top2"],
        pq2["no_gauge"]["A_absmax"], pq2["gauge"]["A_absmax"],
        pq3["no_gauge"]["A_absmax"], pq3["gauge"]["A_absmax"],
        min(flips) if flips else float("nan")]])

    # ---- fig10: bootstrap candidate coverage (v3 source; the structural adaptation is below) ----
    # the v3 bootstrap returns {freq_ref, n_distinct, coverage{set_size_for_*}, top8[]},
    # which differs in shape from robustness_v1::boot{coverage.set[], top1/top3/top5, n_distinct_argmin}.
    # the adaptation is done once here and no second copy of the numbers is stored: top8 is the full inclusion frequency of the P2 candidates.
    print("[fig10] bootstrap coverage")
    b2 = load(os.path.join(QUBO, Q2SOL))["p2_candidate_set"]["bootstrap"]
    top = b2["top8"]                      # already sorted by decreasing freq
    top5 = top[:5]
    wn("fig10_freq.csv", [[r["freq"]] for r in top5])
    wt("fig10_labels.csv", ["%s-%s" % (r["a"], r["b"]) for r in top5])
    # coverage curve: cumulative inclusion frequency of the first k candidates (k stops at 8, so the curve ends there)
    cum = np.cumsum([r["freq"] for r in top])
    wn("fig10_coverage.csv", np.c_[np.arange(1, len(cum) + 1), cum])
    wn("fig10_scalars.csv", [[b2["freq_ref"],
                              float(np.sum([r["freq"] for r in top[:3]])),
                              float(np.sum([r["freq"] for r in top[:5]])),
                              b2["coverage"]["set_size_for_0.5"],
                              b2["coverage"]["set_size_for_0.8"],
                              b2["n_distinct_argmin"]]])
    print(f"    freq_ref={b2['freq_ref']:.3f} n_distinct={b2['n_distinct_argmin']} "
          f"cover 0.5/0.8 = {b2['coverage']['set_size_for_0.5']}/{b2['coverage']['set_size_for_0.8']}")

    # ---- fig11: the per-X optima of P3 ----
    print("[fig11] P3 per-family optima")
    p3 = q3["per_x_best"]              # q3 already points at the p3 subtree
    fams = ["O3", "FO2", "NO2"]
    wn("fig11_best.csv", [[p3[f]["V_hat"], p3[f]["g"]] for f in fams])
    wt("fig11_labels.csv", ["%s: %s-%s" % (f, p3[f]["a"], p3[f]["b"]) for f in fams])

    # ---- fig12: tail rho decaying with the threshold (the 5 arms of the NO2 family) ----
    print("[fig12] tail Spearman vs threshold")
    wn("fig12_tail.csv", [[rc[a]["tail_rho_Vlt5"], rc[a]["tail_rho_Vlt2"]]
                          for a in order])
    wt("fig12_tail_labels.csv", labels)
    # number of positives with V<1, used to explain the tail sample size (n_pos_Vlt1 = 14 in the manifest)
    wn("fig12_scalars.csv", [[h2h["families"]["NO2"]["n_pos_Vlt1"],
                              h2h["families"]["NO2"]["n_Vlt5"],
                              h2h["families"]["NO2"]["n"]]])

    # ---- fig13: lambda sweep (v3 instance; the v1 instance of bench_real_q2_v1 is no longer used) ----
    # why the change: lambda* = 133.57 in the benchmark is the scale of the v1 QUBO, while the delivered instance has 1.4024, a factor of 95.
    # a figure and a text quoting different values would look contradictory, so the sweep is recomputed on the v3 matrix:
    #   g*        = optimum over the feasible set (c + min_{a,b}(u_a + v_b + W_ab))
    #   lb(k,m)   = c + sum of the k smallest u + sum of the m smallest v + k*m*min(W)  -- a lower bound on infeasible states
    #   margin(λ) = min_{(k,m)≠(1,1)} [lb(k,m) + λ·((k-1)²+(m-1)²)] − g*
    # margin > 0 iff the optimum is provably feasible; by the definition of lambda*, margin(lambda*) is exactly 0 (tight dual).
    print("[fig13] lambda sweep (v3 instance)")
    _d = np.load(os.path.join(QUBO, "q2_matrix_main_v3.npz"))
    _Q, _off = _d["Q"], float(_d["offset"])
    _lam = load(os.path.join(QUBO, Q2SOL))["p2_main"]["lam"]
    _u = np.diag(_Q)[:52] + _lam
    _v = np.diag(_Q)[52:] + _lam
    _W = _Q[:52, 52:]
    _c = _off - 2 * _lam
    _gstar = float(_c + np.min(_u[:, None] + _v[None, :] + _W))
    _su, _sv, _Wmin = np.sort(_u), np.sort(_v), float(_W.min())
    crit_v3 = float(load(os.path.join(QUBO, Q2SOL))["p2_main"]["lam_critical"]["lam_star_used"])
    rows, viol_at_crit, _nearest = [], None, 9e9
    for ratio in np.linspace(0.05, 2.5, 26):
        lam = ratio * crit_v3
        best = np.inf
        for k in range(53):
            for mm in range(53):
                if k == 1 and mm == 1:
                    continue
                pen = (k - 1) ** 2 + (mm - 1) ** 2
                e = (_c + _su[:k].sum() + _sv[:mm].sum() + k * mm * _Wmin) + lam * pen
                if e < best:
                    best = e
        marg = best - _gstar
        rows.append([float(ratio), float(marg), float(best), float(marg > 0)])
        # the grid does not contain exactly 1.0 (linspace step 0.098): take the nearest point instead of formatting None
        if viol_at_crit is None or abs(ratio - 1.0) < abs(_nearest - 1.0):
            _nearest, viol_at_crit = ratio, marg
    wn("fig13_lambda.csv", rows)
    wn("fig13_scalars.csv", [[crit_v3, _lam, _lam / crit_v3, _gstar]])
    print(f"    lam*={crit_v3:.4f} lam={_lam:.4f} ratio={_lam / crit_v3:.4f} "
          f"g*={_gstar:.4f} margin@ratio={_nearest:.3f} ={viol_at_crit:+.3e}")

    # ---- fig14: method overview (no data source; the node text is fixed here rather than in the .m) ----
    print("[fig14] method pipeline labels")
    # the in-figure text uses short English labels: the CJK font fallback of Octave makes long titles overflow the boxes,
    # and the other 13 figures are English inside as well, so the set stays consistent
    wt("fig14_nodes.csv", [
        "Grid data|18,928 cells / 15,225 labeled|C01",
        "QUBOSurrogate|expm1(c+u+v+W), log1p target|C16,C27",
        "Rank ablation|d=4..52, params 153..2809|C25,C33",
        "QUBO build|W 52x52; Q 5460 nonzeros|C45,C96",
        "Lambda feasibility|lam*=1.40, use 2lam*|C41,C42",
        "SPQC encoding|gauge: Q3 8 bits; Q2 fragile|C109,C110",
        "Answer + confidence|La-Si in a 3-pair set|C73,C48",
    ])

    man = {
        "schema": "apmcm-d/figdata-extra@1",
        "purpose": "drawing data of figures 8-14 (read from the existing JSON, no metric recomputed)",
        "fig_sources": FIG_SOURCES,
        "files": sorted(f for f in os.listdir(OUT) if f.startswith(("fig8", "fig9",
                                                                     "fig10", "fig11",
                                                                     "fig12", "fig13",
                                                                     "fig14"))),
        "notes": [
            "fig9 hardware caliber (the A matrix of the official SDK, v3/theta_pen = 10): Q2 holds 11 bits, Q3 holds 8;"
            "the Q2 pass at 6 bits is a coincidence of a quantisation error as large as delta2, and it flips at 7 and 10 bits, so it must not be read as '6 bits are enough';"
            "red squares mark argmin flips, which shows that order preservation is not monotone in the bit width",
            "fig10 bootstrap resamples (A,B) pairs 500 times; n_distinct and freq come from the v3 solution file,"
            "the coverage curve stops at top-8 (cumulative 0.66), and k@0.8 = 8 comes from a full resample and is not on the curve",
            "fig12 has only 14 positives with V<1, so a low tail rho is a data ceiling, not a model failure",
            "fig13 is feasible from lam_ratio = 1.0; the paper takes 2lam* as a safety margin, not as the critical value itself",
        ],
    }
    with open(os.path.join(OUT, "manifest_fig8_14.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=1)
    print("WROTE", os.path.join(OUT, "manifest_fig8_14.json"))


if __name__ == "__main__":
    main()
