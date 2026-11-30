# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-23）辅助生成；口径、判据与数值结论由参赛队复核。
"""T1.1 两条零信息基线：常数回归器 + 常数分级器

任务定义（state/model_plan.md v1.1 §3.1）
----------------------------------------
目的：给后面所有模型一个**必须打败的对照下界**。没有这个下界，
"ρ=0.3 算不算做成"是无法回答的。

产出：`证据/Q1/零信息基线.csv`（50 行 + 汇总）、`证据/Q1/零信息基线.json`

两条基线
--------
- **B0 常数回归器**：逐维预测训练折均值（全样本口径即列均值）。给 MAE / RMSE。
  Spearman ρ 对常数**无定义**（无秩变化），本表记 `null`，并在汇总里约定
  "模型 ρ 的对照下界 = 0"。
- **B1 常数分级器**：逐维预测众数档；同时报"全判 1 档"变体（这是最容易被误当成
  有信息的退化解，因为 1 档正好是量表中间值）。

三条口径都报：准确率 / 相邻一档准确率 / 二次加权 κ（QWK）+ 三分类 macro-F1。

★ 一个必须写在前面的事实
------------------------
基线在**全样本**上取最优常数（众数、均值），这是对基线**最有利**的口径：
真实 CV 下常数基线只能更差。所以"模型在 CV 里打败了这张表的基线"是**更强**的结论，
不是更弱。

★ 本任务顺带暴露的一个问题（写进 JSON 的 flags）
------------------------------------------------
"相邻一档准确率"的零信息基线**中位已达 97.6%、最低 87.6%**（因为分级分布退化成
0/1/2 三档为主，众数±1 几乎覆盖全部样本）。这意味着该指标**几乎不具判别力**：
任何模型都能拿到 ~97%，拿不到才说明崩了。故本表给它打 `饱和` 标记，
判定时应改用"相对基线的增量"或 QWK，不能直接比绝对值。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score, f1_score


# ---------------------------------------------------------------- 路径
def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录（缺 data/raw/附件）")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
OUTDIR = COMP / "证据" / "Q1"
OUT_CSV = OUTDIR / "零信息基线.csv"
OUT_JSON = OUTDIR / "零信息基线.json"

# 方案 III：单一 k*，由全局最大跨度除以 6 定
# 依据 theory.md A2 + 论文 Methods「7-point scale」
K_MODE = "方案III"
GRADES = list(range(7))


def reconstruct(u: np.ndarray) -> tuple[np.ndarray, float]:
    """u(250×50) → y(0–6)，按列去最小值再除 k*。"""
    u_min = u.min(axis=0)
    span = u.max(axis=0) - u.min(axis=0)
    k = float(span.max() / 6.0)
    return (u - u_min) / k, k


def grade_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """分级指标：准确率 / 相邻一档 / QWK / 三分类 macro-F1。"""
    acc = float(np.mean(y_true == y_pred))
    adj = float(np.mean(np.abs(y_true - y_pred) <= 1))
    try:
        qwk = float(cohen_kappa_score(y_true, y_pred, weights="quadratic", labels=GRADES))
    except ValueError:
        qwk = float("nan")
    t3 = np.minimum(y_true, 2)
    p3 = np.minimum(y_pred, 2)
    f1m = float(f1_score(t3, p3, labels=[0, 1, 2], average="macro", zero_division=0))
    return {"acc": acc, "adj": adj, "qwk": qwk, "f1_macro": f1m}


def main() -> int:
    print(f"COMP_DIR = {COMP}\n")

    d4 = pd.read_csv(RAW / "4.csv", index_col=0)
    dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    assert len(dims) == 50, f"维度应为 50，实得 {len(dims)}"

    U = d4[dims].to_numpy(float)
    assert np.isfinite(U).all(), "4.csv 的 50 维存在缺失，与既往结论不符"

    Y, K = reconstruct(U)
    assert abs(Y.min()) < 1e-12 and abs(Y.max() - 6.0) < 1e-9, \
        f"重构后应落在 [0,6]，实得 [{Y.min():.6f}, {Y.max():.6f}]"
    G = np.rint(Y).astype(int)
    assert G.min() == 0 and G.max() == 6, f"分级应覆盖 0–6，实得 [{G.min()}, {G.max()}]"
    print(f"k* = {K:.6f}（= 全局最大跨度 / 6）；重构后 y ∈ [{Y.min():.4f}, {Y.max():.4f}]，分级 ∈ [{G.min()}, {G.max()}]")

    # ---- 全表分级分布（这是 B1 的直接依据）
    flat = G.ravel()
    dist = {int(v): int((flat == v).sum()) for v in GRADES}
    dist_pct = {k: round(100 * v / flat.size, 4) for k, v in dist.items()}
    print("全表分级分布:", {k: f"{v} ({dist_pct[k]}%)" for k, v in dist.items()})

    # ---- 逐维
    rows = []
    for j, dim in enumerate(dims):
        u, y, g = U[:, j], Y[:, j], G[:, j]

        # B0 常数回归器：预测列均值
        mae_u = float(np.mean(np.abs(u - u.mean())))
        rmse_u = float(np.sqrt(np.mean((u - u.mean()) ** 2)))
        mae_y = float(np.mean(np.abs(y - y.mean())))
        rmse_y = float(np.sqrt(np.mean((y - y.mean()) ** 2)))

        # B1 常数分级器：众数档
        vals, cnts = np.unique(g, return_counts=True)
        mode = int(vals[cnts.argmax()])
        pred_mode = np.full_like(g, mode)
        m_mode = grade_metrics(g, pred_mode)

        # B1b 全判 1 档
        pred_one = np.ones_like(g)
        m_one = grade_metrics(g, pred_one)

        rows.append({
            "col_4csv": dim,
            "n": int(g.size),
            "u_min": round(float(u.min()), 6),
            "u_max": round(float(u.max()), 6),
            "u_span": round(float(u.max() - u.min()), 6),
            "u_sd": round(float(u.std(ddof=1)), 6),
            # B0
            "B0_mae_u": round(mae_u, 6),
            "B0_rmse_u": round(rmse_u, 6),
            "B0_mae_y": round(mae_y, 6),
            "B0_rmse_y": round(rmse_y, 6),
            "B0_rho": None,
            # B1 众数
            "B1_众数档": mode,
            "B1_acc": round(m_mode["acc"], 6),
            "B1_adj": round(m_mode["adj"], 6),
            "B1_qwk": round(m_mode["qwk"], 6),
            "B1_f1_macro": round(m_mode["f1_macro"], 6),
            # B1b 全判 1 档
            "B1b_acc": round(m_one["acc"], 6),
            "B1b_adj": round(m_one["adj"], 6),
            "B1b_qwk": round(m_one["qwk"], 6),
            "B1b_f1_macro": round(m_one["f1_macro"], 6),
            # 分级分布（0..6）
            **{f"档{v}": int((g == v).sum()) for v in GRADES},
        })

    t = pd.DataFrame(rows)

    # ---- 逐维合理性断言
    assert (t["B1_acc"] >= t["B1b_acc"] - 1e-12).all(), "众数基线不可能弱于全判 1 档"
    assert (t["B1_acc"] >= 1.0 / 7).all(), "众数基线准确率不应低于 1/7（随机猜）"
    assert t["B1_qwk"].abs().max() < 0.05, \
        f"常数预测器的 QWK 应≈0，实得 max|QWK|={t['B1_qwk'].abs().max():.4f}"
    print("[A] 众数 ≥ 全判1档；众数 ≥ 1/7；常数 QWK ≈ 0  ✓")

    # ---- 汇总
    def agg(s: pd.Series, nd: int = 4) -> dict:
        return {
            "中位": round(float(s.median()), nd),
            "均值": round(float(s.mean()), nd),
            "最小": round(float(s.min()), nd),
            "最大": round(float(s.max()), nd),
            "P25": round(float(s.quantile(0.25)), nd),
            "P75": round(float(s.quantile(0.75)), nd),
        }

    summary = {
        "k_star": round(K, 6),
        "重构口径": K_MODE,
        "分级分布": dist,
        "分级分布占比": dist_pct,
        "B0_rho": {"值": None, "说明": "常数预测器无秩变化，Spearman ρ 无定义；约定对照下界取 0"},
        "B0_mae_y": agg(t["B0_mae_y"]),
        "B0_rmse_y": agg(t["B0_rmse_y"]),
        "B1_acc": agg(t["B1_acc"]),
        "B1_adj": agg(t["B1_adj"]),
        "B1_qwk": agg(t["B1_qwk"]),
        "B1_f1_macro": agg(t["B1_f1_macro"]),
        "B1b_acc": agg(t["B1b_acc"]),
        "B1b_adj": agg(t["B1b_adj"]),
        "B1_众数档分布": {int(k): int(v) for k, v in t["B1_众数档"].value_counts().sort_index().items()},
        "flags": [],
    }

    # ---- 关键诊断：相邻一档准确率被基线饱和
    adj_med = float(t["B1_adj"].median())
    adj_min = float(t["B1_adj"].min())
    saturated = adj_med >= 0.95
    if saturated:
        msg = (
            f"相邻一档准确率的零信息基线中位 {adj_med:.4f}、最低 {adj_min:.4f}，"
            "指标已饱和（任何模型都能拿到≈97%），不具判别力；判定须改用相对基线增量或 QWK"
        )
        summary["flags"].append({"指标": "相邻一档准确率", "状态": "饱和", "说明": msg})
        print(f"\n[!] {msg}")

    # ---- 落盘
    OUTDIR.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT_CSV, index=False, encoding="utf-8")
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n写出 {OUT_CSV.name}  ({OUT_CSV.stat().st_size} bytes)")
    print(f"写出 {OUT_JSON.name}  ({OUT_JSON.stat().st_size} bytes)")
    print("\n=== 汇总（50 维） ===")
    for k in ["B0_mae_y", "B0_rmse_y", "B1_acc", "B1_adj", "B1_qwk", "B1_f1_macro", "B1b_acc", "B1b_adj"]:
        v = summary[k]
        print(f"  {k:<14} 中位 {v['中位']:.4f}  范围 [{v['最小']:.4f}, {v['最大']:.4f}]")
    print("  众数档分布:", summary["B1_众数档分布"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
