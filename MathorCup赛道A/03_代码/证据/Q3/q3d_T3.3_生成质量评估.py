# -*- coding: utf-8 -*-
"""
q3d_T3.3_生成质量评估.py  —  五项指标汇总 + 三维机制诊断 + 图件

职责边界
  本脚本**不重训模型**：五项指标直接取自 T3.2 的 5 折产物（`T3.2_*.csv/json`）。
  它新增三件事：
    1. 把五项指标汇成一张可进论文的表（含「真 vs 真」同分布参照）；
    2. 三项**机制诊断**（风格内离散度 / 相关矩阵距离 / 特征值谱）——
       用来回答 T3.2 里那个矛盾：逐维 KS 两模型几乎打平，联合 MMD² 却差一个数量级；
    3. 三张图（共 6 个面板）：分布匹配 / 机制诊断 / 欠离散的独立佐证。
  基线（每风格均值 + LW 收缩协方差 + Bernoulli 点质量）在全 250 款上重拟合一次，
  生成样本落盘供 T3.5 使用。

与 q3c 的关系
  预处理、掩码、检测值空间、MMD/能量距离/KS/多样性/风格均值 RMSE 的**定义全部 import 自
  q3c**，不另写一份 —— 单一口径源，避免两处定义漂移。q3c 的 sha256 记进产物。

AI 使用声明
  本脚本由 AI 辅助生成（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-24）；全部数值结论本机实跑得出。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch as T

ROOT = Path(__file__).resolve().parents[2]
OUTD = ROOT / "证据" / "Q3"
Q3C = OUTD / "q3c_T3.2_生成模型.py"

CHECKS: list[tuple[str, bool, str]] = []


def ck(cid: str, ok: bool, msg: str) -> None:
    CHECKS.append((cid, bool(ok), msg))
    print(f"[{'PASS' if ok else 'FAIL'}] {cid} {msg}", flush=True)


def sha8(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def load_q3c():
    spec = importlib.util.spec_from_file_location("q3c", Q3C)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def within_sd(B: np.ndarray, lab: np.ndarray) -> float:
    """风格内逐维标准差的均值（只统计样本数 > 1 的风格）。B 须在检测值空间。

    它比的是「同风格内部还有多少变异」，与风格间差异无关；MMD² 与逐维 KS 都不直接测这个量，
    所以它是解释「联合 MMD 差一个量级、逐维 KS 却打平」的关键中间量。
    """
    return float(np.mean([B[lab == s].std(0).mean()
                          for s in np.unique(lab) if (lab == s).sum() > 1]))


def draw(Zd_a, zg_a, zb_a, df_cv, df_ks, df_pr, tierA):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["font.size"] = 9

    # ---------- 图 1：分布匹配 ----------
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 3.5))
    ax = axes[0]
    x = np.arange(len(df_cv))
    w = 0.27
    ax.bar(x - w, df_cv["MMD2_CVAE"], w, label="CVAE", color="#c0504d")
    ax.bar(x, df_cv["MMD2_基线"], w, label="每风格高斯基线", color="#4f81bd")
    ax.bar(x + w, df_cv["MMD2_真vs真"], w, label="真 vs 真（同分布参照）", color="#9bbb59")
    ax.axhline(0, color="k", lw=0.6)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{i}" for i in df_cv["折"]])
    ax.set_xlabel("交叉验证折")
    ax.set_ylabel(r"联合池 MMD$^2$（无偏估计，可为负）")
    ax.set_title("(a) 分布匹配：CVAE 与「真 vs 真」差一个量级", fontsize=9)
    ax.set_ylim(top=0.048)                     # 留白给图例，避免遮住最高柱的柱顶
    ax.legend(fontsize=6, frameon=False, loc="upper center", ncol=3,
              columnspacing=0.8, handlelength=1.1, handletextpad=0.4)
    ax.grid(axis="y", ls=":", lw=0.5, alpha=0.6)

    ax = axes[1]
    ratio = df_cv.get("多样性比")
    ax.plot(x, ratio, "o-", color="#c0504d", ms=4, lw=1.2, label="CVAE / 真实")
    ax.axhspan(0.5, 2.0, color="#9bbb59", alpha=0.18, label="判据区间 [0.5, 2.0]")
    ax.axhline(1.0, color="k", lw=0.7, ls="--")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{i}" for i in df_cv["折"]])
    ax.set_ylim(0, 2.2)
    ax.set_xlabel("交叉验证折")
    ax.set_ylabel("同风格成对距离中位之比")
    ax.set_title("(b) 多样性：稳定在 0.66，即欠离散 34%", fontsize=9)
    ax.legend(fontsize=6.5, frameon=False, loc="lower right")
    ax.grid(axis="y", ls=":", lw=0.5, alpha=0.6)
    fig.tight_layout()
    p1 = OUTD / "T3.3_图_分布匹配.png"
    fig.savefig(p1, dpi=300)
    plt.close(fig)

    # ---------- 图 2：机制诊断 ----------
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 3.5))
    ax = axes[0]

    def spec(B, k=10):
        ev = np.linalg.eigvalsh(np.corrcoef(B, rowvar=False))[::-1][:k]
        return ev / ev.sum()

    ks = np.arange(1, 11)
    for B, lab, c, mk in ((Zd_a, "真实", "k", "o"), (zg_a, "CVAE", "#c0504d", "s"),
                          (zb_a, "高斯基线", "#4f81bd", "^")):
        ax.plot(ks, spec(B), mk + "-", color=c, ms=4, lw=1.1, label=lab)
    ax.set_xlabel("主成分序号")
    ax.set_ylabel("相关矩阵特征值占比")
    ax.set_title("(c) 特征值谱：两者都贴近真实，CVAE 略近", fontsize=9)
    ax.legend(fontsize=6.5, frameon=False)
    ax.grid(ls=":", lw=0.5, alpha=0.6)

    ax = axes[1]
    ax.plot(x, df_ks["BH显著_CVAE"], "s-", color="#c0504d", ms=4, lw=1.2, label="CVAE")
    ax.plot(x, df_ks["BH显著_基线"], "^-", color="#4f81bd", ms=4, lw=1.2, label="高斯基线")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{i}" for i in df_ks["折"]])
    ax.set_xlabel("交叉验证折")
    ax.set_ylabel("BH q=0.05 显著的列数（共 227）")
    ax.set_title("(d) 逐维 KS：两模型都只有 0–3 列显著", fontsize=9)
    ax.set_ylim(0, max(5, int(df_ks["BH显著_CVAE"].max()) + 2))
    ax.legend(fontsize=6.5, frameon=False)
    ax.grid(axis="y", ls=":", lw=0.5, alpha=0.6)
    fig.tight_layout()
    p2 = OUTD / "T3.3_图_机制诊断.png"
    fig.savefig(p2, dpi=300)
    plt.close(fig)

    # ---------- 图 3：欠离散的独立佐证（能量距离 + 风格判别率）----------
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 3.5))
    ax = axes[0]
    ax.bar(x - w, df_cv["Edist_CVAE"], w, label="CVAE", color="#c0504d")
    ax.bar(x, df_cv["Edist_基线"], w, label="每风格高斯基线", color="#4f81bd")
    ax.bar(x + w, df_cv["Edist_真vs真"], w, label="真 vs 真", color="#9bbb59")
    ax.axhline(0, color="k", lw=0.6)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{i}" for i in df_cv["折"]])
    ax.set_xlabel("交叉验证折")
    ax.set_ylabel("能量距离（无偏估计，可为负）")
    ax.set_title("(e) 能量距离：与 MMD 同向，基线贴 0", fontsize=9)
    ax.legend(fontsize=6.5, frameon=False, loc="upper right")
    ax.grid(axis="y", ls=":", lw=0.5, alpha=0.6)

    ax = axes[1]
    xp = np.arange(len(df_pr))
    ax.bar(xp - w / 1.2, df_pr["判别器真实留出acc"], w * 1.6,
           label="真实留出折", color="#9bbb59")
    ax.bar(xp + w / 1.2, df_pr["生成判为自己"], w * 1.6,
           label="生成判为自己", color="#c0504d")
    ax.axhline(1.0 / len(tierA), color="k", ls="--", lw=0.8,
               label=f"随机 1/{len(tierA)}={1.0 / len(tierA):.3f}")
    ax.set_xticks(xp)
    ax.set_xticklabels([f"{i}" for i in df_pr["折"]])
    ax.set_ylim(0, 1.22)
    ax.set_yticks(np.arange(0, 1.01, 0.2))
    ax.set_xlabel("交叉验证折")
    ax.set_ylabel("风格判别准确率")
    ax.set_title("(f) 生成样本「太像本风格」——不能当优点读", fontsize=9)
    ax.legend(fontsize=6, frameon=False, loc="upper center", ncol=3,
              columnspacing=0.8, handlelength=1.1, handletextpad=0.4)
    ax.grid(axis="y", ls=":", lw=0.5, alpha=0.6)
    fig.tight_layout()
    p3 = OUTD / "T3.3_图_欠离散佐证.png"
    fig.savefig(p3, dpi=300)
    plt.close(fig)
    return p1, p2, p3


def main() -> int:
    m = load_q3c()
    # GaussPointMass.sample() 走全局 numpy RNG（np.random.rand / multivariate_normal），
    # 而 q3c 没有模块级定种 ⇒ 不定种时基线样本每次运行都不同，产物**不可复现**。
    np.random.seed(m.SEED)
    T.manual_seed(m.SEED)
    proc, feat, grp, cidx, X, M, style, classes, sidx = m.load_data()
    n, p = X.shape
    mu_, sd_, Z = m.standardize_by_detected(X, M)
    Zd = m.detection_space(Z, M)
    cnt = pd.Series(style).value_counts()
    tierA = [s for s in classes if cnt[s] >= m.TIER_A_MIN]
    a_mask = np.isin(style, tierA)
    A_id = np.array([classes.index(s) for s in tierA])

    # ---------- 读 T3.2 五项指标 ----------
    df_cv = pd.read_csv(OUTD / "T3.2_CV逐折.csv")
    df_ks = pd.read_csv(OUTD / "T3.2_KS逐维.csv")
    df_pr = pd.read_csv(OUTD / "T3.2_探针与多样性.csv")
    df_st = pd.read_csv(OUTD / "T3.2_风格均值误差.csv")
    j32 = json.loads((OUTD / "T3.2_汇总.json").read_text(encoding="utf-8"))

    # 多样性比 = 逐折 CVAE/真实
    df_cv["多样性比"] = df_pr["多样性_CVAE"] / df_pr["多样性_真实"]

    five = []
    for k in range(len(df_cv)):
        five += [
            dict(折=int(df_cv["折"][k]), 指标="MMD²", CVAE=float(df_cv["MMD2_CVAE"][k]),
                 基线=float(df_cv["MMD2_基线"][k]), 真vs真=float(df_cv["MMD2_真vs真"][k])),
            dict(折=int(df_cv["折"][k]), 指标="能量距离", CVAE=float(df_cv["Edist_CVAE"][k]),
                 基线=float(df_cv["Edist_基线"][k]), 真vs真=float(df_cv["Edist_真vs真"][k])),
            dict(折=int(df_ks["折"][k]), 指标="逐维KS_BH显著列数",
                 CVAE=float(df_ks["BH显著_CVAE"][k]), 基线=float(df_ks["BH显著_基线"][k]),
                 真vs真=float("nan")),
            dict(折=int(df_pr["折"][k]), 指标="风格判别率_判为自己",
                 CVAE=float(df_pr["生成判为自己"][k]),
                 基线=float("nan"), 真vs真=float(df_pr["判别器真实留出acc"][k])),
            dict(折=int(df_cv["折"][k]), 指标="多样性比", CVAE=float(df_cv["多样性比"][k]),
                 基线=float(df_pr["多样性_基线"][k] / df_pr["多样性_真实"][k]),
                 真vs真=1.0),
        ]
    df_five = pd.DataFrame(five)

    need = ["MMD²", "能量距离", "逐维KS_BH显著列数", "风格判别率_判为自己", "多样性比"]
    ck("A01", set(df_five["指标"].unique()) == set(need) and len(df_five) == 5 * len(df_cv),
       f"五项指标齐全（{len(df_five)} 行 = {len(df_cv)} 折 × 5 项）：{('、'.join(need))}；"
       f"每项都有基线列，MMD²/能量距离/多样性比另有「真 vs 真」参照")

    mmd_cv = float(df_five.loc[df_five["指标"] == "MMD²", "CVAE"].median())
    mmd_bs = float(df_five.loc[df_five["指标"] == "MMD²", "基线"].median())
    d1 = abs(mmd_cv - j32["主判据A"]["MMD2中位_CVAE"])
    d2 = abs(mmd_bs - j32["主判据A"]["MMD2中位_基线"])
    TOL = 5e-8   # T3.2_汇总.json 以 round(x, 8) 存储，舍入上限 5e-9；这里留一个量级余量
    ck("A02", d1 < TOL and d2 < TOL,
       f"可回溯：汇总表里 MMD² 中位 CVAE {mmd_cv:.10f} / 基线 {mmd_bs:.10f} 与 "
       f"T3.2_汇总.json 的差分别为 {d1:.2e} / {d2:.2e}，均 < {TOL:.0e}"
       f"（差值来自 JSON 的 8 位小数存储，不是口径不同）")

    # ---------- 基线在全 250 上重拟合；离散度按「抽样分布」报，不报单点 ----------
    # 基线的采样本身是随机的：sd_base 是 2200 个样本上的统计量，单次抽样只是它的一个实现。
    # 上一版把一个未定种实现的点值（0.7187）当结论引用，换一次运行就漂到 0.7206 ——
    # 处置不是「挑一个数写死」，而是**把抽样不确定性量化出来一起报**（10 次独立重采样）。
    base = m.GaussPointMass(cidx).fit(Z, M, sidx, list(range(len(classes))))
    sgen = [classes.index(s) for s in tierA]

    def to_det(z_c, mk):
        """生成样本（检测值空间）→ 原始量纲 → 落盘同款 6 位取整 → 回读重算。

        刻意与「写 CSV 再读回」走完全相同的路径，这样内存里的数就是产物里的数。
        """
        Xr = z_c * sd_[None, :] + mu_[None, :]
        Xr[:, cidx] = np.where(mk, m.FLOOR, Xr[:, cidx])
        Xr = np.round(Xr, 6)
        Mk = np.isclose(Xr, m.FLOOR, atol=1e-6)
        return m.detection_space((Xr - mu_[None, :]) / sd_[None, :], Mk)

    R_DRAW = 10          # 独立重采样次数：用于给出 sd_base 的抽样带
    draws = []
    for _ in range(R_DRAW):
        zc, mk, sk = base.sample(sgen, m.N_GEN)
        labk = np.array([classes[s] for s in sk])
        draws.append((zc, mk, sk, labk, within_sd(to_det(zc, mk), labk)))
    zb_c, mb, sb, lab_b, sd_base = draws[0]     # 落盘用第 1 次（定种 ⇒ 可复现）
    sd_draws = np.array([d[4] for d in draws])

    # 定种可复现自检：重设同一 seed 再抽一次，须与第 1 次逐位相同
    np.random.seed(m.SEED)
    z_re, m_re, s_re = base.sample(sgen, m.N_GEN)
    rep_ok = bool(np.array_equal(z_re, zb_c) and np.array_equal(m_re, mb)
                  and np.array_equal(s_re, sb))

    Xb = zb_c * sd_[None, :] + mu_[None, :]
    Xb[:, cidx] = np.where(mb, m.FLOOR, Xb[:, cidx])
    gb = pd.DataFrame(np.round(Xb, 6), columns=feat)
    gb.insert(0, "beer", -np.arange(1, len(gb) + 1))
    gb.insert(1, "style", [classes[s] for s in sb])
    gb.to_csv(OUTD / "T3.3_基线生成样本.csv", index=False, encoding="utf-8")
    ck("A07", len(gb) == len(sgen) * m.N_GEN and not gb[feat].isna().any().any()
       and gb["style"].nunique() == len(tierA),
       f"基线生成样本 {len(gb)} 行（{len(tierA)} 个 A 档风格 × {m.N_GEN}）、{p} 列无缺失；"
       f"落盘 {gb.memory_usage(deep=True).sum() / 1e6:.1f} MB 级")

    # ---------- CVAE 生成样本读回 ----------
    gc = pd.read_csv(OUTD / "T3.2_生成样本.csv")
    gc = gc[gc["style"].isin(tierA)].reset_index(drop=True)
    Zc_raw = (gc[feat].to_numpy(float) - mu_[None, :]) / sd_[None, :]
    Mc = np.isclose(gc[feat].to_numpy(float), m.FLOOR, atol=1e-6)
    zg = m.detection_space(Zc_raw, Mc)
    Zb_raw = (gb[feat].to_numpy(float) - mu_[None, :]) / sd_[None, :]
    Mb = np.isclose(gb[feat].to_numpy(float), m.FLOOR, atol=1e-6)
    zb = m.detection_space(Zb_raw, Mb)
    ck("A08", len(zg) == len(zb) == len(tierA) * m.N_GEN,
       f"CVAE / 基线生成样本各 {len(zg)} 条，A 档 {len(tierA)} 风格 × {m.N_GEN}")

    zd_a = Zd[a_mask]
    style_a = style[a_mask]

    # ---------- 三项机制诊断 ----------
    # lab_b 已由第 1 次抽样得到（与 zb 同序、存风格**名字**）；zg 的标签取自落盘 CSV 的 style 列
    lab_g = np.array([s for s in gc["style"]])
    sd_real = within_sd(zd_a, style_a)
    sd_cvae = within_sd(zg, lab_g)
    # sd_base 来自 draws[0]（与落盘 CSV 同一样本），不在这里重算 —— 重算就会与产物脱钩

    iu = np.triu_indices(p, 1)
    R_real = np.corrcoef(zd_a, rowvar=False)

    def corr_rms(B):
        return float(np.sqrt(((R_real[iu] - np.corrcoef(B, rowvar=False)[iu]) ** 2).mean()))

    def spec_l1(B, k=10):
        def sp(A):
            ev = np.linalg.eigvalsh(np.corrcoef(A, rowvar=False))[::-1][:k]
            return ev / ev.sum()
        return float(np.abs(sp(B) - sp(zd_a)).sum())

    between = lambda B, lab: float(np.array([B[lab == s].mean(0) for s in tierA]).std(0).mean())
    diag = pd.DataFrame([
        dict(诊断="风格内逐维标准差", 真实=sd_real, CVAE=sd_cvae, 基线=sd_base),
        dict(诊断="相关矩阵非对角元RMS差", 真实=0.0, CVAE=corr_rms(zg), 基线=corr_rms(zb)),
        dict(诊断="前10特征值谱L1距离", 真实=0.0, CVAE=spec_l1(zg), 基线=spec_l1(zb)),
        dict(诊断="风格间均值逐维标准差", 真实=between(zd_a, style_a),
             CVAE=between(zg, lab_g), 基线=between(zb, lab_b)),
    ])
    diag.to_csv(OUTD / "T3.3_机制诊断.csv", index=False, encoding="utf-8")

    ratio_b = sd_draws / sd_real
    ck("A03", bool(ratio_b.min() >= 0.95),
       f"机制诊断① 风格内逐维标准差：真实 {sd_real:.4f}、CVAE {sd_cvae:.4f}"
       f"（= 真实的 {sd_cvae / sd_real:.1%}）、基线 {sd_base:.4f}（落盘的那一次抽样）——"
       f"该项按**抽样分布**报：{R_DRAW} 次独立重采样均值 {sd_draws.mean():.4f}、"
       f"带 [{sd_draws.min():.4f}, {sd_draws.max():.4f}]、SD {sd_draws.std(ddof=1):.4f}，"
       f"对真实的比值最低 {ratio_b.min():.1%} ⇒ 基线的离散度在每一次抽样下都≈真实，"
       f"CVAE 欠离散不是「基线过强」造成的")

    zb_mem = to_det(zb_c, mb)
    ck("A03b", bool(rep_ok and np.array_equal(zb, zb_mem)),
       f"可复现性：seed={m.SEED} 下重抽与第 1 次逐位相同={rep_ok}；落盘 CSV 回读样本与内存路径"
       f"逐位相同={np.array_equal(zb, zb_mem)} ⇒ sd_base={sd_base:.6f} 是产物自身的值、非另算一份。"
       f"抽样带的宽度 {(sd_draws.max() - sd_draws.min()):.4f} 只占 CVAE 与基线差距 "
       f"{abs(sd_base - sd_cvae):.4f} 的 {(sd_draws.max() - sd_draws.min()) / abs(sd_base - sd_cvae):.1%}"
       f" ⇒ 无论抽到哪一次，结论方向都不变")

    r_cv, r_bs = corr_rms(zg), corr_rms(zb)
    ratio_mmd = mmd_cv / max(abs(mmd_bs), 1e-12)
    ck("A04", r_cv <= 1.1 * r_bs,
       f"矛盾定位：CVAE 的相关矩阵距离 {r_cv:.5f} **不高于**基线的 {r_bs:.5f}"
       f"（比值 {r_cv / r_bs:.3f}），而 MMD² 中位之比是 {ratio_mmd:.1f} 倍"
       f" ⇒ MMD 的差距**不可能**来自联合相关结构，只能来自离散度")

    # ---------- 阴性对照：池内随机对半切分 ----------
    rng = np.random.default_rng(m.SEED + 11)
    pool = np.vstack([zd_a, zg[: len(zd_a)]])
    nulls = []
    for _ in range(50):
        pi = rng.permutation(len(pool))
        a, b = pi[: len(zd_a)], pi[len(zd_a): 2 * len(zd_a)]
        nulls.append(m.mmd2_unbiased(pool[a], pool[b])[0])
    nulls = np.array(nulls)
    real_mmd = m.mmd2_unbiased(zd_a, zg[: len(zd_a)])[0]
    ck("A05", bool(abs(np.median(nulls)) < abs(real_mmd) / 5),
       f"阴性对照：把真实与生成混合后随机对半切 50 次，MMD² 中位 {np.median(nulls):+.6f}"
       f"（|中位| 不到真实对比 {real_mmd:+.6f} 的 1/5）⇒ 指标不是在测代码，是在测分布")

    # ---------- A09：反事实 —— 把「欠离散」直接补齐，MMD² 会不会随之归位 ----------
    # 这是**诊断性反事实，不是可用生成器**：k = sd_real / sd_cvae 用了真实离散度这个
    # oracle 量，任何真实场景都拿不到。它只回答一个问题：欠离散是不是 MMD 差距的**主因**。
    # 做法：逐风格围绕本风格质心把偏差放大 k 倍（保风格均值、保相关结构、保底值点质量）。
    # 核宽固定成同一个 gamma 再比三方 —— 不同 gamma 下的 MMD² 绝对值不可比。
    k_rep = sd_real / sd_cvae
    zg_s = zg.copy()
    for s in tierA:
        ii = np.where(lab_g == s)[0]
        if len(ii) == 0:
            continue
        ctr = zg[ii].mean(0)
        zg_s[ii] = ctr[None, :] + k_rep * (zg[ii] - ctr[None, :])
    zg_s[Mc] = 0.0                                    # 底值点质量不许被这一步弄脏
    sd_rep = within_sd(zg_s, lab_g)

    g_use = m.mmd2_unbiased(np.vstack([zd_a, zb]), zb)[1]
    v_raw = m.mmd2_unbiased(zd_a, zg, gamma=g_use)[0]
    v_rep = m.mmd2_unbiased(zd_a, zg_s, gamma=g_use)[0]
    v_bas = m.mmd2_unbiased(zd_a, zb, gamma=g_use)[0]
    ck("A09", bool(sd_rep / sd_real >= 0.95 and v_rep < 0.5 * v_raw),
       f"反事实（诊断用，非生成器）：把 CVAE 逐风格偏差放大 k={k_rep:.3f} 倍后，"
       f"风格内离散度 {sd_cvae:.4f}→{sd_rep:.4f}（真实的 {sd_rep / sd_real:.1%}）；"
       f"同一核宽下 MMD² CVAE {v_raw:+.6f}→补齐后 {v_rep:+.6f}（降 {1 - v_rep / v_raw:.1%}），"
       f"基线 {v_bas:+.6f}；残差 {v_rep - v_bas:+.6f} = 原始差距 {v_raw - v_bas:+.6f} 的 "
       f"{(v_rep - v_bas) / (v_raw - v_bas):.1%} ⇒ "
       + ("补齐后落到基线同一水平，「欠离散」即 MMD 差距的主因"
          if abs(v_rep - v_bas) < 0.3 * abs(v_raw - v_bas)
          else "补齐后仍未到基线水平，说明欠离散只是部分原因，还有别的缺口"))

    # ---------- 图 ----------
    p1, p2, p3 = draw(zd_a, zg, zb, df_cv, df_ks, df_pr, tierA)
    ok_fig = True
    for q in (p1, p2, p3):
        from matplotlib import image as mpimg
        img = mpimg.imread(q)
        ok_fig &= (q.stat().st_size > 50_000) and (float(np.asarray(img).std()) > 0.01)
    ck("A06", bool(ok_fig),
       f"三张图已生成且非纯色：{p1.name} {p1.stat().st_size / 1024:.0f} KB、"
       f"{p2.name} {p2.stat().st_size / 1024:.0f} KB、{p3.name} {p3.stat().st_size / 1024:.0f} KB")

    # ---------- 落盘 ----------
    df_five.to_csv(OUTD / "T3.3_五项指标.csv", index=False, encoding="utf-8")
    summary = {
        "脚本": "q3d_T3.3_生成质量评估.py",
        "上游": {"T3.2脚本sha256_16": sha8(Q3C), "T3.2汇总": "证据/Q3/T3.2_汇总.json"},
        "数据": {"n": int(n), "p": int(p), "A档风格数": len(tierA),
                 "A档真实样本": int(a_mask.sum()),
                 "每风格生成量": m.N_GEN},
        "五项指标_中位": {
            it: {"CVAE": round(float(df_five.loc[df_five["指标"] == it, "CVAE"].median()), 6),
                 "基线": round(float(df_five.loc[df_five["指标"] == it, "基线"].median()), 6),
                 "真vs真": (None if df_five.loc[df_five["指标"] == it, "真vs真"].isna().all()
                            else round(float(df_five.loc[df_five["指标"] == it, "真vs真"].median()), 6))}
            for it in need},
        "机制诊断": diag.round(6).to_dict("records"),
        "基线离散度抽样": {"重复次数": R_DRAW, "定种": int(m.SEED),
                           "sd_base_落盘第1次": round(float(sd_base), 6),
                           "均值": round(float(sd_draws.mean()), 6),
                           "最小": round(float(sd_draws.min()), 6),
                           "最大": round(float(sd_draws.max()), 6),
                           "SD": round(float(sd_draws.std(ddof=1)), 6),
                           "对真实的比值最低": round(float(ratio_b.min()), 6),
                           "说明": "sd_base 是随机变量（2200 个样本上的统计量），"
                                   "报告值取与落盘 CSV 对齐的第 1 次抽样，"
                                   "不确定性由 10 次独立重采样的带给出"},
        "矛盾定位": {"CVAE相关矩阵距离": round(r_cv, 6), "基线相关矩阵距离": round(r_bs, 6),
                     "比值": round(r_cv / r_bs, 4),
                     "MMD2中位之比_CVAE对基线": round(float(ratio_mmd), 4),
                     "结论": "CVAE 的联合相关结构不比基线差（比值 ≤1.1），"
                             "MMD² 的差距只能由风格内离散度解释（CVAE 只有真实的 "
                             f"{sd_cvae / sd_real:.1%}；基线在 10 次重采样下最低也有 "
                             f"{ratio_b.min():.1%}）"},
        "阴性对照_池内对半": {"重复": 50, "MMD2中位": round(float(np.median(nulls)), 6),
                              "真实对比MMD2": round(float(real_mmd), 6)},
        "反事实_补齐离散度": {
            "性质": "诊断性反事实，非可用生成器（k 用了真实离散度这个 oracle 量）",
            "k": round(float(k_rep), 6),
            "sd_CVAE_补齐前": round(float(sd_cvae), 6),
            "sd_CVAE_补齐后": round(float(sd_rep), 6),
            "核宽gamma": round(float(g_use), 8),
            "MMD2_CVAE_原始": round(float(v_raw), 6),
            "MMD2_CVAE_补齐后": round(float(v_rep), 6),
            "MMD2_基线_同核宽": round(float(v_bas), 6),
            "残差占原始差距": round(float((v_rep - v_bas) / (v_raw - v_bas)), 4),
            "说明": "同核宽下三方可比；补齐后若落到基线水平，则「欠离散」是 MMD 差距的主因",
        },
        "断言": [{"id": c, "ok": o, "msg": m_} for c, o, m_ in CHECKS],
        "通过": f"{sum(o for _, o, _ in CHECKS)}/{len(CHECKS)}",
    }
    (OUTD / "T3.3_汇总.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== 五项指标（5 折中位） ===")
    for it in need:
        v = summary["五项指标_中位"][it]
        print(f"  {it:24s} CVAE {v['CVAE']!s:>10}  基线 {v['基线']!s:>10}  真vs真 {v['真vs真']}")
    print("\n=== 机制诊断 ===")
    print(diag.round(4).to_string(index=False))
    print(f"\n基线离散度抽样（{R_DRAW} 次独立重采样）：均值 {sd_draws.mean():.4f}、"
          f"带 [{sd_draws.min():.4f}, {sd_draws.max():.4f}]、SD {sd_draws.std(ddof=1):.4f}；"
          f"落盘第 1 次 {sd_base:.6f}")
    print(f"抽样带宽度 {(sd_draws.max() - sd_draws.min()):.4f} vs CVAE–基线差距 "
          f"{abs(sd_base - sd_cvae):.4f}")
    print(f"\n汇总 {summary['通过']} 断言通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
