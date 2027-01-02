# -*- coding: utf-8 -*-
"""
run_sim_s2b_rand.py — v11 补算：s2b_corrections.csv 的 size05_arboot_rand 列（第二轮复核 P0-1）

复现 run_sim_s3.size_corrections 的 theta 生成（同种子 SEED+700+i、同调用顺序），
用独立 RNG 流（SEED+9700+i，仿 mixture 的 +9500 惯例）计算随机化 AR(1) 自助的单检验
size（p<0.05 的比例），追加为第 16 列。原 15 列内容保持不变。
对应的正式流程改动已并入 run_sim_s3.size_corrections（未来全量重跑结果一致）。
"""
import os, sys, csv
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import criteria as C
from run_sim_s3 import SEED, W, gen_theta_mix, OUT

SETTINGS = [('iid', None, None, None), ('overlap', 60, 20, None), ('overlap', 60, 5, None),
            ('overlap', 60, 1, None), ('ar1', None, None, 0.4), ('ar1', None, None, 0.6)]
REPS = 2000
NEW = 'size05_arboot_rand'


def main():
    path = os.path.join(OUT, 's2b_corrections.csv')
    with open(path, encoding='utf-8') as f:
        rows = list(csv.reader(f))
    header, data = rows[0], rows[1:]
    assert header[-1] == 'size05_weff_rand' and len(header) == 15, header
    assert len(data) == len(SETTINGS) == 6

    vals = []
    for i, (fam, L, step, rho) in enumerate(SETTINGS):
        rng = np.random.default_rng(SEED + 700 + i)
        if fam == 'iid':
            th = rng.standard_normal((REPS, W))
        elif fam == 'overlap':
            th = gen_theta_mix(rng, REPS, 1, W, 'overlap', L, step, None)[:, 0, :]
        else:
            th = gen_theta_mix(rng, REPS, 1, W, 'ar1', None, None, rho)[:, 0, :]
        rng_ar = np.random.default_rng(SEED + 9700 + i)
        p_arr = C.ar1_boot_rand_p(th, rng_ar, B=199)
        size = '%.3f' % (p_arr < 0.05).mean()
        vals.append(size)
        print('%-8s step=%-4s rho=%-4s size05_arboot_rand=%s' % (fam, step, rho, size), flush=True)

    out_rows = [r + [v] for r, v in zip(data, vals)]
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(header + [NEW])
        w.writerows(out_rows)
    print('-> s2b_corrections.csv: 15 -> 16 columns, rows unchanged:', len(out_rows), flush=True)


if __name__ == '__main__':
    main()
