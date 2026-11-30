"""kaiwu_adapter.py - a Kaiwu-SDK-shaped interface plus a reproducible fallback
used whenever the SDK is unavailable (T05)

This file is NOT hardware execution. The current environment **cannot**
obtain a usable Kaiwu SDK licence, so solve() degrades internally to exact
enumeration / structure-aware SA and labels itself explicitly as
``interface-compatible fallback, not hardware execution``. The official
call branch lives in solve_official_* and raises, so it can never be
mistaken for a real-machine result.

Availability verdict (evidence: KAIMU_EVIDENCE and
state/team/qubo/kaiwu_crosscheck_v1.json)
----------------------------------------------------------------------------------
KAIMU_STATUS = "unavailable(license)", measured in three layers:

1. **Not installable in the project environment (CPython 3.13)**: PyPI's
   ``kaiwu`` 1.4.4 only ships cp310/cp312/cp314 wheels, so
   ``pip install kaiwu`` returns
   ``No matching distribution found for kaiwu``.
2. **Installable and importable under 3.12, but solving needs a licence**:
   in a temporary 3.12 venv ``pip install kaiwu`` succeeds (1.4.4) and
   ``import kaiwu`` works; the moment
   ``kw.classical.SimulatedAnnealingOptimizer(...).solve(...)`` is called it
   prompts ``Please enter user ID:`` and raises
   ``ValueError: EOF when reading a line`` (no stdin). That is, **even the
   local classical SA needs a licence**.
3. **The modelling API needs no licence and has been cross-checked**:
   ``kw.core.QuboModel`` + ``qubo_matrix_to_ising_matrix`` need none. Using
   it to build Q for the same 104-variable model reproduces
   ``qubo_to_upper(build_qubo_q2(...))`` bit for bit
   (``max|diff| = 0.0``, see ``kaiwu_crosscheck.py``).

So the "interface compatibility" claimed here is **empirical**: the same Q
matrix, the same Ising conversion (including the n+1 trailing spin); only
the solver is replaced by the fallback.

Even with the SDK installed, the SPQC machine is out of reach: it needs a
user_id/sdk_code from platform.qboson.com, and the CIM device has 550 spins
with 8-bit coefficients (evidence 5 and 6).

Official documentation the interface is aligned with (verbatim excerpts)
------------------------------------------------------------------------
* ``references/api_reference.md``:
      model = kw.core.QuboModel(); model.set_objective(...)
      model.add_constraint(quicksum(x[i] for i in range(n)) == 1,
                           "one_hot", penalty=10.0)
      qubo_matrix = model.get_matrix()
      ising_matrix, bias =
          kw.core.qubo_matrix_to_ising_matrix(qubo_matrix)
      solutions = optimizer.solve(ising_matrix)
  and the note that ``qubo_matrix_to_ising_matrix`` appends a reference /
  trailing spin, so decoding must first apply
  ``normalized_spin = s * s[-1]`` (implemented in
  ``decode_official_spins()``).
* Precision: ``PrecisionReducer(component, precision=8, target_bits=550,
  ...)`` - 8-bit coefficients plus a 550-spin ceiling (the physical size of
  the CIM device).
"""

from __future__ import annotations

import importlib.util
import os
import platform
import sys

import numpy as np

import qubo_core as qc

KAIMU_STATUS = "unavailable(license)"
KAIMU_EVIDENCE = [
    {
        "type": "pip",
        "cmd": "python -m pip download kaiwu --no-deps   # project env CPython 3.13",
        "result": "ERROR: No matching distribution found for kaiwu",
        "detail": "PyPI ships kaiwu==1.4.4 wheels only for cp310/cp312/cp314,"
                  "this environment runs CPython 3.13, no matching tag",
    },
    {
        "type": "pypi_json",
        "url": "https://pypi.org/pypi/kaiwu/json",
        "quote": "name=kaiwu version=1.4.4 summary='Kaiwu SDK for CIM or QUBO.' "
                 "classifiers: Python 3.10/3.12/3.14; wheel tags: "
                 "cp310/cp312/cp314 × {win_amd64, manylinux1_x86_64, macosx}",
    },
    {
        "type": "measured (3.12 venv)",
        "cmd": "py -3.12 -m venv %TEMP%/kwenv312 && %TEMP%/kwenv312/Scripts/pip install kaiwu",
        "result": "kaiwu==1.4.4 installs and `import kaiwu` works",
        "detail": "the package itself is usable; the blockers are the version tag and the license, not the network",
    },
    {
        "type": "measured (license blocked)",
        "cmd": "kw.classical.SimulatedAnnealingOptimizer(...).solve(ising_matrix)",
        "result": "ValueError: EOF when reading a line",
        "quote": "[INFO] [kaiwu.license._license_utils:108] - Please log in to "
                 "platform.qboson.com for support to get user_id and sdk_code.\n"
                 "Please enter user ID: ",
        "detail": "even the local classical SA requires a license; without stdin it fails with EOF."
                  "measured output under CPython 3.12 + kaiwu 1.4.4",
    },
    {
        "type": "measured (modelling API needs no license)",
        "cmd": "python code/20_qubo/kaiwu_crosscheck.py",
        "result": "status=modeling_api_verified; upper_tri_equal_exactly=true;"
                  "max_abs_diff=0.0 (104 variables)",
        "detail": "the Q built by the official kw.core.QuboModel and our qubo_to_upper(build_qubo_q2) "
                  "agree bit for bit; the official get_offset()=0 (constant term dropped),"
                  "so E_official = E_mine - (c + 2*lambda)",
    },
    {
        "type": "docs",
        "url": "https://kaiwu-sdk-docs.qboson.com/zh/latest/source/advanced/precision.html",
        "quote": "the SPQC supports only 8-bit integers in [-128,127],"
                 "so the coefficient dynamic range must be tightly controlled for feasibility",
    },
    {
        "type": "docs",
        "url": "https://kaiwu-sdk-docs.qboson.com/zh/latest/source/getting_started/sdk_installation_instructions.html",
        "quote": "log in at (https://platform.qboson.com/) to obtain user_id and sdk_code;"
                 "on first use of CIMOptimizer/SimulatedAnnealingOptimizer,"
                 "the console prompts for user_id and sdk_code to generate the license",
    },
    {
        "type": "github_raw",
        "url": "https://raw.githubusercontent.com/qboson/kaiwu-coding-skill/main/references/kaiwu_enterprise.md",
        "quote": "PrecisionReducer(base, precision=8, truncated_precision=20, "
                 "target_bits=550, only_feasible_solution=False) - target_bits caps the expanded dimension;"
                 "a 344-variable model has no feasible solution under plain SA/Tabu/penalty methods; 'this scale belongs to CIM'",
    },
    {
        "type": "github_api",
        "url": "https://api.github.com/repos/qboson/kaiwu-coding-skill",
        "quote": "HTTP 403 (unauthenticated calls throttled); raw.githubusercontent.com is readable",
    },
]


class KaiwuUnavailable(RuntimeError):
    """The official SDK or the licence is unavailable."""


# ---------------------------------------------------------------------------
# Live probe (bench_qubo.py calls it and persists the result)
# ---------------------------------------------------------------------------
def probe() -> dict:
    """Probe whether kaiwu can be imported (without triggering the licence prompt)."""
    out = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "spec_found": importlib.util.find_spec("kaiwu") is not None,
        "import_ok": False,
        "version": None,
        "license_env": {k: bool(os.environ.get(k)) for k in
                        ("KAIWU_USER_ID", "KAIWU_SDK_CODE")},
        "status": KAIMU_STATUS,
    }
    if out["spec_found"]:
        try:
            import kaiwu  # noqa: F401
            out["import_ok"] = True
            try:
                from importlib.metadata import version as _v
                out["version"] = _v("kaiwu")
            except Exception:
                out["version"] = getattr(kaiwu, "__version__", "unknown")
        except Exception as exc:                       # pragma: no cover
            out["import_error"] = f"{type(exc).__name__}: {exc}"
    return out


# ---------------------------------------------------------------------------
# Official call (available only with the SDK and a valid licence); this environment always raises
# ---------------------------------------------------------------------------
OFFICIAL_SNIPPET = '''\
# --- official path (needs SDK + license; unavailable here; kept as a ready-to-enable branch) ---
import numpy as np
import kaiwu as kw
from kaiwu.cim import CIMOptimizer, TaskMode

# 1) license: user_id / sdk_code come from the platform.qboson.com console
kw.license.init(user_id=..., sdk_code=...)

# 2) symbolic model (equivalent to this project's Q)
x = kw.core.ndarray((n,), "x", kw.core.Binary)
model = kw.core.QuboModel()
model.set_objective(kw.core.quicksum(Q[i, j] * x[i] * x[j]
                                    for i in range(n) for j in range(n)))
model.add_constraint(kw.core.quicksum(x[i] for i in range(n)),
                     "one_hot_a", penalty=lam)      # one constraint per one-hot block

qubo_matrix = model.get_matrix()
ising_matrix, bias = kw.core.qubo_matrix_to_ising_matrix(qubo_matrix)  # order n+1, including the tail spin

# 3) hardware (8-bit coefficients, 550-bit cap)
kw.common.CheckpointManager.save_dir = "./_kaiwu_ckpt"
base = CIMOptimizer(task_name="apmcm2026_d_q2", wait=True,
                    task_mode=TaskMode.OPTIMIZATION)
solver = kw.preprocess.PrecisionReducer(base, precision=8,
                                        truncated_precision=20, target_bits=550,
                                        only_feasible_solution=True)
raw = solver.solve(ising_matrix)          # (samples, n+1) spins

# 4) decode: multiply by the tail spin, then convert to bits
norm = raw * raw[:, -1:]
bits = ((norm[:, :-1] + 1) // 2).astype(int)
'''


def solve_official_cim(Q, offset: float = 0.0, **kw_args):
    """Call the official CIM machine. It necessarily raises KaiwuUnavailable here."""
    p = probe()
    if not p["import_ok"]:
        raise KaiwuUnavailable(
            "kaiwu missing or not importable (%s). status=%s. Official call code: "
            "kaiwu_adapter.OFFICIAL_SNIPPET." % (p.get("import_error", "no spec"),
                                                 KAIMU_STATUS))
    raise KaiwuUnavailable(
        "kaiwu imports but no license is available (needs user_id/sdk_code from platform.qboson.com)."
        "status=%s." % KAIMU_STATUS)


def decode_official_spins(raw) -> np.ndarray:
    """The official call returns (samples, n+1) spins with the last entry as the
    reference spin -> bit strings.
    """
    raw = np.asarray(raw, dtype=np.float64)
    norm = raw * raw[:, -1:]
    return ((norm[:, :-1] + 1.0) // 2.0).astype(np.int8)


# ---------------------------------------------------------------------------
# Same-shape solve(): fallback implementation
# ---------------------------------------------------------------------------
def solve(Q, offset: float = 0.0, backend: str = "auto", structure=None,
          n_steps: int = 30000, seed: int = 0, n_restarts: int = 1) -> dict:
    """Entry point shaped like ``optimizer.solve(ising_matrix)`` (it returns a dict).

        Parameters
        ----------
        Q : (n,n) symmetric QUBO matrix; offset : constant term;
        backend : "auto" | "exact" | "sa" | "cim"
            * "exact" needs structure (the feasible-manifold indicator matrix
              S) and returns the **global optimum**;
            * "sa" runs a single-bit-flip SA over the n spins (feasibility not
              guaranteed);
            * "cim" takes the official branch, which always raises
              KaiwuUnavailable here;
        structure : (n_feasible, n) 0/1 indicator matrix, used by exact only.

        Returns
        -------
        dict(bits, energy, feasible, backend, backend_label, n_spins, extra)

        ``backend_label`` is always a non-hardware tag, so a fallback can never
        be misread as a real-machine result:
            "fallback:exact-enumeration" / "fallback:single-flip-SA"
    """
    Q = np.asarray(Q, dtype=np.float64)
    n = Q.shape[0]

    if backend == "cim":
        raise KaiwuUnavailable("CIM backend unavailable (status=%s); see KAIMU_EVIDENCE."
                               % KAIMU_STATUS)
    if backend == "auto":
        backend = "exact" if structure is not None else "sa"

    if backend == "exact":
        if structure is None:
            raise ValueError("backend='exact' requires structure (the feasible-manifold indicator matrix)")
        ex = qc.exact_ground_state(Q, structure, offset)
        return {
            "bits": ex["bits"],
            "energy": ex["energy"],
            "feasible": True,
            "backend": "exact",
            "backend_label": "fallback:exact-enumeration",
            "n_spins": n,
            "hardware_executed": False,
            "n_feasible_manifold": ex["n_feasible"],
            "flat_index": ex["flat_index"],
        }

    if backend == "sa":
        best = None
        for r in range(n_restarts):
            r_ = qc.sa_spinflip(Q, offset, n_steps=n_steps, seed=seed + r)
            if best is None or r_["energy"] < best["energy"]:
                best = r_
        x = best["bits"]
        feas = _check_feasible(x)
        return {
            "bits": x,
            "energy": best["energy"],
            "feasible": feas,
            "backend": "sa",
            "backend_label": "fallback:single-flip-SA",
            "n_spins": n,
            "hardware_executed": False,
            "n_restarts": n_restarts,
        }
    raise ValueError(f"unknown backend: {backend}")


def _check_feasible(x) -> bool:
    """Infer from the dimension whether this is the one-hot feasibility test of
    Q2 (104) or Q3 (315).
    """
    x = np.asarray(x).ravel()
    n = x.size
    if n == 2 * qc.N_ELEM:
        return qc.feasible_mask_q2(x)
    if n == 6 * qc.N_ELEM + 3:
        return qc.feasible_mask_q3(x)
    return bool(x.sum() > 0)


def solve_ising(J, h, offset: float = 0.0, backend: str = "auto", **kwargs) -> dict:
    """Ising entry point (the official solve takes the Ising matrix). Internally it
    converts back to a QUBO and solves that.
    """
    J = np.asarray(J, dtype=np.float64)
    h = np.asarray(h, dtype=np.float64).ravel()
    n = h.size
    Q = 0.5 * J
    np.fill_diagonal(Q, 0.5 * h)
    # Inverting E_I = sum_i h_i s_i + sum_{i<j} J_ij s_i s_j + off back to a QUBO
    # requires solving for the offset. It is used only in the fallback path:
    # evaluating the energy directly from the linear map s -> x is more stable,
    # so we hand Q to solve(Q) and then re-score with the original Ising energy.
    res = solve(Q, offset=0.0, backend=backend, **kwargs)
    s = qc.bits_to_spins(res["bits"])
    res["energy_ising"] = qc.ising_energy(J, h, offset, s)
    return res


if __name__ == "__main__":
    import json
    print(json.dumps(probe(), ensure_ascii=False, indent=2))
    print("\nOFFICIAL_SNIPPET length:", len(OFFICIAL_SNIPPET))
    rng = np.random.default_rng(0)
    W = rng.normal(0, 4, (qc.N_ELEM, qc.N_ELEM))
    u = rng.normal(2, 3, qc.N_ELEM)
    v = rng.normal(2, 3, qc.N_ELEM)
    b = qc.build_qubo_q2(W, u, v, 10.0, 200.0)
    out = solve(b["Q"], b["offset"], backend="exact", structure=qc.indicator_q2())
    print("exact:", out["energy"], out["backend_label"], out["feasible"])
    out2 = solve(b["Q"], b["offset"], backend="sa", n_steps=5000)
    print("sa   :", out2["energy"], out2["backend_label"], out2["feasible"])
