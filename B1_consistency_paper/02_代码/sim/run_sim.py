# -*- coding: utf-8 -*-
"""
run_sim.py — B1 全网格模拟
  S1  精确二项表（解析）
  S2  零假设下的 CWC 分布（iid / 重叠 / AR(1) / t5 / GARCH）→ size、临界阈值
  S3  混合设定（K=100, pi1=0.10, delta）→ 七种判据的 FDR / TPR
输出：03_结果/sim/s1_exact_binom.csv, s2_null_size.csv, s2_boot_size.csv, s3_mixture.csv
运行：python 02_代码/sim/run_sim.py   （约 5–10 分钟）
"""
import os, sys, csv, math, time, json
import numpy as np
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import criteria as C

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, '03_结果', 'sim')
os.makedirs(OUT, exist_ok=True)

SEED = 20261231
W_GRID = [12, 22, 36, 52]
C_GRID = [0.60, 0.70, 0.75, 0.80, 0.85, 0.90]
REPS_NULL = 20000
REPS_MIX = 1000
K = 100
PI1 = 0.10
DELTAS = [0.15, 0.25, 0.40]
B_BOOT = 199

# exact binomial tail lookup: TAIL[W][k]
TAIL = {W: [C.binom_tail(W, k) for k in range(W + 1)] for W in W_GRID}


def write_csv(name, header, rows):
    p = os.path.join(OUT, name)
    with open(p, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    print('  ->', name, len(rows), 'rows', flush=True)


# ------------------------------------------------------------------ DGP
def garch11_paths(rng, r, n, omega=0.05, alpha=0.10, beta=0.85):
    z = rng.standard_normal((r, n))
    x = np.empty((r, n))
    s2 = np.ones(r); prev_e2 = np.ones(r)
    for t in range(n):
        s2 = omega + alpha * prev_e2 + beta * s2
        e = np.sqrt(s2) * z[:, t]
        x[:, t] = e; prev_e2 = e * e
    return x


def gen_theta_null(rng, reps, W, L, step, dist='normal', chunk=2000):
    """窗口统计量 theta (reps, W)：日收益 iid 均值/方差 1（或 GARCH/t5），L 日窗口按 step 滑动。"""
    n = L + step * (W - 1)
    idx = L + step * np.arange(W)
    out = np.empty((reps, W))
    done = 0
    while done < reps:
        r = min(chunk, reps - done)
        if dist == 'normal':
            x = rng.standard_normal((r, n))
        elif dist == 't5':
            x = rng.standard_t(5, (r, n)) / math.sqrt(5 / 3.0)   # unit variance
        elif dist == 'garch11':
            x = garch11_paths(rng, r, n)
        else:
            raise ValueError(dist)
        cs = np.cumsum(np.concatenate([np.zeros((r, 1)), x], axis=1), axis=1)
        out[done:done + r] = (cs[:, idx] - cs[:, idx - L]) / math.sqrt(L)
        done += r
    return out


def gen_theta_ar1(rng, reps, W, rho):
    out = np.empty((reps, W))
    out[:, 0] = rng.standard_normal(reps)
    sd = math.sqrt(max(1 - rho * rho, 0.0))
    for t in range(1, W):
        out[:, t] = rho * out[:, t - 1] + rng.standard_normal(reps) * sd
    return out


def gen_null(rng, reps, W, family, L=None, step=None, rho=None, dist='normal'):
    if family == 'iid':
        return gen_theta_null(rng, reps, W, 1, 1, dist=dist, chunk=min(reps, 2000)) if dist == 't5' else \
               gen_theta_null(rng, reps, W, 1, 1, dist=dist)
    if family == 'overlap':
        return gen_theta_null(rng, reps, W, L, step, dist=dist)
    if family == 'ar1':
        return gen_theta_ar1(rng, reps, W, rho)
    raise ValueError(family)


# ------------------------------------------------------------------ S1
def s1_exact():
    print('S1 exact binomial', flush=True)
    rows = []
    for W in [8, 12, 22, 36, 52]:
        for c in C_GRID:
            k = C.need_k(W, c)
            rows.append([W, c, k, '%.6g' % C.binom_tail(W, k)])
    write_csv('s1_exact_binom.csv', ['W', 'c', 'k', 'p_one_sided'], rows)
    # 指定 alpha 所需的最小 k 与对应 c
    rows2 = []
    for W in [8, 12, 22, 36, 52]:
        for a in [0.05, 0.01, 0.001]:
            ks = [k for k in range(W + 1) if C.binom_tail(W, k) <= a]
            if ks:
                kstar = ks[0]
                rows2.append([W, a, kstar, round(kstar / W, 4), '%.4g' % C.binom_tail(W, kstar)])
            else:
                rows2.append([W, a, 'NA', 'NA', 'NA'])
    write_csv('s1_critical_c.csv', ['W', 'alpha', 'k_star', 'c_star', 'p_at_k'], rows2)


# ------------------------------------------------------------------ S2
def crit_from_sample(vals, W, alpha):
    """由样本分位数得到 c*：令 k* = 最小的 k 使 #{vals>=k/W}/n <= alpha；c* = k*/W。"""
    n = len(vals)
    for k in range(W + 1):
        p = float((vals >= k / W - 1e-12).mean())
        if p <= alpha:
            return k / W, p
    return 1.0, 0.0


def s2_null():
    print('S2 null size', flush=True)
    settings = []
    for W in [12, 22, 36, 52]:
        settings.append(('iid', W, None, None, None, 'normal'))
    for step in [60, 20, 10, 5, 1]:
        settings.append(('overlap', 22, 60, step, None, 'normal'))
    for W in [12, 36, 52]:
        for step in [60, 20, 5]:
            settings.append(('overlap', W, 60, step, None, 'normal'))
    for rho in [0.2, 0.4, 0.6]:
        settings.append(('ar1', 22, None, None, rho, 'normal'))
    settings.append(('iid', 22, None, None, None, 't5'))
    settings.append(('iid', 22, None, None, None, 'garch11'))
    settings.append(('overlap', 22, 60, 5, None, 't5'))
    settings.append(('overlap', 22, 60, 5, None, 'garch11'))

    rows = []
    for i, (fam, W, L, step, rho, dist) in enumerate(settings):
        rng = np.random.default_rng(SEED + 100 + i)
        theta = gen_null(rng, REPS_NULL, W, fam, L, step, rho, dist)
        cw = C.cwc(theta, 'pos')
        r1 = float(np.mean(C.rho_lag1(theta)))
        size80 = float((cw >= 0.80 - 1e-9).mean())
        c05, p05 = crit_from_sample(cw, W, 0.05)
        c01, p01 = crit_from_sample(cw, W, 0.01)
        k80 = C.need_k(W, 0.80)
        pnom = C.binom_tail(W, k80)
        rows.append([fam, W, L if L else '', step if step else '', rho if rho is not None else '', dist,
                     k80, '%.6g' % pnom, '%.5f' % size80, '%.3f' % c05, '%.3f' % c01,
                     round(float(cw.mean()), 4), round(float(cw.std()), 4), round(r1, 3),
                     round(size80 / pnom, 1)])
        print('   %-8s W=%2d L=%s step=%s rho=%s %-8s size80=%.4f (x%.1f) c05=%.2f c01=%.2f rho1=%.2f'
              % (fam, W, L, step, rho, dist, size80, size80 / pnom, c05, c01, r1), flush=True)
    write_csv('s2_null_size.csv',
              ['family', 'W', 'L', 'step', 'rho', 'dist', 'k80', 'p_nominal', 'size_80',
               'c_star_05', 'c_star_01', 'mean_cwc', 'sd_cwc', 'rho_lag1', 'inflation'], rows)

    # ---- 修正方法的实际 size（H0 下）：只有 W=22 的四个设定
    print('S2b size of corrected tests (H0)', flush=True)
    rows2 = []
    for j, (fam, L, step, rho) in enumerate([('iid', None, None, None), ('overlap', 60, 20, None),
                                              ('overlap', 60, 5, None), ('ar1', None, None, 0.4)]):
        rng = np.random.default_rng(SEED + 300 + j)
        reps = 2000
        theta = gen_null(rng, reps, 22, fam, L, step, rho)
        # exact binomial p
        cw = C.cwc(theta, 'pos')
        kk = np.rint(cw * 22).astype(int)
        p_ex = np.array(TAIL[22])[kk]
        # weff p (vectorized via loop on signals is slow; do vectorized here)
        r1 = C.rho_lag1(theta)
        rho_c = np.clip(r1 + (1 + 3 * r1) / 22.0, 0.0, 0.95)
        weff = np.maximum(1.0, 22 * (1 - rho_c) / (1 + rho_c))
        we = np.maximum(1, np.rint(weff).astype(int))
        kw = np.array([[C.need_k(w, c) for w in range(23)] for c in np.linspace(0, 1, 101)])
        # lookup: p for each (we, k)
        p_w = np.empty_like(cw)
        for w in range(1, 23):
            sel = we == w
            if sel.any():
                ks = np.clip(np.ceil(cw[sel] * w - 1e-9).astype(int), 0, w)
                tbl = np.array([C.binom_tail(w, k) for k in range(w + 1)])
                p_w[sel] = tbl[ks]
        # block bootstrap p
        p_b = np.empty_like(cw)
        b = C.block_size_rule(22)
        for i in range(reps):
            p_b[i] = C.block_p(theta[i][None, :], b, rng, B=B_BOOT)[0]
        rows2.append([fam, L if L else '', step if step else '', rho if rho is not None else '', b,
                      '%.4f' % float((p_ex < 0.05).mean()), '%.4f' % float((p_w < 0.05).mean()),
                      '%.4f' % float((p_b < 0.05).mean()), '%.4f' % float((p_b < 0.01).mean()),
                      round(float(weff.mean()), 2)])
        print('   %-8s step=%s rho=%s  size@.05: exact=%s weff=%s block=%s | block@.01=%s mean_weff=%s'
              % (fam, step, rho, rows2[-1][5], rows2[-1][6], rows2[-1][7], rows2[-1][8], rows2[-1][9]), flush=True)
    write_csv('s2_boot_size.csv',
              ['family', 'L', 'step', 'rho', 'block_b', 'size05_exact', 'size05_weff', 'size05_block', 'size01_block', 'mean_weff'], rows2)


# ------------------------------------------------------------------ S3
def zero_one_metrics(sel, k1):
    """sel: (reps, K) bool; k1 true signals at columns 0..k1-1."""
    reps = sel.shape[0]
    fd = sel[:, k1:].sum(axis=1)
    td = sel[:, :k1].sum(axis=1)
    tot = fd + td
    fdp = np.where(tot > 0, fd / np.maximum(tot, 1), 0.0)
    tpr = td / float(k1)
    return dict(fdr=float(fdp.mean()), fdr_mcse=float(fdp.std(ddof=1) / math.sqrt(reps)),
                tpr=float(tpr.mean()), tpr_mcse=float(tpr.std(ddof=1) / math.sqrt(reps)),
                nsel=float(tot.mean()))


def s3_mixture():
    print('S3 mixture', flush=True)
    settings = [('iid', None, None, None), ('overlap', 60, 20, None), ('overlap', 60, 5, None), ('ar1', None, None, 0.4)]
    rules_base = ['cwc_%.2f' % c for c in C_GRID] + ['binom_bh', 'weff_bh', 'block_bh', 't_raw_05', 't_bh', 't_gt3']
    rows = []
    for si, (fam, L, step, rho) in enumerate(settings):
        for di, delta in enumerate(DELTAS):
            t0 = time.time()
            rng = np.random.default_rng(SEED + 500 + si * 10 + di)
            reps, k1 = REPS_MIX, int(K * PI1)
            thetas = np.empty((reps, K, 22))
            done = 0
            while done < reps:
                r = min(100, reps - done)
                th = gen_null(rng, r, 22, fam, L, step, rho)
                if delta:
                    th[:, :k1] += delta
                thetas[done:done + r] = th
                done += r
            cw = C.cwc(thetas, 'pos')                                  # (reps,K)
            # rule: CWC thresholds
            base = {}
            for c in C_GRID:
                base['cwc_%.2f' % c] = cw >= c - 1e-9
            # exact binomial p
            kk = np.rint(cw * 22).astype(int)
            tbl22 = np.array(TAIL[22])
            p_ex = tbl22[kk]
            base['binom_bh'] = C.bh_vec(p_ex, 0.10)
            # weff p
            r1 = C.rho_lag1(thetas)
            rho_c = np.clip(r1 + (1 + 3 * r1) / 22.0, 0.0, 0.95)
            weff = np.maximum(1.0, 22 * (1 - rho_c) / (1 + rho_c))
            we = np.maximum(1, np.rint(weff).astype(int))
            p_w = np.empty_like(cw)
            tabs = {w: np.array([C.binom_tail(w, k) for k in range(w + 1)]) for w in range(1, 23)}
            for w in range(1, 23):
                selm = we == w
                if selm.any():
                    ks = np.clip(np.ceil(cw[selm] * w - 1e-9).astype(int), 0, w)
                    p_w[selm] = tabs[w][ks]
            base['weff_bh'] = C.bh_vec(p_w, 0.10)
            # block bootstrap p
            p_b = np.empty_like(cw)
            b = C.block_size_rule(22)
            for i in range(reps):
                p_b[i] = C.block_p(thetas[i], b, rng, B=B_BOOT)
            base['block_bh'] = C.bh_vec(p_b, 0.10)
            # t tests
            pt = C.t_p(thetas)
            base['t_raw_05'] = pt < 0.05
            base['t_bh'] = C.bh_vec(pt, 0.10)
            tt = thetas.mean(axis=2) / (thetas.std(axis=2, ddof=1) / math.sqrt(22) + 1e-12)
            base['t_gt3'] = tt > 3.0
            for rname in rules_base:
                m = zero_one_metrics(base[rname], k1)
                rows.append([fam, L if L else '', step if step else '', rho if rho is not None else '', delta, rname,
                             round(m['fdr'], 4), round(m['fdr_mcse'], 4), round(m['tpr'], 4), round(m['tpr_mcse'], 4),
                             round(m['nsel'], 2)])
            print('   %-8s step=%s rho=%s delta=%.2f  %.0fs  cwc80(FDR %.3f,TPR %.3f) binomBH(%.3f,%.3f) weffBH(%.3f,%.3f) blockBH(%.3f,%.3f) tBH(%.3f,%.3f)'
                  % (fam, step, rho, delta, time.time() - t0,
                     rows[-len(rules_base) + 3][6], rows[-len(rules_base) + 3][8],
                     rows[-len(rules_base) + 6][6], rows[-len(rules_base) + 6][8],
                     rows[-len(rules_base) + 7][6], rows[-len(rules_base) + 7][8],
                     rows[-len(rules_base) + 8][6], rows[-len(rules_base) + 8][8],
                     rows[-len(rules_base) + 10][6], rows[-len(rules_base) + 10][8]), flush=True)
    write_csv('s3_mixture.csv',
              ['family', 'L', 'step', 'rho', 'delta', 'rule', 'fdr', 'fdr_mcse', 'tpr', 'tpr_mcse', 'mean_nselected'], rows)


if __name__ == '__main__':
    t0 = time.time()
    s1_exact()
    s2_null()
    s3_mixture()
    print('ALL DONE in %.0fs' % (time.time() - t0), flush=True)
