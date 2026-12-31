# -*- coding: utf-8 -*-
"""theory.py — Proposition 1 的解析零方差与模拟对照 (B1)

解析式（Proposition 1）：若窗口统计量 theta_1..theta_W 联合高斯、均值 0、方差相等，
且 Corr(theta_w, theta_{w+k}) = rho_k，则
    Var(CWC+) = 1/(4W) * [ 1 + (4/(pi*W)) * sum_{k=1}^{W-1} (W-k) * arcsin(rho_k) ]
因为 E[sign(X_i) sign(X_j)] = (2/pi) arcsin(rho_ij)（Sheppard 公式），
CWC+ = (W + sum sign(theta_w)) / (2W)。

对滚动窗口（L 天窗、步长 s、日内收益 iid）: rho_k = max(1 - k*s/L, 0)；
对窗口层 AR(1): rho_k = rho^k。t5 是椭圆分布（正态的尺度混合），符号相关同样为 (2/pi) arcsin(rho)；
GARCH 非椭圆，公式只是近似，如实报告偏差。

输出：
  03_结果/sim/s5_theory_sdcheck.csv   每个设定：解析 sd vs 模拟 sd（50,000 次），比值与 MC 误差
  03_结果/sim/s5_theory_Wcheck.csv    AR(1) rho=0.6 与 overlap s=5 下 W=12/22/36/52 的对照
  03_结果/sim/s5_theory_curve.csv     W=22 时 sd(rho) 与 VIF(rho) 曲线（作图用）
"""
import os, sys, math, csv
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import criteria as C
from run_sim import gen_null

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
OUT = os.path.join(ROOT, '03_结果', 'sim')


def rho_overlap(W, L, s):
    k = np.arange(1, W)
    return np.maximum(1.0 - k * s / L, 0.0)


def rho_ar1(W, rho):
    k = np.arange(1, W)
    return rho ** k


def var_cwc(W, rho_k):
    """Proposition 1: null variance of CWC+ given lag correlations rho_k (k=1..W-1)."""
    rho_k = np.asarray(rho_k, float)
    k = np.arange(1, W)
    return (1.0 / (4.0 * W)) * (1.0 + (4.0 / (math.pi * W)) * np.sum((W - k) * np.arcsin(np.clip(rho_k, -1, 1))))


def sim_sd(rng, reps, W, family, L=None, step=None, rho=None, dist='normal'):
    th = gen_null(rng, reps, W, family, L, step, rho, dist=dist)
    cw = C.cwc(th, 'pos')
    return float(cw.std(ddof=1)), float(cw.mean())


def main():
    rng = np.random.default_rng(20261231)
    R = 50000

    settings = [
        ('iid normal',        dict(family='iid', dist='normal'),      rho_ar1(22, 0.0)),
        ('overlap s=20',      dict(family='overlap', L=60, step=20),  rho_overlap(22, 60, 20)),
        ('overlap s=10',      dict(family='overlap', L=60, step=10),  rho_overlap(22, 60, 10)),
        ('overlap s=5',       dict(family='overlap', L=60, step=5),   rho_overlap(22, 60, 5)),
        ('overlap s=1',       dict(family='overlap', L=60, step=1),   rho_overlap(22, 60, 1)),
        ('AR(1) 0.2',         dict(family='ar1', rho=0.2),            rho_ar1(22, 0.2)),
        ('AR(1) 0.4',         dict(family='ar1', rho=0.4),            rho_ar1(22, 0.4)),
        ('AR(1) 0.6',         dict(family='ar1', rho=0.6),            rho_ar1(22, 0.6)),
        ('t5 iid',            dict(family='iid', dist='t5'),          rho_ar1(22, 0.0)),
        ('GARCH iid',         dict(family='iid', dist='garch11'),     rho_ar1(22, 0.0)),
        ('t5 overlap s=5',    dict(family='overlap', L=60, step=5, dist='t5'),   rho_overlap(22, 60, 5)),
        ('GARCH overlap s=5', dict(family='overlap', L=60, step=5, dist='garch11'), rho_overlap(22, 60, 5)),
    ]

    W = 22
    rows = []
    print('%-20s %8s %8s %8s %6s' % ('setting', 'sd_ana', 'sd_sim', 'ratio', 'mean'), flush=True)
    for i, (name, kw, rk) in enumerate(settings):
        sd_a = math.sqrt(var_cwc(W, rk))
        vif = var_cwc(W, rk) * 4 * W
        sd_s, mean_s = sim_sd(np.random.default_rng(1000 + i), R, W, **kw)
        mcse = sd_s / math.sqrt(2.0 * (R - 1))  # approx MC s.e. of sd
        rows.append([name, round(sd_a, 4), round(sd_s, 4), round(sd_s / sd_a, 4), round(vif, 2),
                     round(mean_s, 4), round(mcse, 5), R])
        print('%-20s %8.4f %8.4f %8.4f %6.2f' % (name, sd_a, sd_s, sd_s / sd_a, vif), flush=True)

    with open(os.path.join(OUT, 's5_theory_sdcheck.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['setting', 'sd_analytic', 'sd_simulated', 'ratio_sim_over_analytic', 'variance_inflation',
                    'mean_cwc_sim', 'sd_mcse', 'reps'])
        w.writerows(rows)

    # ---- W sweep at fixed dependence: AR(1) rho=0.6 and overlap s=5 (L=60)
    rows2 = []
    for Wn in [12, 22, 36, 52]:
        for family, rk, kw in [('AR(1) 0.6', rho_ar1(Wn, 0.6), dict(family='ar1', rho=0.6)),
                               ('overlap s=5', rho_overlap(Wn, 60, 5), dict(family='overlap', L=60, step=5))]:
            sd_a = math.sqrt(var_cwc(Wn, rk))
            sd_s, mean_s = sim_sd(np.random.default_rng(2000 + Wn), 30000, Wn, **kw)
            rows2.append([Wn, family, round(sd_a, 4), round(sd_s, 4), round(sd_s / sd_a, 4),
                          round(var_cwc(Wn, rk) * 4 * Wn, 2), 30000])
            print('W=%2d %-12s ana %.4f sim %.4f ratio %.4f' % (Wn, family, sd_a, sd_s, sd_s / sd_a), flush=True)
    with open(os.path.join(OUT, 's5_theory_Wcheck.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['W', 'dependence', 'sd_analytic', 'sd_simulated', 'ratio', 'variance_inflation', 'reps'])
        w.writerows(rows2)

    # ---- overlap curve for figure: L=60, W=22, step s = 1..60
    rows4 = []
    for s in range(1, 61):
        r1 = 1.0 - s / 60.0
        v_ov = var_cwc(22, rho_overlap(22, 60, s))
        v_ar = var_cwc(22, rho_ar1(22, r1))
        rows4.append([s, round(r1, 4), round(math.sqrt(v_ov), 5), round(math.sqrt(v_ar), 5),
                      round(22.0 / (v_ov * 88.0), 3), round(22.0 * (1 - r1) / (1 + r1), 3)])
    with open(os.path.join(OUT, 's5_theory_curve_overlap.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['step', 'rho1', 'sd_overlap_exact', 'sd_ar1_at_rho1', 'weff_exact', 'weff_paper_formula'])
        w.writerows(rows4)

    # ---- curve for figure: W=22, AR(1) rho grid
    rows3 = []
    for rho in np.linspace(0.0, 0.99, 100):
        v = var_cwc(22, rho_ar1(22, float(rho)))
        rows3.append([round(float(rho), 4), round(math.sqrt(v), 5), round(v * 4 * 22, 4)])
    with open(os.path.join(OUT, 's5_theory_curve.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['rho', 'sd_analytic', 'variance_inflation'])
        w.writerows(rows3)

    # ---- sanity checks
    assert abs(var_cwc(22, rho_ar1(22, 0.0)) - 1 / 88) < 1e-12, 'iid variance must equal 1/(4W)'
    assert abs(var_cwc(22, np.ones(21)) - 0.25) < 1e-9, 'rho->1 must give var 1/4'
    print('checks ok: iid var=1/(4W), rho->1 var=1/4; theoretical rho for s=5 rho_1 = %.4f' % rho_overlap(22, 60, 5)[0])


if __name__ == '__main__':
    main()
