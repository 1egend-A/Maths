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
for f in ['01_论文/paper_zh.tex', '01_论文/paper_en.tex', '01_论文/paper_en_csda.tex']:
    t = open(os.path.join(ROOT, f), encoding='utf-8').read()
    req = [x for x in need if not ((x.endswith('naive') and 'zh.tex' in f) or ('朴素' in x and 'zh.tex' not in f))]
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


# 10) v10 expansion: hook probabilities, Proposition 2, gate utility
from scipy.stats import binom as _b
for Wc in (12, 22):
    kc = int(math.ceil(0.8 * Wc))
    p2s = min(1.0, 2 * float(_b.sf(kc - 1, Wc, 0.5)))
    if Wc == 12:
        check('hook p2 W=12', p2s, 0.0386, tol=2e-3)
        check('hook any20 W=12', 1 - (1 - p2s) ** 20, 0.545, tol=2e-3)
    else:
        check('hook p2 W=22', p2s, 0.00434, tol=3e-3)
        check('hook any20 W=22', 1 - (1 - p2s) ** 20, 0.083, tol=2e-3)

def kappa(L, s):
    ks = np.arange(1, int(np.ceil(L / s)))
    rho = np.maximum(1 - ks * s / L, 0)
    vif_inf = 1 + (4 / math.pi) * float(np.sum(np.arcsin(rho)))
    rho1 = 1 - s / L
    return vif_inf, vif_inf * (1 - rho1) / (1 + rho1)

for s_, kexp, vexp in [(20, 0.472, 2.362), (10, 0.409, 4.496), (5, 0.383, 8.820), (1, 0.367, 43.652)]:
    v, k = kappa(60, s_)
    check('prop2 kappa s=%d' % s_, k, kexp, tol=2e-3)
    check('prop2 VIFinf s=%d' % s_, v, vexp, tol=2e-3)
rk5_ = np.maximum(1 - np.arange(1, 22) * 5 / 60, 0)
vif22 = var_cwc(22, rk5_) * 88
check('prop2 W22 s5 ratio', (22 * (1 - 55 / 60) / (55 / 60 + 1) ) / (22 / vif22), 0.320, tol=3e-3)

gdb = pd.read_csv(os.path.join(ROOT, '03_结果/empirical/factor_block_all_W22.csv'), encoding='utf-8-sig')
for col, exp in [('p_binom', 49), ('p_weff', 62), ('p_block', 61), ('p_t', 124)]:
    check('gate pass count %s' % col, float((gdb[col].astype(float) < 0.05).sum()), float(exp))
mask = {c: set(gdb.index[gdb[c].astype(float) < 0.05]) for c in ['p_binom', 'p_weff', 'p_block', 'p_t']}
check('gate union', float(len(set().union(*mask.values()))), 140.0)
check('gate all four', float(len(set.intersection(*mask.values()))), 38.0)
for a, b, jexp in [('p_binom', 'p_weff', .734), ('p_binom', 'p_block', .642), ('p_binom', 'p_t', .331),
                   ('p_weff', 'p_block', .618), ('p_weff', 'p_t', .398), ('p_block', 'p_t', .360)]:
    j = len(mask[a] & mask[b]) / len(mask[a] | mask[b])
    check('gate jaccard %s %s' % (a, b), j, jexp, tol=2e-3)
gj = json.load(open(os.path.join(ROOT, '03_结果/empirical/gate_utility.json'), encoding='utf-8'))
sm = {r['criterion']: r for r in gj['split_gate'] if r['panel'] == 'full_A'}
for crit, exp in [('exact_binom', (20, .0162, .0057, -.0078, -2.24)),
                  ('weff', (28, .0172, .0028, -.0011, -0.35)),
                  ('block', (21, .0166, .0063, -.0022, -0.60)),
                  ('t_test', (39, .0251, .00005, -.0026, -0.69))]:
    r = sm[crit]
    check('gate %s k' % crit, float(r['k_pass']), float(exp[0]))
    check('gate %s diff' % crit, float(r['diff']), exp[1], tol=5e-3)
    check('gate %s perm' % crit, float(r['perm_p']), exp[2], tol=2e-2 if exp[2] > 1e-4 else 1e-5)
    check('gate %s gamma' % crit, float(r['gamma_incremental']), exp[3], tol=5e-2)
    check('gate %s t' % crit, float(r['gamma_t']), exp[4], tol=3e-2)
check('gate spearman |IC|', float(gj['spearman_screen_absIC_vs_OOS']['rho']), 0.907, tol=2e-3)
check('gate spearman CWC', float(gj['spearman_screen_CWC_vs_OOS']['rho']), 0.527, tol=2e-3)

need2 = ['0.545', '0.0386', '0.0043', '0.472', '0.409', '0.383', '0.367', '8.820', '0.320',
         '0.734', '0.642', '0.618', '0.331', '0.398', '0.360', '0.0162', '0.0172', '0.0166',
         '0.0251', '0.0057', '0.0028', '0.0063', '0.0078', '0.907', '0.527', '0.0511', '0.0349',
         '0.0495', '0.0323', '0.0511', '0.0345', '0.0491', '0.0240', 'tab:factorfull']
for f in ['01_论文/paper_zh.tex', '01_论文/paper_en.tex', '01_论文/paper_en_csda.tex']:
    t = open(os.path.join(ROOT, f), encoding='utf-8').read()
    miss = [x for x in need2 if x not in t]
    print(('PASS' if not miss else 'FAIL'), 'v10 text presence', f, 'missing:', miss)
    ok += (not miss); fail += bool(miss)


# 11) v11 (second-round review): arboot_rand size, BY, family permutation, MCSE
sb = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s2b_corrections.csv'), encoding='utf-8-sig')
check('s2b cols', float(len(sb.columns)), 16.0)
for i, exp in enumerate([0.035, 0.039, 0.100, 0.204, 0.056, 0.077]):
    check('s2b arboot_rand row%d' % i, float(sb['size05_arboot_rand'].iloc[i]), exp, tol=5e-4)
mx = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s3_mixture.csv'), encoding='utf-8-sig')
check('mixture rows', float(len(mx)), 204.0)
by25 = mx[(mx.rule == 'binom_by') & np.isclose(mx.delta, 0.25)]
check('by rows', float(len(by25)), 4.0)
for fam, fexp, texp in [('iid', 0.0070, 0.0023), ('overlap_s20', 0.4016, 0.0427),
                        ('overlap_s5', 0.8521, 0.2921), ('ar1_0.4', 0.1657, 0.0189)]:
    pass
_by = {('iid',): None}
r_iid = by25[by25.family == 'iid'].iloc[0]
r_o20 = by25[(by25.family == 'overlap') & (by25.step == 20)].iloc[0]
r_o5 = by25[(by25.family == 'overlap') & (by25.step == 5)].iloc[0]
r_ar = by25[by25.family == 'ar1'].iloc[0]
check('BY fdr iid', float(r_iid.fdr), 0.0070, tol=5e-4)
check('BY tpr iid', float(r_iid.tpr), 0.0023, tol=5e-4)
check('BY fdr s20', float(r_o20.fdr), 0.4016, tol=5e-4)
check('BY fdr s5', float(r_o5.fdr), 0.8521, tol=5e-4)
check('BY fdr ar1', float(r_ar.fdr), 0.1657, tol=5e-4)
check('BY tpr ar1', float(r_ar.tpr), 0.0189, tol=5e-4)
m25 = mx[np.isclose(mx.delta, 0.25)]
check('mcse max fdr', float(m25.fdr_mcse.max()), 0.0151, tol=1e-4)
check('mcse max tpr', float(m25.tpr_mcse.max()), 0.0051, tol=1e-4)
gj2 = json.load(open(os.path.join(ROOT, '03_结果/empirical/gate_utility.json'), encoding='utf-8'))
fam = {r['panel'] + '_' + r['criterion']: r['perm_p_family'] for r in gj2['split_gate']}
for k, exp in [('full_A_exact_binom', 0.00545), ('full_A_weff', 0.0036), ('full_A_block', 0.00445),
               ('full_A_t_test', 5e-05), ('top1000_exact_binom', 0.56077), ('top1000_weff', 0.12789),
               ('top1000_block', 0.37508), ('top1000_t_test', 0.00035)]:
    check('gate fam %s' % k, float(fam[k]), exp, tol=5e-5)
need3 = ['0.035', '0.204', '0.402', '0.0055', '0.0036', '0.0045', '18.5', 'Benjamini--Yekutieli',
         'seven $p$ values', 'seven', 'twelve criteria', 'Lemma~1', 'Lemma~2',
         'IC win rate', 'htsc2018singlefactor', 'shi2020factor', 'lehmann2005testing']
for f in ['01_论文/paper_en.tex', '01_论文/paper_en_csda.tex']:
    t = open(os.path.join(ROOT, f), encoding='utf-8').read()
    miss = [x for x in need3 if x not in t]
    bad = [x for x in ['Proposition~2', 'Proposition~3', 'eleven criteria'] if x in t]
    print(('PASS' if not miss and not bad else 'FAIL'), 'v11 text', f, 'missing:', miss, 'should-be-gone:', bad)
    ok += (not miss and not bad); fail += bool(miss or bad)
need3z = ['0.035', '0.204', '0.402', '0.0055', '0.0036', '0.0045', '18.5', '族内置换', '引理 1', '引理 2',
          'IC 胜率', 'Benjamini--Yekutieli', 'htsc2018singlefactor', 'shi2020factor', 'lehmann2005testing']
t = open(os.path.join(ROOT, '01_论文/paper_zh.tex'), encoding='utf-8').read()
miss = [x for x in need3z if x not in t]
bad = [x for x in ['命题 2', '命题 3', '十一种判据'] if x in t]
print(('PASS' if not miss and not bad else 'FAIL'), 'v11 text zh', 'missing:', miss, 'should-be-gone:', bad)
ok += (not miss and not bad); fail += bool(miss or bad)

print('SUMMARY pass=%d fail=%d' % (ok, fail))
