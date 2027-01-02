# -*- coding: utf-8 -*-
"""
run_sim_s3.py — B1 模拟（修正方法的 size + 混合设定 FDR/TPR）
  1) s2b_corrections.csv : W=22 下四种 p 值（exact / weff / AR(1)-boot / block-boot）的名义 size
  2) s3_mixture.csv      : K=100, pi1=0.10, delta∈{0.15,0.25,0.40} 下各判据的 FDR / TPR
"""
import os, sys, csv, math, time
import numpy as np
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import criteria as C

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, '03_结果', 'sim')
SEED = 20261231
W = 22
C_GRID = [0.60, 0.70, 0.75, 0.80, 0.85, 0.90]
TAIL = np.array([C.binom_tail(W, k) for k in range(W + 1)])


def write_csv(name, header, rows):
    with open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    print('  ->', name, len(rows), flush=True)


def gen_theta_mix(rng, reps, K, W, fam, L=None, step=None, rho=None, delta=0.0, k1=0, chunk=25):
    """theta: (reps, K, W)；k1 个真信号加 delta（窗口均值尺度）。"""
    out = np.empty((reps, K, W))
    done = 0
    while done < reps:
        r = min(chunk, reps - done)
        if fam == 'iid':
            x = rng.standard_normal((r, K, W))
        elif fam == 'overlap':
            n = L + step * (W - 1)
            rr = rng.standard_normal((r, K, n))
            cs = np.cumsum(np.concatenate([np.zeros((r, K, 1)), rr], axis=2), axis=2)
            idx = L + step * np.arange(W)
            x = (cs[:, :, idx] - cs[:, :, idx - L]) / math.sqrt(L)
        elif fam == 'ar1':
            x = np.empty((r, K, W))
            x[:, :, 0] = rng.standard_normal((r, K))
            sd = math.sqrt(1 - rho * rho)
            for t in range(1, W):
                x[:, :, t] = rho * x[:, :, t - 1] + sd * rng.standard_normal((r, K))
        else:
            raise ValueError(fam)
        if delta:
            x[:, :k1, :] += delta
        out[done:done + r] = x
        done += r
    return out


def p_exact(cw):
    kk = np.rint(cw * W).astype(int)
    return TAIL[kk]


def metrics(sel, k1, reps, K):
    fd = sel[:, k1:].sum(axis=1); td = sel[:, :k1].sum(axis=1); tot = fd + td
    fdp = np.where(tot > 0, fd / np.maximum(tot, 1), 0.0); tpr = td / float(k1)
    return (round(float(fdp.mean()), 4), round(float(fdp.std(ddof=1) / math.sqrt(reps)), 4),
            round(float(tpr.mean()), 4), round(float(tpr.std(ddof=1) / math.sqrt(reps)), 4),
            round(float(tot.mean()), 2))


def size_corrections():
    print('1) size of corrected p-values (W=22, reps=2000)', flush=True)
    settings = [('iid', None, None, None), ('overlap', 60, 20, None), ('overlap', 60, 5, None),
                ('overlap', 60, 1, None), ('ar1', None, None, 0.4), ('ar1', None, None, 0.6)]
    rows = []
    for i, (fam, L, step, rho) in enumerate(settings):
        rng = np.random.default_rng(SEED + 700 + i)
        reps = 2000
        if fam == 'iid':
            th = rng.standard_normal((reps, W))
        elif fam == 'overlap':
            th = gen_theta_mix(rng, reps, 1, W, 'overlap', L, step, None)[:, 0, :]
        else:
            th = gen_theta_mix(rng, reps, 1, W, 'ar1', None, None, rho)[:, 0, :]
        cw = C.cwc(th, 'pos')
        p_ex = p_exact(cw)
        p_w = C.weff_p(th)
        p_ar = np.empty(reps); p_bl = np.empty(reps); p_arm = np.empty(reps)
        for c0 in range(0, reps, 200):
            sl = slice(c0, c0 + 200)
            p_ar[sl] = C.ar1_boot_p(th[sl], rng, B=199)
            p_arm[sl] = C.ar1_boot_p(th[sl], rng, B=199, mid=True)
            p_bl[sl] = C.block_p(th[sl], C.block_size_rule(W), rng, B=199)
        rng_wr = np.random.default_rng(SEED + 700 + i + 50)
        p_wr = C.weff_rand_p(th, rng_wr)
        rng_ar = np.random.default_rng(SEED + 9700 + i)  # v11: independent stream for randomized AR(1) bootstrap
        p_arr2 = C.ar1_boot_rand_p(th, rng_ar, B=199)
        rows.append([fam, L if L else '', step if step else '', rho if rho is not None else '',
                     '%.3f' % (p_ex < 0.05).mean(), '%.3f' % (p_w < 0.05).mean(),
                     '%.3f' % (p_ar < 0.05).mean(), '%.3f' % (p_arm < 0.05).mean(), '%.3f' % (p_bl < 0.05).mean(),
                     '%.3f' % (p_ex < 0.01).mean(), '%.3f' % (p_w < 0.01).mean(),
                     '%.3f' % (p_ar < 0.01).mean(), '%.3f' % (p_arm < 0.01).mean(), '%.3f' % (p_bl < 0.01).mean(),
                     '%.3f' % (p_wr < 0.05).mean(), '%.3f' % (p_arr2 < 0.05).mean()])
        print('   %-8s step=%s rho=%s  size@.05 exact=%s weff=%s ar1boot=%s ar1mid=%s block=%s'
              % (fam, step, rho, rows[-1][4], rows[-1][5], rows[-1][6], rows[-1][7], rows[-1][8]), flush=True)
    write_csv('s2b_corrections.csv', ['family', 'L', 'step', 'rho', 'size05_exact', 'size05_weff',
                                      'size05_arboot', 'size05_arboot_mid', 'size05_block', 'size01_exact', 'size01_weff',
                                      'size01_arboot', 'size01_arboot_mid', 'size01_block', 'size05_weff_rand', 'size05_arboot_rand'], rows)


def mixture():
    print('2) mixture (K=100, pi1=0.10, reps=1000)', flush=True)  # v11: rules now include binom_by
    settings = [('iid', None, None, None), ('overlap', 60, 20, None), ('overlap', 60, 5, None), ('ar1', None, None, 0.4)]
    deltas = [0.15, 0.25, 0.40]
    K, k1, reps = 100, 10, 1000
    rules = ['cwc_%.2f' % c for c in C_GRID] + ['binom_bh', 'binom_by', 'weff_bh', 'weff_rand_bh', 'arboot_bh', 'arboot_mid_bh',
                                                'arboot_rand_bh', 'block_bh', 't_raw_05', 't_bh', 't_gt3']
    rows = []
    for si, (fam, L, step, rho) in enumerate(settings):
        for di, delta in enumerate(deltas):
            t0 = time.time()
            rng = np.random.default_rng(SEED + 800 + si * 10 + di)
            th = gen_theta_mix(rng, reps, K, W, fam, L, step, rho, delta, k1)
            cw = C.cwc(th, 'pos')
            base = {}
            for c in C_GRID:
                base['cwc_%.2f' % c] = cw >= c - 1e-9
            p_ex = p_exact(cw)
            base['binom_bh'] = C.bh_vec(p_ex, 0.10)
            base['binom_by'] = C.by_vec(p_ex, 0.10)  # v11: BY arbitrary-dependence control
            p_w = C.weff_p(th)
            base['weff_bh'] = C.bh_vec(p_w, 0.10)
            p_ar = np.empty((reps, K)); p_bl = np.empty((reps, K)); p_arm = np.empty((reps, K))
            for i in range(reps):
                p_ar[i] = C.ar1_boot_p(th[i], rng, B=199)
                p_arm[i] = C.ar1_boot_p(th[i], rng, B=199, mid=True)
                p_bl[i] = C.block_p(th[i], C.block_size_rule(W), rng, B=199)
            base['arboot_bh'] = C.bh_vec(p_ar, 0.10)
            base['arboot_mid_bh'] = C.bh_vec(p_arm, 0.10)
            base['block_bh'] = C.bh_vec(p_bl, 0.10)
            # --- tie-breaking randomization (separate RNG streams: old numbers stay bit-identical)
            rng_wr = np.random.default_rng(SEED + 9000 + si * 10 + di)
            p_wr = C.weff_rand_p(th, rng_wr)
            base['weff_rand_bh'] = C.bh_vec(p_wr, 0.10)
            rng_ar = np.random.default_rng(SEED + 9500 + si * 10 + di)
            p_arr = np.empty((reps, K))
            for i in range(reps):
                p_arr[i] = C.ar1_boot_rand_p(th[i], rng_ar, B=199)
            base['arboot_rand_bh'] = C.bh_vec(p_arr, 0.10)
            pt = C.t_p(th)
            base['t_raw_05'] = pt < 0.05
            base['t_bh'] = C.bh_vec(pt, 0.10)
            tt = th.mean(axis=2) / (th.std(axis=2, ddof=1) / math.sqrt(W) + 1e-12)
            base['t_gt3'] = tt > 3.0
            for rn in rules:
                m = metrics(base[rn], k1, reps, K)
                rows.append([fam, L if L else '', step if step else '', rho if rho is not None else '', delta, rn] + list(m[:4]) + [m[4]])
            g = lambda r: rows[-len(rules) + rules.index(r)]
            print('   %-7s step=%-4s rho=%-4s d=%.2f %3.0fs | cwc80 %.3f/%.3f | weffBH %.3f/%.3f | weffR %.3f/%.3f | arbootR %.3f/%.3f | tBH %.3f/%.3f'
                  % (fam, step, rho, delta, time.time() - t0, g('cwc_0.80')[6], g('cwc_0.80')[8],
                     g('weff_bh')[6], g('weff_bh')[8], g('weff_rand_bh')[6], g('weff_rand_bh')[8],
                     g('arboot_rand_bh')[6], g('arboot_rand_bh')[8], g('t_bh')[6], g('t_bh')[8]), flush=True)
    write_csv('s3_mixture.csv', ['family', 'L', 'step', 'rho', 'delta', 'rule', 'fdr', 'fdr_mcse', 'tpr', 'tpr_mcse', 'mean_nselected'], rows)


if __name__ == '__main__':
    t0 = time.time()
    size_corrections()
    mixture()
    print('S3 DONE %.0fs' % (time.time() - t0), flush=True)
