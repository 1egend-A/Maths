# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-23）辅助生成；口径、判据与数值结论由参赛队复核。
"""T1.2 特征筛选 + 正则回归（M1 筛 top-k + Ridge；M3 全特征 Ridge / ElasticNet）

任务定义（state/model_plan.md v1.2 §3.1）
----------------------------------------
输入：`data/processed/chem_log_noNAN.csv`（250×227，log10 域）
       `4.csv` 的 50 维（原值 u，未重构）
产出：`证据/Q1/M1M3_逐维指标.csv`（50 维 × 6 配置，长表）
       `证据/Q1/M1M3_OOF.npz`（各配置的 OOF 预测，供 T1.4 做分级层）
       `证据/Q1/M1M3_汇总.json`

为什么在 u 上建模而不是在 0–6 上
--------------------------------
Spearman ρ 对单调变换不变 ⇒ 在 `u` 上建模与在 `ŷ=(u−u_min)/k*` 上建模得到**完全相同的 ρ**。
而 u 是附件给定的原始尺度，不依赖 k* 的取值，所以回归在 u 上做；报告误差时除以 k*
换成"级"单位（MAE_级 = MAE_u / k*），便于与 T1.1 的基线对齐。

★ 唯一不能错的一件事：筛选必须在折内
------------------------------------
"全数据筛 top-k 再 CV"会让测试折的 y 参与特征选择，ρ 系统性虚高。
本脚本把这个对比**做成对照组**（`M1k20_leaky`），用实测差值证明守卫是承重的；
另加**置换零模型**（把 y 打乱后重跑）验证 ρ 会落回 0，防止管线本身有泄漏。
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
from sklearn.linear_model import ElasticNetCV, RidgeCV
from sklearn.model_selection import RepeatedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

N_SPLITS = 5
N_REPEATS = 5
SEED = 42
ALPHAS_RIDGE = np.logspace(-2, 3, 20)
ALPHAS_ENET = np.logspace(-4, 1, 15)
L1_RATIOS = (0.2, 0.5, 0.9)
N_JOBS = 6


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
OUT_CSV = OUTDIR / "M1M3_逐维指标.csv"
OUT_NPZ = OUTDIR / "M1M3_OOF.npz"
OUT_JSON = OUTDIR / "M1M3_汇总.json"


# ---------------------------------------------------------------- 工具
def spearman_fast(x: np.ndarray, y: np.ndarray) -> float:
    """单列 Spearman（秩 + 皮尔逊），比 scipy.spearmanr 快一个量级。"""
    rx = rankdata(x)
    ry = rankdata(y)
    rx = rx - rx.mean()
    ry = ry - ry.mean()
    d = np.sqrt((rx * rx).sum() * (ry * ry).sum())
    return float((rx * ry).sum() / d) if d > 0 else 0.0


class SpearmanTopK(BaseEstimator, TransformerMixin):
    """按 |Spearman| 选 top-k 列。**只在 fit 的训练折上算**——这是无泄漏的关键。"""

    def __init__(self, k: int = 20):
        self.k = k

    def fit(self, X, y):
        X = np.asarray(X, float)
        y = np.asarray(y, float)
        rho = np.array([spearman_fast(X[:, j], y) for j in range(X.shape[1])])
        self.scores_ = rho
        k = min(self.k, X.shape[1])
        self.idx_ = np.argsort(-np.abs(rho))[:k]
        return self

    def transform(self, X):
        return np.asarray(X, float)[:, self.idx_]


def make_model(kind: str, k: int | None = None):
    """返回未拟合的 Pipeline。"""
    if kind == "ridge":
        est = RidgeCV(alphas=ALPHAS_RIDGE)
    elif kind == "enet":
        # max_iter 提到 20000：默认 1000 在 p=227 时会报 ConvergenceWarning（对偶间隙略超容差）
        est = ElasticNetCV(l1_ratio=list(L1_RATIOS), alphas=ALPHAS_ENET, cv=3,
                           max_iter=20000, tol=1e-4, n_jobs=1)
    else:
        raise ValueError(kind)

    steps = [("sc", StandardScaler())]
    if k is not None:
        steps.append(("sel", SpearmanTopK(k=k)))
    steps.append(("m", est))
    return Pipeline(steps)


# 配置表：(名字, 类型, k)
CONFIGS = [
    ("M1_k5", "ridge", 5),
    ("M1_k10", "ridge", 10),
    ("M1_k20", "ridge", 20),
    ("M1_k50", "ridge", 50),
    ("M3a_全特征Ridge", "ridge", None),
    ("M3b_全特征ENet", "enet", None),
]


# ---------------------------------------------------------------- 单维评估
def eval_dim(j: int, dim: str, X: np.ndarray, y: np.ndarray, splits: list) -> dict:
    """返回 {model: {"pred": (R, n), "rho": (R,)}}；R = N_REPEATS"""
    n = len(y)
    out = {name: {"pred": np.full((N_REPEATS, n), np.nan), "rho": []} for name, _, _ in CONFIGS}

    for fold_i, (tr, te) in enumerate(splits):
        r = fold_i // N_SPLITS  # 第几次重复
        for name, kind, k in CONFIGS:
            pipe = make_model(kind, k)
            pipe.fit(X[tr], y[tr])
            out[name]["pred"][r, te] = pipe.predict(X[te])

    for name, _, _ in CONFIGS:
        P = out[name]["pred"]
        for r in range(N_REPEATS):
            out[name]["rho"].append(spearman_fast(P[r], y))
    return {"dim": dim, "data": out}


def metrics_on(pred: np.ndarray, y: np.ndarray) -> dict:
    """单次预测向量的连续指标（u 域）。"""
    resid = y - pred
    ss_res = float((resid ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return {
        "rho": spearman_fast(pred, y),
        "mae_u": float(np.abs(resid).mean()),
        "rmse_u": float(np.sqrt((resid ** 2).mean())),
        "r2": 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan"),
    }


# ---------------------------------------------------------------- 主流程
def main() -> int:
    t_start = time.time()
    print(f"COMP_DIR = {COMP}", flush=True)

    Xdf = pd.read_csv(COMP / "data" / "processed" / "chem_log_noNAN.csv", index_col=0)
    d4 = pd.read_csv(RAW / "4.csv", index_col=0)
    assert list(Xdf.index) == list(d4.index), "化学矩阵与感官表的行索引顺序不一致（必须先对齐）"
    dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    assert len(dims) == 50, f"维度应为 50，实得 {len(dims)}"
    X = Xdf.to_numpy(float)
    assert X.shape == (250, 227), f"X 形状应为 (250,227)，实得 {X.shape}"
    assert np.isfinite(X).all(), "X 存在非有限值"

    # k*：全局最大跨度 / 6（与 T1.1 一致）
    Ud = d4[dims].to_numpy(float)
    K_STAR = float((Ud.max(0) - Ud.min(0)).max() / 6.0)
    print(f"X {X.shape} | 50 维 | k* = {K_STAR:.6f}", flush=True)

    # 固定折计划：所有维度、所有配置共用同一套折，保证可比
    rkf = RepeatedKFold(n_splits=N_SPLITS, n_repeats=N_REPEATS, random_state=SEED)
    splits = list(rkf.split(X))
    assert len(splits) == N_SPLITS * N_REPEATS, f"折数应为 25，实得 {len(splits)}"
    print(f"折计划：{N_SPLITS}×{N_REPEATS} = {len(splits)} 折", flush=True)

    # ---- 并行跑 50 维
    print(f"\n[1/4] 跑 {len(CONFIGS)} 个配置 × 50 维 × 25 折（n_jobs={N_JOBS}）…", flush=True)
    res = Parallel(n_jobs=N_JOBS, verbose=5)(
        delayed(eval_dim)(j, dims[j], X, d4[dims[j]].to_numpy(float), splits)
        for j in range(len(dims))
    )
    print(f"    完成，用时 {time.time()-t_start:.1f}s", flush=True)

    # ---- 断言：每个样本被预测恰好 N_REPEATS 次，无 NaN
    for r in res:
        for name, _, _ in CONFIGS:
            P = r["data"][name]["pred"]
            assert P.shape == (N_REPEATS, 250), f"{r['dim']}/{name} 预测形状异常 {P.shape}"
            assert np.isfinite(P).all(), f"{r['dim']}/{name} 有 NaN 预测"
    print("[2/4] 断言：25 折预测齐备、无 NaN  ✓")

    # ---- 汇总逐维指标
    rows = []
    oof = {}
    for j, r in enumerate(res):
        dim = r["dim"]
        y = d4[dim].to_numpy(float)
        for name, _, _ in CONFIGS:
            P = r["data"][name]["pred"]
            oof[f"{dim}|{name}"] = P.mean(axis=0)  # 跨重复平均，供 T1.4
            reps = [metrics_on(P[k], y) for k in range(N_REPEATS)]
            g = lambda key: np.array([x[key] for x in reps], float)
            rows.append({
                "col_4csv": dim,
                "配置": name,
                "rho_中位": round(float(np.median(g("rho"))), 6),
                "rho_Q25": round(float(np.percentile(g("rho"), 25)), 6),
                "rho_Q75": round(float(np.percentile(g("rho"), 75)), 6),
                "mae_u": round(float(np.median(g("mae_u"))), 6),
                "mae_级": round(float(np.median(g("mae_u"))) / K_STAR, 6),
                "rmse_u": round(float(np.median(g("rmse_u"))), 6),
                "rmse_级": round(float(np.median(g("rmse_u"))) / K_STAR, 6),
                "r2_中位": round(float(np.median(g("r2"))), 6),
            })
    t = pd.DataFrame(rows)
    assert len(t) == 50 * len(CONFIGS), f"指标行数应为 {50*len(CONFIGS)}，实得 {len(t)}"
    print(f"[3/4] 逐维指标表 {t.shape}  ✓")

    # ---- 断言：所有 ρ 落在 [-1,1]；k 越小不应系统性更强
    assert t["rho_中位"].between(-1, 1).all(), "存在越界 ρ"

    # ---- 汇总：按配置
    by_model = {}
    for name, _, _ in CONFIGS:
        s = t[t["配置"] == name]["rho_中位"]
        by_model[name] = {
            "rho_中位": round(float(s.median()), 6),
            "rho_均值": round(float(s.mean()), 6),
            "rho_Q25": round(float(s.quantile(0.25)), 6),
            "rho_Q75": round(float(s.quantile(0.75)), 6),
            "rho_最小": round(float(s.min()), 6),
            "rho_最大": round(float(s.max()), 6),
            "维数_rho>0.2": int((s > 0.2).sum()),
            "维数_rho>0.3": int((s > 0.3).sum()),
            "维数_rho<=0": int((s <= 0).sum()),
            "mae_级_中位": round(float(t[t["配置"] == name]["mae_级"].median()), 6),
        }

    best_global = max(by_model.items(), key=lambda kv: kv[1]["rho_中位"])[0]
    print(f"[4/4] 全局最优配置（按 50 维 ρ 中位）：{best_global}  ρ中位={by_model[best_global]['rho_中位']:.4f}")

    # 逐维最优（oracle 上界，仅供参考，不用于选型）
    oracle = t.loc[t.groupby("col_4csv")["rho_中位"].idxmax()]
    oracle_med = float(oracle["rho_中位"].median())

    # ---- 阴性对照 1：置换零模型（打乱 y 应把 ρ 打回 0）
    print("\n[对照 A] 置换零模型（5 维 × 1 次重复）…", flush=True)
    rng = np.random.RandomState(0)
    perm_rhos = []
    for j in rng.choice(len(dims), size=5, replace=False):
        y = d4[dims[j]].to_numpy(float)
        y_perm = rng.permutation(y)
        sub = splits[:N_SPLITS]  # 只用第一次重复
        pred = np.full(250, np.nan)
        for tr, te in sub:
            pipe = make_model("ridge", 20)
            pipe.fit(X[tr], y_perm[tr])
            pred[te] = pipe.predict(X[te])
        perm_rhos.append(spearman_fast(pred, y_perm))
    perm_max = float(np.max(np.abs(perm_rhos)))
    assert perm_max < 0.2, f"置换后 |ρ| 应接近 0，实得 max={perm_max:.4f}（管线可能有泄漏）"
    print(f"    置换后 |ρ| 最大 {perm_max:.4f} < 0.2  ✓")

    # ---- 阴性对照 2：全数据筛特征（泄漏）vs 折内筛
    print("[对照 B] 泄漏对照组：全数据筛 top-20 再 CV（50 维 × 25 折）…", flush=True)

    def leaky_dim(dim: str) -> float:
        y = d4[dim].to_numpy(float)
        sel = SpearmanTopK(k=20).fit(X, y)          # ← 用了全部 y，这就是泄漏
        Xs = sel.transform(X)
        rho_reps = []
        for r in range(N_REPEATS):
            pred = np.full(250, np.nan)
            for tr, te in splits[r * N_SPLITS:(r + 1) * N_SPLITS]:
                pipe = Pipeline([("sc", StandardScaler()), ("m", RidgeCV(alphas=ALPHAS_RIDGE))])
                pipe.fit(Xs[tr], y[tr])
                pred[te] = pipe.predict(Xs[te])
            rho_reps.append(spearman_fast(pred, y))
        return float(np.median(rho_reps))

    leaky = Parallel(n_jobs=N_JOBS)(delayed(leaky_dim)(d) for d in dims)
    t["rho_泄漏对照_k20"] = t["col_4csv"].map(dict(zip(dims, leaky)))
    correct_k20 = t[t["配置"] == "M1_k20"].set_index("col_4csv")["rho_中位"]
    delta = pd.Series(leaky, index=dims) - correct_k20
    leaky_summary = {
        "折内筛_rho中位": round(float(correct_k20.median()), 6),
        "全数据筛_rho中位": round(float(np.median(leaky)), 6),
        "Δρ中位": round(float(delta.median()), 6),
        "Δρ最大": round(float(delta.max()), 6),
        "Δρ>0的维数": int((delta > 0).sum()),
    }
    print(f"    折内 {leaky_summary['折内筛_rho中位']:.4f} → 泄漏 {leaky_summary['全数据筛_rho中位']:.4f}"
          f"（Δ中位 {leaky_summary['Δρ中位']:+.4f}，{leaky_summary['Δρ>0的维数']}/50 维被抬高）")

    # ---- 落盘
    OUTDIR.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT_CSV, index=False, encoding="utf-8")
    np.savez_compressed(OUT_NPZ, **oof)

    summary = {
        "_meta": {
            "n_splits": N_SPLITS, "n_repeats": N_REPEATS, "seed": SEED,
            "X_shape": list(X.shape), "k_star": round(K_STAR, 6),
            "配置": [name for name, _, _ in CONFIGS],
            "建模目标": "u（4.csv 原值）；ρ 对单调变换不变，故与在 0–6 上建模同值",
            "筛选位置": "折内（SpearmanTopK 在 Pipeline 里，只用训练折 y）",
        },
        "按配置": by_model,
        "全局最优配置": best_global,
        "逐维最优_ρ中位_oracle上界": round(oracle_med, 6),
        "泄漏对照": leaky_summary,
        "置换零模型": {"维数": 5, "|ρ|最大": round(perm_max, 6)},
        "对 T1.1 基线的对照": {
            "B0_MAE_级_中位": 0.3741,
            "B0_RMSE_级_中位": 0.5147,
            "说明": "模型 MAE/RMSE 低于 B0 才算有信息；ρ 的对照下界为 0",
        },
    }
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n写出 {OUT_CSV.name} ({OUT_CSV.stat().st_size} B)、{OUT_NPZ.name} ({OUT_NPZ.stat().st_size} B)、{OUT_JSON.name}")
    print("\n=== 按配置（50 维） ===")
    print(f"{'配置':<18}{'ρ中位':>8}{'ρQ25':>8}{'ρQ75':>8}{'ρ>0.2':>7}{'ρ<=0':>6}{'MAE级':>8}")
    for name, _, _ in CONFIGS:
        v = by_model[name]
        print(f"{name:<18}{v['rho_中位']:>8.4f}{v['rho_Q25']:>8.4f}{v['rho_Q75']:>8.4f}"
              f"{v['维数_rho>0.2']:>7}{v['维数_rho<=0']:>6}{v['mae_级_中位']:>8.4f}")
    print(f"\n总耗时 {time.time()-t_start:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
