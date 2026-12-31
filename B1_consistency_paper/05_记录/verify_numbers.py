# -*- coding: utf-8 -*-
"""verify_numbers.py — 关键数字的独立复算与正文出现性检查（只读 03_结果 与 01_论文）"""
import json, math, os, re
import numpy as np, pandas as pd
from scipy import stats as st
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(ROOT, '02_代码', 'sim'))
import criteria as _C
C_bh = _C.bh_vec
ok = fail = 0

def check(name, a, b, tol=1e-9):
    global ok, fail
    good = abs(a - b) <= tol * max(1.0, abs(b))
    print(('PASS' if good else 'FAIL'), name, a, b)
    ok += good; fail += (not good)

# 1) exact binomial independent recompute
def bt(W, k): return sum(math.comb(W, i) for i in range(k, W + 1)) / 2 ** W
s1 = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s1_exact_binom.csv'))
for W, k, exp in [(8, 7, .03516), (12, 10, .01929), (22, 18, .002172), (36, 29, .0001563), (52, 42, 4.532e-6)]:
    check('binom W=%d' % W, bt(W, k), exp, tol=2e-3)

# 2) headline simulation numbers from CSV
s2 = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s2_null_size.csv'))
g = lambda **kw: s2.loc[(s2[list(kw)] == pd.Series(kw)).all(axis=1)].iloc[0]
for step, exp in [(20, .0331), (10, .0904), (5, .1902), (1, .3789)]:
    check('size s=%d' % step, float(g(family='overlap', W=22, step=step).size_80), exp, tol=5e-3)
check('AR1 rho=.6', float(g(family='ar1', W=22, rho=0.6).size_80), .0478, tol=5e-3)

# 3) empirical recompute from raw block file
bk = pd.read_csv(os.path.join(ROOT, '03_结果/empirical/factor_block22.csv'), encoding='utf-8-sig')
check('emp cwc mean', float(bk.cwc.mean()), .5953, tol=2e-4)
check('emp cwc sd', float(bk.cwc.std(ddof=1)), .0676, tol=2e-3)
check('emp n>=18', float((bk.cwc >= 18 / 22 - 1e-9).sum()), 0.0)
check('emp pbinom<.05', float((bk.p_binom < 0.05).sum()), 6.0)
check('emp pt<.05', float((bk.p_t < 0.05).sum()), 26.0)
ic = pd.read_csv(os.path.join(ROOT, '03_结果/empirical/factor_ic.csv'))
ac = ic.groupby('factor')['ic'].apply(lambda s: s.dropna().autocorr(1))
check('emp ic ac1 median', float(ac.median()), -.058, tol=5e-3)

# 4) text presence (headline strings in both tex files)
need = ['0.0022', '0.0331', '0.190', '0.379', '87.6', '174', '0.852', '0.163', '0.028', '0.5953', '0.0676', '2.08', '480', '0.155', '0.027', '0.497', '0.405', '0.923',
        '0.075', '0.674', '0.598', '0.197', '0.136', '2.71', '7.35', '0.289', '2.99', '0.105', '160', '13.3', '0.156',
        '0.6273', '0.0895', '0.0394', '4{,}574', '22 naive', '22 个朴素']
for f in ['01_论文/paper_zh.tex', '01_论文/paper_en.tex']:
    t = open(os.path.join(ROOT, f), encoding='utf-8').read()
    req = [x for x in need if not ((x.endswith('naive') and f.endswith('zh.tex')) or ('朴素' in x and f.endswith('en.tex')))]
    miss = [s for s in req if s not in t]
    print(('PASS' if not miss else 'FAIL'), 'text presence', f, 'missing:', miss)
    ok += (not miss); fail += bool(miss)


# 5) mid-p & CSCV/PBO spot checks
s2b = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s2b_corrections.csv'))
check('mid-p size iid', float(s2b.loc[s2b.family == 'iid', 'size05_arboot_mid'].iloc[0]), .034, tol=5e-3)
check('mid-p size s5', float(s2b.loc[(s2b.family == 'overlap') & (s2b.step == 5), 'size05_arboot_mid'].iloc[0]), .094, tol=5e-3)
s3 = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s3_mixture.csv'))
r = s3[(s3.family == 'iid') & (np.isclose(s3.delta, 0.25)) & (s3.rule == 'arboot_mid_bh')].iloc[0]
check('arboot_mid_bh iid fdr', float(r.fdr), .155, tol=5e-3); check('arboot_mid_bh iid tpr', float(r.tpr), .027, tol=5e-3)
c = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s4_cscv_pbo.csv'))
check('cscv iid_null pbo', float(c.loc[c.scenario == 'iid_null', 'pbo'].iloc[0]), .497, tol=5e-3)
check('cscv ov_s5_null pbo', float(c.loc[c.scenario == 'ov_s5_null', 'pbo'].iloc[0]), .405, tol=5e-3)
empj = json.load(open(os.path.join(ROOT, '03_结果/sim/s4_cscv_empirical.json'), encoding='utf-8'))
check('cscv empirical pbo', float(empj['pbo']), 0.0); check('cscv empirical omega', float(empj['mean_omega']), .923, tol=5e-3)


# 6) Proposition 1: independent recompute of the closed form
def var_cwc(W, rho_k):
    k = np.arange(1, W)
    return (1.0 / (4 * W)) * (1.0 + (4.0 / (math.pi * W)) * float(np.sum((W - k) * np.arcsin(rho_k))))
rk5 = np.maximum(1 - np.arange(1, 22) * 5 / 60, 0)
check('prop var formula sd s=5', math.sqrt(var_cwc(22, rk5)), 0.2890, tol=3e-3)
check('prop VIF s=5', var_cwc(22, rk5) * 88, 7.35, tol=4e-3)
check('prop var iid = 1/(4W)', var_cwc(22, np.zeros(21)) * 88, 1.0, tol=1e-9)
sdchk = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s5_theory_sdcheck.csv'))
check('prop analytic iid', float(sdchk.loc[sdchk.setting == 'iid normal', 'sd_analytic'].iloc[0]), 0.1066, tol=2e-3)
check('prop max |ratio-1|', float((sdchk.ratio_sim_over_analytic - 1).abs().max()) < 0.005, True)
wchk = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s5_theory_Wcheck.csv'))
check('prop W-sweep max |ratio-1|', float((wchk.ratio - 1).abs().max()) < 0.005, True)

# 7) power plan: independent recompute with scipy
from scipy.stats import binom as sbin
p8 = 1 - sbin.cdf(6, 8, st.norm.cdf(0.25))
check('power W=8 d=.25', float(p8), 0.105, tol=8e-3)
k22 = 16
p22 = float(sbin.sf(k22 - 1, 22, st.norm.cdf(0.25)))
check('power W=22 d=.25', p22, 0.1555, tol=5e-3)
mw = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s6_minW.csv'))
check('minW d=.25 50%', float(mw[(mw.delta == 0.25) & (mw.power_target == 0.5) & (mw.sided == 'one')].W_min.iloc[0]), 71.0)
check('minW d=.25 80%', float(mw[(mw.delta == 0.25) & (mw.power_target == 0.8) & (mw.sided == 'one')].W_min.iloc[0]), 160.0)

# 8) randomized p rules
check('weff rand size s=5', float(s2b.loc[(s2b.family == 'overlap') & (s2b.step == 5), 'size05_weff_rand'].iloc[0]), .135, tol=5e-3)
def cell(fam, step, rho, rule):
    q = s3[(s3.family == fam) & (np.isclose(s3.delta, 0.25)) & (s3.rule == rule)]
    if step is not None: q = q[q.step == step]
    if rho is not None: q = q[np.isclose(q.rho, rho)]
    return float(q.fdr.iloc[0]), float(q.tpr.iloc[0])
for args, expect in [((('iid'), None, None, 'weff_rand_bh'), (.075, .016)),
                     (('overlap', 20, None, 'weff_rand_bh'), (.277, .017)),
                     (('overlap', 5, None, 'weff_rand_bh'), (.674, .042)),
                     (('iid', None, None, 'arboot_rand_bh'), (.068, .010)),
                     (('overlap', 20, None, 'arboot_rand_bh'), (.107, .005)),
                     (('overlap', 5, None, 'arboot_rand_bh'), (.598, .051)),
                     (('ar1', None, 0.4, 'arboot_rand_bh'), (.197, .015))]:
    got = cell(*args)
    check('rand %s %s %s' % (args[0], args[1], args[3]), got[0], expect[0], tol=5e-3)
    check('rand tpr %s %s %s' % (args[0], args[1], args[3]), got[1], expect[1], tol=5e-3)


# 9) full-share robustness recompute from raw block file
bk_all = pd.read_csv(os.path.join(ROOT, '03_结果/empirical/factor_block_all_W22.csv'), encoding='utf-8-sig')
check('fullA cwc mean', float(bk_all.cwc.mean()), 0.6273, tol=3e-4)
check('fullA cwc sd', float(bk_all.cwc.std(ddof=1)), 0.0895, tol=2e-3)
check('fullA n>=18/22', float((bk_all.cwc >= 18 / 22 - 1e-9).sum()), 5.0)
check('fullA pbinom<.05', float((bk_all.p_binom.astype(float) < 0.05).sum()), 49.0)
check('fullA pt<.05', float((bk_all.p_t.astype(float) < 0.05).sum()), 124.0)
check('fullA BH binom', int(C_bh(bk_all.p_binom.astype(float).values[None, :], 0.10)[0].sum()), 22.0)
check('fullA BH block', int(C_bh(bk_all.p_block.astype(float).values[None, :], 0.10)[0].sum()), 0.0)
jall = json.load(open(os.path.join(ROOT, '03_结果/empirical/empirical_all_summary.json'), encoding='utf-8'))
check('fullA n_stocks', float(jall['n_stocks']), 4574.0)
check('fullA nwt3', float(jall['n_factors_nwt_3']), 41.0)
check('fullA nwt3 top1000', float(json.load(open(os.path.join(ROOT, '03_结果/empirical/empirical_summary.json'), encoding='utf-8'))['n_factors_nwt_3']), 13.0)
check('fullA W12 BH block', float(jall['W12']['n_bh_block']), 42.0)
check('fullA W36 BH weff', float(jall['W36']['n_bh_weff']), 8.0)

print('SUMMARY pass=%d fail=%d' % (ok, fail))
