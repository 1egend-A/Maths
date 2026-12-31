# -*- coding: utf-8 -*-
"""
B1 pilot: cross-window consistency (CWC) threshold calibration.
Only numpy + stdlib. Outputs sim/out/pilot.json + console summary.

Definitions (frozen for the pilot)
---------------------------------
theta_w : window-level statistic (long-short mean return or IC), w = 1..W
CWC+    : share of windows with theta_w > 0
p_naive : exact one-sided binomial tail  P( Bin(W, 0.5) >= round(CWC*W) )
"""
import json, math, os
import numpy as np

RNG = np.random.default_rng(20261231)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- exact tails
def binom_tail(W, k):
    """P(Bin(W,1/2) >= k), one-sided, exact."""
    if k <= 0: return 1.0
    if k > W: return 0.0
    return sum(math.comb(W, i) for i in range(k, W + 1)) / 2 ** W

def need_k(W, c):
    """minimal integer k with k/W >= c"""
    return int(math.ceil(c * W - 1e-12))

# ---------------------------------------------------- A. exact null by W & c
Ws = [8, 12, 22, 36, 52]
cs = [0.60, 0.70, 0.75, 0.80, 0.85, 0.90]
exact = []
for W in Ws:
    row = {'W': W, 'cells': []}
    for c in cs:
        k = need_k(W, c)
        row['cells'].append({'c': c, 'k': k, 'p': binom_tail(W, k)})
    exact.append(row)

# --------------------------------------- B. null size under window overlap
def simulate_overlap(L=60, step=5, W=22, reps=20000, seed=1, mu=0.0):
    """daily iid normal returns; rolling L-day means stepped by `step` days."""
    rng = np.random.default_rng(seed)
    n = L + step * (W - 1)
    r = rng.normal(mu, 1.0, size=(reps, n))
    cs_ = np.cumsum(np.concatenate([np.zeros((reps, 1)), r], axis=1), axis=1)
    idx = L + step * np.arange(W)
    wins = cs_[:, idx] - cs_[:, idx - L]
    theta = wins / L
    cwc = (theta > 0).mean(axis=1)
    return theta, cwc

def size_table(reps=20000):
    out = []
    for (L, step) in [(60, 60), (60, 20), (60, 10), (60, 5), (60, 1)]:
        theta, cwc = simulate_overlap(L=L, step=step, W=22, reps=reps, seed=step + 100)
        # lag-1 autocorr of window means (population)
        x = theta - theta.mean(axis=1, keepdims=True)
        rho = float((x[:, 1:] * x[:, :-1]).sum() / (x * x).sum())
        rho_theory = (L - step) / L if step < L else 0.0
        row = {'L': L, 'step': step, 'rho_lag1': round(rho, 4), 'rho_theory': round(rho_theory, 4),
               'weff_ar1': round(22 * (1 - rho) / (1 + rho), 2),
               'p_naive_80': binom_tail(22, need_k(22, 0.80)),
               'p_sim_80': float((cwc >= 0.80 - 1e-9).mean()),
               'p_sim_70': float((cwc >= 0.70 - 1e-9).mean()),
               'mean_cwc': round(float(cwc.mean()), 4),
               'sd_cwc': round(float(cwc.std()), 4)}
        out.append(row)
    return out

# ------------------------------------- C. null size under window-level AR(1)
def size_ar1(reps=20000, W=22):
    out = []
    for rho in [0.0, 0.2, 0.4, 0.6]:
        rng = np.random.default_rng(int(1000 + rho * 100))
        x = np.zeros((reps, W))
        sd = math.sqrt(1 - rho ** 2) if rho > 0 else 1.0
        x[:, 0] = rng.normal(0, 1, reps)
        for t in range(1, W):
            x[:, t] = rho * x[:, t - 1] + rng.normal(0, sd, reps)
        cwc = (x > 0).mean(axis=1)
        out.append({'rho': rho, 'weff_ar1': round(W * (1 - rho) / (1 + rho), 2),
                    'p_sim_80': float((cwc >= 0.80 - 1e-9).mean()),
                    'p_sim_70': float((cwc >= 0.70 - 1e-9).mean()),
                    'sd_cwc': round(float(cwc.std()), 4)})
    return out

# ------------------------------------------------ D. mixture: FDR and power
def bh(p, q):
    p = np.asarray(p, float); m = len(p)
    order = np.argsort(p); ranked = p[order]
    thr = q * (np.arange(1, m + 1)) / m
    ok = ranked <= thr
    if not ok.any(): return np.zeros(m, bool)
    kmax = np.max(np.where(ok)[0])
    sel = np.zeros(m, bool); sel[order[:kmax + 1]] = True
    return sel

def _betacf(a, b, x):
    """continued fraction for incomplete beta (Lentz), Numerical Recipes style"""
    MAXIT, EPS, FPMIN = 200, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < FPMIN: d = FPMIN
    d = 1.0 / d; h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN: d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN: c = FPMIN
        d = 1.0 / d; h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN: d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN: c = FPMIN
        d = 1.0 / d; de = d * c; h *= de
        if abs(de - 1.0) < EPS: break
    return h

def betai(a, b, x):
    """regularized incomplete beta I_x(a,b)"""
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1 - x) / b

def t_sf(t, df):
    """one-sided P(T_df > t), exact via incomplete beta"""
    if t != t: return 0.5
    if t <= 0: return 1.0 - t_sf(-t, df)
    x = df / (df + t * t)
    return 0.5 * betai(df / 2.0, 0.5, x)

_t_sf = np.vectorize(t_sf)

def ttest_p(x):
    """one-sided pooled t-test that mean > 0, exact t distribution; x: (..., W)."""
    m = x.mean(axis=-1); s = x.std(axis=-1, ddof=1)
    t = m / (s / math.sqrt(x.shape[-1]) + 1e-12)
    return _t_sf(t, x.shape[-1] - 1)

def mixture_iid(W=22, K=100, pi1=0.10, delta=0.25, reps=2000, seed=7):
    rng = np.random.default_rng(seed)
    k1 = int(K * pi1)
    x = rng.normal(0, 1, size=(reps, K, W))
    x[:, :k1, :] += delta
    cwc = (x > 0).mean(axis=2)                    # reps x K
    mean_ = x.mean(axis=2)
    res = {'delta': delta, 'W': W, 'K': K, 'pi1': pi1}
    grid = [0.60, 0.70, 0.75, 0.80, 0.85, 0.90]
    rows = []
    for c in grid:
        sel = cwc >= c - 1e-9
        fdp = (sel[:, k1:].sum(axis=1)) / np.maximum(sel.sum(axis=1), 1)
        rows.append({'c': c, 'k': need_k(W, c), 'fdr': round(float(fdp.mean()), 4),
                     'tpr': round(float(sel[:, :k1].mean()), 4)})
    res['grid'] = rows
    # BH on exact binomial p
    p_exact = np.vectorize(lambda k: binom_tail(W, int(k)))(np.rint(cwc * W))
    sel = np.array([bh(p_exact[i], 0.10) for i in range(reps)])
    res['bh_exact_q10'] = {'fdr': round(float(((sel[:, k1:].sum(1)) / np.maximum(sel.sum(1), 1)).mean()), 4),
                           'tpr': round(float(sel[:, :k1].mean()), 4)}
    # pooled t-test, raw p<0.05 and BH q=0.10
    pt = ttest_p(x)
    sel05 = pt < 0.05
    res['t_raw_05'] = {'fdr': round(float(((sel05[:, k1:].sum(1)) / np.maximum(sel05.sum(1), 1)).mean()), 4),
                       'tpr': round(float(sel05[:, :k1].mean()), 4)}
    selbh = np.array([bh(pt[i], 0.10) for i in range(reps)])
    res['t_bh_q10'] = {'fdr': round(float(((selbh[:, k1:].sum(1)) / np.maximum(selbh.sum(1), 1)).mean()), 4),
                       'tpr': round(float(selbh[:, :k1].mean()), 4)}
    return res

def mixture_overlap(L=60, step=5, W=22, K=100, pi1=0.10, delta=0.25, reps=800, seed=11):
    """mixture under overlapping windows; compare naive 80% vs W_eff-adjusted BH."""
    rng = np.random.default_rng(seed)
    k1 = int(K * pi1)
    n = L + step * (W - 1)
    out = {'L': L, 'step': step, 'delta': delta, 'K': K, 'pi1': pi1}
    # build theta directly as overlapping sums of iid daily noise: reuse simulate per signal
    theta = np.zeros((reps, K, W))
    for k in range(K):
        mu = delta / math.sqrt(L) if k < k1 else 0.0   # per-window SNR after averaging L days
        r = rng.normal(mu, 1.0, size=(reps, n))
        c = np.cumsum(np.concatenate([np.zeros((reps, 1)), r], axis=1), axis=1)
        idx = L + step * np.arange(W)
        theta[:, k, :] = (c[:, idx] - c[:, idx - L]) / math.sqrt(L)
    cwc = (theta > 0).mean(axis=2)
    # naive 80%
    sel = cwc >= 0.80 - 1e-9
    out['naive_80'] = {'fdr': round(float(((sel[:, k1:].sum(1)) / np.maximum(sel.sum(1), 1)).mean()), 4),
                       'tpr': round(float(sel[:, :k1].mean()), 4)}
    # W_eff-adjusted p: rho from lag-1 autocorr of theta_w per signal (clipped at 0)
    x = theta - theta.mean(axis=2, keepdims=True)
    rho_raw = (x[:, :, 1:] * x[:, :, :-1]).sum(axis=2) / (x * x).sum(axis=2)
    # Kendall-type downward bias of the demeaned lag-1 autocorrelation ~ (1+3*rho)/W
    rho = np.clip(rho_raw + (1 + 3 * rho_raw) / W, 0.0, 0.95)
    weff = np.maximum(1.0, W * (1 - rho) / (1 + rho))
    p_adj = np.zeros_like(weff)
    for i in range(reps):
        for k in range(K):
            we = int(round(weff[i, k]))
            p_adj[i, k] = binom_tail(max(we, 1), need_k(max(we, 1), cwc[i, k]))
    sel2 = np.array([bh(p_adj[i], 0.10) for i in range(reps)])
    out['weff_bh_q10'] = {'fdr': round(float(((sel2[:, k1:].sum(1)) / np.maximum(sel2.sum(1), 1)).mean()), 4),
                          'tpr': round(float(sel2[:, :k1].mean()), 4)}
    out['mean_rho_raw'] = round(float(rho_raw.mean()), 4)
    out['mean_rho_corr'] = round(float(rho.mean()), 4)
    out['mean_weff'] = round(float(weff.mean()), 2)
    # pooled t under overlap (invalid, shown as reference)
    pt = ttest_p(theta)
    sel3 = pt < 0.05
    out['t_raw_05'] = {'fdr': round(float(((sel3[:, k1:].sum(1)) / np.maximum(sel3.sum(1), 1)).mean()), 4),
                       'tpr': round(float(sel3[:, :k1].mean()), 4)}
    return out

if __name__ == '__main__':
    res = {}
    res['exact'] = exact
    print('== A. exact binomial tails: P(Bin(W,.5) >= ceil(cW)) ==')
    for row in exact:
        print('W=%2d  ' % row['W'] + '  '.join('c=%.2f:k=%2d p=%.4g' % (d['c'], d['k'], d['p']) for d in row['cells']))

    res['overlap'] = size_table()
    print('\n== B. null size under overlapping windows (L=60, W=22, daily iid normal) ==')
    for r in res['overlap']:
        print(r)

    res['ar1'] = size_ar1()
    print('\n== C. null size under window-level AR(1) (W=22) ==')
    for r in res['ar1']:
        print(r)

    res['mix'] = [mixture_iid(delta=d) for d in (0.15, 0.25, 0.40)]
    print('\n== D. mixture K=100, pi1=0.10, iid windows ==')
    for m in res['mix']:
        print('delta=%.2f  ' % m['delta'] + '  '.join('c=%.2f FDR=%.3f TPR=%.3f' % (g['c'], g['fdr'], g['tpr']) for g in m['grid']))
        print('    BH(exact) q=.10: FDR=%.3f TPR=%.3f | t raw<.05: FDR=%.3f TPR=%.3f | t BH q=.10: FDR=%.3f TPR=%.3f' % (
            m['bh_exact_q10']['fdr'], m['bh_exact_q10']['tpr'], m['t_raw_05']['fdr'], m['t_raw_05']['tpr'], m['t_bh_q10']['fdr'], m['t_bh_q10']['tpr']))

    res['mix_overlap'] = mixture_overlap()
    print('\n== E. mixture under overlap (L=60, step=5, W=22, delta=0.25) ==')
    print(res['mix_overlap'])

    with open(os.path.join(OUT, 'pilot.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print('\nsaved ->', os.path.join(OUT, 'pilot.json'))
