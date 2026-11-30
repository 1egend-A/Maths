# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-23）辅助生成；口径、判据与数值结论由参赛队复核。
"""缺口 2 的地基：227 个化合物之间的真实共线结构，以及它与 origin_paper 分组的一致性

为什么必须先测这个
------------------
「Q2 去冗余：同一 origin_paper 组内最多取 2 个」这条规则，隐含了两个未经检验的前提：
  (P1) origin_paper 分组对应真实的共线结构（同组 = 化学上同族 = 数值上共线）；
  (P2) 强共线下 Top-3 会被同一族占满，所以需要一条规则去压。
若 (P1) 不成立，规则压错了对象；若 (P2) 不成立，规则是多余的。

★ 同时修正一处被误用的口径（本轮自查发现）
`theory.md` §8.5 的 **λmax/λ+ = 8.52**（λ+ 为 Marchenko–Pastur 噪声上界）衡量的是
**信噪比**，说明存在真实低秩结构——**不是条件数**。我在 model_plan 与工作报告 17/18 里
把它当成「列间强共线」的证据引用，是错的。真正的病态度是 **λmax/λmin**，本脚本一并给出，
并把两者分开标注，避免再次混用。
★ 另一处待核实：工作报告 17 写的「萜烯 8 个成员同进同出」，全项目无任何产物支持。
本脚本用关键词标注数一遍并向，若数量与 8 相差很远，须在该报告处更正。

口径纪律
--------
所有**判定**只用两类附件内信息：① 227 列数据自身算出的共线簇；② 附件 8 的 `origin_paper`。
「萜烯 / 倍半萜」等**外部化学分类只作解释性标注**（关键词启发式，附件未提供），
单独成列、不参与任何判定。

判据
----
- `origin_paper 与共线簇一致` ⟺ 调整 Rand 指数 ≥ 0.3 **且** 最大簇内来自单一 origin 组的
  成员 ≥ 3。达不到就写「origin_paper 分组不等于共线结构，去冗余须按数据簇而非元数据组」。
- `Top-3 会被同族占满` 需在 q2b 里由实测占位率回答，本脚本只提供簇结构。
"""

from __future__ import annotations

import json
import sys
import time
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform
from sklearn.metrics import adjusted_rand_score

RHO_CUT = 0.85        # 共线簇的切分阈值（|ρ| ≥ 0.85 视为同一簇）
N_JOBS = 6

# ★ 外部化学分类（关键词启发式，**附件未提供**，仅供论文解释段使用，不参与判定）
TERPENE_KEYS = [
    "phellandrene", "limonene", "eucalyptol", "ocimene", "terpinolene", "linalool",
    "terpinen", "terpineol", "camphor", "isoborneol", "nerol", "geraniol", "citronellol",
    "myrcene", "pinene", "car.3.en.2.one", "ionone", "damascenone", "cyclohomocitral",
    "humulene", "caryophyllene", "farnesene", "farnesol", "farnesal", "nerolidol",
    "germacrene", "valencene", "calacorene", "spathulenol", "eudesmol", "muurolol",
    "cadinol", "cadalene", "cubenol", "aromadendrene", "manool", "ambroxide",
    "geranyl.linalool", "farnesoate", "humulene.epoxide", "apofarnesal",
]


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
Q2 = COMP / "证据" / "Q2"
OUT_JSON = Q2 / "共线结构.json"
OUT_CLU = Q2 / "共线簇.csv"
OUT_PAIR = Q2 / "高相关对.csv"


def spearman_matrix(X: np.ndarray) -> np.ndarray:
    """列秩变换后取 Pearson ⇒ 精确等于 Spearman（比 scipy 逐对算快一个量级）。"""
    r = np.apply_along_axis(lambda v: pd.Series(v).rank().to_numpy(), 0, X)
    r = r - r.mean(0)
    r /= np.sqrt((r * r).sum(0))
    return r.T @ r


def main() -> int:
    t0 = time.time()
    print(f"COMP_DIR = {COMP}", flush=True)
    Q2.mkdir(parents=True, exist_ok=True)

    Xdf = pd.read_csv(COMP / "data" / "processed" / "chem_log_noNAN.csv", index_col=0)
    feats = list(Xdf.columns)
    X = Xdf.to_numpy(float)
    n, p = X.shape
    print(f"X {X.shape}", flush=True)

    th = pd.read_excel(RAW / "8.xlsx", sheet_name="Sensory thresholds")
    omap = th.set_index("field_name_R")["origin_paper"].to_dict()
    assert all(c in omap and not pd.isna(omap[c]) for c in feats), "有特征缺 origin_paper"
    origin = np.array([omap[c] for c in feats], dtype=object)

    # ---------------- 1) 相关系数谱：把「信噪比」与「病态度」分开
    R = spearman_matrix(X)
    assert np.allclose(R, R.T, atol=1e-10), "相关矩阵不对称"
    assert np.allclose(np.diag(R), 1.0, atol=1e-10), "相关矩阵对角不为 1"

    ev = np.linalg.eigvalsh(R)
    lam_max, lam_min = float(ev.max()), float(ev.min())
    lam_plus = float((1.0 + np.sqrt(p / n)) ** 2)      # Marchenko–Pastur 上界
    cond = lam_max / max(lam_min, 1e-300)
    n_signal = int((ev > lam_plus).sum())
    print(f"\n[1/4] 谱：λmax={lam_max:.4f}  λmin={lam_min:.3e}  条件数 λmax/λmin={cond:.4e}")
    print(f"      MP 上界 λ+={lam_plus:.4f} ⇒ λmax/λ+={lam_max/lam_plus:.3f}（**信噪比，非条件数**）")
    print(f"      超界特征值个数（信号方向下界）={n_signal}")

    # ---------------- 2) 逐对 |ρ|
    iu = np.triu_indices(p, 1)
    absr = np.abs(R[iu])
    qs = {f"P{q}": round(float(np.percentile(absr, q)), 6) for q in (50, 75, 90, 95, 99, 99.9)}
    n_pairs = int(len(absr))
    counts = {f"{t:.2f}": int((absr >= t).sum()) for t in (0.7, 0.8, 0.85, 0.9, 0.95, 0.99)}
    print(f"\n[2/4] 逐对 |ρ|（{n_pairs} 对）：{qs}")
    print(f"      超过阈值对数：{counts}")
    assert counts["0.85"] > 0, "无一对 |ρ| ≥ 0.85 ⇒ 「强共线」前提不成立，整个去冗余讨论失去对象"

    # ---------------- 3) 共线簇（数据驱动，average linkage on 1−|ρ|）
    D = 1.0 - absr
    Z = linkage(D, method="average")
    lab = fcluster(Z, t=1.0 - RHO_CUT, criterion="distance")
    n_clu = int(lab.max())
    sizes = pd.Series(lab).value_counts()
    print(f"\n[3/4] 共线簇（|ρ| ≥ {RHO_CUT} 同簇，average linkage）：{n_clu} 簇")
    print(f"      簇大小分布：{sizes.value_counts().sort_index().to_dict()}")
    print(f"      最大簇 {int(sizes.iloc[0])} 个成员")

    # 萜烯标注（外部启发式，只作解释）
    is_terp = np.array([any(k in c for k in TERPENE_KEYS) for c in feats])
    print(f"      关键词命中「萜类/萜烯衍生物」{int(is_terp.sum())} 个（外部启发式标注，非附件口径）")

    rows = []
    for g in range(1, n_clu + 1):
        m = np.where(lab == g)[0]
        if len(m) < 2:
            continue
        sub = R[np.ix_(m, m)]
        np.fill_diagonal(sub, np.nan)
        org = pd.Series(origin[m]).value_counts()
        rows.append({
            "簇": g, "成员数": len(m),
            "最小簇内ρ": round(float(np.nanmin(sub)), 4),
            "中位簇内ρ": round(float(np.nanmedian(sub)), 4),
            "主导来源": str(org.index[0]), "主导来源占比": round(float(org.iloc[0] / len(m)), 4),
            "来源种类数": int(len(org)),
            "萜类占比": round(float(is_terp[m].mean()), 4),
            "成员": ";".join(feats[i] for i in m[:12]) + ("…" if len(m) > 12 else ""),
        })
    tcl = pd.DataFrame(rows).sort_values("成员数", ascending=False)
    tcl.to_csv(OUT_CLU, index=False, encoding="utf-8")

    pairs = [(feats[a], feats[b], float(R[a, b])) for a, b in zip(*iu) if abs(R[a, b]) >= 0.9]
    pairs.sort(key=lambda x: -abs(x[2]))
    pd.DataFrame(pairs, columns=["A", "B", "rho"]).to_csv(OUT_PAIR, index=False, encoding="utf-8")

    # ---------------- 4) origin_paper 分组 vs 共线簇
    glab, guniq = pd.factorize(origin)
    ari = float(adjusted_rand_score(glab, lab))
    # 每个 origin 组横跨几个簇；每个簇内单一 origin 组的最大成员数
    span = {}
    for g, name in enumerate(guniq):
        m = np.where(glab == g)[0]
        span[str(name)] = {"成员数": int(len(m)), "横跨簇数": int(len(np.unique(lab[m]))),
                           "最大单簇占比": round(float(pd.Series(lab[m]).value_counts().iloc[0] / len(m)), 4)}
    max_same_org_in_cluster = 0
    detail = None
    for g in range(1, n_clu + 1):
        m = np.where(lab == g)[0]
        if len(m) < 2:
            continue
        vc = pd.Series(origin[m]).value_counts()
        if int(vc.iloc[0]) > max_same_org_in_cluster:
            max_same_org_in_cluster = int(vc.iloc[0])
            detail = {"簇": g, "来源": str(vc.index[0]), "同源成员数": int(vc.iloc[0]),
                      "簇大小": int(len(m)), "成员": [feats[i] for i in m]}
    print(f"\n[4/4] origin_paper 分组 vs 共线簇：调整 Rand 指数 ARI = {ari:.4f}")
    for k, v in span.items():
        print(f"      {k:<28} n={v['成员数']:<3} 横跨 {v['横跨簇数']:<2} 簇  最大单簇占比 {v['最大单簇占比']:.2f}")
    print(f"      最大「同一 origin 组落在同一簇」成员数 = {max_same_org_in_cluster}"
          f"（{detail['来源'] if detail else '-'}，簇大小 {detail['簇大小'] if detail else '-'}）")
    if detail:
        print(f"        成员：{detail['成员']}")

    consistent = (ari >= 0.30) and (max_same_org_in_cluster >= 3)
    print(f"\n  判定：origin_paper 分组{'对应' if consistent else '**不等于**'}共线结构"
          f"（需 ARI≥0.30 且 同组同簇≥3；实测 {ari:.3f} / {max_same_org_in_cluster}）")

    summary = {
        "_meta": {
            "输入": "chem_log_noNAN.csv（250×227，log10 域）",
            "共线簇切分": f"average linkage on 1-|ρ|，t={1-RHO_CUT}（即 |ρ|≥{RHO_CUT} 同簇）",
            "外部标注声明": "「萜类」列为关键词启发式标注，附件未提供该分类，**不参与任何判定**",
            "口径修正": "λmax/λ+ 是信噪比（λ+ 为 MP 上界），不是条件数；病态度看 λmax/λmin",
        },
        "谱": {"λmax": round(lam_max, 6), "λmin": lam_min, "条件数_λmax_λmin": cond,
               "λ+_MP上界": round(lam_plus, 6), "λmax_λ+_信噪比": round(lam_max / lam_plus, 6),
               "超界特征值个数": n_signal, "迹": round(float(ev.sum()), 6)},
        "逐对相关": {"对数": n_pairs, "分位": qs, "超阈值对数": counts},
        "共线簇": {"簇数": n_clu, "最大簇成员数": int(sizes.iloc[0]),
                 "簇大小分布": {str(k): int(v) for k, v in sizes.value_counts().sort_index().items()},
                 "萜类命中数_外部启发式": int(is_terp.sum())},
        "按origin分组的簇跨度": span,
        "最大同源同簇": detail,
        "调整Rand指数": round(ari, 6),
        "origin分组对应共线结构": bool(consistent),
    }
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n写出 {OUT_CLU.name}、{OUT_PAIR.name}（{len(pairs)} 对 |ρ|≥0.9）、{OUT_JSON.name}")
    print(f"总耗时 {time.time()-t0:.1f}s")

    print("\n=== 成员数 ≥4 的共线簇 ===")
    for _, r in tcl[tcl["成员数"] >= 4].iterrows():
        print(f"  簇{r['簇']:<3} n={r['成员数']:<3} 中位ρ={r['中位簇内ρ']:+.3f} "
              f"主导={r['主导来源']}({r['主导来源占比']:.0%}) 萜类{r['萜类占比']:.0%}  {r['成员']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
