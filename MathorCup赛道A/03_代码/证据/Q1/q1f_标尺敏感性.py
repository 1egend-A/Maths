# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-23）辅助生成；口径、判据与数值结论由参赛队复核。
"""T1.5 标尺敏感性：方案 III / I / II / 折内分位切点，同一模型、同一预测、仅换标尺

要回答的问题
------------
`theory.md` §2.1 的处置第 2 条要求：「方案 I 与 II 作敏感性对照，报**分级一致率**
（同一模型、同一预测、仅换标尺）」。而 `theory.md` 里现成的 37.8% / 83.7% 是
**真值 vs 真值**（同一份 u 换两把尺子），并非"同一预测换尺子"——两回事，必须重做。

★ 本轮额外发现的问题：**标尺参数本身是标定泄漏源**
方案 III 每维要用 `u_min`（50 个参数）、全局 `k*`（1 个）；方案 I 要用逐维极差（50 个）；
方案 II 要用逐维 Q1/Q99（100 个）。T1.4 已证明"用全样本分位数定切点"会把 QWK 抬高
+0.117（相对 +52%）。那么标尺参数用全样本算，是否同样虚高？
⇒ 每方案都做**两档**：尺度参数取全样本 / **只用训练折**。

六格设计
--------
| 格 | 公式 | 尺度参数来源 |
| --- | --- | --- |
| `III_full` | `(u−u_min)/k*` | 全样本（= T1.4 的 L 路，权威口径） |
| `III_fold` | 同上 | 训练折 |
| `I_fold` | `6(u−u_min)/(u_max−u_min)` | 训练折（逐维） |
| `II_fold` | `6·clip((u−Q1)/(Q99−Q1),0,1)` | 训练折（逐维） |
| `Q_fold` | 训练折分位切点（按真值各档累计占比） | 训练折 |
| `Z_bad` | `(u−u_min)/(10k*)` | 全样本，**故意错的单位**（阴性对照） |

判据
----
- 主判据 **QWK**（与 T1.4 一致），次 macro-F1；acc / 邻档 只报不判（已在 T1.1/T1.4 降级）。
- 一致性检查：`III_full` 的多数表决矩阵必须与 T1.4 的 `分级矩阵.csv` **逐格相等**——
  两个脚本各写一遍模型，若不相等说明有一处漂移。
- 阴性对照：`Z_bad` 的 QWK 必须显著低于 `III_full`，否则说明这把尺子根本分辨不出
  标尺变化，"标尺影响有限"的结论就是空转。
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
from sklearn.metrics import cohen_kappa_score, f1_score
from sklearn.model_selection import RepeatedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

N_SPLITS, N_REPEATS, SEED = 5, 5, 42
ALPHAS = np.logspace(-2, 3, 20)
K_TOP = 50
N_JOBS = 6
GRADES = list(range(7))
CELLS = ["III_full", "III_fold", "I_fold", "II_fold", "Q_fold", "Z_bad"]
CELL_DESC = {
    "III_full": "方案III 全样本尺度（= T1.4 L 路）",
    "III_fold": "方案III 折内尺度（u_min 与 k* 仅用训练折）",
    "I_fold": "方案I 折内逐维极差",
    "II_fold": "方案II 折内 Q1–Q99 拉伸",
    "Q_fold": "折内分位切点（= T1.4 Q 路）",
    "Z_bad": "阴性对照：真值用 k*、预测用 0.5k*（单位错一半）",
}


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
Q1 = COMP / "证据" / "Q1"
OUT_TAB = Q1 / "标尺敏感性.csv"
OUT_JSON = Q1 / "标尺敏感性_汇总.json"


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


def to_grade(y06: np.ndarray) -> np.ndarray:
    """0–6 连续值 → 整数档。与 T1.1 / T1.4 同一规则（rint 而非 floor），否则基线不可比。"""
    return np.clip(np.rint(y06), 0, 6).astype(int)


def gmetrics(gt: np.ndarray, gp: np.ndarray) -> dict:
    """★ `cohen_kappa_score` 在「两列只有一个共同标签」时无定义，默认返回 nan。
    若放任 nan 流进 `np.median`，它会静默传染成 nan（median 不报错）——判据就变成恒假。
    这里显式取 `replace_undefined_by=0.0`（无信息 = 机会水平），并断言结果有限。"""
    m = {
        "acc": float((gt == gp).mean()),
        "adj": float((np.abs(gt - gp) <= 1).mean()),
        "qwk": float(cohen_kappa_score(gt, gp, weights="quadratic", labels=GRADES,
                                       replace_undefined_by=0.0)),
        "f1_macro": float(f1_score(np.minimum(gt, 2), np.minimum(gp, 2),
                                   labels=[0, 1, 2], average="macro", zero_division=0)),
    }
    assert np.isfinite(list(m.values())).all(), f"指标出现非有限值：{m}"
    return m


def majority(G: np.ndarray) -> np.ndarray:
    """跨重复多数表决（并列取较低档）。"""
    out = np.zeros(G.shape[1], int)
    for i in range(G.shape[1]):
        v, cnt = np.unique(G[:, i], return_counts=True)
        # ★ 必须是 cnt.max() 而不是 cnt.argmax()：后者返回下标，拿去比对计数会全 False
        out[i] = int(v[cnt == cnt.max()].min())
    return out


def run_dim(j: int, dim: str, X: np.ndarray, u: np.ndarray, splits: list,
            k_fold: np.ndarray, k_global: float) -> dict:
    """一维：拟合一次，把同一批预测按 6 种标尺判档。**模型只训一次**，故差异全来自标尺。"""
    n = len(u)
    uG_min = float(u.min())                      # 全样本尺度参数
    gtG = to_grade((u - uG_min) / k_global)

    # 存储按「重复」维度组织：每次重复的 5 折恰好覆盖全部 250 个样本各一次
    # （用 fi 索引会留下 20/25 的行是 -1，正是第一次跑报「有样本未判档」的原因）
    GT = {c: np.full((N_REPEATS, n), -1, int) for c in CELLS}
    GP = {c: np.full((N_REPEATS, n), -1, int) for c in CELLS}
    PRED = np.full((N_REPEATS, n), np.nan)

    for fi, (tr, te) in enumerate(splits):
        r = fi // N_SPLITS
        pipe = Pipeline([("sc", StandardScaler()), ("sel", SpearmanTopK(K_TOP)),
                         ("m", RidgeCV(alphas=ALPHAS))])
        pipe.fit(X[tr], u[tr])
        uh = pipe.predict(X[te])
        PRED[r, te] = uh

        utr = u[tr]
        uf_min = float(utr.min())                 # 折内尺度参数
        span_f = float(utr.max() - utr.min())
        qs = np.quantile(utr, [0.01, 0.99])
        q1, q99 = float(qs[0]), float(qs[1])

        # ---- 真值与预测用**同一把尺子**，否则测的是两件事
        # III_full：全样本 k*、全样本 u_min
        GT["III_full"][r, te] = gtG[te]
        GP["III_full"][r, te] = to_grade((uh - uG_min) / k_global)
        # III_fold：k* 与 u_min 都只用训练折
        kf = float(k_fold[fi])
        GT["III_fold"][r, te] = to_grade((u[te] - uf_min) / kf)
        GP["III_fold"][r, te] = to_grade((uh - uf_min) / kf)
        # I_fold：逐维极差缩放到 0–6
        sc = 6.0 / span_f if span_f > 0 else 0.0
        GT["I_fold"][r, te] = to_grade((u[te] - uf_min) * sc)
        GP["I_fold"][r, te] = to_grade((uh - uf_min) * sc)
        # II_fold：Q1–Q99 拉伸并截断到 [0,1] 再乘 6
        if q99 > q1:
            gt2 = to_grade(6.0 * np.clip((u[te] - q1) / (q99 - q1), 0, 1))
            gp2 = to_grade(6.0 * np.clip((uh - q1) / (q99 - q1), 0, 1))
        else:                                     # 退化维（极差为 0）全判 0 档
            gt2 = np.zeros(len(te), int)
            gp2 = np.zeros(len(te), int)
        GT["II_fold"][r, te] = gt2
        GP["II_fold"][r, te] = gp2
        # Q_fold：训练折分位切点（按真值各档累计占比）
        props = np.array([(gtG[tr] == v).mean() for v in GRADES])
        cuts = np.quantile(utr, np.cumsum(props)[:-1])
        GT["Q_fold"][r, te] = np.searchsorted(cuts, u[te], side="right").astype(int)
        GP["Q_fold"][r, te] = np.searchsorted(cuts, uh, side="right").astype(int)
        # Z_bad：阴性对照 —— **真值仍用正确 k*、预测故意用 0.5k***（单位用错一半）
        # 若这样 QWK 都不掉，说明这把尺子根本分辨不出标尺变化，"影响有限"的结论就是空转。
        # （原设计「两边都用 10k*」会让两边全压成 0 档、QWK 无定义，反而测不出东西）
        GT["Z_bad"][r, te] = gtG[te]
        GP["Z_bad"][r, te] = to_grade((uh - uG_min) / (0.5 * k_global))

    for c in CELLS:
        assert (GT[c] >= 0).all() and (GP[c] >= 0).all(), f"{dim}/{c} 有样本未判档"
    return {"dim": dim, "GT": GT, "GP": GP, "PRED": PRED, "gtG": gtG}


def agreement(a: np.ndarray, b: np.ndarray) -> dict:
    """两个分级矩阵的逐格一致率。"""
    d = np.abs(a - b)
    return {"完全一致率": round(float((d == 0).mean()), 6),
            "相差≤1档率": round(float((d <= 1).mean()), 6),
            "平均绝对差": round(float(d.mean()), 6)}


def main() -> int:
    t0 = time.time()
    print(f"COMP_DIR = {COMP}", flush=True)

    Xdf = pd.read_csv(COMP / "data" / "processed" / "chem_log_noNAN.csv", index_col=0)
    d4 = pd.read_csv(RAW / "4.csv", index_col=0)
    assert list(Xdf.index) == list(d4.index), "行索引顺序不一致"
    dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    X = Xdf.to_numpy(float)
    U = d4[dims].to_numpy(float)

    K_GLOBAL = float((U.max(0) - U.min(0)).max() / 6.0)

    rkf = RepeatedKFold(n_splits=N_SPLITS, n_repeats=N_REPEATS, random_state=SEED)
    splits = list(rkf.split(X))
    # 折内 k*：用训练折、跨 50 维的最大跨度 / 6
    k_fold = np.array([float((U[tr].max(0) - U[tr].min(0)).max() / 6.0) for tr, _ in splits])
    print(f"X {X.shape} | k*(全样本) = {K_GLOBAL:.6f} | "
          f"k*(折内) ∈ [{k_fold.min():.6f}, {k_fold.max():.6f}]", flush=True)

    print(f"\n[1/3] 折内跑 {len(dims)} 维 × {len(splits)} 折（n_jobs={N_JOBS}）…", flush=True)
    res = Parallel(n_jobs=N_JOBS, verbose=5)(
        delayed(run_dim)(j, dims[j], X, U[:, j], splits, k_fold, K_GLOBAL)
        for j in range(len(dims))
    )
    print(f"    完成 {time.time()-t0:.1f}s", flush=True)

    # ---- 逐维 × 逐格指标（逐重复算，取中位）+ 多数表决矩阵
    rows = []
    FINAL = {c: {"GT": np.zeros((250, 50), int), "GP": np.zeros((250, 50), int)} for c in CELLS}
    for j, r in enumerate(res):
        dim = r["dim"]
        for c in CELLS:
            ms = [gmetrics(r["GT"][c][k], r["GP"][c][k]) for k in range(N_REPEATS)]
            FINAL[c]["GT"][:, j] = majority(r["GT"][c])
            FINAL[c]["GP"][:, j] = majority(r["GP"][c])
            rows.append({
                "col_4csv": dim, "标尺": c,
                "acc_中位": round(float(np.median([m["acc"] for m in ms])), 6),
                "qwk_中位": round(float(np.median([m["qwk"] for m in ms])), 6),
                "f1_中位": round(float(np.median([m["f1_macro"] for m in ms])), 6),
                "邻档_描述": round(float(np.median([m["adj"] for m in ms])), 6),
                "真值档数": int(len(np.unique(r["gtG"]))),
                "预测档数_众数表决": int(len(np.unique(FINAL[c]["GP"][:, j]))),
            })
    t = pd.DataFrame(rows)
    assert len(t) == 50 * len(CELLS), f"应有 {50*len(CELLS)} 行，实得 {len(t)}"

    # ---- 断言 1：III_full 必须与 T1.4 的分级矩阵逐格相等（两脚本一致性）
    # FINAL[c]["GP"] 的形状是 (样本=250, 维度=50)，与 分级矩阵.csv 同向，不要转置
    mat14 = pd.read_csv(Q1 / "分级矩阵.csv", index_col=0)
    assert list(mat14.columns) == dims, "分级矩阵列序与 4.csv 不一致"
    m14 = mat14.to_numpy(int)
    diff_cells = int((FINAL["III_full"]["GP"] != m14).sum())
    same_dims = int((FINAL["III_full"]["GP"] == m14).all(0).sum())
    print(f"[2/3] 与 T1.4 分级矩阵逐格比对：不一致格数 {diff_cells}（{same_dims}/50 维完全相同）")
    assert diff_cells == 0, (f"III_full 与 T1.4 分级矩阵有 {diff_cells} 格不一致"
                             f"（{same_dims}/50 维完全相同）⇒ 两脚本有一处漂移")

    # ---- 断言 2：阴性对照必须显著变差
    q_iii = float(t[t["标尺"] == "III_full"]["qwk_中位"].median())
    q_bad = float(t[t["标尺"] == "Z_bad"]["qwk_中位"].median())
    assert q_bad < q_iii - 0.05, (f"阴性对照（预测单位错一半）的 QWK 中位 {q_bad:.4f} 未显著低于"
                                  f" III_full 的 {q_iii:.4f} ⇒ 该尺子分辨不出标尺变化，敏感性分析空转")
    print(f"    阴性对照 Z_bad QWK 中位 {q_bad:.4f} < III_full {q_iii:.4f} − 0.05  ✓")

    # ---- 断言 3：敏感性分析必须有信息（至少一方案与 III 判档不同）
    info = {}
    for c in CELLS:
        if c == "III_full":
            continue
        info[c] = {"真值判档": agreement(FINAL["III_full"]["GT"], FINAL[c]["GT"]),
                   "预测判档": agreement(FINAL["III_full"]["GP"], FINAL[c]["GP"])}
    assert any(v["预测判档"]["完全一致率"] < 0.999 for v in info.values()), \
        "所有方案与 III 的预测判档完全一致 ⇒ 敏感性分析无信息，检查是否所有格子走了同一分支"
    print("    至少一方案的预测判档与 III 不同  ✓")

    # ---- 汇总
    def agg(pre: str) -> dict:
        s = t[t["标尺"] == pre]
        # 列名映射：邻档列叫 `邻档_描述`（该指标已降级为描述性，不参与判定）
        colmap = {"acc": "acc_中位", "qwk": "qwk_中位", "f1": "f1_中位", "邻档": "邻档_描述"}
        return {k: {"中位": round(float(s[col].median()), 6),
                    "Q25": round(float(s[col].quantile(.25)), 6),
                    "Q75": round(float(s[col].quantile(.75)), 6)}
                for k, col in colmap.items()}

    # 全样本口径的真值一致性：与 theory.md §2.1 的 37.8% 同口径，便于对账
    U_min, U_span = U.min(0), U.max(0) - U.min(0)
    G3 = to_grade((U - U_min) / K_GLOBAL)
    G1 = to_grade(6.0 * (U - U_min) / U_span)
    Q1s, Q99s = np.quantile(U, 0.01, axis=0), np.quantile(U, 0.99, axis=0)
    G2 = to_grade(6.0 * np.clip((U - Q1s) / (Q99s - Q1s), 0, 1))
    theory_cmp = {"III_vs_I": agreement(G3, G1), "III_vs_II": agreement(G3, G2),
                  "I_vs_II": agreement(G1, G2)}

    summary = {
        "_meta": {
            "配置": f"M1_k{K_TOP}（折内 Spearman 筛 top-{K_TOP}）+ RidgeCV",
            "折计划": f"{N_SPLITS}×{N_REPEATS}, seed={SEED}",
            "k_star_全样本": round(K_GLOBAL, 6),
            "k_star_折内范围": [round(float(k_fold.min()), 6), round(float(k_fold.max()), 6)],
            "判档规则": "clip(rint(0–6 连续值), 0, 6)，与 T1.1/T1.4 一致",
            "模型只训一次": True,
            "口径说明": "同一批折内预测，仅换标尺与尺度参数来源",
            "格子说明": CELL_DESC,
        },
        "各标尺指标": {c: agg(c) for c in CELLS},
        "与III的一致性_真值与预测": info,
        "全样本真值分级一致性（与 theory.md 37.8% 对账口径）": theory_cmp,
        "断言": {
            "与T1.4分级矩阵不一致格数": diff_cells,
            "阴性对照QWK": round(q_bad, 6),
            "III_full_QWK": round(q_iii, 6),
        },
    }
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    t.to_csv(OUT_TAB, index=False, encoding="utf-8")

    print(f"\n[3/3] 写出 {OUT_TAB.name}、{OUT_JSON.name}")
    print("\n=== 各标尺（50 维，逐重复中位再取中位） ===")
    print(f"{'标尺':<10}{'QWK':>9}{'macroF1':>9}{'acc*':>9}{'邻档*':>9}{'vs III 预测完全一致':>22}")
    for c in CELLS:
        a = agg(c)
        ag = "" if c == "III_full" else f"{info[c]['预测判档']['完全一致率']:>20.4f}"
        print(f"{c:<10}{a['qwk']['中位']:>9.4f}{a['f1']['中位']:>9.4f}"
              f"{a['acc']['中位']:>9.4f}{a['邻档']['中位']:>9.4f}{ag}")
    print("* acc / 邻档 为描述性指标，不参与判定")
    print("\n=== 全样本真值分级一致性（对账 theory.md 的 37.8% / 83.7%） ===")
    for k, v in theory_cmp.items():
        print(f"  {k:<10} 完全一致 {v['完全一致率']:.4f}  相差≤1档 {v['相差≤1档率']:.4f}")
    print(f"\n总耗时 {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
