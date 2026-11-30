# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""T4.2·D3/D4/D5：把赛题验收项 ①② 与「必须报的三组数」之一落成可登记产物

为什么要有这个脚本
------------------
`M1M3_逐维指标.csv`、`分级层指标.csv`、`零信息基线.csv` 三张表里**早就有** R²、RMSE、
相邻一档准确率、分级分布的逐维数字，但都是 **CSV**，而护照 `mmops reconcile` 的
`json_path` 只能按 `.` 分段读 JSON ⇒ 这三项一个条目也登不上（实测登记 0 条）。
本节只做一件事：**把已有的数按章节需要的口径汇总成 JSON**。

**只读物资产物、不重跑模型、不改任何现役数值。**

三项口径（每条都已在正文对齐过一次，不许改）
--------------------------------------------
- **D3 R²**：`1 − SS_res/SS_tot`，在 `4.csv` 原值 `u` 上算。R² 对 `y` 的线性变换不变
  （分子分母同乘常数），故与档位尺度上的值**逐位相同**，无需换算。
  零信息基线（全列均值）的 R² **恒等于 0**——这是恒等式不是估计值，所以「R²>0」才叫
  「优于均值」，不存在「基线 R²≈0.02」这种说法。
- **D3 RMSE**：`rmse_级 = rmse_u / k*`，`k* = max_j(跨度_j)/6 = 1.073483` 是**数据集级统一
  1 档宽度**，与 q1d 的档位映射 `grade = clip(rint((u−u_min)/k*), 0, 6)` 是同一把尺子。
  ⇒ 模型与基线**必须同口径**才可比；直接报 `rmse_u` 会因为没有物理单位而失去意义。
- **D4 相邻一档**：`|预测档 − 真档| ≤ 1` 的比例，主口径 `L_线性反解`（方案 III）。
  基线 `B1_adj` = 常数分级器（全判众数档）的同口径值。

一个必须写进正文的坏消息（不是 bug，是数据的性质）
--------------------------------------------------
**相邻一档准确率在本数据上已饱和**：模型中位 0.9900、常数基线 0.9760，只差 1.2pp，
50 维里有 12 维**不优于**基线。根因是 `k*` 取「50 维最大极差/6」⇒ 极差小的维被压进
2–4 档，档位只剩三档时「猜中间」几乎必然落在 ±1 内。
⇒ 该指标**只能报、不能判**。这与 `problem.md` §六·三「主指标用 Spearman + 相邻一档」
的**建议**冲突，冲突以数据为准，并在正文显式说明理由（诚实纪律：不因为赛题建议了
就把它当判据用）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

OUTDIR_REL = Path("证据") / "Q1"
OUT_JSON = "q1i_验收项汇总.json"
OUT_CSV = "q1i_验收项逐维.csv"

K_STAR = 1.073483  # 与 q1c/q1d 的 _meta.k_star 一致；此处只用于断言，不参与计算


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录（缺 data/raw/附件）")


def _agg(x: np.ndarray) -> dict:
    """五数概括；键名不含点（护照 json_path 按 '.' 分段）。"""
    x = np.asarray(x, float)
    return {
        "中位": round(float(np.median(x)), 6),
        "均值": round(float(x.mean()), 6),
        "Q25": round(float(np.percentile(x, 25)), 6),
        "Q75": round(float(np.percentile(x, 75)), 6),
        "最小": round(float(x.min()), 6),
        "最大": round(float(x.max()), 6),
    }


def main() -> int:
    comp = _find_comp_dir()
    print(f"COMP_DIR = {comp}", flush=True)
    q1 = comp / OUTDIR_REL

    # ---------------------------------------------------------------- 读三张表
    per_dim = pd.read_csv(q1 / "M1M3_逐维指标.csv", encoding="utf-8")
    grade = pd.read_csv(q1 / "分级层指标.csv", encoding="utf-8")
    base = pd.read_csv(q1 / "零信息基线.csv", encoding="utf-8")

    m = per_dim[per_dim["配置"] == "M1_k50"].copy()
    assert len(m) == 50, f"M1_k50 应有 50 行，实得 {len(m)}"
    assert len(grade) == 50, f"分级层应有 50 维，实得 {len(grade)}"
    assert len(base) == 50, f"零信息基线应有 50 维，实得 {len(base)}"
    dims = list(m["col_4csv"])
    assert dims == list(grade["col_4csv"]) == list(base["col_4csv"]), "三张表的维度顺序不一致"

    # ---------------------------------------------------------------- D3
    r2 = m["r2_中位"].to_numpy(float)
    rmse_ge = m["rmse_级"].to_numpy(float)
    mae_ge = m["mae_级"].to_numpy(float)
    rmse_u = m["rmse_u"].to_numpy(float)

    # 断言：rmse_级 与 rmse_u/k* 一致（同一把尺子；差 >1e-6 即口径漂移）
    drift = np.abs(rmse_ge - rmse_u / K_STAR).max()
    assert drift < 1e-5, f"rmse_级 与 rmse_u/k* 不一致（最大差 {drift:.2e}），口径已漂移"

    # 基线同口径：B0_rmse_u / k*
    base_rmse_u = base["B0_rmse_u"].to_numpy(float)
    base_rmse_ge = base_rmse_u / K_STAR
    base_mae_ge = base["B0_mae_u"].to_numpy(float) / K_STAR

    n_r2_pos = int((r2 > 0).sum())
    n_r2_neg = int((r2 < 0).sum())
    assert n_r2_pos + n_r2_neg == 50, "R² 有恰好为 0 的维（不预期），请人工核"

    d3 = {
        "配置": "M1_k50（折内 Spearman 筛 top-50 + RidgeCV）",
        "CV": "RepeatedKFold 5 折 × 5 重复，seed=42",
        "指标位置": "每维取 5 次重复的中位数",
        "r2_中位": round(float(np.median(r2)), 6),
        "r2_Q25": round(float(np.percentile(r2, 25)), 6),
        "r2_Q75": round(float(np.percentile(r2, 75)), 6),
        "r2_最小": round(float(r2.min()), 6),
        "r2_最大": round(float(r2.max()), 6),
        "r2_基线": 0.0,
        "r2_优于基线维数": n_r2_pos,
        "r2_劣于基线维数": n_r2_neg,
        "r2_基线说明": "全列均值预测的 R² 恒等于 0（恒等式，非估计值）",
        "rmse_档_中位": round(float(np.median(rmse_ge)), 6),
        "rmse_档_基线中位": round(float(np.median(base_rmse_ge)), 6),
        "rmse_档_改善中位": round(float(np.median(base_rmse_ge - rmse_ge)), 6),
        "rmse_档_中位之差": round(float(np.median(base_rmse_ge) - np.median(rmse_ge)), 6),
        "mae_档_中位": round(float(np.median(mae_ge)), 6),
        "mae_档_基线中位": round(float(np.median(base_mae_ge)), 6),
        "档宽_k_star": K_STAR,
        "尺度换算": "rmse_档 = rmse_u / k*；k* 为数据集级统一 1 档宽度",
    }
    # 改善量分布右偏（均值 > 中位）⇒ 两个口径都要给，且必须注明是哪一个：
    #   rmse_档_改善中位 = 逐维配对差再取中位（推荐，配对比较）
    #   rmse_档_中位之差 = 两个中位数相减（仅供参考，会被少数改善极大的维拉高）
    rel = (base_rmse_ge - rmse_ge) / base_rmse_ge
    d3["rmse_相对改善中位"] = round(float(np.median(rel)), 6)
    d3["rmse_改善维数"] = int((base_rmse_ge > rmse_ge).sum())
    assert 0 < d3["rmse_档_基线中位"] < 1.5, "基线档位 RMSE 越界（应≈1 档）"
    # 同源锚定：R²<0 与 RMSE 劣于基线必须是同一批维（两者是单调对应，不是两个独立结论）
    s_r2 = set(np.array(dims)[r2 < 0])
    s_rm = set(np.array(dims)[base_rmse_ge <= rmse_ge])
    assert s_r2 == s_rm, f"R²<0 与 RMSE 劣于基线的维集合不重合：{s_r2} vs {s_rm}"

    # ---------------------------------------------------------------- D4
    adj = grade["L_邻档_描述"].to_numpy(float)
    b_adj = base["B1_adj"].to_numpy(float)
    d_adj = adj - b_adj
    d4 = {
        "口径": "L_线性反解（方案 III），|预测档 − 真档| ≤ 1",
        "模型_中位": round(float(np.median(adj)), 6),
        "基线_中位": round(float(np.median(b_adj)), 6),
        "差_中位": round(float(np.median(d_adj)), 6),
        "优于基线维数": int((d_adj > 1e-9).sum()),
        "持平维数": int((np.abs(d_adj) <= 1e-9).sum()),
        "劣于基线维数": int((d_adj < -1e-9).sum()),
        "上限": 1.0,
        "可用空间_pp": round(float((1.0 - np.median(b_adj)) * 100), 2),
        "判定": "只报不判（已饱和：基线 97.6%，可用空间仅 2.4pp）",
    }
    assert adj.min() > 0.5 and adj.max() <= 1.0, "邻档准确率越界"
    assert d4["优于基线维数"] + d4["持平维数"] + d4["劣于基线维数"] == 50

    # ---------------------------------------------------------------- D5
    # 分级分布：50 维 × 250 样本 = 12500 格，从 零信息基线.csv 的 档0..档6 列求和
    cnt_cols = [f"档{k}" for k in range(7)]
    tot = base[cnt_cols].to_numpy(int).sum(axis=0)
    n_cell = int(tot.sum())
    assert n_cell == 12500, f"分级格数应为 12500，实得 {n_cell}"
    share = tot / n_cell
    d5 = {
        "样本格数": n_cell,
        "档0格数": int(tot[0]),
        "档1格数": int(tot[1]),
        "档2格数": int(tot[2]),
        "档3格数": int(tot[3]),
        "档4及以上格数": int(tot[4:].sum()),
        "档0占比": round(float(share[0]), 6),
        "档1占比": round(float(share[1]), 6),
        "档2占比": round(float(share[2]), 6),
        "档3占比": round(float(share[3]), 6),
        "档4及以上占比": round(float(share[4:].sum()), 6),
        "0到2档覆盖率": round(float(share[:3].sum()), 6),
        "说明": "0–2 三分类覆盖绝大多数格；整体 acc 被 0/1 档主导，须同时报三分类准确率",
    }
    assert abs(d5["0到2档覆盖率"] - (1 - d5["档4及以上占比"] - d5["档3占比"])) < 1e-9
    # 与 state/problem.md §六·一 的引用值对账：0–2 覆盖 97.3% 已核。
    # ≥4 档：problem.md v1.4（2026-10-25 09:44）已把原文的 0.24% 更正为 0.232%（29/12500 格）。
    # 断言随之收紧到真值 —— 原容差 1.5e-4 会把 0.00232 与 0.0024 一起放过，等于没判。
    assert abs(d5["0到2档覆盖率"] - 0.9729) < 5e-4, "0–2 覆盖率与 problem.md 的 97.3% 已脱钩"
    assert abs(d5["档4及以上占比"] - 0.00232) < 5e-9, \
        "≥4 档占比应为 29/12500 = 0.00232（problem.md v1.4）"

    # ---------------------------------------------------------------- 落盘
    out = {
        "_meta": {
            "用途": "赛题 §四·一 验收 ①②（③见 q1j）+ §六·一 必须报的三组数之一",
            "源产物": [
                "证据/Q1/M1M3_逐维指标.csv（配置 M1_k50）",
                "证据/Q1/分级层指标.csv",
                "证据/Q1/零信息基线.csv",
            ],
            "性质": "汇总既有值，不重跑模型、不改现役数值",
            "幂等": "不含时间戳，重跑逐字节相同",
        },
        "D3_R2与RMSE": d3,
        "D4_相邻一档": d4,
        "D5_分级分布": d5,
    }
    pj = q1 / OUT_JSON
    pj.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 逐维明细（可追溯：每个汇总量都能回到 50 个维）
    detail = pd.DataFrame({
        "col_4csv": dims,
        "r2": np.round(r2, 6),
        "rmse_档": np.round(rmse_ge, 6),
        "rmse_档_基线": np.round(base_rmse_ge, 6),
        "rmse_档_改善": np.round(base_rmse_ge - rmse_ge, 6),
        "mae_档": np.round(mae_ge, 6),
        "邻档": np.round(adj, 6),
        "邻档_基线": np.round(b_adj, 6),
        "邻档_差": np.round(d_adj, 6),
        "真值众数档": grade["真值众数档"].to_numpy(int),
    })
    pc = q1 / OUT_CSV
    detail.to_csv(pc, index=False, encoding="utf-8")

    # ---------------------------------------------------------------- 终端
    print(f"\n[D3 R²]  中位 {d3['r2_中位']:.4f}（Q25 {d3['r2_Q25']:.4f} / Q75 {d3['r2_Q75']:.4f}）"
          f"｜基线 0 ⇒ 优于 {n_r2_pos}/50 维，劣于 {n_r2_neg} 维")
    print(f"[D3 RMSE] 模型 {d3['rmse_档_中位']:.4f} 档 vs 基线 {d3['rmse_档_基线中位']:.4f} 档"
          f"｜配对差中位 {d3['rmse_档_改善中位']:.4f} 档（相对 {d3['rmse_相对改善中位']*100:.1f}%），"
          f"改善 {d3['rmse_改善维数']}/50 维")
    print(f"[D4 邻档] 模型 {d4['模型_中位']:.4f} vs 基线 {d4['基线_中位']:.4f}"
          f"＝差 {d4['差_中位']*100:+.1f}pp｜优 {d4['优于基线维数']} / 平 {d4['持平维数']} / 劣 {d4['劣于基线维数']}")
    print(f"[D5 分布] 0档 {d5['档0占比']*100:.1f}% / 1档 {d5['档1占比']*100:.1f}% / "
          f"2档 {d5['档2占比']*100:.1f}% / 3档 {d5['档3占比']*100:.1f}% / ≥4档 {d5['档4及以上占比']*100:.2f}%"
          f"｜0–2 覆盖 {d5['0到2档覆盖率']*100:.1f}%")
    print(f"\n[写] {pj.relative_to(comp)}  {pj.stat().st_size} B")
    print(f"[写] {pc.relative_to(comp)}  {len(detail)} 行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
