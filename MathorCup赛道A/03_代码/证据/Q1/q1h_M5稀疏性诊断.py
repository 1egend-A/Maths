# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-23）辅助生成；口径、判据与数值结论由参赛队复核。
"""缺口 1：M5 分组 lasso 的稀疏性到底成立不成立

为什么必须补
------------
T1.3 的 `eval_dim` 只存预测，不存 λ* 与非零个数，所以「按 origin_paper 分组能否稀疏化」
在 T1.3 里**没有证据**。而论文如果声称组稀疏、实际上模型留了 200/227 个非零，
就是拿假设当结论。

本轮要回答的四件事
------------------
1. 内层 CV 选出的 λ* 落在路径的哪个位置（贴着最弱惩罚端 ⇒ 等于没正则）；
2. 最终非零系数个数（227 中的占比）；
3. **被整组压成零的组有几个、是哪几个**（这才是"组稀疏"的定义）；
4. 每折非零组数。若恒为 7/7，则组稀疏不成立。

设计
----
- 与 T1.3 完全同一折计划（RepeatedKFold 5×5, seed=42）、同一 `GroupLasso` 实现
  （**import 而非重写**，避免两处实现漂移）、同一 7 个 `origin_paper` 分组。
- 50 维 × 25 折 = 1250 次拟合。为控时间，只跑「折内 CV 选出 λ*」这一条主路径，
  不做额外的 λ 扫描。
- 额外记录：λ* 相对 λmax 的位置（`lam_/lmax`），这是判断"正则强度"的无量纲量。

判据（事先定死，避免看结果再编故事）
----------------------------------
- `组稀疏成立` ⟺ 至少 50% 的拟合里出现 ≥1 个被整组压零的组，且非零个数中位 < 150（<66%）。
- 不成立就写「组稀疏在本数据上不成立，M5 等价于换了惩罚形状的 ridge」，
  并据此**否掉**「用分组 lasso 实现 Q2 去冗余」这条方案。
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.model_selection import RepeatedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

N_SPLITS, N_REPEATS, SEED = 5, 5, 42
N_JOBS = 6
TOL_ZERO = 1e-8


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
Q1 = COMP / "证据" / "Q1"
OUT_CSV = Q1 / "M5稀疏性诊断.csv"
OUT_JSON = Q1 / "M5稀疏性诊断.json"


def load_q1e():
    spec = importlib.util.spec_from_file_location("q1e", Q1 / "q1e_M2M4M5.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_dim(j: int, dim: str, X: np.ndarray, y: np.ndarray, splits: list,
            glabels: np.ndarray, group_names: list) -> dict:
    """一维 × 25 折：记录 λ*、非零个数、被整组压零的组。"""
    q1e = load_q1e()
    rows = []
    for fi, (tr, te) in enumerate(splits):
        pipe = Pipeline([("sc", StandardScaler()), ("m", q1e.GroupLasso(groups=glabels))])
        pipe.fit(X[tr], y[tr])
        m = pipe.named_steps["m"]
        b = np.asarray(m.coef_, float)
        nz = np.abs(b) > TOL_ZERO
        # 每组的系数范数；范数为 0 ⇒ 该组被整组压零
        gnorm = np.array([np.linalg.norm(b[glabels == g]) for g in range(len(group_names))])
        lmax = float(getattr(m, "lam_max_", np.nan))
        rows.append({
            "col_4csv": dim, "折": fi, "重复": fi // N_SPLITS,
            "lam_star": float(m.lam_),
            "lam_rel": float(m.lam_ / lmax) if np.isfinite(lmax) and lmax > 0 else np.nan,
            "非零数": int(nz.sum()),
            "非零组数": int((gnorm > TOL_ZERO).sum()),
            "压零组": "|".join([group_names[g] for g in range(len(group_names))
                              if gnorm[g] <= TOL_ZERO]),
        })
    return {"dim": dim, "rows": rows}


def main() -> int:
    t0 = time.time()
    print(f"COMP_DIR = {COMP}", flush=True)

    Xdf = pd.read_csv(COMP / "data" / "processed" / "chem_log_noNAN.csv", index_col=0)
    d4 = pd.read_csv(RAW / "4.csv", index_col=0)
    assert list(Xdf.index) == list(d4.index), "行索引顺序不一致"
    dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    X = Xdf.to_numpy(float)
    U = d4[dims].to_numpy(float)
    feats = list(Xdf.columns)

    th = pd.read_excel(RAW / "8.xlsx", sheet_name="Sensory thresholds")
    omap = th.set_index("field_name_R")["origin_paper"].to_dict()
    missing = [c for c in feats if c not in omap or pd.isna(omap[c])]
    assert not missing, f"有特征缺 origin_paper：{missing[:5]}"
    origin = np.array([omap[c] for c in feats], dtype=object)
    glabels, uniq = pd.factorize(origin)
    group_names = [str(u) for u in uniq]
    sizes = {str(g): int((glabels == i).sum()) for i, g in enumerate(uniq)}
    print(f"X {X.shape} | {len(group_names)} 组：{sizes}", flush=True)

    rkf = RepeatedKFold(n_splits=N_SPLITS, n_repeats=N_REPEATS, random_state=SEED)
    splits = list(rkf.split(X))
    print(f"\n[1/2] 50 维 × {len(splits)} 折（n_jobs={N_JOBS}），记录 λ* 与非零结构…", flush=True)
    res = Parallel(n_jobs=N_JOBS, verbose=5)(
        delayed(run_dim)(j, dims[j], X, U[:, j], splits, glabels, group_names)
        for j in range(len(dims))
    )
    print(f"    完成 {time.time()-t0:.1f}s", flush=True)

    t = pd.DataFrame([r for d in res for r in d["rows"]])
    assert len(t) == 50 * N_SPLITS * N_REPEATS, f"应有 1250 行，实得 {len(t)}"
    assert t["非零数"].between(0, X.shape[1]).all(), "非零个数越界"
    assert np.isfinite(t["lam_star"]).all() and (t["lam_star"] > 0).all(), "λ* 异常"

    nnz_med = float(t["非零数"].median())
    frac_med = nnz_med / X.shape[1]
    any_zero_frac = float((t["非零组数"] < len(group_names)).mean())
    zero_groups = t["压零组"].replace("", np.nan).dropna()
    grp_count = zero_groups.str.split("|").explode().value_counts().to_dict() if len(zero_groups) else {}

    sparse_ok = (any_zero_frac >= 0.5) and (frac_med < 2 / 3)

    print("\n=== 结论量 ===")
    print(f"  λ* 绝对：中位 {t['lam_star'].median():.5f}  范围 [{t['lam_star'].min():.5f}, {t['lam_star'].max():.5f}]")
    print(f"  λ*/λmax：中位 {t['lam_rel'].median():.4f}  Q25 {t['lam_rel'].quantile(.25):.4f}  "
          f"Q75 {t['lam_rel'].quantile(.75):.4f}")
    print(f"  非零个数：中位 {nnz_med:.0f}/{X.shape[1]}（{frac_med:.1%}）  "
          f"范围 [{t['非零数'].min()}, {t['非零数'].max()}]")
    print(f"  非零组数：中位 {t['非零组数'].median():.0f}/{len(group_names)}  "
          f"范围 [{t['非零组数'].min()}, {t['非零组数'].max()}]")
    print(f"  出现整组压零的拟合占比：{any_zero_frac:.1%}")
    if grp_count:
        print(f"  各组被压零次数：{grp_count}")
    print(f"\n  组稀疏判定：{'成立' if sparse_ok else '不成立'}"
          f"（需 ≥50% 拟合有整组压零 且 非零中位 < 66%；实测 {any_zero_frac:.1%} / {frac_med:.1%}）")

    summary = {
        "_meta": {
            "配置": "M5_GroupLasso（StandardScaler + FISTA 组软阈值，n_lambda=8, 路径 3 个数量级）",
            "折计划": f"{N_SPLITS}×{N_REPEATS}, seed={SEED}",
            "拟合次数": len(t),
            "分组": sizes,
            "判定阈值": "组稀疏成立 ⟺ 整组压零的拟合占比 ≥ 0.5 且 非零中位 < 227 的 2/3",
        },
        "λ_star": {"中位": round(float(t["lam_star"].median()), 6),
                   "最小": round(float(t["lam_star"].min()), 6),
                   "最大": round(float(t["lam_star"].max()), 6)},
        "λ_star相对λmax": {"中位": round(float(t["lam_rel"].median()), 6),
                        "Q25": round(float(t["lam_rel"].quantile(.25)), 6),
                        "Q75": round(float(t["lam_rel"].quantile(.75)), 6)},
        "非零数": {"中位": int(nnz_med), "占全特征": round(frac_med, 6),
                "最小": int(t["非零数"].min()), "最大": int(t["非零数"].max())},
        "非零组数": {"中位": int(t["非零组数"].median()),
                  "最小": int(t["非零组数"].min()), "最大": int(t["非零组数"].max()),
                  "组总数": len(group_names)},
        "整组压零": {"出现占比": round(any_zero_frac, 6), "各组次数": grp_count},
        "组稀疏成立": bool(sparse_ok),
    }
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    t.to_csv(OUT_CSV, index=False, encoding="utf-8")
    print(f"\n写出 {OUT_CSV.name}（{len(t)} 行）、{OUT_JSON.name}")
    print(f"总耗时 {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
