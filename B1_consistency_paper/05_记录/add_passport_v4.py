# -*- coding: utf-8 -*-
"""add_passport_v4.py — 稳健性（全 A 股）数字登记进数字护照（只追加，按 id 去重）"""
import json, os
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
P = os.path.join(ROOT, '05_记录', '数字护照.json')
E = json.load(open(P, encoding='utf-8'))
have = {e['id'] for e in E}


def add(i, label, value, src, loc, where):
    if i not in have:
        E.append(dict(id=i, label=label, value=value, source=src, locator=loc, cited_in=where))


j = json.load(open(os.path.join(ROOT, '03_结果/empirical/empirical_all_summary.json'), encoding='utf-8'))
j0 = json.load(open(os.path.join(ROOT, '03_结果/empirical/empirical_summary.json'), encoding='utf-8'))
add('fullA_nstocks', '全A面板股票数', j['n_stocks'], '03_结果/empirical/empirical_all_summary.json', 'n_stocks', '摘要/§6.5/表9')
add('fullA_nwt3', '全A NW|t|>=3 因子数', j['n_factors_nwt_3'], 'empirical_all_summary.json', 'n_factors_nwt_3', '摘要/§6.5')
add('top1000_nwt3', '前1000池 NW|t|>=3 因子数', j0['n_factors_nwt_3'], 'empirical_summary.json', 'n_factors_nwt_3', '§6.5')
add('fullA_med_ic', '全A 中位|均值IC|', j['med_abs_mean_ic'], 'empirical_all_summary.json', 'med_abs_mean_ic', '§6.5')
add('top1000_med_ic', '前1000 中位|均值IC|', j0['med_abs_mean_ic'], 'empirical_summary.json', 'med_abs_mean_ic', '§6.5')
for W in ['W12', 'W22', 'W36']:
    a = j[W]
    for k in ['n_cells', 'n_blocks', 'cwc_mean', 'cwc_sd', 'n_ge_80', 'exp_ge_80', 'n_pbinom_05', 'n_pweff_05', 'n_pblock_05', 'n_pt_05', 'n_bh_binom', 'n_bh_weff', 'n_bh_block', 'n_bh_t']:
        add('fullA_%s_%s' % (W, k), '全A %s %s' % (W, k), a[k], 'empirical_all_summary.json', '%s.%s' % (W, k), '表9/§6.5')
for k in ['W22_first_half', 'W22_second_half']:
    add('fullA_' + k, '全A 分段 %s' % k, j[k], 'empirical_all_summary.json', k, '§6.5')
json.dump(E, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('passport entries now', len(E))
