# -*- coding: utf-8 -*-
"""
power_plan.py — 样本量规划表（解析，精确二项；不需要模拟）

问题：(i) 给定每窗口效应 δ（窗口统计量的均值/标准差，方向已知）与窗口数 W，
      "一致率 ≥ 80%" 规则（阈值按精确二项 α=0.05 校准为 c*(W)）的功效是多少？
      (ii) 要把功效做到 50% / 80%，需要多少个窗口（相当于多少年，按月度窗口计）？
      (iii) 实证的 W=8 能检出多大的 δ？

设 θ_w ~ N(δ, 1) 独立（单侧），则 P(θ_w>0)=Φ(δ)=p，功效 = P(Bin(W,p) ≥ k*(W,α))。
双侧版（方向未知）：|{θ_w>0} - W/2| 落在拒绝域内，功效 = P(Bin≥k*) + P(Bin≤W-k*)。

输出：03_结果/sim/s6_power_plan.csv      δ × W 的功效表（单侧/双侧）
      03_结果/sim/s6_minW.csv            δ × 目标功效 → 最小 W 与年数
      03_结果/sim/s6_mde.csv             W=8,12,22,36,52 在 50%/80% 功效下的最小可检测 δ（数值求根）
"""
import os, csv, math
import numpy as np
from scipy import stats as st

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
OUT = os.path.join(ROOT, '03_结果', 'sim')


def kstar(W, alpha):
    for k in range(W + 1):
        if st.binom.sf(k - 1, W, 0.5) <= alpha:
            return k
    return None


def power(W, delta, alpha=0.05, two_sided=False):
    k = kstar(W, alpha)
    if k is None:
        return 0.0, None
    p = st.norm.cdf(delta)
    pw = st.binom.sf(k - 1, W, p)
    if two_sided:
        pw += st.binom.cdf(W - k, W, p)
    return float(min(1.0, pw)), k


def min_W(delta, target, alpha=0.05, two_sided=False, Wmax=600):
    for W in range(8, Wmax + 1):
        pw, k = power(W, delta, alpha, two_sided)
        if pw >= target:
            return W, k
    return None, None


def mde(W, target, alpha=0.05, two_sided=False):
    lo, hi = 0.0, 2.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if power(W, mid, alpha, two_sided)[0] < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


if __name__ == '__main__':
    deltas = [0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50]
    Ws = [8, 12, 22, 36, 52]
    rows = []
    hdr = ['delta']
    for W in Ws:
        hdr += ['power_W%d_one' % W, 'power_W%d_two' % W]
    for d in deltas:
        r = [d]
        for W in Ws:
            r.append(round(power(W, d, 0.05, False)[0], 4))
            r.append(round(power(W, d, 0.05, True)[0], 4))
        rows.append(r)
    with open(os.path.join(OUT, 's6_power_plan.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f); w.writerow(hdr); w.writerows(rows)

    # min W for target power
    rows2 = []
    for d in [0.15, 0.25, 0.40]:
        for tgt in [0.5, 0.8]:
            for two in [False, True]:
                W, k = min_W(d, tgt, 0.05, two)
                rows2.append([d, tgt, 'two' if two else 'one', W, round(W / 12.0, 1) if W else None,
                              k, round(k / W, 3) if W else None])
    with open(os.path.join(OUT, 's6_minW.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f); w.writerow(['delta', 'power_target', 'sided', 'W_min', 'years_if_monthly', 'k_star', 'c_star']); w.writerows(rows2)

    # minimum detectable delta at conventional power for fixed W
    rows3 = []
    for W in Ws:
        for tgt in [0.5, 0.8]:
            rows3.append([W, tgt, 'one', round(mde(W, tgt, 0.05, False), 3), round(mde(W, tgt, 0.05, True), 3)])
    with open(os.path.join(OUT, 's6_mde.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f); w.writerow(['W', 'power_target', 'sided_one', 'mde_one_sided', 'mde_two_sided']); w.writerows(rows3)

    # print headline numbers
    print('power at alpha=0.05 (one-sided), W=8: delta .15/.25/.40 -> %.3f/%.3f/%.3f' % tuple(power(8, d)[0] for d in (0.15, 0.25, 0.40)))
    print('power at alpha=0.05, W=22: delta .15/.25/.40 -> %.3f/%.3f/%.3f' % tuple(power(22, d)[0] for d in (0.15, 0.25, 0.40)))
    for d in (0.25,):
        for two in (False, True):
            for tgt in (0.5, 0.8):
                W, k = min_W(d, tgt, 0.05, two)
                print('delta=%.2f %s target %.1f: W=%s (%.1f yr), k=%s c=%.3f' % (d, 'two' if two else 'one', tgt, W, W / 12 if W else 0, k, k / W if W else 0))
    print('MDE (80%% power):', [(W, round(mde(W, 0.8), 2)) for W in Ws])
