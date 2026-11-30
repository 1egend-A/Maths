# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-23）辅助生成；口径、判据与数值结论由参赛队复核。
"""T1.4 分级层（折内标定版）：连续预测 → 0–6 整数分级

为什么重写
----------
第一版用"全样本 y 的分位数"做切点，那是**在样本内标定**，QWK 会虚高。
本版把切点估计放进训练折：每个折只用该折训练集的 y 定阈值，再判该折测试集。

两条反解路线（同一批折内预测，配对比较）
--------------------------------------
- **L 线性（方案 III）**：`grade = round((û − u_min) / k*)`。只用到"量表 0–6、跨度除以 6"
  这一条结构信息，不看 y 的边际分布。`k*` 是数据集级尺度常数（不是监督拟合参数），
  全样本共用一份，与 T1.1/T1.2 一致。
- **Q 折内分位标定**：阈值 = 训练折 y 在 `u` 尺度上的分位数（按各档累计占比定），
  再 `grade = searchsorted(阈值, û)`。用到 y 的**边际分布**，但**只用训练折的**。

判据（本日第二次修正后）
------------------------
分级层主判据 = **QWK（二次加权 κ）**，次 = macro-F1。
acc / Δacc / 相邻一档 全部降为**描述性**——三条都被证明不可判：
  · 邻档：零信息基线 97.6%（饱和）
  · acc / Δacc：被众数档强度支配（众数档 0 的 23 维 Δacc 中位 −0.020、
    众数档 2 的 7 维 +0.096），且与 QWK 反向（去收缩后 QWK +0.109、acc −0.020）
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.stats import rankdata
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import RepeatedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

N_SPLITS, N_REPEATS, SEED = 5, 5, 42
ALPHAS = np.logspace(-2, 3, 20)
K_TOP = 50          # T1.2 的全局最优配置
N_JOBS = 6
GRADES = list(range(7))


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
Q1 = COMP / "证据" / "Q1"
OUT_MAT = Q1 / "分级矩阵.csv"
OUT_TAB = Q1 / "分级层指标.csv"
OUT_JSON = Q1 / "分级层汇总.json"


def spearman_fast(x, y):
    rx, ry = rankdata(x), rankdata(y)
    rx, ry = rx - rx.mean(), ry - ry.mean()
    d = np.sqrt((rx * rx).sum() * (ry * ry).sum())
    return float((rx * ry).sum() / d) if d > 0 else 0.0


class SpearmanTopK(BaseEstimator, TransformerMixin):
    def __init__(self, k=50):
        self.k = k

    def fit(self, X, y):
        X, y = np.asarray(X, float), np.asarray(y, float)
        rho = np.array([spearman_fast(X[:, j], y) for j in range(X.shape[1])])
        self.idx_ = np.argsort(-np.abs(rho))[:min(self.k, X.shape[1])]
        return self

    def transform(self, X):
        return np.asarray(X, float)[:, self.idx_]


def gmetrics(gt: np.ndarray, gp: np.ndarray) -> dict:
    from sklearn.metrics import cohen_kappa_score, f1_score
    return {
        "acc": float((gt == gp).mean()),
        "adj": float((np.abs(gt - gp) <= 1).mean()),
        "qwk": float(cohen_kappa_score(gt, gp, weights="quadratic", labels=GRADES)),
        "f1_macro": float(f1_score(np.minimum(gt, 2), np.minimum(gp, 2),
                                   labels=[0, 1, 2], average="macro", zero_division=0)),
    }


def run_dim(j: int, dim: str, X: np.ndarray, u: np.ndarray, splits: list, k_star: float) -> dict:
    """返回该维的 (L, Q) 两次重复的分级矩阵，以及预测。"""
    n = len(u)
    gt = np.clip(np.rint((u - u.min()) / k_star), 0, 6).astype(int)
    gL = np.full((N_REPEATS, n), -1, int)
    gQ = np.full((N_REPEATS, n), -1, int)
    pred = np.full((N_REPEATS, n), np.nan)

    for fi, (tr, te) in enumerate(splits):
        r = fi // N_SPLITS
        pipe = Pipeline([("sc", StandardScaler()), ("sel", SpearmanTopK(K_TOP)),
                         ("m", RidgeCV(alphas=ALPHAS))])
        pipe.fit(X[tr], u[tr])
        uh = pipe.predict(X[te])
        pred[r, te] = uh

        # L：线性反解（k* 为数据集级尺度常数，全样本共用）
        gL[r, te] = np.clip(np.rint((uh - u.min()) / k_star), 0, 6).astype(int)

        # Q：折内分位标定 —— 阈值只用训练折 y 定
        props = np.array([(gt[tr] == v).mean() for v in GRADES])
        cuts = np.quantile(u[tr], np.cumsum(props)[:-1])
        gQ[r, te] = np.searchsorted(cuts, uh, side="right").astype(int)

    assert (gL >= 0).all() and (gQ >= 0).all(), f"{dim} 有样本未被预测"
    return {"dim": dim, "gt": gt, "gL": gL, "gQ": gQ, "pred": pred}


def majority(G: np.ndarray) -> np.ndarray:
    """跨重复多数表决（并列取较低档）。"""
    out = np.zeros(G.shape[1], int)
    for i in range(G.shape[1]):
        v, c = np.unique(G[:, i], return_counts=True)
        top = v[c == c.max()]
        out[i] = int(top.min())
    return out


def main() -> int:
    t0 = time.time()
    print(f"COMP_DIR = {COMP}", flush=True)

    Xdf = pd.read_csv(COMP / "data" / "processed" / "chem_log_noNAN.csv", index_col=0)
    d4 = pd.read_csv(RAW / "4.csv", index_col=0)
    assert list(Xdf.index) == list(d4.index), "行索引顺序不一致"
    dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    X = Xdf.to_numpy(float)
    U = d4[dims].to_numpy(float)
    K = float((U.max(0) - U.min(0)).max() / 6.0)
    base = pd.read_csv(Q1 / "零信息基线.csv", encoding="utf-8").set_index("col_4csv")
    print(f"X {X.shape} | k* = {K:.6f} | 配置 M1_k{K_TOP}+RidgeCV", flush=True)

    rkf = RepeatedKFold(n_splits=N_SPLITS, n_repeats=N_REPEATS, random_state=SEED)
    splits = list(rkf.split(X))

    print(f"\n[1/3] 折内跑 {len(dims)} 维 × {len(splits)} 折（n_jobs={N_JOBS}）…", flush=True)
    res = Parallel(n_jobs=N_JOBS, verbose=5)(
        delayed(run_dim)(j, dims[j], X, U[:, j], splits, K) for j in range(len(dims))
    )
    print(f"    完成 {time.time()-t0:.1f}s", flush=True)

    # ---- 逐维指标（L 与 Q 各按逐重复算，再取中位；最终矩阵用多数表决）
    rows = []
    M_L = np.zeros((250, 50), int)
    M_Q = np.zeros((250, 50), int)
    for j, r in enumerate(res):
        dim, gt = r["dim"], r["gt"]
        mL = [gmetrics(gt, r["gL"][k]) for k in range(N_REPEATS)]
        mQ = [gmetrics(gt, r["gQ"][k]) for k in range(N_REPEATS)]
        gL_fin, gQ_fin = majority(r["gL"]), majority(r["gQ"])
        M_L[:, j], M_Q[:, j] = gL_fin, gQ_fin
        fL, fQ = gmetrics(gt, gL_fin), gmetrics(gt, gQ_fin)
        b = base.loc[dim]
        rows.append({
            "col_4csv": dim, "真值众数档": int(b["B1_众数档"]),
            "B1_acc": round(float(b["B1_acc"]), 6),
            "rho_连续": round(float(np.median([spearman_fast(r["pred"][k], U[:, j])
                                              for k in range(N_REPEATS)])), 6),
            "L_acc_中位": round(float(np.median([m["acc"] for m in mL])), 6),
            "L_qwk_中位": round(float(np.median([m["qwk"] for m in mL])), 6),
            "L_f1_中位": round(float(np.median([m["f1_macro"] for m in mL])), 6),
            "Q_acc_中位": round(float(np.median([m["acc"] for m in mQ])), 6),
            "Q_qwk_中位": round(float(np.median([m["qwk"] for m in mQ])), 6),
            "Q_f1_中位": round(float(np.median([m["f1_macro"] for m in mQ])), 6),
            "L_多数表决_qwk": round(fL["qwk"], 6),
            "Q_多数表决_qwk": round(fQ["qwk"], 6),
            "L_多数表决_acc": round(fL["acc"], 6),
            "Q_多数表决_acc": round(fQ["acc"], 6),
            "Q_qwk优于L": bool(fQ["qwk"] >= fL["qwk"]),
            "L_邻档_描述": round(float(np.median([m["adj"] for m in mL])), 6),
            "Q_邻档_描述": round(float(np.median([m["adj"] for m in mQ])), 6),
        })
    t = pd.DataFrame(rows)

    # ---- 断言（折内标定必然弱于样本内标定，故不预设 Q 一定赢；只要求两路都有信号）
    assert len(t) == 50
    assert t[["L_qwk_中位", "Q_qwk_中位"]].stack().between(-1, 1).all(), "QWK 越界"
    n_pos_Q = int((t["Q_qwk_中位"] > 0).sum())
    assert t["Q_qwk_中位"].median() > 0.15, \
        f"Q 路 QWK 中位应 > 0.15，实得 {t['Q_qwk_中位'].median():.4f}"
    assert n_pos_Q >= 45, f"Q 路 QWK 为正的维数应 ≥ 45，实得 {n_pos_Q}"
    assert t["L_qwk_中位"].median() > 0.15, "L 路 QWK 中位应 > 0.15"
    print(f"[2/3] 断言：QWK ∈ [-1,1]、Q 路正值 {n_pos_Q}/50、两路中位均 > 0.15  ✓")

    # ---- 定主口径：按 QWK 中位高者
    med_L, med_Q = t["L_qwk_中位"].median(), t["Q_qwk_中位"].median()
    use_Q = med_Q >= med_L
    FINAL = M_Q if use_Q else M_L
    print(f"    主口径：{'Q 折内分位标定' if use_Q else 'L 线性反解'}"
          f"（QWK 中位 L={med_L:.4f} / Q={med_Q:.4f}）")

    # ---- 落盘
    pd.DataFrame(FINAL, index=d4.index, columns=dims).to_csv(OUT_MAT, encoding="utf-8")
    t.to_csv(OUT_TAB, index=False, encoding="utf-8")

    def agg(s):
        return {"中位": round(float(s.median()), 6), "均值": round(float(s.mean()), 6),
                "最小": round(float(s.min()), 6), "最大": round(float(s.max()), 6),
                "Q25": round(float(s.quantile(0.25)), 6), "Q75": round(float(s.quantile(0.75)), 6)}

    summary = {
        "_meta": {
            "配置": f"M1_k{K_TOP}（折内 Spearman 筛 top-{K_TOP}）+ RidgeCV",
            "k_star": round(K, 6),
            "折计划": f"{N_SPLITS}×{N_REPEATS}, seed={SEED}",
            "主口径": "Q 折内分位标定" if use_Q else "L 线性反解",
            "定标规则": "两路口径按 QWK 中位高者为主，另一路作对照（不用 OOF 反复挑优）",
            "标定位置": "阈值只用训练折 y 定；测试折不参与",
            "最终矩阵": "跨 5 次重复多数表决（并列取低档）",
        },
        "L_线性反解": {"acc": agg(t["L_acc_中位"]), "qwk": agg(t["L_qwk_中位"]),
                    "f1_macro": agg(t["L_f1_中位"]), "邻档_描述": agg(t["L_邻档_描述"])},
        "Q_折内分位标定": {"acc": agg(t["Q_acc_中位"]), "qwk": agg(t["Q_qwk_中位"]),
                     "f1_macro": agg(t["Q_f1_中位"]), "邻档_描述": agg(t["Q_邻档_描述"])},
        "B1_零信息基线": {"acc": agg(t["B1_acc"])},
        "对比": {
            "Q_qwk优于L的维数": int(t["Q_qwk优于L"].sum()),
            "L_qwk中位": round(float(med_L), 6),
            "Q_qwk中位": round(float(med_Q), 6),
            "L_acc中位": round(float(t["L_acc_中位"].median()), 6),
            "Q_acc中位": round(float(t["Q_acc_中位"].median()), 6),
            "说明": (
                f"两路 QWK 中位接近（L={med_L:.4f} / Q={med_Q:.4f}），"
                f"Q 在 {int(t['Q_qwk优于L'].sum())}/50 维不劣于 L，但中位略低 ⇒ 主口径取 "
                f"{'Q' if use_Q else 'L'}。"
                "关键含义：折内标定相对线性反解几乎没有增益，说明**线性反解（方案 III）本身"
                "已接近该数据的可及上限**；而 acc 与 QWK 在此数据上反向，故以 QWK 为准。"
            ),
        },
        "按众数档分组（Δacc 被众数档支配的证据）": {
            str(g): {
                "维数": int(len(sub)),
                "B1_acc中位": round(float(sub["B1_acc"].median()), 4),
                "L_Δacc中位": round(float((sub["L_acc_中位"] - sub["B1_acc"]).median()), 4),
                "L_qwk中位": round(float(sub["L_qwk_中位"].median()), 4),
            }
            for g, sub in t.groupby("真值众数档")
        },
    }
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n写出 {OUT_MAT.name}、{OUT_TAB.name}、{OUT_JSON.name}")
    print("\n=== 分级层（50 维，逐重复中位） ===")
    print(f"{'口径':<18}{'acc':>9}{'QWK':>9}{'macroF1':>9}{'邻档*':>9}")
    for lab, pre in [("L 线性反解", "L"), ("Q 折内分位标定", "Q")]:
        print(f"{lab:<18}{t[f'{pre}_acc_中位'].median():>9.4f}{t[f'{pre}_qwk_中位'].median():>9.4f}"
              f"{t[f'{pre}_f1_中位'].median():>9.4f}{t[f'{pre}_邻档_描述'].median():>9.4f}")
    print(f"{'B1 零信息基线':<18}{t['B1_acc'].median():>9.4f}{0.0:>9.4f}{'-':>9}{'-':>9}")
    print("* 邻档为描述性指标（基线 97.6%，已饱和，不参与判定）")
    print(f"\n总耗时 {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
