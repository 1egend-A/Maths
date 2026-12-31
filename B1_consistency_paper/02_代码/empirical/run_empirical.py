# -*- coding: utf-8 -*-
"""
run_empirical.py — B1 实证部分（A 股 60 个价量因子 × 月度窗口）
输入 : 03_结果/empirical/monthly_raw.csv.gz, universe.csv
输出 : 03_结果/empirical/factor_list.csv
       03_结果/empirical/factor_ic.csv        (long: factor, month, ic, n)
       03_结果/empirical/factor_summary.csv   (per factor: mean_ic, nw_t, ac1, cwc_full ...)
       03_结果/empirical/factor_block22.csv   (factor x 8 个 22 月窗口的 CWC 与各口径 p)
       03_结果/empirical/empirical_summary.json
"""
import os, json, math
import numpy as np
import pandas as pd
from scipy import stats as st

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
EMP = os.path.join(ROOT, '03_结果', 'empirical')
SIM = os.path.join(ROOT, '03_结果', 'sim')
import sys
sys.path.insert(0, os.path.join(ROOT, '02_代码', 'sim'))
import criteria as C

BLOCK = 22
N_BLOCKS = 8
MIN_N = 30          # 每月最少有效股票数
START_IC = '2012-01-01'
BOOT_B = 199


def nw_t(x, lag=6):
    x = np.asarray(x, float); x = x[np.isfinite(x)]; T = len(x)
    m = x.mean(); e = x - m
    g0 = (e * e).mean()
    v = g0
    for l in range(1, lag + 1):
        gl = (e[l:] * e[:-l]).mean()
        v += 2 * (1 - l / (lag + 1.0)) * gl
    v = max(v, 1e-12)
    return m / math.sqrt(v / T)


def roll_corr(x, y, n):
    mx = x.rolling(n).mean(); my = y.rolling(n).mean()
    mxy = (x * y).rolling(n).mean()
    vx = (x * x).rolling(n).mean() - mx * mx
    vy = (y * y).rolling(n).mean() - my * my
    return (mxy - mx * my) / np.sqrt(vx.clip(lower=1e-18) * vy.clip(lower=1e-18))


def build_factors(px):
    close, open_, high, low, vol = px['close'], px['open'], px['high'], px['low'], px['volume']
    r = close / close.shift(1) - 1.0
    lv = np.log(vol.where(vol > 0))
    amt = close * vol
    mkt = r.mean(axis=1)
    mkt_cum = lambda n: (1 + mkt).rolling(n).apply(np.prod, raw=True) - 1
    mkt_cum3 = mkt_cum(3); mkt_cum12 = mkt_cum(12)
    F = {}

    def mdd(win):
        return close / close.rolling(win).max() - 1.0

    F['mom_1m'] = close / close.shift(1) - 1
    F['mom_3m'] = close / close.shift(3) - 1
    F['mom_6m'] = close / close.shift(6) - 1
    F['mom_12m'] = close / close.shift(12) - 1
    F['mom_24m'] = close / close.shift(24) - 1
    F['mom_12_1'] = close.shift(1) / close.shift(13) - 1
    F['mom_6_1'] = close.shift(1) / close.shift(7) - 1
    F['ret_accel'] = F['mom_3m'] - F['mom_6m']
    F['ma_dev_6'] = close / close.rolling(6).mean() - 1
    F['ma_dev_12'] = close / close.rolling(12).mean() - 1
    F['ma_dev_24'] = close / close.rolling(24).mean() - 1
    rng12 = high.rolling(12).max() - low.rolling(12).min()
    F['price_pos_12'] = (close - low.rolling(12).min()) / rng12.replace(0, np.nan)
    F['rev_1m'] = -F['mom_1m']
    F['rev_3m'] = -F['mom_3m']
    F['vol_3m'] = r.rolling(3).std()
    F['vol_6m'] = r.rolling(6).std()
    F['vol_12m'] = r.rolling(12).std()
    F['vol_24m'] = r.rolling(24).std()
    F['downside_vol_12'] = (r.clip(upper=0) ** 2).rolling(12).mean() ** 0.5
    F['skew_12'] = r.rolling(12).skew()
    F['kurt_12'] = r.rolling(12).kurt()
    F['max_ret_3m'] = r.rolling(3).max()
    F['max_ret_12m'] = r.rolling(12).max()
    F['min_ret_12m'] = r.rolling(12).min()
    F['vratio_1_12'] = vol / vol.rolling(12).mean()
    F['vratio_3_12'] = vol.rolling(3).mean() / vol.rolling(12).mean()
    F['logvol_std_12'] = lv.rolling(12).std()
    F['illiq_12'] = (r.abs() / amt.replace(0, np.nan)).rolling(12).mean()
    F['illiq_3'] = (r.abs() / amt.replace(0, np.nan)).rolling(3).mean()
    F['amt_chg_12'] = lv - lv.shift(12)
    F['amt_chg_1'] = lv - lv.shift(1)
    F['obv_12'] = (np.sign(r) * vol).rolling(12).sum() / vol.rolling(12).sum()
    F['upvol_6'] = vol.where(r > 0, 0).rolling(6).sum() / vol.rolling(6).sum()
    F['upvol_12'] = vol.where(r > 0, 0).rolling(12).sum() / vol.rolling(12).sum()
    F['vpc_12'] = roll_corr(r, lv, 12)
    F['vpc_6'] = roll_corr(r, lv, 6)
    F['amt_ratio_1_12'] = amt / amt.rolling(12).mean()
    F['logvol_cv_12'] = vol.rolling(12).std() / vol.rolling(12).mean()
    F['hl_range_1'] = (high - low) / close
    F['hl_range_12'] = ((high - low) / close).rolling(12).mean()
    F['gap_open_1'] = (open_ / close.shift(1) - 1).abs()
    F['upper_shadow_12'] = ((high - np.maximum(open_, close)) / close).rolling(12).mean()
    F['lower_shadow_12'] = ((np.minimum(open_, close) - low) / close).rolling(12).mean()
    cp = (close - low) / (high - low).replace(0, np.nan)
    F['close_pos_1'] = cp
    F['close_pos_12'] = cp.rolling(12).mean()
    F['mdd_12'] = mdd(12)
    F['mdd_6'] = mdd(6)
    cov12 = (r * mkt.values[:, None]).rolling(12).mean() - r.rolling(12).mean() * mkt.rolling(12).mean().values[:, None]
    var12 = mkt.rolling(12).var()
    F['beta_12'] = cov12.div(var12.values, axis=0)
    F['corr_mkt_12'] = roll_corr(r, pd.DataFrame(np.repeat(mkt.values[:, None], r.shape[1], axis=1),
                                                index=r.index, columns=r.columns), 12)
    F['idio_vol_12'] = F['vol_12m'] * np.sqrt((1 - F['corr_mkt_12'] ** 2).clip(lower=0))
    F['rel_str_12'] = F['mom_12m'] - pd.DataFrame(np.repeat(mkt_cum12.values[:, None], r.shape[1], axis=1),
                                                  index=r.index, columns=r.columns)
    F['rel_str_3'] = F['mom_3m'] - pd.DataFrame(np.repeat(mkt_cum3.values[:, None], r.shape[1], axis=1),
                                                index=r.index, columns=r.columns)
    F['ret_ac1_12'] = roll_corr(r, r.shift(1), 12)
    F['winrate_12'] = (r > 0).rolling(12).mean()
    F['winrate_6'] = (r > 0).rolling(6).mean()
    F['high_dist_12'] = close / high.rolling(12).max() - 1
    F['low_dist_12'] = close / low.rolling(12).min() - 1
    F['mom_12_voladj'] = F['mom_12m'] / F['vol_12m'].replace(0, np.nan)
    F['mom_6_voladj'] = F['mom_6m'] / F['vol_6m'].replace(0, np.nan)
    F['vol_ratio_6_24'] = F['vol_6m'] / F['vol_24m'].replace(0, np.nan)
    return F, r


FAMILY = {
    '动量趋势': ['mom_1m', 'mom_3m', 'mom_6m', 'mom_12m', 'mom_24m', 'mom_12_1', 'mom_6_1', 'ret_accel',
                 'ma_dev_6', 'ma_dev_12', 'ma_dev_24', 'price_pos_12'],
    '反转与风险': ['rev_1m', 'rev_3m', 'vol_3m', 'vol_6m', 'vol_12m', 'vol_24m', 'downside_vol_12', 'skew_12',
                   'kurt_12', 'max_ret_3m', 'max_ret_12m', 'min_ret_12m'],
    '流动性与量能': ['vratio_1_12', 'vratio_3_12', 'logvol_std_12', 'illiq_12', 'illiq_3', 'amt_chg_12', 'amt_chg_1',
                     'obv_12', 'upvol_6', 'upvol_12', 'vpc_12', 'vpc_6'],
    '振幅与形态': ['amt_ratio_1_12', 'logvol_cv_12', 'hl_range_1', 'hl_range_12', 'gap_open_1', 'upper_shadow_12',
                   'lower_shadow_12', 'close_pos_1', 'close_pos_12', 'mdd_12', 'mdd_6'],
    '市场关联': ['beta_12', 'corr_mkt_12', 'idio_vol_12', 'rel_str_12', 'rel_str_3', 'ret_ac1_12', 'winrate_12',
                 'winrate_6', 'high_dist_12', 'low_dist_12', 'mom_12_voladj', 'mom_6_voladj', 'vol_ratio_6_24'],
}


def main():
    raw = pd.read_csv(os.path.join(EMP, 'monthly_raw.csv.gz'), parse_dates=['date'])
    # drop symbols with non-positive price after 2007-12 (hfq edge cases)
    bad = raw[raw['date'] >= '2007-12-01'].groupby('symbol')['close'].apply(lambda s: (s <= 0).any())
    bad = set(bad[bad].index)
    raw = raw[~raw['symbol'].isin(bad)]
    # normalise to calendar month (take last observation inside each month)
    raw['ym'] = raw['date'].dt.to_period('M')
    raw = raw.sort_values(['symbol', 'date']).groupby(['symbol', 'ym'], as_index=False).last()
    px = {c: raw.pivot(index='ym', columns='symbol', values=c).sort_index()
          for c in ['open', 'close', 'high', 'low', 'volume']}
    px = {k: v[v.index >= pd.Period('2007-12', 'M')] for k, v in px.items()}
    F, r = build_factors(px)
    order = list(F.keys())
    assert len(order) == 60, len(order)

    # factor list table
    fl = []
    for fam, names in FAMILY.items():
        for n in names:
            fl.append((n, fam))
    assert set(n for n, _ in fl) == set(order)
    pd.DataFrame(fl, columns=['factor', 'family']).to_csv(os.path.join(EMP, 'factor_list.csv'), index=False, encoding='utf-8-sig')

    # IC: Spearman rank correlation between factor at t and return at t+1
    months = r.index[r.index >= pd.Period(START_IC, 'M')]
    fwd = r.shift(-1)
    fwd_rank = fwd.rank(axis=1, pct=True)
    ic_rows, summ = [], []
    for n in order:
        f = F[n].reindex(months)
        fr = f.rank(axis=1, pct=True)
        ic = fr.corrwith(fwd_rank.reindex(months), axis=1)
        nn = f.notna().mul(fwd.reindex(months).notna()).sum(axis=1)
        ic = ic.where(nn >= MIN_N)
        ic.index = ic.index.strftime('%Y-%m')
        for mth, v, c in zip(ic.index, ic.values, nn.values):
            ic_rows.append((n, mth, None if not np.isfinite(v) else round(float(v), 6), int(c)))
        v = ic.dropna().values
        cwc_full = float((v > 0).mean())
        p_full = float(st.binom.sf(int((v > 0).sum()) - 1, len(v), 0.5))
        ac1 = float(pd.Series(v).autocorr(1)) if len(v) > 3 else np.nan
        summ.append(dict(factor=n, family=dict(fl)[n], T=len(v), mean_ic=round(float(v.mean()), 4),
                         sd_ic=round(float(v.std(ddof=1)), 4), nw_t=round(nw_t(v), 2), ac1=round(ac1, 3),
                         cwc_full=round(cwc_full, 4), p_full='%.3g' % p_full))
    ic_df = pd.DataFrame(ic_rows, columns=['factor', 'month', 'ic', 'n'])
    ic_df.to_csv(os.path.join(EMP, 'factor_ic.csv'), index=False)
    sm = pd.DataFrame(summ).sort_values('nw_t', ascending=False)
    sm.to_csv(os.path.join(EMP, 'factor_summary.csv'), index=False, encoding='utf-8-sig')

    # 22-month non-overlapping blocks
    mlist = list(months)
    blocks = [mlist[i * BLOCK:(i + 1) * BLOCK] for i in range(N_BLOCKS)]
    blocks = [b for b in blocks if len(b) == BLOCK]
    rows = []
    rng_boot = np.random.default_rng(20261231)
    for n in order:
        s = ic_df[ic_df.factor == n].set_index('month')['ic']
        for bi, b in enumerate(blocks):
            x = s.reindex([str(m) for m in b]).values.astype(float)
            x = x[np.isfinite(x)]
            if len(x) < BLOCK: continue
            k = int((x > 0).sum())
            ka = max(k, BLOCK - k)
            cwb = ka / BLOCK
            p_binom = min(1.0, 2.0 * C.binom_tail(BLOCK, ka))
            p_weff = float(C.weff_p(x[None, :], np.array([cwb]), mode='abs')[0])
            p_blk = float(C.block_p(x[None, :], C.block_size_rule(BLOCK), rng_boot, B=BOOT_B, mode='abs')[0])
            t = x.mean() / (x.std(ddof=1) / math.sqrt(BLOCK))
            p_t = float(2.0 * st.t.sf(abs(t), df=BLOCK - 1))
            rows.append(dict(factor=n, block=bi + 1, start=str(b[0]), end=str(b[-1]),
                             mean_ic=round(float(x.mean()), 4), pos=k, cwc=round(cwb, 3),
                             p_binom='%.5g' % p_binom, p_weff='%.5g' % p_weff, p_block='%.5g' % p_blk,
                             t=round(float(t), 2), p_t='%.5g' % p_t))
    bk = pd.DataFrame(rows)
    bk.to_csv(os.path.join(EMP, 'factor_block22.csv'), index=False, encoding='utf-8-sig')

    # -------- aggregate statistics
    M = len(bk)
    p_bin = bk['p_binom'].astype(float).values
    p_we = bk['p_weff'].astype(float).values
    p_bl = bk['p_block'].astype(float).values
    p_t = bk['p_t'].astype(float).values
    cwc_vals = bk['cwc'].values
    pn = C.binom_tail(BLOCK, C.need_k(BLOCK, 0.80))
    out = dict(
        n_stocks=int(px['close'].shape[1]), n_months=int(len(months)),
        sample_start=str(months[0]), sample_end=str(months[-1]),
        n_factors=len(order), n_blocks=len(blocks), n_tests=int(M),
        noc_blocks=[str(blocks[0][0]), str(blocks[-1][-1])],
        zero_hold_pct=round(100 * float((bk.pos == 0).mean()), 1),
        cwc_mean=round(float(cwc_vals.mean()), 4), cwc_sd=round(float(cwc_vals.std(ddof=1)), 4),
        binom_mean=0.5, binom_sd=round(math.sqrt(0.25 / BLOCK), 4),
        share_cwc_ge_18=round(float((cwc_vals >= 18 / 22 - 1e-9).mean()), 5),
        share_cwc_ge_17=round(float((cwc_vals >= 17 / 22 - 1e-9).mean()), 5),
        n_cwc_ge_18=int((cwc_vals >= 18 / 22 - 1e-9).sum()),
        n_expected_ge_18=round(2 * pn * M, 2),
        n_pbinom_05=int((p_bin < 0.05).sum()), n_pweff_05=int((p_we < 0.05).sum()),
        n_pblock_05=int((p_bl < 0.05).sum()), n_pt_05=int((p_t < 0.05).sum()),
        n_pt_01=int((p_t < 0.01).sum()),
        n_bh_binom=int(C.bh_vec(p_bin[None, :], 0.10)[0].sum()),
        n_bh_weff=int(C.bh_vec(p_we[None, :], 0.10)[0].sum()),
        n_bh_block=int(C.bh_vec(p_bl[None, :], 0.10)[0].sum()),
        n_bh_t=int(C.bh_vec(p_t[None, :], 0.10)[0].sum()),
        n_bh_t05=int(C.bh_vec(p_t[None, :], 0.05)[0].sum()),
        cwc_abs_mean=round(float(bk['cwc'].mean()), 4), cwc_abs_sd=round(float(bk['cwc'].std(ddof=1)), 4),
        cwc_abs_median=round(float(bk['cwc'].median()), 4),
        cwc_abs_ge_17=int((bk['cwc'] >= 17 / 22 - 1e-9).sum()),
        cwc_abs_ge_16=int((bk['cwc'] >= 16 / 22 - 1e-9).sum()),
        p_le_01_binom=int((p_bin <= 0.01).sum()), p_le_01_weff=int((p_we <= 0.01).sum()),
        p_le_01_block=int((p_bl <= 0.01).sum()), p_le_01_t=int((p_t <= 0.01).sum()),
        min_p_t='%.3g' % float(p_t.min()), min_p_binom='%.3g' % float(p_bin.min()),
        n_block_pass80=int((bk['cwc'] >= 18 / 22 - 1e-9).sum()),
        pi0_binom=round(float((p_bin > 0.5).sum() / (M * 0.5)), 3),
        pi0_t=round(float((p_t > 0.5).sum() / (M * 0.5)), 3),
        ic_ac1_median=float(sm['ac1'].median()) if sm['ac1'].notna().any() else None,
        ic_ac1_share_pos=round(float((sm['ac1'] > 0).mean()), 3),
        n_factors_nwt_2=round(float((sm['nw_t'].abs() >= 2).mean()), 3),
        n_factors_nwt_3=int((sm['nw_t'].abs() >= 3).sum()),
        med_abs_mean_ic=round(float(sm['mean_ic'].abs().median()), 4),
        n_factors_mean_ic_pos=int((sm['mean_ic'] > 0).sum()),
        min_n_per_month=int(ic_df.n.min()), mean_n_per_month=round(float(ic_df.n.mean()), 1),
    )
    json.dump(out, open(os.path.join(EMP, 'empirical_summary.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
