# -*- coding: utf-8 -*-
"""
criteria.py — B1 判据与检验函数（模拟与实证共用）
    binom_tail(W,k)            : 精确单侧二项尾概率 P(Bin(W,0.5) >= k)
    cwc(theta, mode)           : 跨窗口一致率（'pos' 为预设正方向；'abs' 为方向未知）
    bh_vec(p, q)               : 向量化 Benjamini–Hochberg（p: reps x K）
    t_p(x)                     : 单侧池化 t 检验（精确 t 分布，scipy）
    weff_p(theta, c)           : AR(1) 有效窗口数修正后的二项 p（逐信号）
    block_p(theta, b, rng, B)  : 循环块自助（去均值序列）的 p 值（逐信号）
"""
import math
import numpy as np
from scipy import stats as st


def binom_tail(W, k):
    """P(Bin(W, 0.5) >= k)，精确单侧。"""
    W = int(W); k = int(k)
    if k <= 0: return 1.0
    if k > W: return 0.0
    return sum(math.comb(W, i) for i in range(k, W + 1)) / float(2 ** W)


def need_k(W, c):
    """使 k/W >= c 的最小整数 k。"""
    return int(math.ceil(c * W - 1e-12))


def cwc(theta, mode='pos'):
    """theta: (..., W).  'pos': #{theta>0}/W ；'abs': max(pos, 1-pos)。"""
    pos = (theta > 0).mean(axis=-1)
    return pos if mode == 'pos' else np.maximum(pos, 1.0 - pos)


def bh_vec(p, q):
    """向量化 BH。p: (reps, K) -> bool (reps, K)."""
    p = np.asarray(p, float)
    m = p.shape[1]
    order = np.argsort(p, axis=1)
    ps = np.take_along_axis(p, order, axis=1)
    thr = q * np.arange(1, m + 1) / m
    ok = ps <= thr
    kmax = np.where(ok.any(axis=1), m - np.argmax(ok[:, ::-1], axis=1), 0)
    rank = np.empty_like(order)
    np.put_along_axis(rank, order, np.arange(1, m + 1)[None, :].repeat(p.shape[0], 0), axis=1)
    return rank <= kmax[:, None]


def t_p(x):
    """单侧（均值>0）池化 t 检验 p 值。x: (..., W)。"""
    x = np.asarray(x, float)
    W = x.shape[-1]
    m = x.mean(axis=-1); s = x.std(axis=-1, ddof=1)
    t = m / (s / math.sqrt(W) + 1e-12)
    return st.t.sf(t, df=W - 1)


def rho_lag1(theta, demean=True):
    """窗口统计量一阶自相关（逐信号，最后两维 W）。"""
    x = theta - theta.mean(axis=-1, keepdims=True) if demean else theta
    num = (x[..., 1:] * x[..., :-1]).sum(axis=-1)
    den = (x * x).sum(axis=-1) + 1e-12
    return num / den


def _table(Wmax=64):
    """尾概率表 T[w, k] = P(Bin(w, 1/2) >= k)；多留一列使 T[w, w+1] = 0，供随机化 p 使用。"""
    T = np.zeros((Wmax + 1, Wmax + 2))
    for w in range(1, Wmax + 1):
        for k in range(w + 1):
            T[w, k] = binom_tail(w, k)
    T[:, 0] = 1.0
    return T

_TBL = None

def _weff_k(theta, c=None, mode='pos'):
    """返回 (we, k)：有效窗口数及其所需同向窗口数。"""
    global _TBL
    if _TBL is None:
        _TBL = _table(64)
    theta = np.asarray(theta, float)
    W = theta.shape[-1]
    if c is None:
        c = cwc(theta, mode)
    rho = rho_lag1(theta)
    rho_c = np.clip(rho + (1 + 3 * rho) / W, 0.0, 0.95)
    weff = np.maximum(1.0, W * (1 - rho_c) / (1 + rho_c))
    we = np.maximum(1, np.rint(weff).astype(int))
    k = np.clip(np.ceil(c * we - 1e-9).astype(int), 0, 64)
    return we, k


def weff_p(theta, c=None, mode='pos'):
    """AR(1) 有效窗口数修正的二项 p（向量化，任意前置维度）。theta: (..., W)。"""
    we, k = _weff_k(theta, c, mode)
    p = _TBL[we, k]
    if mode == 'abs':
        p = np.minimum(1.0, 2.0 * p)
    return p


def weff_rand_p(theta, rng, c=None, mode='pos'):
    """随机化（连续化）的 W_eff p：p* = P(Bin(we,.5) > k) + U * P(Bin(we,.5) = k)。
    用于破除离散 p 值在 BH 中的并列（ties）；rng 只用于 U，独立于其它随机流。"""
    we, k = _weff_k(theta, c, mode)
    p_ge = _TBL[we, k]
    p_gt = _TBL[we, np.minimum(k + 1, 65)]
    U = rng.random(p_ge.shape)
    p = p_gt + U * (p_ge - p_gt)
    if mode == 'abs':
        p = np.minimum(1.0, 2.0 * p)
    return p


def ar1_boot_p(theta, rng, B=199, mode='pos', mid=False):
    """参数自助：以偏差校正后的 AR(1) 系数为依赖结构，模拟零均值高斯序列并计算 CWC*。
    theta: (K, W) -> p: (K,)。mid=True 时用 mid-p：(#{CWC*>obs} + 0.5#{CWC*=obs}) / B。"""
    theta = np.asarray(theta, float)
    K, W = theta.shape
    x = theta - theta.mean(axis=1, keepdims=True)
    r1 = (x[:, 1:] * x[:, :-1]).sum(axis=1) / ((x * x).sum(axis=1) + 1e-12)
    rho = np.clip(r1 + (1 + 3 * r1) / W, 0.0, 0.95)
    s = np.sqrt(1 - rho ** 2)[:, None]
    z = rng.standard_normal((K, B, W))
    X = np.empty((K, B, W))
    X[:, :, 0] = rng.standard_normal((K, B)) / np.sqrt(1 - rho ** 2)[:, None]
    for t in range(1, W):
        X[:, :, t] = rho[:, None] * X[:, :, t - 1] + s * z[:, :, t]
    cstar = (X > 0).mean(axis=2)
    if mode == 'abs':
        cstar = np.maximum(cstar, 1 - cstar)
    obs = cwc(theta, mode)[:, None]
    if mid:
        gt = (cstar > obs + 1e-12).sum(axis=1)
        eq = (np.abs(cstar - obs) <= 1e-12).sum(axis=1)
        return (gt + 0.5 * eq) / float(B)
    return (1.0 + (cstar >= obs - 1e-12).sum(axis=1)) / (B + 1.0)


def block_p(theta, b, rng, B=199, mode='pos', mid=False):
    """循环块自助（对去均值序列重抽，块长 b）的单侧 p 值。
    H0 的零分布：把 theta 去均值后按块重抽，统计 CWC* >= CWC_obs 的比例。
    theta: (K, W) -> p: (K,)
    """
    theta = np.asarray(theta, float)
    K, W = theta.shape
    y = theta - theta.mean(axis=1, keepdims=True)
    m = int(math.ceil(W / b))
    starts = rng.integers(0, W, size=(K, B, m))
    offs = np.arange(b)
    idx = (starts[:, :, :, None] + offs[None, None, None, :]) % W   # (K,B,m,b)
    idx = idx.reshape(K, B, m * b)[:, :, :W]
    vals = np.take_along_axis(y[:, None, :].repeat(B, axis=1), idx, axis=2)  # (K,B,W)
    cstar = (vals > 0).mean(axis=2) if mode == 'pos' else np.maximum((vals > 0).mean(axis=2), 1 - (vals > 0).mean(axis=2))
    obs = cwc(theta, mode)[:, None]
    if mid:
        gt = (cstar > obs + 1e-12).sum(axis=1)
        eq = (np.abs(cstar - obs) <= 1e-12).sum(axis=1)
        return (gt + 0.5 * eq) / float(B)
    return (1.0 + (cstar >= obs - 1e-12).sum(axis=1)) / (B + 1.0)


def ar1_boot_rand_p(theta, rng, B=199, mode='pos'):
    """随机化版本 AR(1) 参数自助 p：p* = (G + U*(E+1))/(B+1)，
    G = #{CWC* > obs}，E = #{CWC* = obs}，U ~ Unif(0,1)。rng 需与保守版分开传入。"""
    theta = np.asarray(theta, float)
    K, W = theta.shape
    x = theta - theta.mean(axis=1, keepdims=True)
    r1 = (x[:, 1:] * x[:, :-1]).sum(axis=1) / ((x * x).sum(axis=1) + 1e-12)
    rho = np.clip(r1 + (1 + 3 * r1) / W, 0.0, 0.95)
    s = np.sqrt(1 - rho ** 2)[:, None]
    z = rng.standard_normal((K, B, W))
    X = np.empty((K, B, W))
    X[:, :, 0] = rng.standard_normal((K, B)) / np.sqrt(1 - rho ** 2)[:, None]
    for t in range(1, W):
        X[:, :, t] = rho[:, None] * X[:, :, t - 1] + s * z[:, :, t]
    cstar = (X > 0).mean(axis=2)
    if mode == 'abs':
        cstar = np.maximum(cstar, 1 - cstar)
    obs = cwc(theta, mode)[:, None]
    gt = (cstar > obs + 1e-12).sum(axis=1)
    eq = (np.abs(cstar - obs) <= 1e-12).sum(axis=1)
    U = rng.random(K)
    return (gt + U * (eq + 1.0)) / (B + 1.0)


def block_size_rule(W):
    """默认块长：ceil(W^(1/3))，下限 2。"""
    return max(2, int(math.ceil(W ** (1.0 / 3.0))))


def by_vec(p, q):
    """Benjamini-Yekutieli：BH 阈值乘 1/c(m)，c(m)=sum_{i=1}^m 1/i；任意依赖下控制 FDR。
    p: (reps, K) -> bool (reps, K)。确定性，无 RNG。"""
    p = np.asarray(p, float)
    m = p.shape[1]
    c = float(np.sum(1.0 / np.arange(1, m + 1)))
    order = np.argsort(p, axis=1)
    ps = np.take_along_axis(p, order, axis=1)
    thr = q * np.arange(1, m + 1) / (m * c)
    ok = ps <= thr
    kmax = np.where(ok.any(axis=1), m - np.argmax(ok[:, ::-1], axis=1), 0)
    rank = np.empty_like(order)
    np.put_along_axis(rank, order, np.arange(1, m + 1)[None, :].repeat(p.shape[0], 0), axis=1)
    return rank <= kmax[:, None]
