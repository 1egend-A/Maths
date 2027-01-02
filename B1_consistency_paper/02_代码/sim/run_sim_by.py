# -*- coding: utf-8 -*-
"""
run_sim_by.py — v11 补算：s3_mixture.csv 的 BY 对照行（第二轮复核 P0-3）

复现 run_sim_s3.mixture 的 theta 生成（同种子 SEED+800+si*10+di、同调用顺序），
先复算 binom_bh 行与既有 CSV 逐值核对（应为完全一致——BY 不消耗 RNG），
再计算 binom_by（Benjamini-Yekutieli, q=0.10，确定性）的 FDR/TPR/MCSE，
将 12 行按规则顺序（binom_bh 之后）插入 s3_mixture.csv。
"""
import os, sys, csv
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import criteria as C
from run_sim_s3 import SEED, W, C_GRID, gen_theta_mix, p_exact, metrics, OUT

SETTINGS = [('iid', None, None, None), ('overlap', 60, 20, None), ('overlap', 60, 5, None), ('ar1', None, None, 0.4)]
DELTAS = [0.15, 0.25, 0.40]
K, K1, REPS = 100, 10, 1000


def main():
    path = os.path.join(OUT, 's3_mixture.csv')
    with open(path, encoding='utf-8') as f:
        rows = list(csv.reader(f))
    header, data = rows[0], rows[1:]
    assert header[5:] == ['rule', 'fdr', 'fdr_mcse', 'tpr', 'tpr_mcse', 'mean_nselected'], header
    assert len(data) == 192, len(data)

    by_rows, checks = {}, []
    for si, (fam, L, step, rho) in enumerate(SETTINGS):
        for di, delta in enumerate(DELTAS):
            rng = np.random.default_rng(SEED + 800 + si * 10 + di)
            th = gen_theta_mix(rng, REPS, K, W, fam, L, step, rho, delta, K1)
            cw = C.cwc(th, 'pos')
            p_ex = p_exact(cw)
            # 交叉校验：binom_bh 行必须与既有 CSV 完全一致
            old = [r for r in data if r[0] == fam and r[1] == str(L or '') and r[2] == str(step or '')
                   and r[3] == str(rho if rho is not None else '') and r[4] == str(delta)
                   and r[5] == 'binom_bh']
            assert len(old) == 1, old
            m = metrics(C.bh_vec(p_ex, 0.10), K1, REPS, K)
            new_vals = [fam, L if L else '', step if step else '', rho if rho is not None else '', delta, 'binom_bh'] + list(m[:4]) + [m[4]]
            for j, col in enumerate(['fdr', 'fdr_mcse', 'tpr', 'tpr_mcse', 'mean_nselected']):
                a, b = float(old[0][6 + j]), float(new_vals[6 + j])
                assert abs(a - b) < 5e-5, (fam, delta, col, a, b)
            checks.append((fam, delta, 'binom_bh ok'))
            # BY 行
            m_by = metrics(C.by_vec(p_ex, 0.10), K1, REPS, K)
            by_rows[(fam, L, step, rho, delta)] = [fam, L if L else '', step if step else '',
                                                   rho if rho is not None else '', delta, 'binom_by'] + list(m_by[:4]) + [m_by[4]]
            print('%-8s step=%-4s rho=%-4s d=%.2f binom_bh(%s/%s) -> BY fdr=%s tpr=%s'
                  % (fam, step, rho, delta, old[0][6], old[0][8], m_by[0], m_by[2]), flush=True)

    # 按 binom_bh 行位置插入 BY 行（与 patched run_sim_s3 的规则顺序一致）
    out = []
    for r in data:
        out.append(r)
        if r[5] == 'binom_bh':
            key = (r[0], int(r[1]) if r[1] else None, int(r[2]) if r[2] else None,
                   float(r[3]) if r[3] else None, float(r[4]))
            out.append(by_rows.pop(key))
    assert not by_rows, by_rows.keys()
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(out)
    print('-> s3_mixture.csv: 192 -> %d rows (binom_by inserted after binom_bh); binom_bh 12/12 verified' % len(out), flush=True)


if __name__ == '__main__':
    main()
