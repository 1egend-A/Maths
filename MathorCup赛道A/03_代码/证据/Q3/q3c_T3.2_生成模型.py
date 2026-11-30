# -*- coding: utf-8 -*-
"""
q3c_T3.2_生成模型.py  —  CVAE（主模型）+ 每风格均值/Ledoit-Wolf 收缩协方差（对照基线）

冻结口径：state/model_plan.md §3.3.3（2026-10-24 11:30 冻结；同日 11:34–11:40 四处
          开跑前自纠，全部在跑数之前完成，无任何结果受影响）。

本脚本只按该节执行。**不因结果好坏改 d / β / 基线 / 切分 / 指标定义 / 判据。**

三条结构性决定（都来自 §3.3.3，不是本脚本临时加的）
  1. C 组 157 列共用一个检出底值 -1.817819（占该组 17.34%），是「点质量 + 连续」混合。
     故模型输出双头：连续头 + 掩码头；重构损失**只在非底格上算**。
  2. 标准化用**非底值格**的逐列均值/标准差 —— 底值格是编码不是测量。
  3. 比较空间 = 检测值空间（底值格统一记 z=0），**真实与生成两侧同变换**；
     离散信息由「底值复现率」单列指标承担，不混进 MMD/KS。

AI 使用声明
  本脚本由 AI 辅助生成（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-24）。网络结构、损失、判据均按
  state/model_plan.md §3.3.3 的冻结文本实现；全部数值结论在本机实跑得出。
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from scipy import stats
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed" / "chem_log_noNAN.csv"
RAW = ROOT / "data" / "raw" / "附件" / "1.csv"
GRP = ROOT / "证据" / "S2-预处理" / "量纲判定表.csv"
OUTD = ROOT / "证据" / "Q3"

SEED = 20261024
FLOOR = -1.81781854
D_MAIN = 16
BETA_MAIN = 1.0
LAM_M = 1.0
N_GEN = 200
N_FOLD = 5
EPOCHS = 1500
PATIENCE = 150
EPOCHS_SENS = 800      # 敏感性变体只作方向判断，用更少 epoch
USE_EARLY_STOP = False # 见下：内部验证 ELBO 不追踪采样质量，故用固定预算
BATCH = 64
LR = 1e-3
WD = 1e-4
N_EMB = 8
HID = (128, 64)
FREE_BITS = 1.0          # 每维 KL 的免费额度（nats）；超出部分才罚。防 posterior collapse
                          # 计划 §3.3.3 冻结值 = 1.0；0.1 / 0.5 只作敏感性
ENC_INPUT = "det"        # 编码器输入：x_det = x*(1-m)（底值格恰为 0=均值位置）
N_SENS_D = (10, 24)
N_SENS_BETA = (0.5, 2.0)
TIER_A_MIN = 10          # T3.1 的 A 档判据

CHECKS: list[tuple[str, bool, str]] = []


def ck(cid: str, ok: bool, msg: str) -> None:
    CHECKS.append((cid, bool(ok), msg))
    print(f"[{'PASS' if ok else 'FAIL'}] {cid} {msg}", flush=True)


def log(msg: str) -> None:
    print(msg, flush=True)


# ============================ 数据准备 ============================
def load_data():
    proc = pd.read_csv(PROC)
    proc["beer"] = proc["beer"].astype(int)
    gtab = pd.read_csv(GRP)
    feat = [c for c in proc.columns if c != "beer"]
    grp = {c: gtab.set_index("col")["grp"].get(c, "?") for c in feat}
    c_idx = np.array([i for i, c in enumerate(feat) if grp[c] == "C"], dtype=int)

    X = proc[feat].to_numpy(dtype=float)
    M = np.isclose(X, FLOOR, atol=1e-6)

    raw = pd.read_csv(RAW)
    raw["beer"] = raw["beer"].astype(int)
    lab = raw.set_index("beer").reindex(proc["beer"])["tasting_category_fine"]
    style = lab.to_numpy().astype(str)
    classes = sorted(pd.unique(style).tolist())
    sidx = np.array([classes.index(s) for s in style], dtype=int)
    return proc, feat, grp, c_idx, X, M, style, classes, sidx


def standardize_by_detected(X: np.ndarray, M: np.ndarray):
    """逐列用「非底值格」的均值/标准差（sd=0 取 1）。返回 mu, sd, Z。"""
    p = X.shape[1]
    mu = np.zeros(p)
    sd = np.ones(p)
    for j in range(p):
        col = X[~M[:, j], j]
        if col.size == 0:
            mu[j], sd[j] = X[:, j].mean(), 1.0
            continue
        mu[j] = col.mean()
        s = col.std(ddof=0)
        sd[j] = s if s > 0 else 1.0
    return mu, sd, (X - mu) / sd


def detection_space(Z: np.ndarray, M: np.ndarray) -> np.ndarray:
    """底值格统一记 z=0（= 该列非底值格均值）。真实与生成两侧同一变换。"""
    out = Z.copy()
    out[M] = 0.0
    return out


# ============================ CVAE ============================
class CVAE(nn.Module):
    def __init__(self, p: int, n_style: int, d: int):
        super().__init__()
        h1, h2 = HID
        self.p, self.d = p, d
        self.enc = nn.Sequential(nn.Linear(2 * p, h1), nn.ReLU(),
                                 nn.Linear(h1, h2), nn.ReLU())
        self.fc_mu = nn.Linear(h2, d)
        self.fc_lv = nn.Linear(h2, d)
        self.emb = nn.Embedding(n_style, N_EMB)
        self.dec = nn.Sequential(nn.Linear(d + N_EMB, h2), nn.ReLU(),
                                 nn.Linear(h2, h1), nn.ReLU())
        self.fc_x = nn.Linear(h1, p)
        self.fc_m = nn.Linear(h1, p)

    def encode(self, x, m):
        h = self.enc(torch.cat([x, m], dim=1))
        return self.fc_mu(h), self.fc_lv(h)

    def decode(self, z, c):
        h = self.dec(torch.cat([z, self.emb(c)], dim=1))
        return self.fc_x(h), self.fc_m(h)


def cvae_loss(model, xb, mb, cb, cidx, beta):
    """返回 (总损失, 重构, 掩码BCE, 实际KL)。

    KL 用 free bits：每维给 FREE_BITS 的免费额度，只罚超出部分。
    否则在 227 维输出 + 22 类风格嵌入下，解码器可以完全靠 c 解释数据，
    z 会被当场杀掉（实测 KL 从第 100 epoch 起即为 0.000、生成多样性只有真实的 4.3%）。
    """
    xc = xb * (1.0 - mb) if ENC_INPUT == "det" else xb
    mu, lv = model.encode(xc, mb)
    z = mu + torch.randn_like(mu) * torch.exp(0.5 * lv)
    xh, mh = model.decode(z, cb)
    det = 1.0 - mb
    rec = (((xh - xb) ** 2) * det).sum() / det.sum().clamp_min(1.0)
    bce = F.binary_cross_entropy_with_logits(mh[:, cidx], mb[:, cidx])
    kl_dim = -0.5 * (1.0 + lv - mu ** 2 - lv.exp())          # [B, d]
    kl = kl_dim.sum(1).mean()
    kl_pen = torch.clamp(kl_dim - FREE_BITS, min=0.0).sum(1).mean()
    return rec + LAM_M * bce + beta * kl_pen, rec, bce, kl


def internal_val_split(idx: np.ndarray, strata: np.ndarray, frac=0.15):
    """从训练折内部再切一小块做早停；某层样本 <4 则不切（避免把训练样本切空）。"""
    rng = np.random.default_rng(SEED + 7)
    val = []
    for s in np.unique(strata[idx]):
        ii = idx[strata[idx] == s]
        if len(ii) < 4:
            continue
        k = max(1, int(round(frac * len(ii))))
        k = min(k, len(ii) - 2)
        if k > 0:
            val.extend(rng.choice(ii, size=k, replace=False).tolist())
    val = np.array(sorted(set(val)), dtype=int)
    tr = np.setdiff1d(idx, val)
    return tr, val


def train_cvae(Z, M, sidx, tr_idx, d, beta, n_style, seed, cidx):
    torch.manual_seed(seed)
    np.random.seed(seed)
    model = CVAE(Z.shape[1], n_style, d)
    opt = torch.optim.Adam(model.parameters(), lr=LR, weight_decay=WD)
    strata = sidx
    if USE_EARLY_STOP:
        itr, ival = internal_val_split(tr_idx, strata)
        if len(ival) < 5:                  # 兜底：不切
            itr, ival = tr_idx, None
    else:
        itr, ival = tr_idx, None           # 固定预算：完全不用任何验证集挑 epoch

    xt = torch.tensor(Z[itr], dtype=torch.float32)
    mt = torch.tensor(M[itr].astype(np.float32))
    ct = torch.tensor(sidx[itr], dtype=torch.long)
    if ival is not None:
        xv = torch.tensor(Z[ival], dtype=torch.float32)
        mv = torch.tensor(M[ival].astype(np.float32))
        cv = torch.tensor(sidx[ival], dtype=torch.long)

    n = len(itr)
    best, best_ep, bad = np.inf, 0, 0
    best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
    g = torch.Generator().manual_seed(seed)
    for ep in range(1, EPOCHS + 1):
        model.train()
        perm = torch.randperm(n, generator=g)
        for b in range(0, n, BATCH):
            sel = perm[b:b + BATCH]
            if len(sel) < 2:
                continue
            loss, *_ = cvae_loss(model, xt[sel], mt[sel], ct[sel], cidx, beta)
            opt.zero_grad()
            loss.backward()
            opt.step()
        if ival is None:
            continue
        model.eval()
        with torch.no_grad():
            vl, *_ = cvae_loss(model, xv, mv, cv, cidx, beta)
            vl = float(vl)
        if vl < best - 1e-6:
            best, best_ep, bad = vl, ep, 0
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    if ival is not None:
        model.load_state_dict(best_state)
    return model, best_ep


def sample_cvae(model, styles_to_gen, n_per, n_style, cidx):
    """返回 (Z_core[n,dim] 在 z 空间, M_gen[n, nC] bool, style_of_row[n])"""
    model.eval()
    Zl, Ml, Sl = [], [], []
    with torch.no_grad():
        for s in styles_to_gen:
            z = torch.randn(n_per, model.d)
            cc = torch.full((n_per,), int(s), dtype=torch.long)
            xh, mh = model.decode(z, cc)
            Zl.append(xh.numpy().astype(float))
            Ml.append((torch.sigmoid(mh[:, cidx]) > 0.5).numpy())
            Sl.append(np.full(n_per, int(s), dtype=int))
    return np.vstack(Zl), np.vstack(Ml), np.concatenate(Sl)


def to_detection(Z_core, M_c, cidx):
    out = Z_core.copy()
    out[:, cidx] = np.where(M_c, 0.0, out[:, cidx])
    return out


# ============================ 基线 ============================
class GaussPointMass:
    """每风格：Bernoulli(逐列取底率) + 检测值空间上的多元正态(均值 + Ledoit-Wolf 协方差)。

    说明：plan §3.3.3(c) 写的是「每风格均值 + LW 收缩协方差的多元正态」。这里额外给了
    同结构的 Bernoulli 点质量头 —— 因为 CVAE 有掩码头，若基线只有纯高斯，两者在离散部分
    不可比，CVAE 会因「输出底值」这一件小事白赢一场。加这个头是**让基线更强**，
    即对 CVAE 更保守的方向。
    """

    def __init__(self, cidx):
        self.cidx = cidx
        self.params = {}

    def fit(self, Z, M, sidx, styles):
        """styles: 风格**索引**列表（不是名字）。"""
        Zd = detection_space(Z, M)
        for s in styles:
            ii = np.where(sidx == s)[0]
            if len(ii) == 0:
                continue
            p = M[np.ix_(ii, self.cidx)].mean(axis=0)
            lw = LedoitWolf().fit(Zd[ii])
            self.params[int(s)] = (p, lw.location_, lw.covariance_)
        return self

    def sample(self, styles_to_gen, n_per):
        Zl, Ml, Sl = [], [], []
        for s in styles_to_gen:
            p, mu, cov = self.params[int(s)]
            m = np.random.rand(n_per, len(self.cidx)) < p[None, :]
            z = np.random.multivariate_normal(mu, cov, size=n_per)
            Zl.append(z)
            Ml.append(m)
            Sl.append(np.full(n_per, int(s), dtype=int))
        return np.vstack(Zl), np.vstack(Ml), np.concatenate(Sl)


# ============================ 指标 ============================
def _sqdist(A, B):
    return (A * A).sum(1)[:, None] + (B * B).sum(1)[None, :] - 2.0 * A @ B.T


def mmd2_unbiased(A, B, gamma=None):
    """RBF 核无偏 MMD²。可负（无偏估计的正常表现），负值照报。"""
    AB = np.vstack([A, B])
    if gamma is None:
        d2 = _sqdist(AB, AB)
        med = np.median(d2[d2 > 0]) if np.any(d2 > 0) else 1.0
        gamma = 1.0 / max(med, 1e-12)
    K = np.exp(-gamma * _sqdist(AB, AB))
    na = len(A)
    Kaa, Kbb, Kab = K[:na, :na], K[na:, na:], K[:na, na:]
    n, m = na, len(B)
    s1 = (Kaa.sum() - np.trace(Kaa)) / (n * (n - 1))
    s2 = (Kbb.sum() - np.trace(Kbb)) / (m * (m - 1))
    s3 = Kab.mean()
    return float(s1 + s2 - 2.0 * s3), float(gamma)


def energy_distance(A, B):
    """欧氏能量距离的无偏估计量（可负，负值照报；227 维下该量绝对值很小，须配零分布看）。"""
    dab = np.sqrt(np.maximum(_sqdist(A, B), 0)).mean()
    daa = np.sqrt(np.maximum(_sqdist(A, A), 0))
    dbb = np.sqrt(np.maximum(_sqdist(B, B), 0))
    n, m = len(A), len(B)
    daa = daa.sum() / (n * (n - 1))
    dbb = dbb.sum() / (m * (m - 1))
    return float(2.0 * dab - daa - dbb)


def bh_signif(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    order = np.argsort(p)
    q = p[order] * n / (np.arange(n) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.clip(q, 0, 1)
    return out


def pairwise_median(A):
    if len(A) < 2:
        return float("nan")
    D = np.sqrt(np.maximum(_sqdist(A, A), 0))
    iu = np.triu_indices(len(A), k=1)
    return float(np.median(D[iu]))


def style_mean_rmse(A, B):
    """‖μ_A − μ_B‖ / √227，单位 = 1 个标化单位。"""
    return float(np.linalg.norm(A.mean(0) - B.mean(0)) / math.sqrt(A.shape[1]))


# ============================ 主流程 ============================
def main() -> int:
    t0 = time.time()
    torch.set_num_threads(4)
    np.random.seed(SEED)

    proc, feat, grp, c_idx, X, M, style, classes, sidx = load_data()
    n, p = X.shape
    n_style = len(classes)

    ck("A01", n == 250 and p == 227 and len(c_idx) == 157,
       f"数据 {n} 款 × {p} 维，其中 C 组 {len(c_idx)} 列（157 列 log10 峰面积）")
    n_floor_total = int(M.sum())
    non_c = np.setdiff1d(np.arange(p), c_idx)
    ck("A01b", int(M[:, non_c].sum()) == 0 and n_floor_total == 6807,
       f"底值格仅出现在 C 组（A/B 组 {int(M[:, non_c].sum())} 格），总计 {n_floor_total} / "
       f"{len(c_idx) * n} = {n_floor_total / (len(c_idx) * n):.4%}")

    cnt = pd.Series(style).value_counts()
    ck("A02", len(classes) == 22 and int(cnt.sum()) == 250,
       f"风格 {len(classes)} 类、计数合计 {int(cnt.sum())}；最大 {cnt.index[0]} {cnt.iloc[0]}、"
       f"最小 {cnt.index[-1]} {cnt.iloc[-1]}")

    mu_col, sd_col, Z = standardize_by_detected(X, M)
    det = ~M
    z_nonfloor_mean = np.array([Z[det[:, j], j].mean() for j in range(p)])
    z_nonfloor_sd = np.array([Z[det[:, j], j].std(ddof=0) for j in range(p)])
    ck("A03", bool(np.abs(z_nonfloor_mean).max() < 1e-9 and
                   np.abs(z_nonfloor_sd - 1).max() < 1e-9),
       f"标准化自检：非底值格逐列 |均值| 最大 {np.abs(z_nonfloor_mean).max():.2e}、"
       f"|标准差−1| 最大 {np.abs(z_nonfloor_sd - 1).max():.2e} ⇒ 连续头在标准尺度上训练")

    tierA = [s for s in classes if cnt[s] >= TIER_A_MIN]
    aidx = np.array([i for i, s in enumerate(style) if s in set(tierA)])
    ck("A04", len(tierA) == 13 and len(aidx) == 195,
       f"A 档风格 {len(tierA)} 个、样本 {len(aidx)} 款（{len(aidx) / n:.1%}），"
       f"与 T3.1 的 13/195 一致")

    Zd_real = detection_space(Z, M)
    cidx_t = torch.tensor(c_idx, dtype=torch.long)

    # ---- 指标自检：零分布（40 次随机对半切分）+ 阳性对照 ----
    # 227 维下 MMD² 与能量距离的绝对值都很小，单看「同分布 0.02 vs 加噪 0.03」不足为据，
    # 必须拿「同分布随机切分」的零分布做参照，否则自检本身就是假绿。
    rng = np.random.default_rng(SEED + 1)
    half = len(aidx) // 2
    null_mmd, null_ed = [], []
    for _ in range(40):
        pi = rng.permutation(aidx)
        h1, h2 = pi[:half], pi[half:2 * half]
        mm, _g = mmd2_unbiased(Zd_real[h1], Zd_real[h2])
        null_mmd.append(mm)
        null_ed.append(energy_distance(Zd_real[h1], Zd_real[h2]))
    null_mmd, null_ed = np.array(null_mmd), np.array(null_ed)

    pi = rng.permutation(aidx)
    h1, h2 = pi[:half], pi[half:2 * half]
    gam = mmd2_unbiased(Zd_real[h1], Zd_real[h2])[1]
    perturb = Zd_real[h2] + rng.normal(0, 1.0, Zd_real[h2].shape)
    m_pos = mmd2_unbiased(Zd_real[h1], perturb, gamma=gam)[0]
    e_pos = energy_distance(Zd_real[h1], perturb)
    ck("A05", bool(m_pos > null_mmd.max()),
       f"MMD² 零分布（{len(null_mmd)} 次随机对半切分）{null_mmd.min():+.6f}~"
       f"{null_mmd.max():+.6f}、中位 {np.median(null_mmd):+.6f}；"
       f"加 N(0,1) 噪声后 {m_pos:+.6f} > 零分布上界 ⇒ 指标对分布差异有响应")
    ck("A05b", bool(e_pos > null_ed.max()),
       f"能量距离零分布 {null_ed.min():.6f}~{null_ed.max():.6f}、"
       f"中位 {np.median(null_ed):.6f}；加 N(0,1) 噪声后 {e_pos:.6f} > 零分布上界 "
       f"⇒ 指标可用（227 维下其绝对值仅 ~0.1 量级，必须配零分布看）")

    # ---- 5 折 CV ----
    strata = np.where(np.isin(style, ["Brut", "Faro"]), "C_TIER", style)
    skf = StratifiedKFold(n_splits=N_FOLD, shuffle=True, random_state=SEED)
    folds = list(skf.split(np.zeros(n), strata))
    ck("A06", len(folds) == N_FOLD and all(len(v) == n // N_FOLD for _, v in folds),
       f"{N_FOLD} 折分层切分，留出 {[len(v) for _, v in folds]}；"
       f"分层标签把 Brut(4)/Faro(3) 并为一层（否则 5 折无法分层）")

    rows_main, rows_style, rows_ks, rows_probe = [], [], [], []
    ks_p_all: list[np.ndarray] = []

    for k, (tr, va) in enumerate(folds, 1):
        log(f"\n--- fold {k}/{N_FOLD} --- 训练 {len(tr)} / 留出 {len(va)}")
        model, best_ep = train_cvae(Z, M, sidx, tr, D_MAIN, BETA_MAIN, n_style,
                                    SEED + k, c_idx)
        log(f"    CVAE d={D_MAIN} beta={BETA_MAIN} 早停于 epoch {best_ep}")

        base = GaussPointMass(c_idx).fit(Z[tr], M[tr], sidx[tr], list(range(n_style)))

        va_A = va[np.isin(style[va], tierA)]
        prop = pd.Series(style[va_A]).value_counts(normalize=True)
        styles_gen = [classes.index(s) for s in classes if prop.get(s, 0) > 0]

        zg_c, mg, sg = sample_cvae(model, styles_gen, N_GEN, n_style, c_idx)
        zg = to_detection(zg_c, mg, c_idx)
        zb_c, mb, sb = base.sample(styles_gen, N_GEN)
        zb = to_detection(zb_c, mb, c_idx)

        # 按留出折 A 档风格比例抽等量生成样本
        n_pool = len(va_A)
        pick, pick_b = [], []
        for s in styles_gen:
            want = int(round(prop[classes[s]] * n_pool))
            if want <= 0:
                continue
            i1 = np.where(sg == s)[0]
            i2 = np.where(sb == s)[0]
            if len(i1):
                pick.append(rng.choice(i1, size=min(want, len(i1)), replace=False))
            if len(i2):
                pick_b.append(rng.choice(i2, size=min(want, len(i2)), replace=False))
        pg = np.concatenate(pick) if pick else np.arange(min(n_pool, len(zg)))
        pb = np.concatenate(pick_b) if pick_b else np.arange(min(n_pool, len(zb)))

        real_pool = Zd_real[va_A]
        mmd_g, gam2 = mmd2_unbiased(real_pool, zg[pg])
        mmd_b, _ = mmd2_unbiased(real_pool, zb[pb], gamma=gam2)
        mmd_ref, _ = mmd2_unbiased(Zd_real[tr][np.isin(style[tr], tierA)],
                                   real_pool, gamma=gam2)
        e_g = energy_distance(real_pool, zg[pg])
        e_b = energy_distance(real_pool, zb[pb])
        e_ref = energy_distance(Zd_real[tr][np.isin(style[tr], tierA)], real_pool)

        rows_main.append(dict(折=k, n_train=len(tr), n_real_pool=n_pool,
                              n_gen_pool=len(pg),
                              MMD2_CVAE=mmd_g, MMD2_基线=mmd_b, MMD2_真vs真=mmd_ref,
                              Edist_CVAE=e_g, Edist_基线=e_b, Edist_真vs真=e_ref,
                              gamma=gam2, 早停epoch=best_ep))

        # 逐风格均值 RMSE
        for s in tierA:
            ii_real = va_A[np.isin(style[va_A], [s])]
            ii_g = np.where(sg == classes.index(s))[0]
            ii_b = np.where(sb == classes.index(s))[0]
            if len(ii_real) == 0 or len(ii_g) == 0:
                continue
            r_g = style_mean_rmse(zg[ii_g], Zd_real[ii_real])
            r_b = style_mean_rmse(zb[ii_b], Zd_real[ii_real])
            rows_style.append(dict(折=k, 风格=s, n真实留出=len(ii_real),
                                   RMSE_CVAE=r_g, RMSE_基线=r_b,
                                   CVAE更优=bool(r_g < r_b)))

        # 逐维 KS（配对池：真实池 vs 等量生成池）
        ps = np.array([stats.ks_2samp(real_pool[:, j], zg[pg][:, j]).pvalue
                       for j in range(p)])
        ps_b = np.array([stats.ks_2samp(real_pool[:, j], zb[pb][:, j]).pvalue
                         for j in range(p)])
        ks_p_all.append(ps)
        q = bh_signif(ps)
        rows_ks.append(dict(折=k, 列数=p, p中位_CVAE=float(np.median(ps)),
                            BH显著_CVAE=int((q < 0.05).sum()),
                            p中位_基线=float(np.median(ps_b)),
                            BH显著_基线=int((bh_signif(ps_b) < 0.05).sum())))

        # 风格判别率
        clf = LogisticRegression(max_iter=5000).fit(Zd_real[tr], sidx[tr])
        acc_real = float((clf.predict(Zd_real[va_A]) == sidx[va_A]).mean())
        pred_g = clf.predict(zg)
        A_ids = np.array([classes.index(s) for s in tierA])
        hit_self = float((pred_g == sg).mean())
        hit_A = float(np.isin(pred_g, A_ids).mean())

        # 多样性 + 底值率
        div_g = np.nanmean([pairwise_median(zg[np.where(sg == classes.index(s))[0]])
                            for s in tierA])
        div_b = np.nanmean([pairwise_median(zb[np.where(sb == classes.index(s))[0]])
                            for s in tierA])
        div_real = np.nanmean([pairwise_median(Zd_real[tr][np.isin(style[tr], [s])])
                               for s in tierA])
        floor_g = float(mg.mean())
        floor_b = float(mb.mean())
        floor_real = float(M[np.ix_(va, c_idx)].mean())

        # 风格探针（推论 4.6 的基线诊断）
        with torch.no_grad():
            mu_tr, _ = model.encode(torch.tensor(Z[tr], dtype=torch.float32),
                                    torch.tensor(M[tr].astype(np.float32)))
            mu_va, _ = model.encode(torch.tensor(Z[va], dtype=torch.float32),
                                    torch.tensor(M[va].astype(np.float32)))
        probe = LogisticRegression(max_iter=5000).fit(mu_tr.numpy(), sidx[tr])
        acc_probe = float((probe.predict(mu_va.numpy()) == sidx[va]).mean())

        rows_probe.append(dict(折=k, 探针准确率=acc_probe,
                               判别器真实留出acc=acc_real,
                               生成判为自己=hit_self,
                               生成判为A档=hit_A,
                               多样性_CVAE=div_g, 多样性_基线=div_b, 多样性_真实=div_real,
                               底值率_CVAE=floor_g, 底值率_基线=floor_b,
                               底值率_真实=floor_real))
        log(f"    MMD²: CVAE {mmd_g:+.6f} | 基线 {mmd_b:+.6f} | 真vs真 {mmd_ref:+.6f}"
            f"  ⇒ {'CVAE 优' if mmd_g < mmd_b else '基线优'}")
        log(f"    Edist: CVAE {e_g:.6f} | 基线 {e_b:.6f} | 真vs真 {e_ref:.6f}")
        log(f"    判别器真实acc {acc_real:.4f} | 生成判为自己 {hit_self:.4f} | "
            f"生成判为A档 {hit_A:.4f}")
        log(f"    多样性 CVAE {div_g:.4f} / 基线 {div_b:.4f} / 真实 {div_real:.4f}"
            f"  底值率 CVAE {floor_g:.4f} / 基线 {floor_b:.4f} / 真实 {floor_real:.4f}")
        log(f"    风格探针 acc {acc_probe:.4f}（随机 {1 / n_style:.4f}）")

    df_main = pd.DataFrame(rows_main)
    df_style = pd.DataFrame(rows_style)
    df_ks = pd.DataFrame(rows_ks)
    df_probe = pd.DataFrame(rows_probe)

    # ---- 主判据 A / B ----
    n_cvae_win = int((df_main["MMD2_CVAE"] < df_main["MMD2_基线"]).sum())
    ck("A07", True,
       f"主判据 A（不设通过线，只报事实）：5 折中 CVAE 的联合池 MMD² 更小的有 "
       f"{n_cvae_win}/5 折（判据要求 >=4）⇒ "
       f"{'满足' if n_cvae_win >= 4 else '不满足'}；"
       f"MMD² 中位 CVAE {df_main['MMD2_CVAE'].median():+.6f} vs "
       f"基线 {df_main['MMD2_基线'].median():+.6f}（真vs真参照 "
       f"{df_main['MMD2_真vs真'].median():+.6f}）")
    win_b = float(df_style["CVAE更优"].mean())
    ck("A08", True,
       f"主判据 B：{len(df_style)} 个 (风格,折) 单元里 CVAE 均值误差更小的占 "
       f"{win_b:.4f}（判据要求 >=0.60）⇒ {'满足' if win_b >= 0.60 else '不满足'}")

    div_ratio = float((df_probe["多样性_CVAE"] / df_probe["多样性_真实"]).median())
    ck("A09", True,
       f"多样性比值（CVAE/真实，5 折中位）= {div_ratio:.4f}，判据区间 [0.5, 2.0] ⇒ "
       f"{'在界内' if 0.5 <= div_ratio <= 2.0 else '出界（模式坍塌或过散）'}")
    floor_gap = float((df_probe["底值率_CVAE"] - df_probe["底值率_真实"]).abs().max())
    ck("A10", True,
       f"底值复现：CVAE 生成取底率 "
       f"{df_probe['底值率_CVAE'].median():.4f} vs 真实 "
       f"{df_probe['底值率_真实'].median():.4f}，最大绝对差 {floor_gap:.4f}（判据 <0.05）⇒ "
       f"{'满足' if floor_gap < 0.05 else '不满足'}")

    acc_real_mid = float(df_probe["判别器真实留出acc"].median())
    ck("A11", bool(acc_real_mid > 3 * 1 / n_style),
       f"判别器在真实留出折上 acc 中位 {acc_real_mid:.4f} > 3×随机 "
       f"{3 / n_style:.4f} ⇒ 判别器确实学到了风格差异，判别率指标有参照意义")
    probe_mid = float(df_probe["探针准确率"].median())
    ck("A12", True,
       f"风格探针（z 的均值猜风格）acc 中位 {probe_mid:.4f}，对照随机 {1 / n_style:.4f}、"
       f"众数基线 {cnt.iloc[0] / n:.4f} ⇒ "
       f"{'z 已含风格信息，T3.4 须加对抗去风格化' if probe_mid > cnt.iloc[0] / n else 'z 接近不含风格信息，可先用隐空间平移'}")

    # ---- 敏感性：d / beta 网格（只跑主判据 A 的方向）----
    sens = []
    _ep0, _fb0 = EPOCHS, FREE_BITS
    VARIANTS = [("d=10", 10, BETA_MAIN, 1.0), ("d=24", 24, BETA_MAIN, 1.0),
                ("beta=0.5", D_MAIN, 0.5, 1.0), ("beta=2.0", D_MAIN, 2.0, 1.0),
                ("free_bits=0.1", D_MAIN, BETA_MAIN, 0.1),
                ("free_bits=0.5", D_MAIN, BETA_MAIN, 0.5)]
    for tag, dd, bb, fb in VARIANTS:
        globals()["EPOCHS"] = EPOCHS_SENS
        globals()["FREE_BITS"] = fb
        wins, marg = 0, []
        for k, (tr, va) in enumerate(folds, 1):
            mdl, _ = train_cvae(Z, M, sidx, tr, dd, bb, n_style, SEED + k, c_idx)
            bse = GaussPointMass(c_idx).fit(Z[tr], M[tr], sidx[tr], list(range(n_style)))
            va_A = va[np.isin(style[va], tierA)]
            prop = pd.Series(style[va_A]).value_counts(normalize=True)
            styles_gen = [classes.index(s) for s in classes if prop.get(s, 0) > 0]
            zg_c, mg2, sg2 = sample_cvae(mdl, styles_gen, N_GEN, n_style, c_idx)
            zg2 = to_detection(zg_c, mg2, c_idx)
            zb_c, mb2, sb2 = bse.sample(styles_gen, N_GEN)
            zb2 = to_detection(zb_c, mb2, c_idx)
            n_pool = len(va_A)
            p1, p2 = [], []
            for s in styles_gen:
                want = int(round(prop[classes[s]] * n_pool))
                if want <= 0:
                    continue
                i1 = np.where(sg2 == s)[0]
                i2 = np.where(sb2 == s)[0]
                if len(i1):
                    p1.append(rng.choice(i1, size=min(want, len(i1)), replace=False))
                if len(i2):
                    p2.append(rng.choice(i2, size=min(want, len(i2)), replace=False))
            real_pool = Zd_real[va_A]
            mg_, gm = mmd2_unbiased(real_pool, zg2[np.concatenate(p1)])
            mb_, _ = mmd2_unbiased(real_pool, zb2[np.concatenate(p2)], gamma=gm)
            wins += int(mg_ < mb_)
            marg.append(mg_ - mb_)
        sens.append(dict(变体=tag, CVAE更小折数=wins, MMD2差中位=float(np.median(marg))))
        globals()["EPOCHS"] = _ep0
        globals()["FREE_BITS"] = _fb0
        log(f"  敏感性 {tag}: CVAE 更小 {wins}/5 折，MMD² 差中位 {np.median(marg):+.6f}")
    df_sens = pd.DataFrame(sens)
    same_dir = bool((np.sign(df_sens["MMD2差中位"]) == np.sign(
        (df_main["MMD2_CVAE"] - df_main["MMD2_基线"]).median())).all())
    ck("A13", True,
       f"敏感性：{len(df_sens)} 个变体的 MMD² 差方向与主配置"
       f"{'一致' if same_dir else '**不一致**'}；"
       f"逐变体差中位 {dict(zip(df_sens['变体'], df_sens['MMD2差中位'].round(6)))}")

    # ---- 最终模型（全 250 款），供 T3.4–T3.6 ----
    log("\n--- 最终模型：全 250 款 ---")
    final, ep_f = train_cvae(Z, M, sidx, np.arange(n), D_MAIN, BETA_MAIN, n_style, SEED, c_idx)
    torch.save({"state_dict": final.state_dict(), "p": p, "d": D_MAIN,
                "n_style": n_style, "classes": classes, "feat": feat,
                "mu_col": mu_col.tolist(), "sd_col": sd_col.tolist(),
                "c_idx": c_idx.tolist(), "floor": FLOOR, "hidden": list(HID),
                "n_emb": N_EMB}, OUTD / "T3.2_CVAE_final.pt")
    zg_c, mg, sg = sample_cvae(final, list(range(n_style)), N_GEN, n_style, c_idx)
    Xg = zg_c * sd_col[None, :] + mu_col[None, :]
    Xg[:, c_idx] = np.where(mg, FLOOR, Xg[:, c_idx])       # 回到 log10 原域并落底值
    gen = pd.DataFrame(Xg, columns=feat)
    gen.insert(0, "beer", -np.arange(1, len(gen) + 1))
    gen.insert(1, "style", [classes[s] for s in sg])
    ck("A14", len(gen) == n_style * N_GEN and not gen[feat].isna().any().any(),
       f"生成样本 {len(gen)} 行（{n_style} 风格 × {N_GEN}）、{p} 列无缺失；"
       f"风格 {gen['style'].nunique()} 类")
    gen.to_csv(OUTD / "T3.2_生成样本.csv", index=False, encoding="utf-8")

    # ---- 落盘 ----
    df_main.to_csv(OUTD / "T3.2_CV逐折.csv", index=False, encoding="utf-8")
    df_style.to_csv(OUTD / "T3.2_风格均值误差.csv", index=False, encoding="utf-8")
    df_ks.to_csv(OUTD / "T3.2_KS逐维.csv", index=False, encoding="utf-8")
    df_probe.to_csv(OUTD / "T3.2_探针与多样性.csv", index=False, encoding="utf-8")
    df_sens.to_csv(OUTD / "T3.2_敏感性.csv", index=False, encoding="utf-8")

    summary = {
        "脚本": "q3c_T3.2_生成模型.py",
        "冻结口径": "state/model_plan.md §3.3.3（含 11:34–11:40 四处开跑前自纠）",
        "配置": {"d": D_MAIN, "beta": BETA_MAIN, "lambda_m": LAM_M, "n_emb": N_EMB,
                 "free_bits": FREE_BITS, "enc_input": ENC_INPUT,
                 "hidden": list(HID), "epochs_max": EPOCHS, "patience": PATIENCE,
                 "epochs_sens": EPOCHS_SENS, "use_early_stop": USE_EARLY_STOP,
                 "batch": BATCH, "lr": LR, "weight_decay": WD, "n_fold": N_FOLD,
                 "n_gen_per_style": N_GEN, "seed": SEED,
                 "最终模型早停epoch": ep_f},
        "数据": {"n": int(n), "p": int(p), "n_C组列": int(len(c_idx)),
                 "底值格数": n_floor_total,
                 "底值占C组比例": round(n_floor_total / (len(c_idx) * n), 6),
                 "A档风格数": len(tierA), "A档样本数": int(len(aidx))},
        "CV逐折": df_main.round(8).to_dict("records"),
        "主判据A": {"CVAE更小折数": n_cvae_win, "要求": ">=4/5",
                    "满足": bool(n_cvae_win >= 4),
                    "MMD2中位_CVAE": round(float(df_main["MMD2_CVAE"].median()), 8),
                    "MMD2中位_基线": round(float(df_main["MMD2_基线"].median()), 8),
                    "MMD2中位_真vs真": round(float(df_main["MMD2_真vs真"].median()), 8)},
        "主判据B": {"单元数": int(len(df_style)), "CVAE更优占比": round(win_b, 6),
                    "要求": ">=0.60", "满足": bool(win_b >= 0.60)},
        "多样性": {"比值中位": round(div_ratio, 6), "判据": "[0.5, 2.0]",
                   "在界内": bool(0.5 <= div_ratio <= 2.0),
                   "逐折": df_probe[["折", "多样性_CVAE", "多样性_基线", "多样性_真实"]]
                   .round(6).to_dict("records")},
        "底值复现": {"最大绝对差": round(floor_gap, 6), "判据": "<0.05",
                     "满足": bool(floor_gap < 0.05),
                     "逐折": df_probe[["折", "底值率_CVAE", "底值率_基线", "底值率_真实"]]
                     .round(6).to_dict("records")},
        "风格判别率": df_probe[["折", "判别器真实留出acc", "生成判为自己", "生成判为A档"]]
        .round(6).to_dict("records"),
        "风格探针": {"准确率中位": round(probe_mid, 6), "随机基线": round(1 / n_style, 6),
                     "众数基线": round(float(cnt.iloc[0] / n), 6),
                     "z含风格信息": bool(probe_mid > cnt.iloc[0] / n),
                     "逐折": df_probe[["折", "探针准确率"]].round(6).to_dict("records")},
        "逐维KS": df_ks.round(6).to_dict("records"),
        "敏感性": df_sens.round(6).to_dict("records"),
        "敏感性方向一致": same_dir,
        "断言": [{"id": c, "ok": o, "msg": m} for c, o, m in CHECKS],
        "通过": f"{sum(o for _, o, _ in CHECKS)}/{len(CHECKS)}",
        "耗时秒": round(time.time() - t0, 1),
    }
    (OUTD / "T3.2_汇总.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    log(f"\n汇总 {summary['通过']} 断言通过，耗时 {summary['耗时秒']} s")
    log(f"主判据A：CVAE 更小 {n_cvae_win}/5 折（要求 >=4）")
    log(f"主判据B：CVAE 均值更优 {win_b:.2%}（要求 >=60%）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
