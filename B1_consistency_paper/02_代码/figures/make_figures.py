# -*- coding: utf-8 -*-
"""
make_figures.py — B1 六张主图（只读 03_结果 下的 CSV，不重算数据；输出 300 dpi PDF+PNG 到 04_图表/figures）
同时把每张图用到的数据另存到 04_图表/figdata/*.csv
"""
import os, math, shutil
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import rcParams
from scipy import stats as st

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
RES = os.path.join(ROOT, '03_结果')
FIG = os.path.join(ROOT, '04_图表', 'figures')
FD = os.path.join(ROOT, '04_图表', 'figdata')
os.makedirs(FIG, exist_ok=True); os.makedirs(FD, exist_ok=True)

rcParams.update({
    'font.sans-serif': ['Microsoft YaHei', 'SimHei', 'Noto Sans SC'],
    'font.family': 'sans-serif',
    'axes.unicode_minus': False,
    'figure.dpi': 150, 'savefig.dpi': 300,
    'font.size': 9, 'axes.titlesize': 10, 'axes.labelsize': 9.5,
    'xtick.labelsize': 8.5, 'ytick.labelsize': 8.5, 'legend.fontsize': 8.2,
    'axes.spines.top': False, 'axes.spines.right': False,
    'axes.edgecolor': '#3a3a3a', 'axes.linewidth': 0.8,
    'xtick.color': '#3a3a3a', 'ytick.color': '#3a3a3a',
    'axes.labelcolor': '#1c1c1c', 'text.color': '#1c1c1c',
    'savefig.bbox': 'tight', 'pdf.fonttype': 42,
})
BLUE, ORANGE, GREEN, RED, PURPLE, SKY, GREY = '#0072B2', '#E69F00', '#009E73', '#D55E00', '#CC79A7', '#56B4E9', '#7F7F7F'

LANG = os.environ.get('B1_FIG_LANG', 'zh')
if LANG == 'en':
    FIG = os.path.join(ROOT, '04_图表', 'figures_en'); os.makedirs(FIG, exist_ok=True)
EN = {
    '80% 经验阈值': 'empirical 80% threshold',
    'c = 0.80 时：W=12 → p = 0.019；W=22 → p = 0.0022；W=52 → p = 4.5e-6': 'at c = 0.80: W=12, p=0.019; W=22, p=0.0022; W=52, p=4.5e-6',
    '一致率阈值 c（CWC ≥ c 判为通过）': 'consistency threshold c (pass if CWC ≥ c)',
    '精确单侧 p 值（对数轴）': 'exact one-sided p value (log scale)',
    '二项名义值 %.4f（虚线）': 'binomial nominal %.4f (dashed)',
    '60\n(不重叠)': '60\n(non-overlap)',
    '滚动窗口步长 s（交易日，L=60, W=22）': 'rolling step s (trading days, L=60, W=22)',
    'P(CWC ≥ 0.80 | H0)（对数轴）': 'P(CWC ≥ 0.80 | H0) (log scale)',
    '(a) 窗口重叠下的实际第一类错误率': '(a) Actual type-I error under window overlap',
    '窗口层面 AR(1) 系数 ρ（W=22）': 'window-level AR(1) parameter ρ (W=22)',
    '(b) 持续性依赖': '(b) Persistence dependence',
    '独立': 'Independent',
    '重叠 s=20': 'Overlap s=20',
    '重叠 s=5': 'Overlap s=5',
    '重叠 s=1': 'Overlap s=1',
    'AR(1) ρ=.4': 'AR(1) ρ=.4',
    'AR(1) ρ=.6': 'AR(1) ρ=.6',
    '二项精确': 'Exact binomial',
    'W_eff 修正': '$W_{\\mathrm{eff}}$ correction',
    'AR(1) 自助（保守）': 'AR(1) bootstrap (conservative)',
    'AR(1) 自助 mid-p': 'AR(1) bootstrap mid-p',
    '循环块自助': 'Circular block bootstrap',
    '名义 0.05': 'nominal 0.05',
    '实测拒绝率（α = 0.05）': 'empirical rejection rate (α = 0.05)',
    '一致率\n≥80%': 'CWC\n≥80%',
    '一致率\n≥85%': 'CWC\n≥85%',
    '二项p\nBH': 'binom p\nBH',
    'W_eff\nBH': '$W_{\\mathrm{eff}}$\nBH',
    'AR(1)\nBH': 'AR(1)\nBH',
    'AR(1)\nmid-p BH': 'AR(1)\nmid-p BH',
    '块自助\nBH': 'block\nBH',
    't 检验\nBH': 't-test\nBH',
    't>3': 't>3',
    '独立窗口': 'Independent',
    '实际 FDR': 'empirical FDR',
    '真阳性率 TPR': 'true positive rate (TPR)',
    '(a) 错误发现率 FDR（越低越好）': '(a) False discovery rate FDR (lower is better)',
    '(b) 功效 TPR（越高越好）': '(b) Power TPR (higher is better)',
    'A 股实证（60 因子 × 8 窗口 = 480）': 'A-share empirical (60 factors × 8 windows = 480)',
    '二项零分布 Bin(22, ½)（双侧映射）': 'binomial null Bin(22, ½) (two-sided mapping)',
    '22 个月度窗口的双侧一致率 max(k, 22−k)/22': 'two-sided consistency over 22 monthly windows, max(k, 22−k)/22',
    '因子-窗口个数': 'number of factor-windows',
    '80% 规则\n(18/22)': '80% rule\n(18/22)',
    '480 个因子-窗口中，达到 18/22 的为 0 个（最大 17/22，共 %d 个）': 'none of the 480 factor-windows reaches 18/22 (max 17/22, %d such)',
    '步长 60\n(不重叠)': 'step 60\n(non-overlap)',
    '步长 20': 'step 20',
    '步长 5': 'step 5',
    '滚动窗口步长 s（L=60）': 'rolling step s (L=60)',
    '窗口数 W': 'number of windows W',
    'Proposition 1 解析式': 'Proposition 1 closed form',
    '模拟（50,000 次）': 'simulation (50,000 reps)',
    '窗口层面 AR(1) 系数 ρ': 'window-level AR(1) parameter ρ',
    'CWC$^{+}$ 零分布标准差': 'null s.d. of CWC$^{+}$',
    '(a) AR(1) 族：$\\rho_k=\\rho^k$': '(a) AR(1) family: $\\rho_k=\\rho^k$',
    'Proposition 1（$\\rho_k=\\max(1-ks/L,0)$）': 'Proposition 1 ($\\rho_k=\\max(1-ks/L,0)$)',
    '把 $\\rho_1$ 代入 AR(1) 近似': 'AR(1) curve at the same $\\rho_1$',
    '(b) 重叠窗口族：同 $\\rho_1$ 不同长程结构': '(b) Overlap family: same $\\rho_1$, different long-run structure',
    '滚动步长 s（L=60, W=22）': 'rolling step s (L=60, W=22)',
}


def tr(s):
    return EN.get(s, s) if LANG == 'en' else s


def save(fig, name):
    fig.savefig(os.path.join(FIG, name + '.pdf'))
    fig.savefig(os.path.join(FIG, name + '.png'))
    plt.close(fig)
    print('saved', name, flush=True)


# ------------------------------------------------------------------ Fig 1
def fig1():
    d = pd.read_csv(os.path.join(RES, 'sim', 's1_exact_curve.csv'))
    d.to_csv(os.path.join(FD, 'fig1_exact_p.csv'), index=False)
    fig, ax = plt.subplots(figsize=(6.6, 3.9))
    cols = {8: SKY, 12: BLUE, 22: ORANGE, 36: RED, 52: GREY}
    for W in [8, 12, 22, 36, 52]:
        s = d[d.W == W]
        ax.plot(s.c, s.p, color=cols[W], lw=1.7, label='W = %d' % W)
    for a, ls in [(0.05, (0, (4, 3))), (0.01, (0, (2, 2))), (0.001, (0, (1, 1)))]:
        ax.axhline(a, color='#9a9a9a', lw=0.8, ls=ls)
        ax.text(0.505, a * 1.35, 'α = %g' % a, fontsize=7.5, color='#6a6a6a')
    ax.axvline(0.80, color='#333333', lw=0.9, ls=':')
    ax.text(0.805, 2e-11, tr('80% 经验阈值'), fontsize=8, color='#333333')
    ax.text(0.505, 4e-10, tr('c = 0.80 时：W=12 → p = 0.019；W=22 → p = 0.0022；W=52 → p = 4.5e-6'), fontsize=7.4, color='#333333')
    ax.set_yscale('log')
    ax.set_xlim(0.50, 1.00); ax.set_ylim(1e-11, 1.2)
    ax.set_xlabel(tr('一致率阈值 c（CWC ≥ c 判为通过）'))
    ax.set_ylabel(tr('精确单侧 p 值（对数轴）'))
    pass  # title provided by LaTeX caption
    ax.legend(frameon=False, loc='lower left', ncol=5, bbox_to_anchor=(0, -0.33), columnspacing=1.2, handlelength=1.4)
    save(fig, 'fig1_threshold_p')


# ------------------------------------------------------------------ Fig 2
def fig2():
    d = pd.read_csv(os.path.join(RES, 'sim', 's2_null_size.csv'))
    ov = d[(d.family == 'overlap') & (d.W == 22)].copy()
    ov['step'] = ov['step'].astype(int)
    ar = d[(d.family == 'ar1') & (d.W == 22)].copy()
    sub = pd.concat([ov, ar]).copy()
    sub.to_csv(os.path.join(FD, 'fig2_overlap_ar1.csv'), index=False)
    nom = float(ov.p_nominal.iloc[0])

    fig, axes = plt.subplots(1, 2, figsize=(6.9, 3.1), gridspec_kw={'width_ratios': [1.45, 1]})
    ax = axes[0]
    steps = [60, 20, 10, 5, 1]
    vals = [float(ov[ov.step == s].size_80.iloc[0]) for s in steps]
    x = np.arange(len(steps))
    bars = ax.bar(x, vals, width=0.58, color=[GREEN, ORANGE, ORANGE, RED, RED], edgecolor='white')
    ax.axhline(nom, color='#333333', ls='--', lw=1.0)
    ax.text(0.03, 0.62, tr('二项名义值 %.4f（虚线）') % nom, transform=ax.transAxes, fontsize=7.5)
    for xi, v in zip(x, vals):
        ax.text(xi, v * 1.25, ('%.3f' % v) if v >= 0.01 else '%.4f' % v, ha='center', fontsize=8, fontweight='bold')
    ax.set_yscale('log'); ax.set_ylim(1e-3, 1.2)
    ax.set_xticks(x); ax.set_xticklabels([tr('60\n(不重叠)'), '20', '10', '5', '1'])
    ax.set_xlabel(tr('滚动窗口步长 s（交易日，L=60, W=22）'))
    ax.set_ylabel(tr('P(CWC ≥ 0.80 | H0)（对数轴）'))
    ax.set_title(tr('(a) 窗口重叠下的实际第一类错误率'), loc='left', fontsize=9.5)

    ax = axes[1]
    rhos = [0.2, 0.4, 0.6]
    vals = [float(ar[ar.rho == r].size_80.iloc[0]) for r in rhos]
    x = np.arange(len(rhos))
    ax.bar(x, vals, width=0.55, color=[SKY, ORANGE, RED], edgecolor='white')
    ax.axhline(nom, color='#333333', ls='--', lw=1.0)
    for xi, v in zip(x, vals):
        ax.text(xi, v * 1.3, '%.3f' % v, ha='center', fontsize=8, fontweight='bold')
    ax.set_yscale('log'); ax.set_ylim(1e-3, 1.2)
    ax.set_xticks(x); ax.set_xticklabels(['ρ = 0.2', 'ρ = 0.4', 'ρ = 0.6'])
    ax.set_xlabel(tr('窗口层面 AR(1) 系数 ρ（W=22）'))
    ax.set_title(tr('(b) 持续性依赖'), loc='left', fontsize=9.5)
    pass  # title provided by LaTeX caption
    fig.tight_layout()
    save(fig, 'fig2_overlap_ar1')


# ------------------------------------------------------------------ Fig 3
def fig3():
    d = pd.read_csv(os.path.join(RES, 'sim', 's2b_corrections.csv'))
    d.to_csv(os.path.join(FD, 'fig3_corrections.csv'), index=True)
    labels = [tr('独立'), tr('重叠 s=20'), tr('重叠 s=5'), tr('重叠 s=1'), 'AR(1) ρ=.4', 'AR(1) ρ=.6']
    methods = [('size05_exact', tr('二项精确'), GREY), ('size05_weff', tr('W_eff 修正'), ORANGE),
               ('size05_arboot', tr('AR(1) 自助（保守）'), BLUE), ('size05_arboot_mid', tr('AR(1) 自助 mid-p'), SKY),
               ('size05_arboot_rand', tr('AR(1) 自助（随机化）'), PURPLE), ('size05_block', tr('循环块自助'), GREEN)]
    fig, ax = plt.subplots(figsize=(6.9, 3.3))
    x = np.arange(len(d)); w = 0.135
    for i, (col, lab, colr) in enumerate(methods):
        ax.bar(x + (i - 2.5) * w, d[col].values, width=w, color=colr, label=lab, edgecolor='white', linewidth=0.4)
    ax.axhline(0.05, color='#333333', ls='--', lw=1.0)
    ax.text(-0.46, 0.06, tr('名义 0.05'), fontsize=7.5, ha='left')
    ax.set_xticks(x); ax.set_xticklabels(labels)
    ax.set_ylabel(tr('实测拒绝率（α = 0.05）')); ax.set_ylim(0, 0.46)
    pass  # title provided by LaTeX caption
    ax.legend(frameon=False, ncol=3, loc='upper center', bbox_to_anchor=(0.5, -0.18), fontsize=7.0)
    save(fig, 'fig3_corrections')


# ------------------------------------------------------------------ Fig 4
def fig4():
    d = pd.read_csv(os.path.join(RES, 'sim', 's3_mixture.csv'))
    d = d[np.isclose(d.delta, 0.25)].copy()
    d.to_csv(os.path.join(FD, 'fig4_mixture_delta025.csv'), index=False)
    rules = ['cwc_0.80', 'cwc_0.85', 'binom_bh', 'binom_by', 'weff_bh', 'weff_rand_bh', 'arboot_bh', 'arboot_mid_bh', 'arboot_rand_bh', 'block_bh', 't_bh', 't_gt3']
    names = [tr('一致率\n≥80%'), tr('一致率\n≥85%'), tr('二项p\nBH'), 'p\nBY', tr('W_eff\nBH'), 'W_eff\nrand', 'AR(1)\nBH', 'AR(1)\nmid-p BH', 'AR(1)\nrand', tr('块自助\nBH'), tr('t 检验\nBH'), 't>3']
    sets = [('iid', None, None, None, tr('独立窗口'), BLUE), ('overlap', 60, 20, None, tr('重叠 s=20'), ORANGE),
            ('overlap', 60, 5, None, tr('重叠 s=5'), RED), ('ar1', None, None, 0.4, 'AR(1) ρ=.4', PURPLE)]
    fig, axes = plt.subplots(2, 1, figsize=(6.9, 5.0), sharex=True, gridspec_kw={'height_ratios': [1, 1]})
    x = np.arange(len(rules)); w = 0.2
    for si, (fam, L, step, rho, lab, colr) in enumerate(sets):
        s = d[(d.family == fam)]
        if step is not None: s = s[s.step == step]
        if rho is not None: s = s[s.rho == rho]
        s = s.set_index('rule')
        fdr = [float(s.loc[r, 'fdr']) for r in rules]
        tpr = [float(s.loc[r, 'tpr']) for r in rules]
        axes[0].bar(x + (si - 1.5) * w, fdr, width=w, color=colr, label=lab, edgecolor='white', linewidth=0.4)
        axes[1].bar(x + (si - 1.5) * w, tpr, width=w, color=colr, edgecolor='white', linewidth=0.4)
    axes[0].axhline(0.10, color='#333333', ls='--', lw=1.0)
    axes[0].set_ylabel(tr('实际 FDR')); axes[0].set_ylim(0, 1.0)
    axes[0].set_title(tr('(a) 错误发现率 FDR（越低越好）'), loc='left', fontsize=9.5)
    axes[1].set_ylabel(tr('真阳性率 TPR')); axes[1].set_ylim(0, 0.62)
    axes[1].set_title(tr('(b) 功效 TPR（越高越好）'), loc='left', fontsize=9.5)
    axes[1].set_xticks(x); axes[1].set_xticklabels(names, fontsize=6.6)
    axes[0].legend(frameon=False, ncol=4, loc='upper left', bbox_to_anchor=(0, 1.30), fontsize=7.8)
    pass  # title provided by LaTeX caption
    fig.tight_layout()
    save(fig, 'fig4_mixture')


# ------------------------------------------------------------------ Fig 5
def fig5():
    bk = pd.read_csv(os.path.join(RES, 'empirical', 'factor_block22.csv'), encoding='utf-8-sig')
    vals = bk['cwc'].values
    W = 22
    ks = np.arange(11, 23)
    pmf = st.binom.pmf(ks, W, 0.5)
    pmf[ks > 11] *= 2.0
    null_cnt = pmf * len(vals)
    kk = np.rint(vals * W).astype(int)
    obs_cnt = np.array([(kk == k).sum() for k in ks])
    out = pd.DataFrame({'k_pos': ks, 'cwc_abs': ks / W, 'observed': obs_cnt, 'null_binom': np.round(null_cnt, 2)})
    out.to_csv(os.path.join(FD, 'fig5_empirical_cwc.csv'), index=False)
    fig, ax = plt.subplots(figsize=(6.6, 3.1))
    ax.bar(ks / W, obs_cnt, width=0.028, color=BLUE, label=tr('A 股实证（60 因子 × 8 窗口 = 480）'), edgecolor='white', linewidth=0.4)
    ax.plot(ks / W, null_cnt, color=RED, lw=1.8, marker='o', ms=3.6, label=tr('二项零分布 Bin(22, ½)（双侧映射）'))
    ax.set_xlabel(tr('22 个月度窗口的双侧一致率 max(k, 22−k)/22'))
    ax.set_ylabel(tr('因子-窗口个数'))
    pass  # title provided by LaTeX caption
    ax.legend(frameon=False, loc='upper left', fontsize=7.8)
    ax.axvline(18 / 22, color='#333333', ls=':', lw=0.9)
    ax.text(18 / 22 + 0.004, ax.get_ylim()[1] * 0.86, tr('80% 规则\n(18/22)'), fontsize=7.3)
    ax.text(0.03, 0.72, tr('480 个因子-窗口中，达到 18/22 的为 0 个（最大 17/22，共 %d 个）') % int(obs_cnt[-6]), transform=ax.transAxes, fontsize=7.5)
    save(fig, 'fig5_empirical_cwc')


# ------------------------------------------------------------------ Fig 6
def fig6():
    d = pd.read_csv(os.path.join(RES, 'sim', 's2_null_size.csv'))
    ov = d[(d.family == 'overlap') & (d.dist == 'normal')].copy()
    Ws, steps = [12, 22, 36, 52], [60, 20, 5]
    M = np.full((len(Ws), len(steps)), np.nan)
    for i, W in enumerate(Ws):
        for j, s in enumerate(steps):
            r = ov[(ov.W == W) & (ov.step == s)]
            if len(r): M[i, j] = float(r.size_80.iloc[0])
    pd.DataFrame(M, index=['W=%d' % w for w in Ws], columns=['step=60', 'step=20', 'step=5']).to_csv(
        os.path.join(FD, 'fig6_heatmap.csv'))
    fig, ax = plt.subplots(figsize=(4.6, 2.9))
    im = ax.imshow(np.log10(M), cmap='YlOrRd', aspect='auto')
    for i in range(len(Ws)):
        for j in range(len(steps)):
            v = M[i, j]
            ax.text(j, i, ('%.2g' % v) if v < 0.01 else ('%.3f' % v), ha='center', va='center', fontsize=8,
                    color='white' if np.log10(v) > -0.9 else '#1c1c1c')
    ax.set_xticks(range(len(steps))); ax.set_xticklabels([tr('步长 60\n(不重叠)'), tr('步长 20'), tr('步长 5')])
    ax.set_yticks(range(len(Ws))); ax.set_yticklabels(['W=12', 'W=22', 'W=36', 'W=52'])
    ax.set_xlabel(tr('滚动窗口步长 s（L=60）')); ax.set_ylabel(tr('窗口数 W'))
    pass  # title provided by LaTeX caption
    cb = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.03)
    cb.set_label('log10(size)', fontsize=7.5); cb.ax.tick_params(labelsize=7)
    save(fig, 'fig6_heatmap')


# ------------------------------------------------------------------ Fig 7 (Proposition 1 validation)
def fig7():
    cur = pd.read_csv(os.path.join(RES, 'sim', 's5_theory_curve.csv'))
    ovc = pd.read_csv(os.path.join(RES, 'sim', 's5_theory_curve_overlap.csv'))
    chk = pd.read_csv(os.path.join(RES, 'sim', 's5_theory_sdcheck.csv'))
    cur.to_csv(os.path.join(FD, 'fig7_theory_ar1_curve.csv'), index=False)
    ovc.to_csv(os.path.join(FD, 'fig7_theory_overlap_curve.csv'), index=False)
    chk.to_csv(os.path.join(FD, 'fig7_theory_sdcheck.csv'), index=False)

    fig, axes = plt.subplots(1, 2, figsize=(6.9, 3.0), gridspec_kw={'width_ratios': [1, 1.15]})
    # (a) AR(1) family
    ax = axes[0]
    ax.plot(cur.rho, cur.sd_analytic, color=BLUE, lw=1.8, label=tr('Proposition 1 解析式'))
    ax.axhline(0.1066, color='#8a8a8a', lw=0.9, ls='--')
    ax.text(0.22, 0.0985, '1/(2√W) = 0.1066', fontsize=7.2, color='#5a5a5a')
    pts = chk[chk.setting.isin(['iid normal', 'AR(1) 0.2', 'AR(1) 0.4', 'AR(1) 0.6'])]
    xs = [0.0, 0.2, 0.4, 0.6]
    ax.plot(xs, pts.sd_simulated.values, 'o', ms=4.6, mfc='white', mec='#1c1c1c', mew=1.1,
            label=tr('模拟（50,000 次）'), zorder=5)
    ax.set_xlim(0, 0.65); ax.set_ylim(0.09, 0.20)
    ax.set_xlabel(tr('窗口层面 AR(1) 系数 ρ'))
    ax.set_ylabel(tr('CWC$^{+}$ 零分布标准差'))
    ax.set_title(tr('(a) AR(1) 族：$\\rho_k=\\rho^k$'), loc='left', fontsize=9.3)
    ax.legend(frameon=False, loc='upper left', fontsize=7.0, handlelength=1.6)

    # (b) overlap family
    ax = axes[1]
    ax.plot(ovc.step, ovc.sd_overlap_exact, color=BLUE, lw=1.8, label=tr('Proposition 1（$\\rho_k=\\max(1-ks/L,0)$）'))
    ax.plot(ovc.step, ovc.sd_ar1_at_rho1, color=ORANGE, lw=1.5, ls='--', label=tr('把 $\\rho_1$ 代入 AR(1) 近似'))
    ovp = chk[chk.setting.isin(['iid normal', 'overlap s=20', 'overlap s=10', 'overlap s=5', 'overlap s=1'])]
    sv = [60, 20, 10, 5, 1]
    ax.plot(sv, ovp.sd_simulated.values, 'o', ms=4.6, mfc='white', mec='#1c1c1c', mew=1.1, zorder=5)
    ax.set_xlim(0, 62); ax.set_ylim(0.09, 0.46)
    ax.invert_xaxis()
    ax.set_xlabel(tr('滚动步长 s（L=60, W=22）'))
    ax.set_ylabel(tr('CWC$^{+}$ 零分布标准差'))
    ax.set_title(tr('(b) 重叠窗口族：同 $\\rho_1$ 不同长程结构'), loc='left', fontsize=9.3)
    ax.annotate('s=5：0.289 vs 0.326', xy=(5, 0.289), xytext=(30, 0.315), fontsize=7.2,
                arrowprops=dict(arrowstyle='->', lw=0.7, color='#555555'))
    ax.legend(frameon=False, loc='upper left', fontsize=6.8, handlelength=1.6)
    fig.tight_layout()
    save(fig, 'fig7_theory')


if __name__ == '__main__':
    fig1(); fig2(); fig3(); fig4(); fig5(); fig6(); fig7()
    print('figures done')
