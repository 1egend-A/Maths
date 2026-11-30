"""qubo_core.py - QUBO formalisation and solving core for the perovskite ABX3
rare-target search (T05)

Module boundary
---------------
Depends on numpy only. It reads no data; the input is the bilinear
coefficient set (W, u, v, c) produced by the surrogate model, and the
output is the Q matrix / Ising matrix / solutions / diagnostics.

Notation and conventions (**module-wide; always state them when quoting**)
--------------------------------------------------------------------------
* variable vector x in {0,1}^n;
* **Q is a symmetric matrix** (Q = Q.T) and the energy is
  E(x) = x^T Q x + offset,
  i.e. E = sum_i Q_ii x_i + 2 sum_{i<j} Q_ij x_i x_j + offset.
  This convention matches the Kaiwu documentation
  H_QUBO = sum_i q_ii x_i + sum_{i!=j} q_ij x_i x_j term by term once
  q_ij := Q_ij: for a symmetric matrix every cross term of the sum over
  i != j appears once and is counted twice in total.
* Compact upper-triangle form: store only Q_ij with i <= j and store the
  cross terms as q_ij = 2 Q_ij, so that E = sum_{i<=j} q_ij x_i x_j.
  qubo_to_upper() performs this conversion.
* Ising: s_i = 2 x_i - 1 in {-1,+1} (the same sign convention as the Kaiwu
  documentation), E_I(s) = sum_i h_i s_i + sum_{i<j} J_ij s_i s_j + offset_I.

Formalisation of P2 / P3
------------------------
P2 (Q2, X fixed to NO2): 104 logical variables
    a in {0,1}^52 (A position one-hot), b in {0,1}^52 (B position one-hot)
    min  sum_ij W_ij a_i b_j + sum_i u_i a_i + sum_j v_j b_j + c
    s.t. sum_i a_i = 1, sum_j b_j = 1
    QUBO: the objective above + lambda[(sum a - 1)^2 + (sum b - 1)^2]

P3 (Q3, one of X in {O3,NO2,FO2}): **315 logical variables**, block form
    variables: a_{i,k} (3x52=156), b_{j,k} (3x52=156), x_k (3) -> 315
    constraints: sum_i a_{i,k} = x_k, sum_j b_{j,k} = x_k (k=1..3),
                 sum_k x_k = 1
    objective: sum_k [ sum_ij W^k_ij a_{i,k} b_{j,k} + sum_i u^k_i a_{i,k}
                       + sum_j v^k_j b_{j,k} + c^k x_k ]
    QUBO: + lambda{ sum_k[(sum_i a_{i,k} - x_k)^2 + (sum_j b_{j,k} - x_k)^2]
                    + (sum_k x_k - 1)^2 }

**Why not 8112 one-hot triples** (see work report Sec. 3 for details):
the naive route one-hot-encodes the whole (k,i,j) triple, which needs 8112
binary variables and the single constraint sum y = 1. That costs three
things: (1) 8112 = 25.8x more variables than 315, beyond the physical spin
count of CIM/SPQC (order 100 to 1000); (2) to keep the legal subspace of
"pick exactly one triple", the dense penalty needs C(8112,2) ~ 3.29e7
coefficients, far beyond the coupling budget and memory of any device;
(3) the linear cost of a single y_{kij} destroys the separable bilinear
structure of A/B, which amounts to throwing away the rank structure of the
surrogate and degenerating the QUBO into a lookup table - neither a quantum
advantage nor a compressible coefficient set. The 315-variable block form
compresses the same information into 3x52 + 3x52 + 3, gives 16383 couplings
(33081 non-zero entries) and lets the a/b blocks correspond naturally to the
two 52-dimensional degrees of freedom; it is the smallest complete encoding
that fits on hardware.

Self-check
----------
`python qubo_core.py` runs a set of built-in assertions (construction,
energy agreement, Ising agreement, exact enumeration).
"""

from __future__ import annotations

import numpy as np

__all__ = [
    "N_ELEM", "X_FAMILIES_P3",
    "build_qubo_q2", "build_qubo_q3", "var_names_q2", "var_names_q3",
    "qubo_energy", "qubo_to_upper", "qubo_to_ising", "ising_energy",
    "indicator_q2", "indicator_q3", "manifold_energies",
    "manifold_qubo_energies", "manifold_ising_energies",
    "exact_ground_state", "feasible_mask_q2", "feasible_mask_q3",
    "lambda_critical_q2", "lambda_critical_q3", "penalty_bounds_q2",
    "sa_q2_swap", "sa_q3_block", "sa_spinflip", "sa_shape", "sa_shape_q3",
    "quantize_matrix", "quantize_ising_int8", "gauge_groups", "gauge_shift_ising",
    "count_terms", "obj_and_penalty_q2", "obj_and_penalty_q3",
    "q2_objective_table", "q3_objective_table", "check_ising_identity",
]

N_ELEM = 52
X_FAMILIES_P3 = ("O3", "NO2", "FO2")   # the three X candidates of P3 (order = k = 0,1,2)


# ----------------------------------------------------------------------------
# Variable naming
# ----------------------------------------------------------------------------
def var_names_q2(elements) -> list[str]:
    """Q2 variable-name table: the first 52 entries are a_i, the last 52 are b_j."""
    assert len(elements) == N_ELEM
    return [f"a_{e}" for e in elements] + [f"b_{e}" for e in elements]


def var_names_q3(elements, xs=X_FAMILIES_P3) -> list[str]:
    """Q3 variable-name table: a_{i,k} (k-major) -> b_{j,k} -> x_k, 315 in total."""
    assert len(elements) == N_ELEM
    names = []
    names += [f"a_{e}|{x}" for x in xs for e in elements]
    names += [f"b_{e}|{x}" for x in xs for e in elements]
    names += [f"x_{x}" for x in xs]
    assert len(names) == 3 * N_ELEM * 2 + 3
    return names


def _idx_a_q3(k: int, i: int) -> int:
    return k * N_ELEM + i


def _idx_b_q3(k: int, j: int) -> int:
    return 3 * N_ELEM + k * N_ELEM + j


def _idx_x_q3(k: int) -> int:
    return 6 * N_ELEM + k


# ----------------------------------------------------------------------------
# Q2: 104 variables
# ----------------------------------------------------------------------------
def build_qubo_q2(W, u, v, c, lam: float, offset_in: float = 0.0) -> dict:
    """Build the 104-variable symmetric Q of P2.

        Parameters
        ----------
        W : (52,52) cross-term coefficients; u : (52,) linear terms on A;
        v : (52,) linear terms on B; c : float constant;
        lam : one-hot penalty coefficient lambda;
        offset_in : extra constant (usually 0).

        Returns
        -------
        dict(Q=(104,104) symmetric, offset=float, vars=[...], meta={...})

        Derivation (a_i^2 = a_i)
            lambda(sum a - 1)^2 = lambda[2 sum_{i<i'} a_i a_i' - sum_i a_i + 1]
            lambda(sum b - 1)^2 likewise. Hence
            Q_ii (a block) = u_i - lambda ;  Q_ii (b block) = v_j - lambda
            Q_{a_i,a_i'} = lambda (i != i') ;  Q_{b_j,b_j'} = lambda (j != j')
            Q_{a_i,b_j} = W_ij / 2  (symmetric matrix: the expanded cross term
                                     is 2Q = W_ij)
            offset = c + 2*lambda
    """
    W = np.asarray(W, dtype=np.float64)
    u = np.asarray(u, dtype=np.float64).ravel()
    v = np.asarray(v, dtype=np.float64).ravel()
    assert W.shape == (N_ELEM, N_ELEM), W.shape
    assert u.shape == (N_ELEM,) and v.shape == (N_ELEM,)
    n = 2 * N_ELEM
    Q = np.zeros((n, n), dtype=np.float64)

    Q[:N_ELEM, :N_ELEM] = lam * (np.ones((N_ELEM, N_ELEM)) - np.eye(N_ELEM))
    Q[N_ELEM:, N_ELEM:] = lam * (np.ones((N_ELEM, N_ELEM)) - np.eye(N_ELEM))
    Q[:N_ELEM, N_ELEM:] = 0.5 * W
    Q[N_ELEM:, :N_ELEM] = 0.5 * W.T

    d = np.concatenate([u - lam, v - lam])
    Q[np.diag_indices(n)] = d
    # The diagonal has already been overwritten directly, but the previous step
    # set the a-block diagonal to 0 (ones-eye), so there is no conflict.

    offset = float(c) + 2.0 * float(lam) + float(offset_in)
    meta = count_terms(Q)
    meta.update({"lam": float(lam), "offset_theory": offset})
    return {
        "Q": Q,
        "offset": offset,
        "vars": var_names_q2([f"E{i}" for i in range(N_ELEM)]),
        "meta": meta,
    }


def indicator_q2() -> np.ndarray:
    """(2704, 104) indicator matrix of the feasible manifold: each row is one
    one-hot (i,j) configuration.
    """
    S = np.zeros((N_ELEM * N_ELEM, 2 * N_ELEM), dtype=np.float64)
    for i in range(N_ELEM):
        for j in range(N_ELEM):
            r = i * N_ELEM + j
            S[r, i] = 1.0
            S[r, N_ELEM + j] = 1.0
    return S


def feasible_mask_q2(x: np.ndarray) -> bool:
    x = np.asarray(x).ravel()
    return bool(x[:N_ELEM].sum() == 1 and x[N_ELEM:].sum() == 1)


# ----------------------------------------------------------------------------
# Q3: 315 variables (block form)
# ----------------------------------------------------------------------------
def build_qubo_q3(Ws, us, vs, cs, lam: float, offset_in: float = 0.0) -> dict:
    """Build the 315-variable block-form symmetric Q of P3.

        Ws/us/vs/cs are sequences of length 3 (order = X_FAMILIES_P3).

        Derivation (a^2 = a, x^2 = x)
            (sum a_k - x_k)^2 = sum a_k + 2 sum_{i<i'} a_{i,k} a_{i',k}
                                - 2 x_k sum_i a_{i,k} + x_k
        Hence (lambda multiplies everything in front; note that, unlike Q2,
        there is **no** cancellation between -sum a and +sum a here, because the
        constant 1 has been absorbed by x_k)
            a block diagonal = +lambda ; a-a within a block (i != i') = lambda ;
            a-x cross = -lambda (symmetric matrix, 2Q = -2*lambda)
            b block diagonal = +lambda ; b-b within a block = lambda ;
            b-x cross = -lambda
            x diagonal = +2*lambda (from the +lambda*x_k of the a and b groups)
                         - lambda (from the -sum x_k of (sum x - 1)^2) = +lambda
            x-x (k != k') = lambda (from the +2*lambda sum_{k<k'} x_k x_{k'} of
                         (sum x - 1)^2)
            offset = lambda (the constant 1 of (sum x - 1)^2); c^k enters the
                         diagonal of x_k, not the offset
        Consistency at a feasible point: a-part = lambda*1 - 2*lambda*1 +
        lambda*1 = 0, b-part = 0, x-part = -lambda + lambda = 0, so the total
        penalty vanishes. The self-test asserts this point by point.
    """
    assert len(Ws) == 3 and len(us) == 3 and len(vs) == 3 and len(cs) == 3
    n = 6 * N_ELEM + 3
    Q = np.zeros((n, n), dtype=np.float64)

    for k in range(3):
        W = np.asarray(Ws[k], dtype=np.float64)
        u = np.asarray(us[k], dtype=np.float64).ravel()
        v = np.asarray(vs[k], dtype=np.float64).ravel()
        assert W.shape == (N_ELEM, N_ELEM)
        ia = np.array([_idx_a_q3(k, i) for i in range(N_ELEM)])
        ib = np.array([_idx_b_q3(k, j) for j in range(N_ELEM)])
        ix = _idx_x_q3(k)

        Q[np.ix_(ia, ia)] = lam * (np.ones((N_ELEM, N_ELEM)) - np.eye(N_ELEM))
        Q[np.ix_(ib, ib)] = lam * (np.ones((N_ELEM, N_ELEM)) - np.eye(N_ELEM))
        Q[np.ix_(ia, ib)] = 0.5 * W
        Q[np.ix_(ib, ia)] = 0.5 * W.T
        # a-x / b-x cross terms: the -2*x_k*sum(a) part of (sum(a_k) - x_k)^2;
        # for a symmetric matrix 2Q = -2*lambda, hence Q = -lambda
        Q[np.ix_(ia, [ix])] = -lam
        Q[np.ix_([ix], ia)] = -lam
        Q[np.ix_(ib, [ix])] = -lam
        Q[np.ix_([ix], ib)] = -lam

        Q[ia, ia] = u + lam
        Q[ib, ib] = v + lam
        Q[ix, ix] = lam + float(cs[k])

    for k in range(3):
        for k2 in range(k + 1, 3):
            Q[_idx_x_q3(k), _idx_x_q3(k2)] = lam
            Q[_idx_x_q3(k2), _idx_x_q3(k)] = lam

    offset = float(lam) + float(offset_in)
    meta = count_terms(Q)
    meta.update({"lam": float(lam), "offset_theory": offset})
    return {
        "Q": Q,
        "offset": offset,
        "vars": var_names_q3([f"E{i}" for i in range(N_ELEM)]),
        "meta": meta,
    }


def indicator_q3() -> np.ndarray:
    """(8112, 315) indicator matrix of the feasible manifold: each row is one
    (k,i,j) triple.
    """
    S = np.zeros((3 * N_ELEM * N_ELEM, 6 * N_ELEM + 3), dtype=np.float64)
    r = 0
    for k in range(3):
        for i in range(N_ELEM):
            for j in range(N_ELEM):
                S[r, _idx_a_q3(k, i)] = 1.0
                S[r, _idx_b_q3(k, j)] = 1.0
                S[r, _idx_x_q3(k)] = 1.0
                r += 1
    return S


def feasible_mask_q3(x: np.ndarray) -> bool:
    x = np.asarray(x).ravel()
    ok_x = x[6 * N_ELEM:].sum() == 1
    if not ok_x:
        return False
    k = int(np.argmax(x[6 * N_ELEM:]))
    a = x[k * N_ELEM:(k + 1) * N_ELEM]
    b = x[3 * N_ELEM + k * N_ELEM:3 * N_ELEM + (k + 1) * N_ELEM]
    rest_a = np.delete(x[:3 * N_ELEM].reshape(3, N_ELEM), k, axis=0)
    rest_b = np.delete(x[3 * N_ELEM:6 * N_ELEM].reshape(3, N_ELEM), k, axis=0)
    return bool(a.sum() == 1 and b.sum() == 1
                and rest_a.sum() == 0 and rest_b.sum() == 0)


# ----------------------------------------------------------------------------
# Energy and statistics
# ----------------------------------------------------------------------------
def qubo_energy(Q, x, offset: float = 0.0) -> float:
    """E(x) = x^T Q x + offset (Q symmetric convention)."""
    x = np.asarray(x, dtype=np.float64).ravel()
    return float(x @ (Q @ x) + offset)


def qubo_energy_batch(Q, X, offset: float = 0.0) -> np.ndarray:
    X = np.asarray(X, dtype=np.float64)
    return np.einsum("fi,ij,fj->f", X, Q, X) + offset


def qubo_to_upper(Q) -> np.ndarray:
    """Symmetric Q -> compact upper-triangular matrix q, so that
    E = sum_{i<=j} q_ij x_i x_j + offset.
    """
    Q = np.asarray(Q, dtype=np.float64)
    n = Q.shape[0]
    q = np.triu(2.0 * Q, k=1) + np.diag(np.diag(Q))
    assert q.shape == (n, n)
    return q


def count_terms(Q) -> dict:
    """Size statistics: number of variables, number of couplings (undirected,
    i < j, non-zero), number of non-zero coefficients and their range.
    """
    Q = np.asarray(Q, dtype=np.float64)
    n = Q.shape[0]
    off = Q - np.diag(np.diag(Q))
    iu = np.triu_indices(n, k=1)
    couplings = int(np.count_nonzero(np.abs(off[iu]) > 0))
    nnz = int(np.count_nonzero(np.abs(Q) > 0))
    nz = np.abs(Q[np.abs(Q) > 0])
    dmax = float(np.abs(Q).max())
    dmin = float(nz.min()) if nz.size else 0.0
    return {
        "n_vars": n,
        "n_couplings": couplings,        # number of undirected couplings (non-zero for i<j)
        "n_nnz": nnz,                    # non-zero entries of the matrix (symmetric count, diagonal included)
        "n_diag": int(np.count_nonzero(np.diag(Q))),
        "absmax": dmax,
        "absmin_nonzero": dmin,
        "dyn_range": (dmax / dmin) if dmin > 0 else float("inf"),
    }


# ----------------------------------------------------------------------------
# QUBO → Ising
# ----------------------------------------------------------------------------
def qubo_to_ising(Q, offset: float = 0.0) -> dict:
    """s_i = 2 x_i - 1. Returns (J, h, offset_I) satisfying E_Q(x) == E_I(s).

        E = sum_i Q_ii (1+s_i)/2 + sum_{i!=j} Q_ij (1+s_i)(1+s_j)/4 + offset
          = sum_{i<j} (Q_ij/2) s_i s_j
            + sum_i [Q_ii/2 + (1/2) sum_{k!=i} Q_ik] s_i
            + [ (1/2) sum_i Q_ii + (1/2) sum_{i<j} Q_ij ] + offset
    """
    Q = np.asarray(Q, dtype=np.float64)
    n = Q.shape[0]
    assert np.allclose(Q, Q.T, atol=0, rtol=0), "qubo_to_ising requires a symmetric Q"
    rowsum = Q.sum(axis=1)
    h = 0.5 * np.diag(Q) + 0.5 * (rowsum - np.diag(Q))
    J = 0.5 * Q
    np.fill_diagonal(J, 0.0)
    off_I = 0.5 * float(np.trace(Q)) + 0.5 * float(np.triu(Q, k=1).sum()) + float(offset)
    return {"J": J, "h": h, "offset": off_I, "n": n}


def ising_energy(J, h, offset: float, s) -> float:
    s = np.asarray(s, dtype=np.float64).ravel()
    return float(s @ h + 0.5 * s @ (J @ s) + offset)


def bits_to_spins(x) -> np.ndarray:
    return 2.0 * np.asarray(x, dtype=np.float64).ravel() - 1.0


def spins_to_bits(s) -> np.ndarray:
    return ((np.asarray(s, dtype=np.float64).ravel() + 1.0) / 2.0).astype(np.int8)


def check_ising_identity(Q, offset: float, n_trials: int = 100, seed: int = 7,
                         tol: float = 1e-9) -> dict:
    """Assert pointwise, on n_trials random bit strings, that the QUBO energy
    equals the Ising energy.
    """
    Q = np.asarray(Q, dtype=np.float64)
    n = Q.shape[0]
    rng = np.random.default_rng(seed)
    ising = qubo_to_ising(Q, offset)
    errs = []
    for _ in range(n_trials):
        x = (rng.random(n) < 0.5).astype(np.int8)
        eq = qubo_energy(Q, x, offset)
        s = bits_to_spins(x)
        ei = ising_energy(ising["J"], ising["h"], ising["offset"], s)
        errs.append(abs(eq - ei))
    errs = np.asarray(errs)
    assert errs.max() < tol, f"Ising consistency failed: max_err={errs.max():.3e}"
    return {"n_trials": n_trials, "max_abs_err": float(errs.max()),
            "tol": tol, "passed": True}


# ----------------------------------------------------------------------------
# Exact enumeration (global optimum on the feasible manifold)
# ----------------------------------------------------------------------------
def manifold_energies(Q, S, offset: float = 0.0) -> np.ndarray:
    """Evaluate x^T Q x + offset for every row of the indicator matrix S (dense
    reference implementation).
    """
    Q = np.asarray(Q, dtype=np.float64)
    S = np.asarray(S, dtype=np.float64)
    return np.einsum("fi,ij,fj->f", S, Q, S) + offset


def _support(S):
    """Column indices of the 1s in every row of S, aligned into an (n_f, m) integer
    array.

        The support size must be the same for every row (2 for Q2, 3 for Q3 in
        this problem), otherwise the sparse formula does not hold.
    """
    S = np.asarray(S)
    sums = S.sum(axis=1)
    m = int(sums.max())
    assert np.all(sums == m), "sparse energy requires equal support size per row"
    idx = np.argsort(-S, axis=1, kind="stable")[:, :m]
    return idx.astype(np.int64), m


def manifold_qubo_energies(Q, S, offset: float = 0.0) -> np.ndarray:
    """Sparse version: every row of S has only m ones (m = 2 or 3 here), so the
    cost is O(n_f * m^2), two orders of magnitude faster than the dense form.
    """
    Q = np.asarray(Q, dtype=np.float64)
    idx, m = _support(S)
    nf = idx.shape[0]
    d = np.diag(Q)
    e = d[idx[:, 0]].copy() + offset * np.ones(nf)
    for a in range(1, m):
        e += d[idx[:, a]]
    for a in range(m):
        for b in range(a + 1, m):
            e += 2.0 * Q[idx[:, a], idx[:, b]]
    return e


def manifold_ising_energies(J, h, S, offset: float = 0.0) -> np.ndarray:
    """Sparse Ising energy: s = 2x - 1, only the support is used, but the **global
    constant terms must be added back**.

        The field and coupling terms of the Ising model act on all n spins;
        x = 0 implies s = -1, whose contribution is non-zero (unlike the QUBO
        case, where an unselected variable contributes exactly 0). Expanding
        s = 2x - 1 gives

            sum_i h_i s_i       = 2*sum_{i in supp} h_i - sum_all h_i
            sum_{i<j} J_ij s_i s_j = 4*sum_{i<j in supp} J_ij
                                     - 2*sum_{i in supp} rowsum(J)_i
                                     + sum_{i<j} J_ij

        This makes each row O(m^2); with n_f = 8112 it is two orders of
        magnitude faster than a dense einsum.
    """
    J = np.asarray(J, dtype=np.float64)
    h = np.asarray(h, dtype=np.float64)
    idx, m = _support(S)
    hsum = float(h.sum())
    Jrow = J.sum(axis=1)
    Jtot = float(0.5 * J.sum())
    e = (2.0 * h[idx].sum(axis=1) - hsum
         - 2.0 * Jrow[idx].sum(axis=1) + Jtot + offset)
    for a in range(m):
        for b in range(a + 1, m):
            e = e + 4.0 * J[idx[:, a], idx[:, b]]
    return e


def exact_ground_state(Q, S, offset: float = 0.0) -> dict:
    """Exact enumeration over the feasible manifold -> the global optimum (ground
    truth).
    """
    e = manifold_energies(Q, S, offset)
    f = int(np.argmin(e))
    return {
        "flat_index": f,
        "energy": float(e[f]),
        "bits": S[f].astype(np.int8),
        "n_feasible": int(S.shape[0]),
        "table": e,
        "argmin_feasible": True,
        "degeneracy_atol": 1e-9,
        "n_ties": int(np.sum(np.abs(e - e[f]) <= 1e-9)),
    }


def q2_objective_table(W, u, v, c) -> np.ndarray:
    """(52,52) table V(i,j) = W_ij + u_i + v_j + c, used to cross-check the
    enumeration result.
    """
    W = np.asarray(W, dtype=np.float64)
    u = np.asarray(u, dtype=np.float64).ravel()
    v = np.asarray(v, dtype=np.float64).ravel()
    return W + u[:, None] + v[None, :] + float(c)


def q3_objective_table(Ws, us, vs, cs) -> np.ndarray:
    """(3,52,52) table."""
    T = np.empty((3, N_ELEM, N_ELEM))
    for k in range(3):
        T[k] = q2_objective_table(Ws[k], us[k], vs[k], cs[k])
    return T


# ----------------------------------------------------------------------------
# Lower bound on the penalty coefficient lambda
# ----------------------------------------------------------------------------
def _k_smallest_sum(a: np.ndarray, k: int) -> float:
    if k == 0:
        return 0.0
    return float(np.sort(a)[:k].sum())


def penalty_bounds_q2(W, u, v, c) -> dict:
    """Enumerate the small violation families and return the critical value and a
    certified upper bound for lambda.

        The violation penalty is p(x) = (sum a - 1)^2 + (sum b - 1)^2, taking
        values in {0,1,2,4,5,8,...}. For each family (n_a = sum a, n_b = sum b)
        compute its minimum objective exactly; then lambda must satisfy
            lambda >= (obj* - obj_min(n_a,n_b)) / p(n_a,n_b)
        where obj* is the feasible minimum. The maximum over families is
        lambda_crit. All families with p <= 4 are enumerated here
        ((0,0),(0,1),(1,0),(0,2),(2,0),(2,1),(1,2),(2,2),(3,0),(0,3),(3,1),
        (1,3)), which covers every possibly binding term; families with p >= 5
        are covered by the crude but strict bound (obj* - obj_min_box)/5.
    """
    W = np.asarray(W, dtype=np.float64)
    u = np.asarray(u, dtype=np.float64).ravel()
    v = np.asarray(v, dtype=np.float64).ravel()
    c = float(c)

    T = q2_objective_table(W, u, v, c)
    obj_star = float(T.min())

    fam = {}

    # (0,0): obj = 0, p = 1 + 1 = 2
    fam["(0,0)"] = {"obj": 0.0, "p": 2}
    # (0,1)/(1,0): p = 1
    fam["(0,1)"] = {"obj": float(v.min()), "p": 1}
    fam["(1,0)"] = {"obj": float(u.min()), "p": 1}
    # (0,2)/(2,0): p = 2
    fam["(0,2)"] = {"obj": _k_smallest_sum(v, 2), "p": 2}
    fam["(2,0)"] = {"obj": _k_smallest_sum(u, 2), "p": 2}
    # (0,3)/(3,0): p = 4
    fam["(0,3)"] = {"obj": _k_smallest_sum(v, 3), "p": 4}
    fam["(3,0)"] = {"obj": _k_smallest_sum(u, 3), "p": 4}

    # (2,1): fix (i,i'), minimise sum(u_i + W_ij) over j
    best21 = np.inf
    for i in range(N_ELEM):
        for i2 in range(i + 1, N_ELEM):
            g = u[i] + W[i, :] + u[i2] + W[i2, :] + v
            best21 = min(best21, float(g.min()))
    fam["(2,1)"] = {"obj": float(best21), "p": 1}
    best12 = np.inf
    for j in range(N_ELEM):
        for j2 in range(j + 1, N_ELEM):
            g = v[j] + W[:, j] + v[j2] + W[:, j2] + u
            best12 = min(best12, float(g.min()))
    fam["(1,2)"] = {"obj": float(best12), "p": 1}

    # (2,2): fix (i,i'); on the j side take the sum of the two smallest values
    # of g (g contains only W and v; u is added once, separately)
    best22 = np.inf
    for i in range(N_ELEM):
        for i2 in range(i + 1, N_ELEM):
            g = W[i, :] + W[i2, :] + v
            best22 = min(best22, float(u[i] + u[i2]) + _k_smallest_sum(g, 2))
    fam["(2,2)"] = {"obj": float(best22), "p": 2}

    # (3,1): triple (i,i',i'') + a single j
    best31 = np.inf
    for i in range(N_ELEM):
        for i2 in range(i + 1, N_ELEM):
            base = u[i] + W[i, :] + u[i2] + W[i2, :]
            for i3 in range(i2 + 1, N_ELEM):
                g = base + u[i3] + W[i3, :] + v
                val = float(g.min())
                if val < best31:
                    best31 = val
    fam["(3,1)"] = {"obj": float(best31), "p": 4}
    best13 = np.inf
    for j in range(N_ELEM):
        for j2 in range(j + 1, N_ELEM):
            base = v[j] + W[:, j] + v[j2] + W[:, j2]
            for j3 in range(j2 + 1, N_ELEM):
                g = base + v[j3] + W[:, j3] + u
                val = float(g.min())
                if val < best13:
                    best13 = val
    fam["(1,3)"] = {"obj": float(best13), "p": 4}

    terms = {k: (obj_star - (d["obj"] + c)) / d["p"] for k, d in fam.items()}
    lam_crit = float(max(terms.values()))
    binding = max(terms, key=terms.get)

    # ---- Sampling self-check: no (|A|,|B| <= 2) configuration falls below the
    # family minimum (guards against double-counting bugs) ----
    rng = np.random.default_rng(0)
    viol = 0
    for _ in range(2000):
        na, nb = int(rng.integers(1, 3)), int(rng.integers(1, 3))
        A = rng.choice(N_ELEM, na, replace=False)
        B = rng.choice(N_ELEM, nb, replace=False)
        obj = float(W[np.ix_(A, B)].sum() + u[A].sum() + v[B].sum() + c)
        key = f"({na},{nb})"
        if key in fam and obj < fam[key]["obj"] + c - 1e-9:
            viol += 1

    # Strict coarse lower bound: the minimum of obj over the whole box
    # (a,b in {0,1}^52, one-hot not required)
    obj_min_box = float(np.minimum(W, 0).sum() + np.minimum(u, 0).sum()
                        + np.minimum(v, 0).sum() + c)
    lam_cert = max(lam_crit, (obj_star - obj_min_box) / 5.0)

    return {
        "obj_star": obj_star,
        "obj_min_box": obj_min_box,
        "lam_crit": lam_crit,
        "lam_crit_binding_family": binding,
        "lam_cert_p_ge_5": float((obj_star - obj_min_box) / 5.0),
        "lam_cert": float(lam_cert),
        "selfcheck_random_violations": int(viol),
        "families": {k: {"obj_min": d["obj"] + c, "p": d["p"],
                         "lam_required": float(terms[k])} for k, d in fam.items()},
    }


def lambda_critical_q3(Ws, us, vs, cs) -> dict:
    """Critical lambda of Q3 = max_k lambda_crit of the k-th block of Q2.

        Reason: with sum_k x_k = 1 the constraints inside the active block are
        isomorphic to Q2 and the inactive blocks are all zero and contribute
        nothing to the objective, while any configuration with sum_k x_k != 1
        pays an extra (sum x - 1)^2 of at least lambda and can never become a new
        binding term.
    """
    per = []
    for k in range(3):
        b = penalty_bounds_q2(Ws[k], us[k], vs[k], cs[k])
        b["block"] = k
        per.append(b)
    best = max(per, key=lambda d: d["lam_crit"])
    return {
        "lam_crit": float(best["lam_crit"]),
        "binding_block": int(best["block"]),
        "lam_cert": float(max(d["lam_cert"] for d in per)),
        "per_block": [{"block": d["block"], "lam_crit": d["lam_crit"],
                       "obj_star": d["obj_star"],
                       "binding_family": d["lam_crit_binding_family"],
                       "families": d["families"]} for d in per],
        "detail_binding": best,
    }


def sa_shape(W, u, v, c, lam: float, n_steps: int = 3000, seed: int = 0,
             T0: float = 40.0, T1: float = 1e-2, max_side: int = 2) -> dict:
    """Run SA on the shape subspace "at most max_side selected per side" (covering
    both the feasible manifold and the small violation families).

        Why this is needed: a generic single-bit-flip SA on the 104/315-
        dimensional penalty form simply cannot reach the optimum (a single
        violation needs two coordinated flips; see the official documentation's
        experience with the 344-variable model). Compressing the state to the two
        sets (A, B) and moving by add / remove / replace one element covers
        exactly the families (0,0),(0,1),(1,0),(0,2),(2,0),(2,1),(1,2),(2,2),
        i.e. every possible shape with penalty
        (sum a - 1)^2 + (sum b - 1)^2 <= 2.
        Energy = sum_{i in A, j in B} W_ij + sum u + sum v + c
                 + lambda[(|A|-1)^2 + (|B|-1)^2].
    """
    W = np.asarray(W, dtype=np.float64)
    u = np.asarray(u, dtype=np.float64).ravel()
    v = np.asarray(v, dtype=np.float64).ravel()
    c = float(c)
    rng = np.random.default_rng(seed)

    def energy(A, B):
        e = c + lam * ((len(A) - 1) ** 2 + (len(B) - 1) ** 2)
        for i in A:
            e += u[i]
            for j in B:
                e += W[i, j]
        for j in B:
            e += v[j]
        return float(e)

    A = {int(rng.integers(N_ELEM))}
    B = {int(rng.integers(N_ELEM))}
    cur = energy(A, B)
    best, bA, bB = cur, set(A), set(B)
    temps = _sa_cooling(n_steps, T0, T1)
    for t in range(n_steps):
        T = temps[t]
        side = rng.integers(2)
        S = A if side == 0 else B
        op = rng.random()
        newA, newB = set(A), set(B)
        if op < 0.5:                       # add
            if len(S) >= max_side:
                continue
            x = int(rng.integers(N_ELEM))
            if x in S:
                continue
            (newA if side == 0 else newB).add(x)
        elif op < 0.8:                     # remove
            if not S:
                continue
            x = int(rng.choice(sorted(S)))
            (newA if side == 0 else newB).discard(x)
        else:                              # replace
            if not S:
                continue
            x = int(rng.choice(sorted(S)))
            y = int(rng.integers(N_ELEM))
            if y in S:
                continue
            tgt = newA if side == 0 else newB
            tgt.discard(x)
            tgt.add(y)
        e = energy(newA, newB)
        delta = e - cur
        if delta <= 0 or rng.random() < np.exp(-delta / T):
            A, B, cur = newA, newB, e
            if cur < best - 1e-12:
                best, bA, bB = cur, set(A), set(B)
    return {"energy": float(best), "A": sorted(bA), "B": sorted(bB),
            "feasible": bool(len(bA) == 1 and len(bB) == 1),
            "penalty": int((len(bA) - 1) ** 2 + (len(bB) - 1) ** 2),
            "n_steps": n_steps}


def sa_shape_q3(Ws, us, vs, cs, lam: float, n_steps: int = 3000, seed: int = 0,
                max_side: int = 2) -> dict:
    """Q3: run the shape SA once per block and keep the one with the lowest
    penalised energy (equivalent to the analytic merge curve).
    """
    best = None
    for k in range(3):
        r = sa_shape(Ws[k], us[k], vs[k], cs[k], lam, n_steps=n_steps,
                     seed=seed + 31 * k, T0=40.0, T1=1e-2, max_side=max_side)
        r["block"] = k
        if best is None or r["energy"] < best["energy"]:
            best = r
    return best


def obj_and_penalty_q2(W, u, v, c, x):
    x = np.asarray(x).ravel()
    a = x[:N_ELEM]
    b = x[N_ELEM:]
    obj = float(a @ W @ b + u @ a + v @ b + c)
    sa, sb = a.sum(), b.sum()
    pen = (sa - 1) ** 2 + (sb - 1) ** 2
    return obj, int(pen)


def obj_and_penalty_q3(Ws, us, vs, cs, x):
    x = np.asarray(x).ravel()
    A = x[:3 * N_ELEM].reshape(3, N_ELEM)
    B = x[3 * N_ELEM:6 * N_ELEM].reshape(3, N_ELEM)
    xv = x[6 * N_ELEM:]
    obj = 0.0
    pen = 0.0
    for k in range(3):
        obj += float(A[k] @ np.asarray(Ws[k]) @ B[k] + us[k] @ A[k]
                     + vs[k] @ B[k] + cs[k] * xv[k])
        pen += (A[k].sum() - xv[k]) ** 2 + (B[k].sum() - xv[k]) ** 2
    pen += (xv.sum() - 1) ** 2
    return obj, int(pen)


# ----------------------------------------------------------------------------
# Simulated annealing
# ----------------------------------------------------------------------------
def _sa_cooling(n_steps: int, T0: float, T1: float) -> np.ndarray:
    return T0 * (T1 / T0) ** (np.arange(n_steps) / max(1, n_steps - 1))


def sa_q2_swap(W, u, v, c, n_steps: int = 20000, seed: int = 0,
               T0: float = 5.0, T1: float = 1e-3) -> dict:
    """One-hot-preserving SA on the 104-variable space (swap moves inside a block).

        The state can be written as (i,j); each move swaps the selected position
        of one block for another position, so the walk never leaves the feasible
        manifold (hard-constraint projection). Neighbourhood:
        52*51*2 = 5304.
    """
    W = np.asarray(W, dtype=np.float64)
    u = np.asarray(u, dtype=np.float64).ravel()
    v = np.asarray(v, dtype=np.float64).ravel()
    c = float(c)
    rng = np.random.default_rng(seed)
    i = int(rng.integers(N_ELEM))
    j = int(rng.integers(N_ELEM))
    cur = float(W[i, j] + u[i] + v[j] + c)
    best, bi, bj = cur, i, j
    temps = _sa_cooling(n_steps, T0, T1)
    for t in range(n_steps):
        T = temps[t]
        if rng.random() < 0.5:
            i2 = int(rng.integers(N_ELEM))
            if i2 == i:
                continue
            delta = float(W[i2, j] - W[i, j] + u[i2] - u[i])
            if delta <= 0 or rng.random() < np.exp(-delta / T):
                i = i2
                cur += delta
        else:
            j2 = int(rng.integers(N_ELEM))
            if j2 == j:
                continue
            delta = float(W[i, j2] - W[i, j] + v[j2] - v[j])
            if delta <= 0 or rng.random() < np.exp(-delta / T):
                j = j2
                cur += delta
        if cur < best - 1e-12:
            best, bi, bj = cur, i, j
    x = np.zeros(2 * N_ELEM, dtype=np.int8)
    x[bi] = 1
    x[N_ELEM + bj] = 1
    return {"energy": float(best), "i": int(bi), "j": int(bj), "bits": x,
            "n_steps": n_steps}


def sa_q3_block(Ws, us, vs, cs, n_steps: int = 30000, seed: int = 0,
                T0: float = 5.0, T1: float = 1e-3) -> dict:
    """SA on the 315-variable block structure: moves are an A swap inside a block,
    a B swap inside a block, or switching the active block.

        The state (k,i,j) uniquely determines the 315-bit vector (exactly one of
        the three x is 1), so the search always stays on the feasible manifold
        (8112 feasible points).
    """
    Wu = [np.asarray(w, dtype=np.float64) for w in Ws]
    us = [np.asarray(a, dtype=np.float64).ravel() for a in us]
    vs = [np.asarray(a, dtype=np.float64).ravel() for a in vs]
    cs = [float(x) for x in cs]
    rng = np.random.default_rng(seed)
    k = int(rng.integers(3))
    i = int(rng.integers(N_ELEM))
    j = int(rng.integers(N_ELEM))

    def val(kk, ii, jj):
        return float(Wu[kk][ii, jj] + us[kk][ii] + vs[kk][jj] + cs[kk])

    cur = val(k, i, j)
    best, bk, bi, bj = cur, k, i, j
    temps = _sa_cooling(n_steps, T0, T1)
    for t in range(n_steps):
        T = temps[t]
        r = rng.random()
        if r < 0.45:
            i2 = int(rng.integers(N_ELEM))
            if i2 == i:
                continue
            delta = float(Wu[k][i2, j] - Wu[k][i, j] + us[k][i2] - us[k][i])
            if delta <= 0 or rng.random() < np.exp(-delta / T):
                i = i2
                cur += delta
        elif r < 0.90:
            j2 = int(rng.integers(N_ELEM))
            if j2 == j:
                continue
            delta = float(Wu[k][i, j2] - Wu[k][i, j] + vs[k][j2] - vs[k][j])
            if delta <= 0 or rng.random() < np.exp(-delta / T):
                j = j2
                cur += delta
        else:
            k2 = int(rng.integers(3))
            if k2 == k:
                continue
            delta = val(k2, i, j) - val(k, i, j)
            if delta <= 0 or rng.random() < np.exp(-delta / T):
                k = k2
                cur += delta
        if cur < best - 1e-12:
            best, bk, bi, bj = cur, k, i, j
    x = np.zeros(6 * N_ELEM + 3, dtype=np.int8)
    x[_idx_a_q3(bk, bi)] = 1
    x[_idx_b_q3(bk, bj)] = 1
    x[_idx_x_q3(bk)] = 1
    return {"energy": float(best), "k": int(bk), "i": int(bi), "j": int(bj),
            "bits": x, "n_steps": n_steps}


def sa_spinflip(Q, offset: float = 0.0, n_steps: int = 20000, seed: int = 0,
                T0: float = 5.0, T1: float = 1e-3, x0=None):
    """**Unconstrained** single-bit-flip SA over the full 104/315-spin space.

        Used to expose "lambda too small -> the solution violates the constraint":
        without the projection the walk moves freely inside the box and the
        returned bit string may fail the one-hot condition.
    """
    Q = np.asarray(Q, dtype=np.float64)
    n = Q.shape[0]
    rng = np.random.default_rng(seed)
    x = (rng.random(n) < 0.5).astype(np.float64) if x0 is None else \
        np.asarray(x0, dtype=np.float64).copy()
    h = Q @ x                      # h = Q x, maintained incrementally (O(n) per step)
    cur = float(x @ h + offset)
    dQ = np.diag(Q).copy()
    best = cur
    bx = x.copy()
    temps = _sa_cooling(n_steps, T0, T1)
    for t in range(n_steps):
        T = temps[t]
        idx = int(rng.integers(n))
        xi = x[idx]
        grad = 2.0 * h[idx] - dQ[idx] * xi        # ∂E/∂x_i
        step = 1.0 - 2.0 * xi                     # flip direction (+1 / -1)
        delta = step * grad
        if delta <= 0 or rng.random() < np.exp(-delta / T):
            x[idx] = 1.0 - xi
            h += Q[:, idx] * step
            cur += delta
            if cur < best - 1e-12:
                best = cur
                bx = x.copy()
    return {"energy": float(best), "bits": bx.astype(np.int8), "n_steps": n_steps}


# ----------------------------------------------------------------------------
# Coefficient quantisation (hardware precision)
# ----------------------------------------------------------------------------
def quantize_matrix(Q, bits: int) -> dict:
    """Normalise Q by max|Q| and then quantise it to a signed integer with `bits`
    bits (level = 2^(b-1) - 1).

        Returns Qq plus diagnostics; bits = 8 corresponds to the SPQC range
        [-128,127].
    """
    Q = np.asarray(Q, dtype=np.float64)
    levels = 2 ** (bits - 1) - 1
    amax = float(np.abs(Q).max())
    scale = levels / amax
    Qi = np.rint(Q * scale)
    Qi = np.clip(Qi, -levels - 1, levels)
    Qq = Qi / scale
    return {
        "bits": int(bits),
        "levels": int(levels),
        "scale": float(scale),
        "int_min": int(Qi.min()),
        "int_max": int(Qi.max()),
        "fits_signed_bits": bool(Qi.min() >= -levels - 1 and Qi.max() <= levels),
        "rel_err_max": float(np.abs(Qq - Q).max() / amax),
        "abs_err_max": float(np.abs(Qq - Q).max()),
        "Qq": Qq,
    }


def quantize_ising_int8(J, h, offset: float, bits: int = 8) -> dict:
    """Fixed-point quantisation on the Ising side: the physical constraint of SPQC
    is an 8-bit signed integer (|.| <= 127).

        Use the common scale k = (2^(bits-1) - 1) / max(|J|,|h|), round to the
        nearest integer and map back. bits = 8 is the SPQC caliber; bits > 8 is
        used only in the "how many bits are needed" control experiment.
        Note that the penalty lifts |h| to O(lambda*m) (m = number of elements in
        a block), so a **direct mapping** often pushes the objective terms
        |J| ~ |W|/2 below one integer grid step -> see gauge_shift_ising().
    """
    J = np.asarray(J, dtype=np.float64)
    h = np.asarray(h, dtype=np.float64)
    levels = 2 ** (bits - 1) - 1
    amax = max(float(np.abs(J).max()), float(np.abs(h).max()))
    k = levels / amax
    Ji = np.rint(J * k)
    hi = np.rint(h * k)
    return {
        "bits": int(bits),
        "levels": int(levels),
        "scale_k": float(k),
        "Jq": Ji / k,
        "hq": hi / k,
        "int_min": int(min(Ji.min(), hi.min())),
        "int_max": int(max(Ji.max(), hi.max())),
        "rel_err_max": float(max(np.abs(Ji / k - J).max(),
                                 np.abs(hi / k - h).max()) / amax),
        "grid_step": float(1.0 / k),
        "offset_true": float(offset),
    }


def gauge_groups(n: int) -> list:
    """Return the groups over which "the sum of spins inside a block is constant",
    used for the constant shift of h (the gauge).

        Q2 (n=104): block a = 0..51, block b = 52..103.
        Q3 (n=315): all of a = 0..155, all of b = 156..311, all of x = 312..314.
        Feasibility: with one-hot, sum s over the a block is 1-51 = -50, and for
        Q3 the three a blocks total -50 + 2*(-52) = -154, both **constants**;
        with one-hot x the three x entries give sum s = 1-2 = -1, also a
        constant. Hence shifting a whole group as h_i -> h_i - c only adds a
        constant to the energy and leaves the argmin unchanged.
    """
    if n == 2 * N_ELEM:
        return [np.arange(0, N_ELEM), np.arange(N_ELEM, 2 * N_ELEM)]
    if n == 6 * N_ELEM + 3:
        return [np.arange(0, 3 * N_ELEM), np.arange(3 * N_ELEM, 6 * N_ELEM),
                np.arange(6 * N_ELEM, 6 * N_ELEM + 3)]
    raise ValueError(f"undefined gauge grouping: n={n}")


def gauge_shift_ising(h, groups) -> tuple:
    """Apply a constant shift of h per group; returns (h_shifted, shifts).

        On the feasible manifold, where the spin sum of every group is constant,
        this transformation is **strictly equivalent** (it differs by a
        constant only), yet it squeezes |h| from O(lambda*m) down to
        O(max|W|), which widens the usable range of 8-bit coefficients a lot.
    """
    h = np.asarray(h, dtype=np.float64)
    h2 = h.copy()
    shifts = []
    for g in groups:
        c = float(np.mean(h2[g]))
        h2[g] -= c
        shifts.append(c)
    return h2, shifts


# ----------------------------------------------------------------------------
# Self-check
# ----------------------------------------------------------------------------
def _selftest(seed: int = 2026) -> None:
    rng = np.random.default_rng(seed)
    W = rng.normal(0, 4.0, (N_ELEM, N_ELEM))
    u = rng.normal(2.0, 3.0, N_ELEM)
    v = rng.normal(2.0, 3.0, N_ELEM)
    c = 10.0
    lam = float(np.abs(q2_objective_table(W, u, v, c)).max()) * 2 + 1
    b = build_qubo_q2(W, u, v, c, lam)
    assert b["Q"].shape == (104, 104)
    assert np.array_equal(b["Q"], b["Q"].T), "Q must be symmetric"
    assert b["meta"]["n_couplings"] == 5356, b["meta"]["n_couplings"]
    assert b["meta"]["n_nnz"] == 10816, b["meta"]["n_nnz"]

    S = indicator_q2()
    T = q2_objective_table(W, u, v, c)
    e = manifold_energies(b["Q"], S, b["offset"])
    assert np.allclose(e.reshape(52, 52), T, atol=1e-9), "feasible-manifold energy must equal V-hat pointwise"

    r = check_ising_identity(b["Q"], b["offset"], 100, seed)
    print("[Q2] ok  n=104 couplings=%d nnz=%d ising_max_err=%.2e"
          % (b["meta"]["n_couplings"], b["meta"]["n_nnz"], r["max_abs_err"]))

    Ws = [rng.normal(0, 4.0, (N_ELEM, N_ELEM)) for _ in range(3)]
    us = [rng.normal(2.0, 3.0, N_ELEM) for _ in range(3)]
    vs = [rng.normal(2.0, 3.0, N_ELEM) for _ in range(3)]
    cs = [10.0, 10.0, 10.0]
    b3 = build_qubo_q3(Ws, us, vs, cs, lam)
    assert b3["Q"].shape == (315, 315)
    assert np.array_equal(b3["Q"], b3["Q"].T)
    assert b3["meta"]["n_couplings"] == 16383, b3["meta"]["n_couplings"]
    assert b3["meta"]["n_nnz"] == 33081, b3["meta"]["n_nnz"]
    S3 = indicator_q3()
    T3 = q3_objective_table(Ws, us, vs, cs)
    e3 = manifold_energies(b3["Q"], S3, b3["offset"])
    assert np.allclose(e3.reshape(3, 52, 52), T3, atol=1e-9)
    r3 = check_ising_identity(b3["Q"], b3["offset"], 100, seed + 1)
    print("[Q3] ok  n=315 couplings=%d nnz=%d ising_max_err=%.2e"
          % (b3["meta"]["n_couplings"], b3["meta"]["n_nnz"], r3["max_abs_err"]))

    ex = exact_ground_state(b["Q"], S, b["offset"])
    ij = np.unravel_index(int(np.argmin(T)), T.shape)
    assert abs(ex["energy"] - T[ij]) < 1e-9
    ex3 = exact_ground_state(b3["Q"], S3, b3["offset"])
    kij = np.unravel_index(int(np.argmin(T3)), T3.shape)
    assert abs(ex3["energy"] - T3[kij]) < 1e-9

    lb = penalty_bounds_q2(W, u, v, c)
    assert lb["selfcheck_random_violations"] == 0, "family-minimum enumeration is buggy (a sampled value is smaller)"
    print("[lambda] Q2 lam_crit=%.4f family=%s lam_cert=%.4f"
          % (lb["lam_crit"], lb["lam_crit_binding_family"], lb["lam_cert"]))
    q = quantize_matrix(b["Q"], 8)
    print("[quant] 8bit int_range=[%d,%d] rel_err=%.4f"
          % (q["int_min"], q["int_max"], q["rel_err_max"]))

    # The gauge shift must be equivalent on the feasible manifold: argmin unchanged
    isi = qubo_to_ising(b["Q"], b["offset"])
    h2, _ = gauge_shift_ising(isi["h"], gauge_groups(b["Q"].shape[0]))
    Ss = 2.0 * S - 1.0
    e_g = Ss @ h2 + 0.5 * np.einsum("fi,ij,fj->f", Ss, isi["J"], Ss)
    assert int(np.argmin(e_g)) == ex["flat_index"], "gauge shift changed the argmin"
    print("[gauge] |h| %.3f -> %.3f, argmin unchanged" % (np.abs(isi["h"]).max(),
                                                    np.abs(h2).max()))
    print("self-test passed")


if __name__ == "__main__":
    _selftest()
