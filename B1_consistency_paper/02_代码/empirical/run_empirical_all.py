# -*- coding: utf-8 -*-
"""
run_empirical_all.py — 稳健性检验：全 A 股（≈5,000 只）重复 B1 实证，并对 W 与子样本做稳健性

输入 : 03_结果/empirical/monthly_raw_all.csv.gz, universe_all.csv, universe.csv（原 top-1000 名单）
输出 : 03_结果/empirical/factor_block_all_W{12,22,36}.csv
       03_结果/empirical/factor_ic_all.csv（只存每因子汇总，不存逐月 IC 以省空间）
       03_结果/empirical/empirical_all_summary.json
"""
import os, sys, math, json, time
import numpy as np
import pandas as pd
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
EMP = os.path.join(ROOT, '03_结果', 'empirical')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, '02_代码', 'sim'))
import criteria as C
from run_empirical import build_factors, nw_t, MIN_N, START_IC, BOOT_B

MIN_MONTHS = 24


def load_px(path):
    raw = pd.read_csv(os.path.join(EMP, path), parse_dates=['date'])
    bad = raw[raw['date'] >= '2007-12-01'].groupby('symbol')['close'].apply(lambda s: (s <= 0).any())
    bad = set(bad[bad].index)
    raw = raw[~raw['symbol'].isin(bad)]
    raw['ym'] = raw['date'].dt.to_period('M')
    raw = raw.sort_values(['symbol', 'date']).groupby(['symbol', 'ym'], as_index=False).last()
    px = {c: raw.pivot(index='ym', columns='symbol', values=c).sort_index()
          for c in ['open', 'close', 'high', 'low', 'volume']}
    px = {k: v[v.index >= pd.Period('2007-12', 'M')] for k, v in px.items()}
    return px


def ic_panel(px, symbols=None):
    if symbols is not None:
        px = {k: v[[c for c in v.columns if c in symbols]] for k, v in px.items()}
    F, r = build_factors(px)
    months = r.index[r.index >= pd.Period(START_IC, 'M')]
    fwd = r.shift(-1)
    fwd_rank = fwd.rank(axis=1, pct=True)
    ics = {}
    for n, f in F.items():
        fr = f.reindex(months).rank(axis=1, pct=True)
        ic = fr.corrwith(fwd_rank.reindex(months), axis=1)
        nn = f.reindex(months).notna().mul(fwd.reindex(months).notna()).sum(axis=1)
        ics[n] = ic.where(nn >= MIN_N)
    return ics, months, px


def block_table(ics, months, W, rng):
    mlist = list(months)
    nb = len(mlist) // W
    blocks = [mlist[i * W:(i + 1) * W] for i in range(nb)]
    rows = []
    for n, ic in ics.items():
        s = ic.copy()
        for bi, b in enumerate(blocks):
            x = s.reindex(b).values.astype(float)
            x = x[np.isfinite(x)]
            if len(x) < W:
                continue
            k = int((x > 0).sum())
            ka = max(k, W - k)
            cwb = ka / W
            p_binom = min(1.0, 2.0 * C.binom_tail(W, ka))
            p_weff = float(C.weff_p(x[None, :], np.array([cwb]), mode='abs')[0])
            p_blk = float(C.block_p(x[None, :], C.block_size_rule(W), rng, B=BOOT_B, mode='abs')[0])
            t = x.mean() / (x.std(ddof=1) / math.sqrt(W))
            p_t = float(2.0 * st.t.sf(abs(t), df=W - 1))
            rows.append(dict(factor=n, block=bi + 1, start=str(b[0]), end=str(b[-1]), W=W,
                             mean_ic=round(float(x.mean()), 4), pos=k, cwc=round(cwb, 3),
                             p_binom='%.5g' % p_binom, p_weff='%.5g' % p_weff, p_block='%.5g' % p_blk,
                             t=round(float(t), 2), p_t='%.5g' % p_t))
    return pd.DataFrame(rows), nb


def agg(bk, W):
    M = len(bk)
    p_bin = bk['p_binom'].astype(float).values
    p_we = bk['p_weff'].astype(float).values
    p_bl = bk['p_block'].astype(float).values
    p_t = bk['p_t'].astype(float).values
    v = bk['cwc'].values
    kthr = C.need_k(W, 0.80)
    pn = C.binom_tail(W, kthr)
    return dict(W=W, n_cells=int(M), n_blocks=int(bk.block.max()),
                cwc_mean=round(float(v.mean()), 4), cwc_sd=round(float(v.std(ddof=1)), 4),
                cwc_median=round(float(np.median(v)), 4),
                k80=int(kthr), c80=round(kthr / W, 4),
                n_ge_80=int((v >= kthr / W - 1e-9).sum()), exp_ge_80=round(2 * pn * M, 2),
                n_pbinom_05=int((p_bin < 0.05).sum()), n_pweff_05=int((p_we < 0.05).sum()),
                n_pblock_05=int((p_bl < 0.05).sum()), n_pt_05=int((p_t < 0.05).sum()),
                n_bh_binom=int(C.bh_vec(p_bin[None, :], 0.10)[0].sum()),
                n_bh_weff=int(C.bh_vec(p_we[None, :], 0.10)[0].sum()),
                n_bh_block=int(C.bh_vec(p_bl[None, :], 0.10)[0].sum()),
                n_bh_t=int(C.bh_vec(p_t[None, :], 0.10)[0].sum()),
                cwc_abs_ge_16=int((v >= 16 / 22 - 1e-9).sum()) if W == 22 else None)


def main():
    t0 = time.time()
    px = load_px('monthly_raw_all.csv.gz')
    print('all universe symbols', px['close'].shape[1], 'months', px['close'].shape[0], flush=True)
    ics, months, px = ic_panel(px)
    print('IC computed %.0fs' % (time.time() - t0), flush=True)

    out = {'n_stocks': int(px['close'].shape[1]), 'n_months': int(len(months)),
           'sample_start': str(months[0]), 'sample_end': str(months[-1]), 'n_factors': len(ics)}

    # per-factor summary on full sample (comparison with top-1000 run)
    ac1s, nwts, mics = [], [], []
    for n, ic in ics.items():
        v = ic.dropna().values
        ac1s.append(float(pd.Series(v).autocorr(1)) if len(v) > 3 else np.nan)
        nwts.append(nw_t(v)); mics.append(float(v.mean()))
    out['ic_ac1_median'] = float(np.nanmedian(ac1s))
    out['ic_ac1_share_pos'] = round(float(np.mean(np.array(ac1s) > 0)), 3)
    out['n_factors_nwt_2'] = round(float(np.mean(np.abs(nwts) >= 2)), 3)
    out['n_factors_nwt_3'] = int(np.sum(np.abs(nwts) >= 3))
    out['med_abs_mean_ic'] = round(float(np.median(np.abs(mics))), 4)
    out['n_factors_mean_ic_pos'] = int(np.sum(np.array(mics) > 0))
    pd.DataFrame({'factor': list(ics.keys()), 'mean_ic': np.round(mics, 4), 'nw_t': np.round(nwts, 2),
                  'ac1': np.round(ac1s, 3)}).to_csv(os.path.join(EMP, 'factor_ic_all_summary.csv'), index=False, encoding='utf-8-sig')

    # blocks at W = 12, 22, 36
    for W in [12, 22, 36]:
        rng = np.random.default_rng(20261231)
        bk, nb = block_table(ics, months, W, rng)
        bk.to_csv(os.path.join(EMP, 'factor_block_all_W%d.csv' % W), index=False, encoding='utf-8-sig')
        a = agg(bk, W)
        out['W%d' % W] = a
        print('W=%d: blocks %d cells %d cwc mean %.4f sd %.4f  n>=80%%: %d (exp %.1f)  p<.05 binom %d weff %d block %d t %d  BH binom %d'
              % (W, a['n_blocks'], a['n_cells'], a['cwc_mean'], a['cwc_sd'], a['n_ge_80'], a['exp_ge_80'],
                 a['n_pbinom_05'], a['n_pweff_05'], a['n_pblock_05'], a['n_pt_05'], a['n_bh_binom']), flush=True)

    # split-half: first 4 vs last 4 blocks of W=22
    bk22 = pd.read_csv(os.path.join(EMP, 'factor_block_all_W22.csv'), encoding='utf-8-sig')
    for name, sub in [('first_half', bk22[bk22.block <= 4]), ('second_half', bk22[bk22.block > 4])]:
        out['W22_' + name] = dict(
            n_cells=int(len(sub)), start=str(sub.start.min()), end=str(sub.end.max()),
            cwc_mean=round(float(sub.cwc.mean()), 4), cwc_sd=round(float(sub.cwc.std(ddof=1)), 4),
            n_ge_80=int((sub.cwc >= 18 / 22 - 1e-9).sum()),
            n_pt_05=int((sub.p_t.astype(float) < 0.05).sum()),
            n_pbinom_05=int((sub.p_binom.astype(float) < 0.05).sum()))

    # subset = original top-1000 universe (should reproduce factor_block22.csv closely)
    uni = pd.read_csv(os.path.join(EMP, 'universe.csv'))
    syms = set(uni['symbol'].astype(str))
    px_s = load_px('monthly_raw_all.csv.gz')
    ics_s, months_s, px_s = ic_panel(px_s, syms)
    rng = np.random.default_rng(20261231)
    bk_s, _ = block_table(ics_s, months_s, 22, rng)
    a = agg(bk_s, 22)
    a['n_stocks'] = int(px_s['close'].shape[1])
    out['top1000_subset'] = a
    bk_s.to_csv(os.path.join(EMP, 'factor_block_top1000_recheck.csv'), index=False, encoding='utf-8-sig')
    print('top-1000 recheck: stocks %d cells %d cwc mean %.4f  n>=18/22 %d  p<.05 binom %d weff %d block %d t %d'
          % (a['n_stocks'], a['n_cells'], a['cwc_mean'], a['n_ge_80'], a['n_pbinom_05'], a['n_pweff_05'], a['n_pblock_05'], a['n_pt_05']), flush=True)

    json.dump(out, open(os.path.join(EMP, 'empirical_all_summary.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('DONE %.0fs' % (time.time() - t0), flush=True)


if __name__ == '__main__':
    main()
