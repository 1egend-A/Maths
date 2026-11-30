# -*- coding: utf-8 -*-
"""SPQC hardware submitter. **By default it neither goes online nor submits.**

Why it exists: to turn "what to do once user_id / sdk_code are available"
from a verbal instruction into a single command, and to persist the
**non-recomputable part (what the hardware read and what it returned)**
verbatim.

Three gates (all closed by default, each must be opened explicitly):
    --dry-run          only build the A matrix and print its size and bit
                       widths; no licence initialisation, no network
    --local-sa         run the official SimulatedAnnealingOptimizer on the
                       same A (no quota); verifies that the decoding chain
                       spin -> feasible state -> QUBO energy -> answer is
                       correct
    --confirm-hardware actually submit to SPQC (consumes quota).
                       **Without this flag nothing is ever submitted.**

Credentials: prefer the environment variables KAIWU_USER_ID / KAIWU_SDK_CODE;
when both are missing the script does **not** exit but relies on the
SDK-cached licence (generated 2026-11-26 14:08, still valid when measured).

* Energy caliber (once written wrongly, keep it right): the energy s^T A s on
  A and the QUBO energy x^T Q x + off differ by an affine transform
  (Q2 gauge: 3622.49 vs 1.7508). Whether the hardware reproduces our solution
  can only be compared on the **QUBO energy**, and the baseline must be the
  QUBO energy of the registered answer itself - never the energy on A.

Usage:
    # 0) pre-flight (no credentials needed)
    <workspace>/_envs/apmcm/Scripts/python.exe -X utf8 code/45_spqc/preflight.py
    # 1) inspect the size
    ... code/45_spqc/run_spqc.py --instance q2 --dry-run
    # 2) official local SA self-check (no quota; must pass first)
    ... code/45_spqc/run_spqc.py --instance q2 --local-sa --samples 100
    # 3) real machine (consumes quota)
    ... code/45_spqc/run_spqc.py --instance q2 --confirm-hardware --samples 10

Exit codes: 0 success and validation passed | 3 missing credentials or
licence failure (nothing submitted) | 4 submission or solve failed |
5 hardware solution failed the energy check | 6 off-manifold gate failed
(the lowest point of some block is not at a legal k), **refusing to consume
quota on purpose**
Product: state/team/qubo/spqc_run_<instance>_<mode>_<timestamp>.json
(**never written to outputs/results/**; see contract Sec. 6.5)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
QUBO = os.path.join(ROOT, "state", "team", "qubo")
sys.path.insert(0, os.path.join(ROOT, "code", "45_spqc"))
from preflight import block_bounds, feasible_spins, ising_ours, quantize   # noqa: E402,F401

FILES = {"q2": "q2_matrix_main_v3.npz", "q3": "q3_matrix_v3.npz"}
REGISTERED = {"q2": (22, 40), "q3": (0, 8, 44)}      # (i,j) / (k,i,j); v3: Q2=La-Si, Q3=O3-Ca-Te
NBLOCK = {"q2": (52, 52), "q3": (52, 52, 52, 52, 52, 52, 3)}


def load_q(inst: str):
    d = np.load(os.path.join(QUBO, FILES[inst]))
    return np.asarray(d["Q"], float), float(d["offset"])


def qubo_energy(Q: np.ndarray, off: float, X: np.ndarray) -> np.ndarray:
    """Energy of a canonical upper-triangular QUBO:
    E(x) = sum Q_ii x_i + sum_{i<j} Q_ij x_i x_j + off.
    """
    iu = np.triu_indices(Q.shape[0], 1)
    lin = np.diag(Q)
    quad = (X[:, iu[0]] * X[:, iu[1]] * Q[iu]).sum(axis=1)
    return X @ lin + quad + off


def x_of_registered(inst: str, n: int) -> np.ndarray:
    """Registered answer -> one-hot vector (layout identical to build_q2_ut /
    build_q3_ut).
    """
    x = np.zeros(n)
    if inst == "q2":
        i, j = REGISTERED["q2"]
        x[i] = 1.0
        x[52 + j] = 1.0
        return x
    k, i, j = REGISTERED["q3"]
    K, m = 3, 52
    x[k * m + i] = 1.0
    x[K * m + k * m + j] = 1.0
    x[2 * K * m + k] = 1.0
    return x


def decode(inst: str, s: np.ndarray, n: int):
    """Spin -> (feasible?, x, answer). The SDK's negtail_flip is already normalised,
    so multiplying by s[-1] once more here is idempotent.

        ** Fixed 2026-11-26: the feasibility criterion of Q3 is **not** "every
           block is one-hot". `build_q3_ut` imposes a **conditional one-hot**:
           sum_i p_ik = x_k and sum_j q_jk = x_k (plus sum_k x_k = 1), so the two
           blocks of an unselected family must be **all zero**. The old version
           required sum = 1 for all seven blocks, i.e. it demanded that the six
           52-blocks be one-hot simultaneously - which directly contradicts
           sum x = 1, so **every correct solution was judged infeasible**. Q3 was
           therefore never submitted to the machine because of this bug (the next
           submission would have produced a false negative); Q2 has two
           unconditional one-hot blocks, for which the old criterion happens to be
           correct, so the "0/14 feasible" of Q2 is genuine.
    """
    s = np.asarray(s, float).ravel()
    s = s * s[-1]
    x = (1.0 + s[:n]) / 2.0
    if inst == "q2":
        if abs(x[:52].sum() - 1.0) > 1e-6 or abs(x[52:104].sum() - 1.0) > 1e-6:
            return False, x, None
        return True, x, (int(np.argmax(x[:52])), int(np.argmax(x[52:104])))
    K, m = 3, 52
    xs = x[2 * K * m:]                                    # family-selection bits x_0..x_2
    if abs(xs.sum() - 1.0) > 1e-6:
        return False, x, None
    for kk in range(K):
        if abs(x[kk * m:(kk + 1) * m].sum() - xs[kk]) > 1e-6:
            return False, x, None
        if abs(x[K * m + kk * m:K * m + (kk + 1) * m].sum() - xs[kk]) > 1e-6:
            return False, x, None
    k = int(np.argmax(xs))
    i = int(np.argmax(x[k * m:(k + 1) * m]))
    j = int(np.argmax(x[K * m + k * m:K * m + (k + 1) * m]))
    return True, x, (k, i, j)


def selftest() -> int:
    """Decoding-chain self-test: the registered answer must be judged feasible and
    decode back to itself. Both instances must pass.

        Had this self-test existed before 2026-11-26, the over-strict Q3
        criterion would have been exposed immediately.
    """
    bad = 0
    for inst in ("q2", "q3"):
        Q, _ = load_q(inst)
        n = Q.shape[0]
        x = x_of_registered(inst, n)
        s = 2.0 * np.r_[x, 1.0] - 1.0                     # x -> spin, aux = +1
        feas, xd, ans = decode(inst, s, n)
        ok = feas and tuple(ans) == REGISTERED[inst]
        print(f"[{'OK ' if ok else 'FAIL'}] {inst} registered answer {REGISTERED[inst]} -> "
              f"feasible={feas} decoded={ans}")
        bad += 0 if ok else 1
    # Negative control: shift the answer by one position; it must be judged
    # infeasible, or a different answer must come out
    Q, _ = load_q("q3")
    n = Q.shape[0]
    x = x_of_registered("q3", n)
    k, i, j = REGISTERED["q3"]
    x2 = x.copy()
    x2[k * 52 + i] = 0.0
    x2[k * 52 + (i + 1) % 52] = 1.0
    feas, _, ans = decode("q3", 2.0 * np.r_[x2, 1.0] - 1.0, n)
    neg_ok = (not feas) or tuple(ans) != REGISTERED["q3"]
    print(f"[{'OK ' if neg_ok else 'FAIL'}] negative control (shift i of (k,i) by one) -> feasible={feas} decoded={ans}")
    bad += 0 if neg_ok else 1
    return 0 if bad == 0 else 1


def block_guard(A: np.ndarray, s_star: np.ndarray, inst: str, rng, per_k: int = 400):
    """Check block by block whether "the lowest-energy point sits at a legal k".
    Returns (passed?, details).

        * This gate was added for the hardware run of 2026-11-26 15:09. That
          submission used the gauge matrix and the 8-bit order-preservation check
          (argmin over the feasible set) **passed**, but the sampler does not
          minimise over the feasible set: the intra-block gauge shift of h turns
          the one-hot penalty lambda(k-1)^2 into lambda(k-1)^2 - c*k, which moves
          the minimum of every block to k ~ 26. The per-block count of +1 over the
          10 hardware samples was indeed 25-26 (see spqc_hw_findings_v1.json).
          The order-preservation criterion cannot see the off-manifold landscape,
          so a separate check is mandatory.
    """
    n = A.shape[0] - 1
    x_star = (1.0 + s_star) / 2.0
    rows, ok = [], True
    for bi, (a, b) in enumerate(block_bounds(n)):
        want = int(round(x_star[a:b].sum()))
        best = {}
        for k in sorted({0, 1, 2, want, (b - a) // 2, b - a}):
            if k < 0 or k > b - a:
                continue
            m = np.inf
            for _ in range(per_k):
                s = s_star.copy()
                s[a:b] = -1.0
                if k:
                    s[rng.choice(np.arange(a, b), size=k, replace=False)] = 1.0
                m = min(m, float(s @ A @ s))
            best[k] = m
        kmin = min(best, key=best.get)
        good = (kmin == want)
        ok &= good
        rows.append({"block": bi, "want_k": want, "k_at_min": int(kmin),
                     "E_by_k": {str(k): v for k, v in best.items()}, "ok": good})
    return ok, rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", choices=["q2", "q3"], required=True)
    ap.add_argument("--samples", type=int, default=10)
    ap.add_argument("--task-name", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--local-sa", action="store_true")
    ap.add_argument("--confirm-hardware", action="store_true")
    ap.add_argument("--bits", type=int, default=8, help="quantisation bits used on submission (hardware = 8)")
    ap.add_argument("--gauge", action="store_true",
                    help="in-block h shift; preserves 8-bit order but moves each block minimum to k~26,"
                         "see code/45_spqc/k_profile_probe.py; disabled by default on hardware")
    ap.add_argument("--selftest", action="store_true", help="run the decode self-test only and exit (no matrix energies)")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.dry_run and (args.local_sa or args.confirm_hardware):
        print("--dry-run cannot be combined with --local-sa/--confirm-hardware", file=sys.stderr)
        return 2

    Q, qoff = load_q(args.instance)
    n = Q.shape[0]
    # ** Sign convention (measured on the real machine on 2026-11-26; everyone
    #    will hit this): the A of our ising_ours and the A of the official
    #    kw.qubo_matrix_to_ising_matrix are **exactly negated**
    #    (max|A + A_sdk| = 7.8e-14, sign agreement 0.95%). Since the SDK solve()
    #    follows the official convention, submitting our A directly amounts to
    #    submitting a negated problem => the hardware returns an all-equal
    #    garbage solution (measured block sum 0/52).
    #    Hence the submission matrix must be negated: A_submit = -A_ours.
    #    The bit-width conclusions are unaffected: rounding is symmetric in +/-A
    #    and argmin corresponds one-to-one with argmax.
    A_ours, h, W = ising_ours(Q, gauge=args.gauge)
    A = -A_ours          # SDK convention (= official A plus the intra-block gauge shift)
    S, labels = feasible_spins(n, args.instance)
    # Under the SDK convention the objective of hardware/solve corresponds to
    # the **maximum** of s^T A (equivalent to the minimum of e_ours)
    e_full = np.einsum("mi,ij,mj->m", S, -A, S)      # = our energy; argmin is the QUBO optimum
    k0 = int(np.argmin(e_full))

    # Bit-width caliber: **sustained order preservation** (preserved from b all
    # the way to 16 bits), consistent with contract Sec. 5.5
    ok_bits = []
    for b in range(6, 17):
        Aq, _ = quantize(A, b)
        ok_bits.append(int(np.argmax(np.einsum("mi,ij,mj->m", S, Aq, S))) == k0)
    sustained = None
    for idx in range(len(ok_bits) - 1, -1, -1):
        if ok_bits[idx]:
            sustained = 6 + idx
        else:
            break

    x_reg = x_of_registered(args.instance, n)
    e_reg = float(qubo_energy(Q, qoff, x_reg[None, :])[0])
    info = {"instance": args.instance, "matrix_files": FILES[args.instance],
            "gauge": bool(args.gauge), "n_variables": n, "n_feasible": int(S.shape[0]),
            "A_absmax": float(np.abs(A).max()),
            "submitted_sign": "-A_ours (SDK convention; see the sign note in main())",
            "bits_sustained": sustained, "bits_first_hit": 6 + ok_bits.index(True) if any(ok_bits) else None,
            "registered_answer": list(REGISTERED[args.instance]),
            "registered_E_qubo": e_reg,
            "registered_E_ising": float(e_full[k0]),
            "feasible_argmin_index": k0,
            "samples_requested": args.samples}
    print(json.dumps(info, ensure_ascii=False, indent=1))

    # ** Off-manifold gate (added 2026-11-26; a **hard block** before any
    #    hardware submission): "8-bit order preservation" only speaks about the
    #    feasible set, whereas the sampler minimises over all 2^n states. The
    #    gauge moves the lowest point of every block to k ~ 26, which is exactly
    #    where the previous hardware run landed (25-26).
    guard_ok, guard_rows = block_guard(-A, S[k0], args.instance, np.random.default_rng(2026))
    info["offmanifold_guard"] = {"passed": bool(guard_ok), "rows": guard_rows}
    for r in guard_rows:
        print(f"[guard] block {r['block']:2d} should be k={r['want_k']} -> E(k) minimum at k={r['k_at_min']} "
              f"{'OK' if r['ok'] else 'x'}")
    if not guard_ok:
        print("[guard] x the per-block energy minimum is off the legal k, so the sampler will fall into an infeasible basin.", file=sys.stderr)

    if args.dry_run:
        print("[dry-run] no license initialised, no network, nothing submitted.")
        return 0
    if args.confirm_hardware and not guard_ok:
        print("[ABORT] off-manifold gate failed; refusing to spend quota.\n"
              "        inspect the E(k) profile from code/45_spqc/k_profile_probe.py;"
              "switch encoding (e.g. domain-wall) or shrink the instance before submitting.", file=sys.stderr)
        return 6

    import kaiwu as kw

    uid, code = os.environ.get("KAIWU_USER_ID"), os.environ.get("KAIWU_SDK_CODE")
    license_src = None
    if uid and code:
        try:
            kw.license.init(user_id=uid, sdk_code=code)
            license_src = "env"
        except Exception as e:                                    # noqa: BLE001
            print(f"[LICENSE-FAIL] {type(e).__name__}: {e}", file=sys.stderr)
            return 4
    else:
        license_src = "cached"      # without the env var we rely on the SDK-cached licence
    print(f"[license] {license_src}")

    ts = time.strftime("%Y%m%d-%H%M%S")
    mode = "hw" if args.confirm_hardware else "sa"
    out = os.path.join(QUBO, f"spqc_run_{args.instance}_{mode}_{ts}.json")
    rec = {"schema": "apmcm-d/spqc-run@1",
           "created_at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
           "mode": mode, "license_src": license_src,
           "preflight": info, "sdk_version": getattr(kw, "__version__", "?"),
           "gauge": ("block-wise h centering enabled (see code/45_spqc/preflight.py::block_bounds;"
                     "note it moves each block minimum to k~26)" if args.gauge else "not enabled")}

    if args.confirm_hardware:
        # Constructing CIMOptimizer requires CheckpointManager.save_dir (the Cython
        # layer raises "The save directory is required"; it is not a constructor
        # argument). Setting it also enables resumption: re-running the same
        # task_name reads the checkpoint and does not consume the quota twice.
        ckdir = os.path.join(QUBO, "spqc_checkpoints")
        os.makedirs(ckdir, exist_ok=True)
        kw.common.CheckpointManager.save_dir = ckdir
        solver = kw.cim.CIMOptimizer(task_name=args.task_name or f"apmcm-d-{args.instance}-{ts}",
                                     wait=True, sample_number=args.samples,
                                     task_mode=kw.TaskMode.OPTIMIZATION)
    else:
        print("[local-sa] run the same A with the official SimulatedAnnealingOptimizer (no quota)")
        solver = kw.classical.SimulatedAnnealingOptimizer(
            initial_temperature=10, alpha=0.9, cutoff_temperature=0.01,
            iterations_per_t=20, rand_seed=42)

    try:
        # Both paths use the same **post-quantisation** matrix:
        # (1) the hardware does not accept a floating-point A (the first submission
        #     was returned with "CSV data file precision too high"; 8-bit
        #     coefficients are mandatory);
        # (2) a local self-check on an unquantised matrix is no longer a proxy for
        #     the hardware: the gauge squeezes |A|max down to 0.74, which is 13x away
        #     from the SA default temperature 10 and produces a spurious "0 feasible"
        #     (measured). After quantisation the magnitude is normalised to 127, the
        #     same scale as the hardware, and only then is local-sa trustworthy.
        # Quantisation changes the solution, so the submission matrix and the QUBO
        # used for scoring are kept apart; scoring always uses the original Q.
        A_sub = np.asarray(kw.adjust_ising_matrix_precision(A, args.bits), float)
        rec["submitted_matrix"] = {
            "bits": args.bits, "absmax": float(np.abs(A_sub).max()),
            "n_unique_abs": int(len(np.unique(np.abs(A_sub)))),
            "sha256_16": hashlib.sha256(np.ascontiguousarray(A_sub).tobytes()).hexdigest()[:16],
            "preserves_argmin": bool(int(np.argmax(np.einsum("mi,ij,mj->m", S, A_sub, S))) == k0),
        }
        print(f"[quantize] {args.bits} bits matrix {json.dumps(rec['submitted_matrix'], ensure_ascii=False)}")
        raw = np.asarray(solver.solve(A_sub), float)
    except Exception as e:                                        # noqa: BLE001
        rec["error"] = f"{type(e).__name__}: {e}"
        rec["status"] = "auth_or_submit_failed"
        with open(out, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        print(f"[FAIL] {rec['error']}\n  written to {out}", file=sys.stderr)
        return 3 if args.confirm_hardware else 4

    rec["status"] = "ok"
    rec["raw_spins_shape"] = list(raw.shape)
    np.save(out.replace(".json", "_spins.npy"), raw)   # raw spins persisted as-is; the only part that cannot be recomputed
    rec["raw_spins_sha256_16"] = hashlib.sha256(
        np.ascontiguousarray(raw).tobytes()).hexdigest()[:16]

    rows = []
    for s in raw:
        feas, x, ans = decode(args.instance, s, n)
        if not feas:
            rows.append({"feasible": False})
            continue
        rows.append({"feasible": True, "E_qubo": float(qubo_energy(Q, qoff, x[None, :])[0]),
                     "answer": list(ans) if ans else None})
    feas = [r for r in rows if r["feasible"]]
    best = min(feas, key=lambda r: r["E_qubo"]) if feas else None
    rec["samples"] = {
        "n": len(rows), "n_feasible": len(feas),
        "best_E_qubo": best["E_qubo"] if best else None,
        "best_answer": best["answer"] if best else None,
        "registered_E_qubo": e_reg,
        "matches_registered": bool(best and abs(best["E_qubo"] - e_reg) < 1e-6),
        "n_exact_registered": int(sum(1 for r in feas
                                      if r["answer"] == list(REGISTERED[args.instance]))),
    }
    with open(out, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    print(f"[DONE] {out}\n  {json.dumps(rec['samples'], ensure_ascii=False)}")
    return 0 if rec["samples"]["matches_registered"] else 5


if __name__ == "__main__":
    raise SystemExit(main())
