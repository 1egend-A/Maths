# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""缺口 2 的 B 步：Top-3 到底会不会被同一族占满，以及「去冗余 ≤2」这条规则的真实代价

为什么 A 步不够
---------------
q2a 已证 `origin_paper` 分组与共线结构不一致（ARI = 0.0016）。但那只说明
「这条分组线不是共线结构」，**不能**直接推出「去冗余规则无用」——
一个与共线结构无关的分组，仍可能恰好捕捉到 Top-3 的语义冗余。

必须再测两件事：
  (B1) 实测 Top-3 里「同组占满（重数 = 3）」的发生率，与**随机基线**比；
  (B2) 规则落地后会改掉多少个 Top-3、多少维会不足 3 个（规则的真实代价）。

★ 随机基线不可省
`origin_paper` 的 Hops 组有 90 个成员 ⇒ 从 227 个里随机抽 3 个，也有
**10.55%** 的概率全落在 Hops。「三连同源」本身不携带信息，只有**显著高于基线**
才是冗余证据。共线簇一侧相反：最大簇仅 5 个成员，随机基线 5.2e-6，几乎必为 0。

判据（事先定死，不得事后改）
----------------------------
- J1 统计去冗余（按共线簇）：`三连同簇率 ≤ 5%` **且** 与随机基线之差 < 2 个百分点
  ⇒ 「按共线簇去冗余」**不必要**（问题不存在，规则是空转）。
- J2 元数据去冗余（按 origin_paper）：以随机基线 q 为 p 的二项检验，`p < 0.01`
  **且** 实测率 ≥ 2q ⇒ origin_paper 确实携带冗余信号，即使 ARI 很低也必须保留该规则。
- J3 规则代价：`规则改否` 占比 < 2% ⇒ 规则对交付物无影响，写进论文只是噪声。
- 三条结论互斥，按 J1 → J2 → J3 顺序裁决。

口径纪律（沿用 q2a）
-------------------
判定只用两类附件内信息：① 227 列数据自身算出的共线簇；② 附件 8 的 `origin_paper`。
「萜烯 / 酯类」等外部化学分类附件未提供，本脚本**不使用**，也不生成任何该类标注。

产出
----
- `证据/Q2/Top3占位诊断.csv`   （50 维 × 2 选择器 的长表）
- `证据/Q2/Top3稳定性.csv`     （bootstrap 重采样后的成员留存分布）
- `证据/Q2/Top3占位诊断.json`  （汇总 + 基线 + 裁决）
"""

from __future__ import annotations

import json
import os
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform
from scipy.stats import binomtest
from sklearn.linear_model import ElasticNetCV, RidgeCV

warnings.filterwarnings("ignore")

RHO_CUT = 0.85          # 与 q2a 一致
N_CLU_Q2A = 215         # q2a 实测簇数，用来抓漂移
B_BOOT = 200
SEED = 20261024
TOP_K = 3
ALPHAS_RIDGE = np.logspace(-1, 3, 20)
N_ALPHA_ENET = 20
L1_RATIO = 0.5
MC_DRAWS = 20000

# 判据阈值（事先定死）
J1_RATE_MAX = 0.05
J1_GAP_MAX = 0.02
J2_P_MAX = 0.01
J2_RATIO_MIN = 2.0
J3_CHANGE_MIN = 0.02


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
Q2 = COMP / "证据" / "Q2"
OUT_CSV = Q2 / "Top3占位诊断.csv"
OUT_STAB = Q2 / "Top3稳定性.csv"
OUT_JSON = Q2 / "Top3占位诊断.json"


def spearman_matrix(X: np.ndarray) -> np.ndarray:
    r = np.apply_along_axis(lambda v: pd.Series(v).rank().to_numpy(), 0, X)
    r = r - r.mean(0)
    r /= np.sqrt((r * r).sum(0))
    return r.T @ r


def topk_idx(beta: np.ndarray, k: int) -> np.ndarray:
    """按 |β| 降序取前 k 个；绝对值并列时按特征序号升序（确定性），防随机漂移。"""
    order = np.lexsort((np.arange(len(beta)), -np.abs(beta)))
    return order[:k]


def ridge_svd(Z: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """一次 SVD 供多个 α 复用；bootstrap 里 200 次重采样只做 200 次分解。"""
    return np.linalg.svd(Z, full_matrices=False)


def ridge_solve_svd(svd: tuple, Yc: np.ndarray, alpha: float) -> np.ndarray:
    """标准化、中心化后的闭式解：β = V diag(s/(s²+α)) Uᵀ Yc。Yc 需已中心化。"""
    Uu, s, Vt = svd
    d = s / (s ** 2 + alpha)
    return Vt.T @ (d[:, None] * (Uu.T @ Yc))


def max_multiplicity(labels: np.ndarray) -> int:
    v, c = np.unique(labels, return_counts=True)
    return int(c.max())


def rule_changes(top: np.ndarray, group: np.ndarray, cap: int = 2) -> bool:
    """「同组最多取 cap 个」是否真的改动了这组 Top-3。"""
    best: dict = {}
    for i in top:
        best[group[i]] = best.get(group[i], 0) + 1
    return any(v > cap for v in best.values())


def main() -> int:
    t0 = time.time()
    print(f"COMP_DIR = {COMP}", flush=True)
    Q2.mkdir(parents=True, exist_ok=True)

    Xdf = pd.read_csv(COMP / "data" / "processed" / "chem_log_noNAN.csv", index_col=0)
    d4 = pd.read_csv(RAW / "4.csv", index_col=0)
    assert list(Xdf.index) == list(d4.index), "行索引顺序不一致"
    dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    feats = list(Xdf.columns)
    X = Xdf.to_numpy(float)
    U = d4[dims].to_numpy(float)
    n, p = X.shape
    q_dims = len(dims)
    print(f"X {X.shape}  U {U.shape}", flush=True)

    th = pd.read_excel(RAW / "8.xlsx", sheet_name="Sensory thresholds")
    omap = th.set_index("field_name_R")["origin_paper"].to_dict()
    assert all(c in omap and not pd.isna(omap[c]) for c in feats), "有特征缺 origin_paper"
    origin = np.array([omap[c] for c in feats], dtype=object)

    # ---------------- 0) 分组：共线簇（复算 q2a 并对账）
    R = spearman_matrix(X)
    iu = np.triu_indices(p, 1)
    D = 1.0 - np.abs(R[iu])
    Zc = linkage(D, method="average")
    clu = fcluster(Zc, t=1.0 - RHO_CUT, criterion="distance")
    assert int(clu.max()) == N_CLU_Q2A, f"共线簇数与 q2a 不一致：{int(clu.max())} vs {N_CLU_Q2A}"
    clu_sizes = pd.Series(clu).value_counts().sort_index()
    org_sizes = pd.Series(origin).value_counts()
    print(f"\n[0/4] 共线簇 {int(clu.max())} 个（大小分布 {clu_sizes.value_counts().sort_index().to_dict()}）"
          f"；origin_paper {len(org_sizes)} 组", flush=True)

    # ---------------- 1) 随机基线（解析 + MC 交叉验证）
    def analytic_prob(sizes: pd.Series, k: int = TOP_K) -> float:
        from math import comb
        tot = comb(p, k)          # ★ 从 p=227 个**特征**里抽，不是从 n=250 个样本里抽
        return float(sum(comb(int(s), k) for s in sizes if s >= k) / tot)

    def mc_prob(labels: np.ndarray, k: int = TOP_K, draws: int = MC_DRAWS) -> tuple[float, dict]:
        rng = np.random.default_rng(SEED)
        hit = 0
        mult: dict = {}
        for _ in range(draws):
            pick = rng.choice(len(labels), size=k, replace=False)
            m = max_multiplicity(labels[pick])
            mult[m] = mult.get(m, 0) + 1
            if m == k:
                hit += 1
        return hit / draws, {k2: round(v / draws, 6) for k2, v in sorted(mult.items())}

    q_clu = analytic_prob(clu_sizes)
    q_org = analytic_prob(org_sizes)
    mc_clu, mc_clu_dist = mc_prob(clu)
    mc_org, mc_org_dist = mc_prob(origin)
    assert abs(mc_clu - q_clu) < 2e-5, f"共线簇基线解析/MC 不一致：{q_clu} vs {mc_clu}"
    assert abs(mc_org - q_org) < 0.01, f"origin 基线解析/MC 不一致：{q_org} vs {mc_org}"
    print(f"\n[1/4] 随机 Top-{TOP_K} 的「三连同组」基线")
    print(f"      共线簇  ：解析 {q_clu:.3e}  MC {mc_clu:.3e}   重数分布 {mc_clu_dist}")
    print(f"      origin ：解析 {q_org:.4f}  MC {mc_org:.4f}   重数分布 {mc_org_dist}")
    print(f"      ⇒ origin 基线高达 {q_org*100:.2f}%：Hops 组 90 个成员，随机抽 3 个也常三连同源")

    # ---------------- 2) 两个选择器出 Top-3（全样本）
    mu, sd = X.mean(0), X.std(0, ddof=0)
    sd[sd == 0] = 1.0
    Zs = (X - mu) / sd

    ridge_alpha = np.zeros(q_dims)
    beta_ridge = np.zeros((q_dims, p))
    beta_enet = np.zeros((q_dims, p))
    enet_alpha = np.zeros(q_dims)
    t1 = time.time()
    for j in range(q_dims):
        y = U[:, j]
        m = RidgeCV(alphas=ALPHAS_RIDGE, cv=5).fit(Zs, y)
        ridge_alpha[j] = float(m.alpha_)
        me = ElasticNetCV(l1_ratio=L1_RATIO, alphas=N_ALPHA_ENET, cv=5,
                          max_iter=5000, random_state=0, n_jobs=1).fit(Zs, y)
        enet_alpha[j] = float(me.alpha_)
        beta_enet[j] = me.coef_
    # Ridge 用各自 CV 选出的 α（逐维不同 ⇒ 不能一次解完，但 SVD 可复用一次）
    svd_full = ridge_svd(Zs)
    Uc = U - U.mean(0, keepdims=True)
    for j in range(q_dims):
        beta_ridge[j] = ridge_solve_svd(svd_full, Uc[:, [j]], ridge_alpha[j])[:, 0]
    print(f"\n[2/4] 全样本拟合完成（{time.time()-t1:.1f} s）"
          f"  Ridge α 中位 {np.median(ridge_alpha):.3g}  ENet α 中位 {np.median(enet_alpha):.3g}", flush=True)

    n_nz_enet = (np.abs(beta_enet) > 1e-12).sum(1)
    print(f"      ENet 非零个数：中位 {int(np.median(n_nz_enet))}  范围 [{n_nz_enet.min()}, {n_nz_enet.max()}]")
    print(f"      非零 < {TOP_K} 的维数：{int((n_nz_enet < TOP_K).sum())}（这些维的 Top-3 无定义，单列报告）")

    rows = []
    for j in range(q_dims):
        for sel, beta in (("Ridge", beta_ridge[j]), ("ENet", beta_enet[j])):
            nz = int((np.abs(beta) > 1e-12).sum())
            if sel == "ENet" and nz < TOP_K:
                rows.append({"维序": j + 1, "col_4csv": dims[j], "选择器": sel, "非零个数": nz,
                             "可评估": False, "top1": "", "top2": "", "top3": "",
                             "同簇重数": np.nan, "同源重数": np.nan,
                             "三连同簇": False, "三连同源": False,
                             "规则改否_簇": False, "规则改否_源": False,
                             "簇1": np.nan, "簇2": np.nan, "簇3": np.nan,
                             "源1": "", "源2": "", "源3": ""})
                continue
            top = topk_idx(beta, TOP_K)
            cl, og = clu[top], origin[top]
            rows.append({
                "维序": j + 1, "col_4csv": dims[j], "选择器": sel, "非零个数": nz, "可评估": True,
                "top1": feats[top[0]], "top2": feats[top[1]], "top3": feats[top[2]],
                "同簇重数": max_multiplicity(cl), "同源重数": max_multiplicity(og),
                "三连同簇": bool(max_multiplicity(cl) == TOP_K),
                "三连同源": bool(max_multiplicity(og) == TOP_K),
                "规则改否_簇": bool(rule_changes(top, clu)),
                "规则改否_源": bool(rule_changes(top, origin)),
                "簇1": int(cl[0]), "簇2": int(cl[1]), "簇3": int(cl[2]),
                "源1": og[0], "源2": og[1], "源3": og[2],
            })
    tab = pd.DataFrame(rows)
    tab.to_csv(OUT_CSV, index=False, encoding="utf-8")
    ev = tab[tab["可评估"]]
    n_ev = len(ev)
    print(f"\n[3/5] 占位诊断（{n_ev} 个 维×选择器 单元，长表已落盘）")

    summary = {}
    for sel in ("Ridge", "ENet"):
        s = ev[ev["选择器"] == sel]
        summary[sel] = {
            "单元数": int(len(s)),
            "同簇重数分布": {int(k): int(v) for k, v in s["同簇重数"].value_counts().sort_index().items()},
            "同源重数分布": {int(k): int(v) for k, v in s["同源重数"].value_counts().sort_index().items()},
            "三连同簇率": round(float(s["三连同簇"].mean()), 6),
            "三连同源率": round(float(s["三连同源"].mean()), 6),
            "规则改否_簇占比": round(float(s["规则改否_簇"].mean()), 6),
            "规则改否_源占比": round(float(s["规则改否_源"].mean()), 6),
            "同簇重数中位": int(np.median(s["同簇重数"])),
            "同源重数中位": int(np.median(s["同源重数"])),
        }
        print(f"      {sel}: 三连同簇 {summary[sel]['三连同簇率']*100:.1f}%  "
              f"三连同源 {summary[sel]['三连同源率']*100:.1f}%  "
              f"规则改否(簇/源) {summary[sel]['规则改否_簇占比']*100:.1f}% / "
              f"{summary[sel]['规则改否_源占比']*100:.1f}%")

    # ---------------- 4) 二项检验 + 裁决
    k_clu = int(ev["三连同簇"].sum())
    k_org = int(ev["三连同源"].sum())
    p_clu = float(binomtest(k_clu, n_ev, q_clu, alternative="greater").pvalue)
    p_org = float(binomtest(k_org, n_ev, q_org, alternative="greater").pvalue)
    rate_clu, rate_org = k_clu / n_ev, k_org / n_ev
    change_max = max(summary["Ridge"]["规则改否_簇占比"], summary["ENet"]["规则改否_簇占比"],
                     summary["Ridge"]["规则改否_源占比"], summary["ENet"]["规则改否_源占比"])
    print(f"\n[4/5] 二项检验（零假设 = 与随机 Top-3 同分布）")
    print(f"      共线簇 {k_clu}/{n_ev} = {rate_clu:.3e} vs 基线 {q_clu:.3e}   p = {p_clu:.4g}")
    print(f"      origin {k_org}/{n_ev} = {rate_org:.4f} vs 基线 {q_org:.4f}   p = {p_org:.4g}")

    if rate_clu <= J1_RATE_MAX and (rate_clu - q_clu) < J1_GAP_MAX:
        verdict = "统计去冗余不必要"
        detail = (f"三连同簇率 {rate_clu*100:.1f}% ≤ {J1_RATE_MAX*100:.0f}%，且与随机基线 "
                  f"{q_clu*100:.3f}% 几乎无差 ⇒ 227 列的共线结构稀薄（最大簇仅 5 个），"
                  f"「Top-3 被同一共线族占满」这个风险不存在，按共线簇去冗余是空转。")
    elif rate_org >= J2_RATIO_MIN * q_org and p_org < J2_P_MAX:
        verdict = "保留 origin_paper 去冗余（语义冗余真实存在）"
        detail = (f"三连同源率 {rate_org*100:.1f}% ≥ 2× 基线 {q_org*100:.2f}%，二项检验 "
                  f"p = {p_org:.3g} < {J2_P_MAX} ⇒ 尽管 ARI 仅 0.0016，origin_paper 仍捕捉到"
                  f"Top-3 的实际冗余，规则该留。")
    elif change_max < J3_CHANGE_MIN:
        verdict = "规则空转，删除"
        detail = (f"两组三连占满率均不显著（簇 p={p_clu:.3g}、源 p={p_org:.3g}），"
                  f"且规则最多改动 {change_max*100:.1f}% 的 Top-3 < {J3_CHANGE_MIN*100:.0f}% ⇒ "
                  f"写进论文只会增加噪声。")
    else:
        verdict = "未达任一判据，需人工裁决"
        detail = (f"簇 p={p_clu:.3g}（率 {rate_clu:.3e}）、源 p={p_org:.3g}（率 {rate_org:.4f}）、"
                  f"最大规则改动 {change_max*100:.1f}%，三条判据都未触发。")
    print(f"\n  ⇒ 裁决：{verdict}")

    # ---------------- 5) Bootstrap 稳定性（α 固定为全样本 CV 值）
    t2 = time.time()
    rng = np.random.default_rng(SEED)
    full_top = {j: topk_idx(beta_ridge[j], TOP_K) for j in range(q_dims)}
    retained = np.zeros((B_BOOT, q_dims), int)          # 每次重采样保留了全样本 Top-3 中的几个
    kept_member = np.zeros((B_BOOT, q_dims, TOP_K), bool)
    swap_clu = np.zeros((B_BOOT, q_dims, TOP_K), bool)  # 未保留者是否只是同簇换人
    for b in range(B_BOOT):
        idx = rng.choice(n, size=n, replace=True)
        Xb = X[idx]
        mu_b, sd_b = Xb.mean(0), Xb.std(0, ddof=0)
        sd_b[sd_b == 0] = 1.0
        Zb = (Xb - mu_b) / sd_b
        Ub = U[idx]
        Ubc = Ub - Ub.mean(0, keepdims=True)
        svd_b = ridge_svd(Zb)                      # ★ 每次重采样只分解一次
        for j in range(q_dims):
            bb = ridge_solve_svd(svd_b, Ubc[:, [j]], ridge_alpha[j])[:, 0]
            tb = topk_idx(bb, TOP_K)
            tbs = set(tb.tolist())
            retained[b, j] = sum(1 for f in full_top[j] if f in tbs)
            for ii, f in enumerate(full_top[j]):
                if f in tbs:
                    kept_member[b, j, ii] = True
                    continue
                swap_clu[b, j, ii] = any(clu[t] == clu[f] for t in tb)
    ret_rate = retained.mean() / TOP_K
    n_slots = int((TOP_K - retained).sum())        # 全部「未保留」的成员槽位
    swap_ratio = float(swap_clu.sum() / max(n_slots, 1))
    print(f"\n[5/5] Bootstrap（B={B_BOOT}，α 固定为全样本 CV 值，{time.time()-t2:.1f} s）")
    print(f"      Top-3 成员平均留存率 = {ret_rate:.4f}")
    for kk in range(TOP_K + 1):
        print(f"      保留 {kk}/3 的占比 = {float((retained == kk).mean()):.4f}")
    print(f"      「同簇换人」占未保留槽位比例 = {swap_ratio:.4f}"
          f"（{int(swap_clu.sum())} / {n_slots}）")

    # 第 3 名与第 4 名的可分性：若差距远小于抽样波动，Top-3 的"第 3 个"本身就是任意的
    gap34 = []
    for j in range(q_dims):
        ab = np.sort(np.abs(beta_ridge[j]))[::-1]
        gap34.append(float(ab[TOP_K - 1] - ab[TOP_K]) / max(float(ab[TOP_K - 1]), 1e-12))
    gap34 = np.array(gap34)
    print(f"      第3↔第4名 |β| 相对差：中位 {np.median(gap34)*100:.2f}%  "
          f"P25 {np.percentile(gap34,25)*100:.2f}%  P75 {np.percentile(gap34,75)*100:.2f}%")
    print(f"      相对差 < 5% 的维数 = {int((gap34 < 0.05).sum())}/{q_dims}"
          f"（这些维的第 3 个在抽样噪声内不可分辨）")

    stab = pd.DataFrame({
        "维序": [j + 1 for j in range(q_dims) for _ in range(TOP_K)],
        "col_4csv": [dims[j] for j in range(q_dims) for _ in range(TOP_K)],
        "全样本Top3成员": [int(full_top[j][i]) for j in range(q_dims) for i in range(TOP_K)],
        "特征名": [feats[int(full_top[j][i])] for j in range(q_dims) for i in range(TOP_K)],
        "共线簇": [int(clu[int(full_top[j][i])]) for j in range(q_dims) for i in range(TOP_K)],
        "bootstrap留存率": [float(kept_member[:, j, i].mean()) for j in range(q_dims) for i in range(TOP_K)],
        "同簇换人占比": [float(swap_clu[:, j, i].mean()) for j in range(q_dims) for i in range(TOP_K)],
    })
    stab.to_csv(OUT_STAB, index=False, encoding="utf-8")

    out = {
        "_meta": {
            "输入": "chem_log_noNAN.csv（250×227，log10 域）+ 4.csv 的 50 维 u",
            "分组1_共线簇": f"|ρ| ≥ {RHO_CUT}，average linkage on 1−|ρ|，复算并与 q2a 对账 {N_CLU_Q2A} 簇",
            "分组2_origin_paper": "附件 8 Sensory thresholds.origin_paper（7 组）",
            "选择器": {"Ridge": f"RidgeCV(alpha∈logspace(-1,3,20), cv=5)，β 取闭式解",
                       "ENet": f"ElasticNetCV(l1_ratio={L1_RATIO}, alphas={N_ALPHA_ENET}, cv=5)"},
            "bootstrap": f"B={B_BOOT}，α 固定为全样本 CV 值（只测排序抽样波动，不含 α 选择波动）",
            "口径声明": "不使用任何外部化学分类（附件未提供），判定只依赖共线簇与 origin_paper",
            "判据": {"J1": f"三连同簇率 ≤ {J1_RATE_MAX} 且 与基线差 < {J1_GAP_MAX}",
                     "J2": f"origin 率 ≥ {J2_RATIO_MIN}× 基线 且 二项 p < {J2_P_MAX}",
                     "J3": f"规则改动占比 < {J3_CHANGE_MIN}"},
        },
        "随机基线": {
            "共线簇_解析": q_clu, "共线簇_MC": mc_clu, "共线簇_重数分布": mc_clu_dist,
            "origin_解析": q_org, "origin_MC": mc_org, "origin_重数分布": mc_org_dist,
            "说明": "共线簇最大 5 个成员 ⇒ 基线 5.2e-6；origin 的 Hops 有 90 个 ⇒ 基线 10.5%",
        },
        "各选择器": summary,
        "检验": {"三连同簇_k": k_clu, "三连同簇率": rate_clu, "三连同簇_p": p_clu,
                 "三连同源_k": k_org, "三连同源率": rate_org, "三连同源_p": p_org,
                 "单元数": n_ev},
        "ENet非零": {"中位": int(np.median(n_nz_enet)), "最小": int(n_nz_enet.min()),
                     "最大": int(n_nz_enet.max()), "不足Top3的维数": int((n_nz_enet < TOP_K).sum())},
        "bootstrap": {
            "B": B_BOOT,
            "Top3成员平均留存率": round(float(ret_rate), 6),
            "保留k个的占比": {int(k): round(float((retained == k).mean()), 6) for k in range(TOP_K + 1)},
            "同簇换人槽位数": int(swap_clu.sum()),
            "未保留槽位总数": n_slots,
            "同簇换人占未保留槽位比例": round(swap_ratio, 6),
            "第3与第4名|β|相对差_中位": round(float(np.median(gap34)), 6),
            "第3与第4名|β|相对差_P25": round(float(np.percentile(gap34, 25)), 6),
            "第3与第4名|β|相对差_P75": round(float(np.percentile(gap34, 75)), 6),
            "相对差小于5%的维数": int((gap34 < 0.05).sum()),
        },
        "裁决": verdict,
        "裁决依据": detail,
        "耗时秒": round(time.time() - t0, 1),
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n已落盘：{OUT_CSV.name} / {OUT_STAB.name} / {OUT_JSON.name}")
    print(f"总耗时 {time.time()-t0:.1f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
