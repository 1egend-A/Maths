# -*- coding: utf-8 -*-
"""add_passport_v3.py — 把第二轮新增数字（命题 1、随机化 p、功效规划）登记进 05_记录/数字护照.json（只追加，按 id 去重）"""
import json, os, math
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
P = os.path.join(ROOT, '05_记录', '数字护照.json')
E = json.load(open(P, encoding='utf-8'))
have = {e['id'] for e in E}


def add(i, label, value, src, loc, where):
    if i in have:
        return
    E.append(dict(id=i, label=label, value=value, source=src, locator=loc, cited_in=where))


# ---- Proposition 1
sd = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s5_theory_sdcheck.csv'))
wchk = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s5_theory_Wcheck.csv'))
ovc = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s5_theory_curve_overlap.csv'))
r = lambda name: sd.loc[sd.setting == name].iloc[0]

add('prop_sd_s5', '命题1 s=5 解析标准差', float(r('overlap s=5').sd_analytic), '03_结果/sim/s5_theory_sdcheck.csv', 'setting=overlap s=5', '摘要/§3.4/§5.2/图7')
add('prop_sd_s5_sim', '命题1 s=5 模拟标准差', float(r('overlap s=5').sd_simulated), '03_结果/sim/s5_theory_sdcheck.csv', 'setting=overlap s=5', '§5.2')
add('prop_vif_s5', 's=5 方差膨胀 VIF', float(r('overlap s=5').variance_inflation), '03_结果/sim/s5_theory_sdcheck.csv', 'setting=overlap s=5', '摘要/§5.2')
add('prop_iid_sd', '命题1 iid 解析标准差 1/(2√22)', float(r('iid normal').sd_analytic), '03_结果/sim/s5_theory_sdcheck.csv', 'setting=iid normal', '§3.4/§5.2/图7')
add('prop_weffstar_s5', 's=5 方差一致有效窗口数 W*', float(ovc.loc[ovc.step == 5].weff_exact.iloc[0]), '03_结果/sim/s5_theory_curve_overlap.csv', 'step=5', '摘要/§3.4/§5.2/§5.3')
add('prop_weff_paper_s5', 's=5 AR(1) 代入式有效窗口数', float(ovc.loc[ovc.step == 5].weff_paper_formula.iloc[0]), '03_结果/sim/s5_theory_curve_overlap.csv', 'step=5;weff_paper_formula', '§3.4/§5.3')
add('prop_sd_ar1rho_s5', '同一 ρ1=0.917 的 AR(1) 解析标准差', float(ovc.loc[ovc.step == 5].sd_ar1_at_rho1.iloc[0]), '03_结果/sim/s5_theory_curve_overlap.csv', 'step=5', '§3.4/图7b')
add('prop_maxrel', '12 设定解析/模拟最大相对偏差', round(float((sd.ratio_sim_over_analytic - 1).abs().max()), 4), '03_结果/sim/s5_theory_sdcheck.csv', 'max|ratio-1|', '摘要/§5.2')
add('prop_wcheck_maxrel', 'W 扫描最大相对偏差', round(float((wchk.ratio - 1).abs().max()), 4), '03_结果/sim/s5_theory_Wcheck.csv', 'max|ratio-1|', '§5.2')
add('prop_garch_s5', 'GARCH/overlap s=5 模拟标准差', float(r('GARCH overlap s=5').sd_simulated), '03_结果/sim/s5_theory_sdcheck.csv', 'setting=GARCH overlap s=5', '§5.2')
add('prop_z_iid', '80% 线在独立零分布下的 z', round((18 / 22 - 0.5) / float(r('iid normal').sd_analytic), 2), '由 sd 与 18/22 计算', '(0.8182-0.5)/sd', '§5.2')
add('prop_z_s5', '80% 线在 s=5 零分布下的 z', round((18 / 22 - 0.5) / float(r('overlap s=5').sd_analytic), 2), '同上', '同上', '§5.2')
add('prop_tail_normal', '正态近似 P(CWC≥18/22) | s=5', 0.136, 'Φ 计算 (z=1.10)', '1-Phi(1.10)', '§5.2')

# ---- randomized p
s2b = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s2b_corrections.csv'))
keymap = {('iid', None, None): 'iid', ('overlap', 20, None): 's20', ('overlap', 5, None): 's5',
          ('overlap', 1, None): 's1', ('ar1', None, 0.4): 'ar1.4', ('ar1', None, 0.6): 'ar1.6'}
for _, row in s2b.iterrows():
    fam = row.family
    st = None if pd.isna(row.step) else int(row.step)
    rh = None if pd.isna(row.rho) else float(row.rho)
    k = keymap.get((fam, st, rh))
    if k:
        add('weffr_size_' + k, 'W_eff 随机化 p 单检验 size@.05 (%s)' % k, float(row.size05_weff_rand),
            '03_结果/sim/s2b_corrections.csv', '%s;size05_weff_rand' % k, '表3')
s3 = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s3_mixture.csv'))
for fam, st, rh, lab in [('iid', None, None, 'iid'), ('overlap', 20, None, 's20'), ('overlap', 5, None, 's5'), ('ar1', None, 0.4, 'ar1.4')]:
    for rule in ['weff_rand_bh', 'arboot_rand_bh']:
        q = s3[(s3.family == fam) & (s3.rule == rule) & (s3.delta.sub(0.25).abs() < 1e-9)]
        if st is not None:
            q = q[q.step == st]
        if rh is not None:
            q = q[(q.rho - rh).abs() < 1e-9]
        row = q.iloc[0]
        add('mix_%s_%s' % (lab, rule), 'δ=.25 %s %s' % (lab, rule), {'fdr': float(row.fdr), 'tpr': float(row.tpr)},
            '03_结果/sim/s3_mixture.csv', '%s;delta=0.25;rule=%s' % (lab, rule), '表4/§5.4/图4')

# ---- power plan
pw = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s6_power_plan.csv'))
mw = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s6_minW.csv'))
md = pd.read_csv(os.path.join(ROOT, '03_结果/sim/s6_mde.csv'))
for d in [0.15, 0.25, 0.40]:
    row = pw[pw.delta == d].iloc[0]
    for W in [8, 12, 22, 36, 52]:
        add('pow_d%s_W%d' % (str(d).replace('.', ''), W), 'δ=%s W=%d 单侧功效' % (d, W), float(row['power_W%d_one' % W]),
            '03_结果/sim/s6_power_plan.csv', 'delta=%s;power_W%d_one' % (d, W), '表6/§5.6')
for d in [0.15, 0.25, 0.40]:
    for tgt in [0.5, 0.8]:
        row = mw[(mw.delta == d) & (mw.power_target == tgt) & (mw.sided == 'one')].iloc[0]
        add('minW_d%s_p%d' % (str(d).replace('.', ''), int(tgt * 100)), 'δ=%s 达 %d%% 功效的最小 W' % (d, tgt * 100), int(row.W_min),
            '03_结果/sim/s6_minW.csv', 'delta=%s;power_target=%s;sided=one' % (d, tgt), '§5.6')
add('mde_W8_80', 'W=8、80% 功效的最小可检 δ', float(md[(md.W == 8) & (md.power_target == 0.8)].iloc[0].mde_one_sided),
    '03_结果/sim/s6_mde.csv', 'W=8;power_target=0.8', '§5.6')

json.dump(E, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('passport entries now', len(E), 'added', len(E) - len(have))
