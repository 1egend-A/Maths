# -*- coding: utf-8 -*-
"""
run_cscv.py — CSCV / PBO 对照（Bailey, Borwein, López de Prado & Zhu, 2017 的 CSCV 程序）
  - 把 T=176 期均分为 S=8 个子样本（每块 22 期），枚举 C(8,4)=70 种「训练/测试」划分
  - 每个划分：在训练集上取表现最好的信号 n*，看它在测试集上的排名分位 omega
    PBO = P(lambda = logit(omega) < 0) = #{omega < 0.5} / 组合数
  - 情景：iid（δ=0 / 0.25）、AR(1) ρ=0.4（δ=0 / 0.25）、重叠 L=60,s=5（δ=0 / 0.25）、重叠 L=60,s=20（δ=0）
  - 实证：60 个 A 股因子 × 176 个月 IC（2012-01..2026-08）
输出：03_结果/sim/s4_cscv_pbo.csv, s4_cscv_empirical.json
"""
import os, sys, json, math, itertools, csv
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, '03_结果', 'sim')
SEED = 20261231
K = 100
K1 = 10
S = 8
T = 176                     # 8 x 22
BLK = T // S
COMBOS = list(itertools.combinations(range(S), S // 2))
MASK = np.zeros((len(COMBOS), S))
for i, c in enumerate(COMBOS):
    MASK[i, list(c)] = 1.0


def pbo_from_theta(theta):
    """theta: (K, 176)。返回 (pbo, mean_omega)。"""
    Kx = theta.shape[0]
    blocks = theta.reshape(Kx, S, BLK).sum(axis=2)           # (K, S)
    total = blocks.sum(axis=1)
    is_ = blocks @ MASK.T / (S / 2 * BLK)                    # (K, ncombo)
    oos = (total[:, None] - blocks @ MASK.T) / (S / 2 * BLK)
    ncombo = len(COMBOS)
    win = is_.argmax(axis=0)                                 # IS-best per combo
    lam = []
    for c in range(ncombo):
        nstar = win[c]
        o = oos[:, c]
        # rank of nstar in OOS (average rank for ties, then percentile)
        rank = (o < o[nstar]).sum() + 0.5 * ((o == o[nstar]).sum() - 1) + 1
        om = rank / (Kx + 1.0)
        lam.append(math.log(om / (1 - om)))
    lam = np.array(lam)
    return float((lam < 0).mean()), float(np.mean([1 / (1 + math.exp(-l)) for l in lam]))


def gen_theta(rng, reps, fam, L=None, step=None, rho=None, delta=0.0):
    """theta: (reps, K, T) —— 复用 02_代码/sim 的 DGP 定义（窗口均值口径）。"""
    out = np.empty((reps, K, T))
    done = 0
    while done < reps:
        r = min(10, reps - done)
        if fam == 'iid':
            x = rng.standard_normal((r, K, T))
        elif fam == 'ar1':
            x = np.empty((r, K, T)); x[:, :, 0] = rng.standard_normal((r, K))
            sd = math.sqrt(1 - rho * rho)
            for t in range(1, T):
                x[:, :, t] = rho * x[:, :, t - 1] + sd * rng.standard_normal((r, K))
        elif fam == 'overlap':
            n = L + step * (T - 1)
            rr = rng.standard_normal((r, K, n))
            cs = np.cumsum(np.concatenate([np.zeros((r, K, 1)), rr], axis=2), axis=2)
            idx = L + step * np.arange(T)
            x = (cs[:, :, idx] - cs[:, :, idx - L]) / math.sqrt(L)
        if delta:
            x[:, :K1, :] += delta
        out[done:done + r] = x
        done += r
    return out


def run_scenario(name, fam, delta, reps=300, L=None, step=None, rho=None, seed_off=0):
    rng = np.random.default_rng(SEED + 900 + seed_off)
    vals, oms = [], []
    for _ in range(reps):
        th = gen_theta(rng, 1, fam, L, step, rho, delta)[0]
        p, om = pbo_from_theta(th)
        vals.append(p); oms.append(om)
    vals = np.array(vals); oms = np.array(oms)
    return dict(scenario=name, family=fam, L=L, step=step, rho=rho, delta=delta, reps=reps,
                pbo=round(float(vals.mean()), 4), pbo_mcse=round(float(vals.std(ddof=1) / math.sqrt(reps)), 4),
                mean_omega=round(float(oms.mean()), 4))


if __name__ == '__main__':
    t0 = pd.Timestamp.now()
    rows = []
    sc = [('iid_null', 'iid', 0.0, {}), ('iid_d25', 'iid', 0.25, {}),
          ('ar1_04_null', 'ar1', 0.0, dict(rho=0.4)), ('ar1_04_d25', 'ar1', 0.25, dict(rho=0.4)),
          ('ov_s5_null', 'overlap', 0.0, dict(L=60, step=5)), ('ov_s5_d25', 'overlap', 0.25, dict(L=60, step=5)),
          ('ov_s20_null', 'overlap', 0.0, dict(L=60, step=20))]
    for i, (nm, fam, d, kw) in enumerate(sc):
        r = run_scenario(nm, fam, d, reps=300, seed_off=i * 17, **kw)
        rows.append(r); print(r, flush=True)
    with open(os.path.join(OUT, 's4_cscv_pbo.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    # ---- empirical: 60 factors x 176 monthly ICs (2012-01..2026-08)
    ic = pd.read_csv(os.path.join(ROOT, '03_结果', 'empirical', 'factor_ic.csv'))
    ic = ic[(ic.month >= '2012-01') & (ic.month <= '2026-08')]
    piv = ic.pivot(index='factor', columns='month', values='ic')
    piv = piv.dropna(axis=0, thresh=T).dropna(axis=1, thresh=10)
    months = sorted(piv.columns)[:T]
    th = piv[months].values  # (60, 176)
    th = np.nan_to_num(th, nan=0.0)
    pbo, om = pbo_from_theta(th)
    emp = dict(n_factors=int(th.shape[0]), T=int(th.shape[1]), S=S, n_combos=len(COMBOS),
               pbo=round(pbo, 4), mean_omega=round(om, 4), span=[months[0], months[-1]])
    json.dump(emp, open(os.path.join(OUT, 's4_cscv_empirical.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('EMPIRICAL', emp, flush=True)
    print('done %.0fs' % ((pd.Timestamp.now() - t0).total_seconds()), flush=True)
