# -*- coding: utf-8 -*-
"""top-k order preservation under 8-bit quantisation (closes the gap flagged in
evaluation report Sec. 8.2-3: only top-1 had been tested).

Why it must be tested separately
--------------------------------
The pre-flight criterion is "does the argmin over the feasible set stay the
same", i.e. **top-1**. But the paper explicitly reports a candidate set for
P2 (top-4; 3 pairs for coverage 0.5, 8 pairs for 0.8). Neither direction of
inference holds:
  - if top-1 is not preserved then top-k cannot be either (a weak claim, no
    test needed);
  - **top-1 preserved does NOT imply top-k preserved**: rank 1 staying put
    while ranks 2..k permute among themselves is the common case.
Hence top-k must be measured directly and cannot be extrapolated from top-1.

Criteria (fixed in this file beforehand; not to be relaxed after seeing the
results)
-------------------------------------------------------------------------
1. `overlap@k` = |full_top-k intersect quant_top-k| / k
   The ordering uses argsort(kind="stable") with ascending index as the
   tie-break, so the result is deterministic but **contaminated by that
   tie-break convention**.
2. `ties@k` = number of states whose quantised energy lies within `TOL` of
   the k-th smallest value. **This column matters more than overlap**:
   when it exceeds 1 the set "top-k" is itself undefined and the value of
   overlap@k is merely an artefact of one tie-break convention. When
   reporting the candidate set one must then switch to "all states with
   energy <= the k-th smallest value", a set that may be larger than k.
3. `rank_of_full_argmin` = rank of the full-precision argmin in the quantised
   ordering (best rank among ties).
4. `rho_manifold` = Spearman correlation (average ranks) between the
   full-precision and the quantised energy **on the feasible manifold**.
   Note that rho is descriptive only: rho = 1 can still come with a top-1
   flip (ties), and rho < 1 need not flip anything.

Negative controls (a failure means ABORT, exit 2)
------------------------------------------------
A. **Encoder consistency**: recompute `scale` and `argmin_same` for widths
   6-16 with the same `ising_ours` + `quantize` used by the pre-flight; they
   must match `spqc_preflight_v3.json::instances.*.calibers.*.bits_sweep`
   cell by cell (relative error of scale < 1e-12). A mismatch means this
   script and the registered caliber do not come from the same source.
B. **High-width consistency**: at `bits=48` (step ~1e-13, far below float64
   noise) overlap@k must be 1.0 for every k. If it is not, the harness
   itself is wrong (e.g. the feasible spin matrix S is built incorrectly).

* The first version wrote control B as `bits=16` and demanded exactness -
  **that was a wrong criterion, not a harness bug**: at 16 bits the step of
  Q2/no_gauge is 35.19/32767 ~ 1.07e-3, while the energy gaps between ranks
  2..10 can be far smaller, so top-5 is rounded into ties and then broken by
  index, which necessarily permutes the list. **16 bits only guarantees
  top-1** (delta2 = 0.01285 is 12 steps), never top-k. The phenomenon is
  itself a usable conclusion and is kept as a data point under `bits["16"]`,
  no longer as a control.

Usage
-----
    <workspace>/.venvs/mmenv/Scripts/python.exe -X utf8 code/45_spqc/topk_quantization.py
    ... --dry-run     run the controls only, write nothing to disk

Output
------
    state/team/metrics/topk_quantization_v1.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PREFLIGHT = os.path.join(HERE, "preflight.py")
PRE_JSON = os.path.join(ROOT, "state", "team", "qubo", "spqc_preflight_v3.json")
OUT = os.path.join(ROOT, "state", "team", "metrics", "topk_quantization_v1.json")

CST = timezone(timedelta(hours=8))
TOL = 1e-9          # tie tolerance (same caliber as n_ties_1e9 in preflight)
KMAX = 20           # report k = 1..20
BITS_TOPK = (8, 11, 16)   # 8 = hardware; 11 = Q2 sustained; 16 = no_gauge sustained
BITS_CONTROL = tuple(range(6, 17))
BITS_HARNESS = 48   # for control B: step far below float64 noise, i.e. "no quantisation"

INSTANCES = [
    ("q2", "q2", os.path.join(ROOT, "state", "team", "qubo", "q2_matrix_main_v3.npz")),
    ("q3", "q3", os.path.join(ROOT, "state", "team", "qubo", "q3_matrix_v3.npz")),
]


def load_preflight():
    """Load the pre-flight module by file path (the directory name 45_spqc starts
    with a digit, so it cannot be imported directly).
    """
    spec = importlib.util.spec_from_file_location("_apmcm_preflight", PREFLIGHT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def energies(S: np.ndarray, A: np.ndarray) -> np.ndarray:
    """Energy of the feasible states: the last column of S is always 1, so the bias
    term is included here (same formula as the pre-flight).
    """
    T = S @ A
    return np.einsum("mi,mi->m", T, S)


def rank_average(x: np.ndarray) -> np.ndarray:
    """Average rank (ties handled), used for the Spearman correlation."""
    order = np.argsort(x, kind="stable")
    ranks = np.empty(len(x), float)
    ranks[order] = np.arange(1, len(x) + 1, dtype=float)
    # Average rank for ties
    xs = x[order]
    i = 0
    n = len(xs)
    while i < n:
        j = i + 1
        while j < n and abs(xs[j] - xs[i]) <= TOL:
            j += 1
        if j - i > 1:
            ranks[order[i:j]] = (i + 1 + j) / 2.0
        i = j
    return ranks


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra, rb = rank_average(a), rank_average(b)
    ra -= ra.mean()
    rb -= rb.mean()
    den = np.sqrt((ra * ra).sum() * (rb * rb).sum())
    return float((ra * rb).sum() / den) if den > 0 else float("nan")


def topk_metrics(e_full: np.ndarray, e_q: np.ndarray, kmax: int = KMAX):
    """Return overlap@k / coverage@k / ties@k / the first k that is not exact.

        Both metric families must be reported because they answer two different
        questions:
          - `overlap@k` (tie-broken): are the two lists **identical item by
            item**? This is contaminated by the tie-break convention.
          - `coverage@k` (tie-aware): does the full-precision top-k **still lie
            inside** the quantised set "energy <= the k-th smallest value"? The
            size of that set is `n_in_tie_set` and may be far larger than k.
        A typical disagreement: at 8 bits with Q2/no_gauge, 550 states tie for
        the minimum and the full-precision argmin is one of them. Then
        overlap@1 = 0 (the tie-break did not pick it) while coverage@1 = 1 (it
        is still tied-optimal). **The former says "the list changed", the latter
        says "the answer is still there but cannot be separated" - the paper must
        use the latter wording, never the former.**
    """
    order_full = np.argsort(e_full, kind="stable")
    order_q = np.argsort(e_q, kind="stable")
    es_q = np.sort(e_q)                      # already ascending
    rows = []
    first_bad = None
    for k in range(1, kmax + 1):
        sf = set(order_full[:k].tolist())
        sq = set(order_q[:k].tolist())
        inter = len(sf & sq)
        thr = es_q[k - 1]
        tie_mask = e_q <= thr + TOL
        n_tie = int(tie_mask.sum())
        tie_set = set(np.flatnonzero(tie_mask).tolist())
        cover = len(sf & tie_set)
        exact = (inter == k)
        if not exact and first_bad is None:
            first_bad = k
        rows.append({"k": k, "overlap": inter / k, "intersection": inter,
                     "coverage": cover / k, "coverage_hits": cover,
                     "n_in_tie_set": n_tie, "ties_at_kth": n_tie,
                     "exact": bool(exact)})
    return rows, first_bad, order_q


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    t0 = time.time()
    pf = load_preflight()
    pre = json.load(open(PRE_JSON, encoding="utf-8"))

    out = {
        "schema": "apmcm-d/topk-quantization@1",
        "created_at": datetime.now(CST).isoformat(timespec="seconds"),
        "purpose": "Follow-up to review report Sec. 8.2-3: does the top-k list survive 8-bit quantisation (previously only top-1 was tested)",
        "caliber": {
            "encoder": "code/45_spqc/preflight.py::ising_ours + ::quantize (same implementation, not re-implemented)",
            "energy": "e = s^T A s, with s from preflight::feasible_spins (bias column included, last column always 1)",
            "quantize": "scale = |A|max / (2^(b-1) - 1); A_q = round(A/scale) * scale",
            "tie_tol": TOL,
            "kmax": KMAX,
            "bits_reported": list(BITS_TOPK),
            "note": "overlap breaks ties by argsort(stable) index order; ties_at_kth is the only source of ambiguity",
        },
        "instances": {},
        "verdict": {},
    }

    ctrl_fail = []
    for key, kind, path in INSTANCES:
        d = np.load(path)
        Q = np.asarray(d["Q"], float)
        n = Q.shape[0]
        S, labels = pf.feasible_spins(n, kind)
        name = os.path.basename(path)
        rec = {"file": os.path.relpath(path, ROOT).replace("\\", "/"),
               "n_variables": int(n), "n_feasible_states": int(S.shape[0]), "calibers": {}}

        for cal in ("no_gauge", "gauge"):
            A, h, W = pf.ising_ours(Q, gauge=(cal == "gauge"))
            e_full = energies(S, A)
            k0 = int(np.argmin(e_full))
            es_full = np.sort(e_full)
            d2 = float(es_full[1] - es_full[0])

            # ---- Negative control A: cell-by-cell comparison with the registered bits_sweep
            reg = pre["instances"][key]["calibers"][cal]["bits_sweep"]
            diffs = []
            for b in BITS_CONTROL:
                Aq, sc = pf.quantize(A, b)
                e_q = energies(S, Aq)
                same = bool(int(np.argmin(e_q)) == k0)
                d = {"scale": float(sc), "argmin_same": same}
                reg_b = reg.get(str(b), {})
                sc_ok = abs(d["scale"] - reg_b.get("scale", np.nan)) <= 1e-12 * max(1.0, abs(d["scale"]))
                if not (sc_ok and d["argmin_same"] == reg_b.get("argmin_same")):
                    diffs.append({"bits": b, "scale_ok": sc_ok, "argmin_ok":
                                  d["argmin_same"] == reg_b.get("argmin_same")})
            rec["calibers"][cal] = {
                "A_absmax": float(np.abs(A).max()),
                "full_precision_argmin_index": k0,
                "full_precision_argmin_label": (list(labels[k0]) if kind == "q3"
                                                else [int(labels[k0][0]), int(labels[k0][1])]),
                "full_precision_delta2": d2,
                "encoder_control_vs_registry": {"n_bits_checked": len(BITS_CONTROL),
                                                "mismatches": diffs,
                                                "result": "PASS" if not diffs else "FAIL"},
                "bits": {},
            }
            if diffs:
                ctrl_fail.append({"instance": key, "caliber": cal, "mismatches": diffs})

            # ---- top-k body
            for b in BITS_TOPK + (BITS_HARNESS,):
                Aq, sc = pf.quantize(A, b)
                e_q = energies(S, Aq)
                rows, first_bad, order_q = topk_metrics(e_full, e_q)
                # Best rank attained by the full-precision argmin in the quantised ordering (ties included)
                r_best = int(np.sum(e_q < e_q[k0] - TOL) + 1)
                rank_in_q = int(np.where(order_q == k0)[0][0]) + 1
                # * Prefer a false negative to a false positive: when the argmin flips, two
                #   cases must be told apart -
                #   (1) the original answer is still (tied) optimal and np.argmin merely
                #       broke the tie against it;
                #   (2) the original answer was genuinely pushed back.
                #   The first is a tie-breaking artefact, only the second is a failure.
                in_tie = bool(e_q[k0] <= e_q.min() + TOL)
                # Deliverable candidate-set ceiling: coverage == 1 and the tie set has size
                # exactly k (no degenerate ties)
                cover_ok = [r["k"] for r in rows if r["coverage"] == 1.0]
                deliver = [r["k"] for r in rows
                           if r["coverage"] == 1.0 and r["n_in_tie_set"] == r["k"]]
                rec["calibers"][cal]["bits"][str(b)] = {
                    "scale": float(sc),
                    "argmin_same": bool(int(np.argmin(e_q)) == k0),
                    "full_argmin_in_min_tie": in_tie,
                    "rank_of_full_argmin_best": r_best,
                    "rank_of_full_argmin_argsort": rank_in_q,
                    "rho_manifold": spearman(e_full, e_q),
                    "max_exact_k": (first_bad - 1) if first_bad else KMAX,
                    "first_bad_k": first_bad,
                    "max_cover_k": (max(cover_ok) if cover_ok else 0),
                    "max_deliverable_k": (max(deliver) if deliver else 0),
                    "topk": rows,
                }

        out["instances"][key] = rec

    # ---- Negative control B: 48 bits (~ no quantisation) must be exact for every k
    hi_all_ok = True
    hi_fail = []
    for key in out["instances"]:
        for cal in ("no_gauge", "gauge"):
            b_hi = out["instances"][key]["calibers"][cal]["bits"][str(BITS_HARNESS)]
            if not all(r["exact"] for r in b_hi["topk"]):
                hi_all_ok = False
                hi_fail.append({"instance": key, "caliber": cal,
                                "max_exact_k": b_hi["max_exact_k"]})

    out["verdict"] = {
        "encoder_control": "PASS" if not ctrl_fail else "FAIL",
        "encoder_control_failures": ctrl_fail,
        f"bits{BITS_HARNESS}_topk_all_exact": bool(hi_all_ok),
        f"bits{BITS_HARNESS}_failures": hi_fail,
        "note": ("encoder_control mismatch, or 48-bit not exact throughout => this table is unusable and the harness must be fixed first. "
                 "16-bit not being fully exact is expected; see the module docstring. It does not enter the verdict."),
        "elapsed_s": round(time.time() - t0, 2),
    }

    print(f"[ctrl ] encoder vs registry: {out['verdict']['encoder_control']}"
          f" (failures={len(ctrl_fail)})")
    print(f"[ctrl ] bits={BITS_HARNESS} top-k all exact: {hi_all_ok}  fails={hi_fail}")
    for key in out["instances"]:
        for cal in ("no_gauge", "gauge"):
            c = out["instances"][key]["calibers"][cal]
            line = [f"[{key}/{cal}]"]
            for b in BITS_TOPK:
                x = c["bits"][str(b)]
                ties1 = x["topk"][0]["ties_at_kth"]
                line.append(f"b{b}: argmin_same={x['argmin_same']} "
                            f"maxExactK={x['max_exact_k']} ties@1={ties1} rho={x['rho_manifold']:.4f}")
            print("  ".join(line))

    if ctrl_fail or not hi_all_ok:
        print("ABORT: the negative control failed, nothing written", file=sys.stderr)
        return 2
    if args.dry_run:
        print("[dry-run] nothing written")
        return 0

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    payload = json.dumps(out, ensure_ascii=False, indent=1)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(payload + "\n")
    print(f"[write] {os.path.relpath(OUT, ROOT)}  ({len(payload)+1} bytes, "
          f"{out['verdict']['elapsed_s']} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
