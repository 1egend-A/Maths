# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""T4.2·D7：把 Q1 主模型的 227×50 系数导出，回答赛题验收 ③「化学可解释的 Top 特征方向」

为什么必须新写
--------------
`M1M3_OOF.npz` 只存 OOF 预测、`分组lasso归约自检.json` 只校验 GL 与 sklearn 的系数**一致**
而不留系数本身 ⇒ **系数从未落盘**，第 4.6 节此前无法作答。

口径（与 q1c 逐项对齐，不改任何现役值）
--------------------------------------
- 模型：`M1_k50` = StandardScaler → SpearmanTopK(50)（**折内**选列）→ RidgeCV
- 折计划：RepeatedKFold 5 折 × 5 重复，`random_state=42`，与 q1c **同一份**折
- 系数还原：`w_orig = w_scaled / scaler.scale_`，再按 `sel.idx_` 散回 227 列
  （未入选列记 NaN，**不记 0**——「没被选」与「系数恰为 0」是两件事）
- 符号含义：X 是 log10 浓度，故 `w>0` 意为「该化合物浓度升高 → 该感官强度升高」

判据：为什么盯「符号」而不是「排名」
------------------------------------
`SpearmanTopK` 就是按 |Spearman| 选列的 ⇒ 「某化合物进了 Top-5」**部分是同义反复**，
它只证明筛选器在工作，不证明模型学到了化学通路。
独立信息只有两条：
  1. **符号方向**是否符合化学预期（浓度↑→感官↑ 应为正）—— 回归学的，不受筛选器影响
  2. **折间符号一致率**（25 折里有几折同号）—— 衡量该方向是结构性的还是折间噪声

三层通路（按证据强度分，不混着报）
----------------------------------
- **L1 同物异名**：化学特征与感官维指同一物质，方向无歧义
- **L2 同族同源**：同一风味通路的代表物（如 4-乙烯基愈创木酚 ↔ 丁香/辛香）
- **L3 未命中**：也照实报——不允许只报命中项（否则就是选择性汇报）
"""

from __future__ import annotations

import argparse
import json
import sys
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

N_SPLITS = 5
N_REPEATS = 5
SEED = 42
K = 50
ALPHAS_RIDGE = np.logspace(-2, 3, 20)
N_JOBS = 6

OUT_CSV = "q1j_化学可解释Top特征.csv"
OUT_JSON = "q1j_化学可解释.json"

# ---------------------------------------------------------------- 通路表
# (感官维, 化学特征, 层, 预期符号, 通路说明)
# 预期符号一律 +1：附件 1 给的是浓度/峰面积、附件 4 给的是强度，正向是唯一有化学依据的方向。
# 若实测为负，那是**需要解释的反例**，不是「换个预期」了事。
#
# ★ 一个必须写进正文的坑（本轮实测踩到）：
#   `X4.ethyl.guaiacol`（4-乙基愈创木酚）名字与 `X4vg`（4-乙烯基愈创木酚）极像，但**不是同物**：
#   与 `X4VG` 列 Spearman 仅 −0.074，与 `X4vg` 感官 −0.359。按名字猜通路会直接猜反。
#   ⇒ 同名锚点只能取**全名相同**的列（`X4VG`），其余一律先查相关再定层。
PATHWAYS = [
    ("dms", "DMS", "L1", +1, "二甲基硫醚：同名；赛题 §四·一 验收③ 点名的那条"),
    ("diacetyl", "X2.3.butanedione", "L1", +1, "2,3-丁二酮即双乙酰：同物异名"),
    ("lactic", "lactic_acid.mg.L.", "L1", +1, "乳酸：同名（化学表单位 mg/L）"),
    ("acetic", "acetic_acid.g.L.", "L1", +1, "乙酸：同名（化学表单位 g/L）"),
    ("A_esters_isoaa", "isopentyl_acetate", "L1", +1, "乙酸异戊酯 = isopentyl/isoamyl acetate：同物异名"),
    ("A_esters_ethac", "ethyl_acetate", "L1", +1, "乙酸乙酯：同名"),
    ("X4vg", "X4VG", "L1", +1, "4-乙烯基愈创木酚：附 1 有全名同名列 X4VG（非 X4.ethyl.guaiacol）"),
    ("clove", "eugenol", "L2", +1, "丁香酚：丁香气味代表物"),
    ("A_hops_citrus", "citronellol", "L2", +1, "香茅醇：柑橘/花香酒花萜类"),
    ("A_esters_fruity", "ethyl_hexanoate", "L2", +1, "己酸乙酯：果香酯类的代表物"),
]


# ---------------------------------------------------------------- 与 q1c 同源
def spearman_fast(x: np.ndarray, y: np.ndarray) -> float:
    rx = rankdata(x)
    ry = rankdata(y)
    rx = rx - rx.mean()
    ry = ry - ry.mean()
    d = np.sqrt((rx * rx).sum() * (ry * ry).sum())
    return float((rx * ry).sum() / d) if d > 0 else 0.0


class SpearmanTopK(BaseEstimator, TransformerMixin):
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


def make_pipe() -> Pipeline:
    return Pipeline([
        ("sc", StandardScaler()),
        ("sel", SpearmanTopK(k=K)),
        ("m", RidgeCV(alphas=ALPHAS_RIDGE)),
    ])


def fit_dim(j: int, dim: str, X: np.ndarray, y: np.ndarray, splits: list) -> dict:
    """跑 25 折，返回 (25, 227) 系数矩阵；未入选记 NaN。"""
    p = X.shape[1]
    W = np.full((len(splits), p), np.nan)
    alphas = np.full(len(splits), np.nan)
    for f, (tr, te) in enumerate(splits):
        pipe = make_pipe()
        pipe.fit(X[tr], y[tr])
        sc = pipe.named_steps["sc"]
        sel = pipe.named_steps["sel"]
        m = pipe.named_steps["m"]
        w_scaled = np.asarray(m.coef_, float)
        # 还原到原始（log10 浓度）尺度：标准化是 x' = (x-mu)/sd ⇒ w_orig = w/sd
        w_orig = w_scaled / np.asarray(sc.scale_, float)[sel.idx_]
        W[f, sel.idx_] = w_orig
        alphas[f] = float(m.alpha_)
    return {"dim": dim, "W": W, "alphas": alphas}


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录（缺 data/raw/附件）")


# 列名规则分类（**只用可核验的列名特征，不做语义猜测**；附件 1 的数据说明里没有分组标注）
UNIT_SUFFIX = (".mg.L.", ".g.L.", ".EBC.", ".v.v.")
SUM_SUFFIX = "_sum"
# 少数无单位后缀、但字面就不是化合物名的整体指标。只列 4 个，且全部是
# 「单凭列名即可判定不是某一种化合物」的——凡需斟酌的一律不列入，宁可漏标
# （CS2 是二硫化碳、glycerol 是甘油，都是化合物，故不在此列）。
WHOLE_MEASURE = {"pH", "kcalperc", "unfermentables", "bitterness"}


def col_kind(name: str) -> str:
    """返回 加总派生 / 带单位指标 / 整体指标 / 化合物。"""
    if name.endswith(SUM_SUFFIX):
        return "加总派生"
    if name.endswith(UNIT_SUFFIX):
        return "带单位指标"
    if name in WHOLE_MEASURE:
        return "整体指标"
    return "化合物"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--neg", type=int, default=0, choices=[0, 1],
                    help="1 = 阴性对照：逐维独立打乱 y 后重跑，检验「方向符合」是否只是噪声")
    ap.add_argument("--neg-out", type=str, default="",
                    help="阴性对照的输出目录（默认落 证据/Q1/_阴性对照/）")
    args = ap.parse_args()
    is_neg = (args.neg == 1)

    comp = _find_comp_dir()
    print(f"COMP_DIR = {comp}", flush=True)
    q1 = comp / "证据" / "Q1"
    if is_neg:
        od = Path(args.neg_out) if args.neg_out else (q1 / "_阴性对照")
        od.mkdir(parents=True, exist_ok=True)
        print("!! 阴性对照模式：逐维独立打乱 y，标签与预测已断开", flush=True)
    else:
        od = q1

    Xdf = pd.read_csv(comp / "data" / "processed" / "chem_log_noNAN.csv", index_col=0)
    d4 = pd.read_csv(comp / "data" / "raw" / "附件" / "4.csv", index_col=0)
    assert list(Xdf.index) == list(d4.index), "化学矩阵与感官表行索引顺序不一致"
    cols = list(Xdf.columns)
    dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    assert len(dims) == 50 and Xdf.shape == (250, 227), f"形状异常 {Xdf.shape}/{len(dims)}"

    X = Xdf.to_numpy(float)
    assert np.isfinite(X).all(), "X 存在非有限值"

    # 阴性对照：只打乱 y（每维独立），X 与折计划不动 ⇒ 若「方向符合」仍高，说明判据无判别力
    Y = d4[dims].to_numpy(float).copy()
    if is_neg:
        rng = np.random.default_rng(20261024)
        for j in range(Y.shape[1]):
            rng.shuffle(Y[:, j])
        d4 = d4.copy()
        d4[dims] = Y
        print("   已打乱 50 维 y（seed=20261024）", flush=True)

    # 与 q1c 完全同源的折计划
    rkf = RepeatedKFold(n_splits=N_SPLITS, n_repeats=N_REPEATS, random_state=SEED)
    splits = list(rkf.split(X))
    assert len(splits) == 25, f"折数应为 25，实得 {len(splits)}"

    print(f"[1/3] 跑 {K} 特征 × 50 维 × 25 折（n_jobs={N_JOBS}）…", flush=True)
    res = Parallel(n_jobs=N_JOBS, verbose=0)(
        delayed(fit_dim)(j, dims[j], X, d4[dims[j]].to_numpy(float), splits)
        for j in range(50)
    )

    # ---------------------------------------------------------------- 汇总
    rows = []
    per_dim_top = {}
    STAT = {}   # dim -> {"mean_w","n_in","sign_cons","dom","rank","rank_s"}，供通路核验查表
    for r in res:
        W = r["W"]                      # (25, 227) 含 NaN
        dim = r["dim"]
        n_in = np.isfinite(W).sum(axis=0)          # 每列被选入几折（0–25）
        # 逐列 nan 均值；全 NaN 列置 0 并单独用 n_in==0 判（不参与排名）
        mean_w = np.zeros(227)
        with np.errstate(invalid="ignore"):
            for k in np.where(n_in > 0)[0]:
                v = W[:, k]
                mean_w[k] = v[np.isfinite(v)].mean()
        n_pos = np.nansum(W > 0, axis=0)
        n_neg = np.nansum(W < 0, axis=0)
        sign_cons = np.where(n_in > 0, np.maximum(n_pos, n_neg) / np.maximum(n_in, 1), np.nan)
        dom = np.where(n_in > 0, np.where(n_pos >= n_neg, 1, -1), 0)
        # 排名：|mean_w| 在「至少入选 1 折」的列里降序
        cand = np.where(n_in > 0)[0]
        order = cand[np.argsort(-np.abs(mean_w[cand]))]
        rank = np.full(227, np.nan)
        rank[order] = np.arange(1, len(order) + 1)
        # 稳健榜：只在 ≥50% 折入选的列里再排一次（正文可引用更保守的版本）
        stable = cand[n_in[cand] >= int(np.ceil(25 * 0.5))]
        order_s = stable[np.argsort(-np.abs(mean_w[stable]))]
        rank_s = np.full(227, np.nan)
        rank_s[order_s] = np.arange(1, len(order_s) + 1)

        STAT[dim] = {"mean_w": mean_w, "n_in": n_in, "sign_cons": sign_cons,
                     "dom": dom, "rank": rank, "rank_s": rank_s, "n_cand": len(cand)}

        per_dim_top[dim] = {
            "top": [
                {
                    "特征": cols[i],
                    "类": col_kind(cols[i]),
                    "平均系数": round(float(mean_w[i]), 6),
                    "入选折数": int(n_in[i]),
                    "符号一致率": round(float(sign_cons[i]), 4),
                    "主导符号": int(dom[i]),
                    "排名_全体": int(rank[i]),
                    "排名_稳健": (None if not np.isfinite(rank_s[i]) else int(rank_s[i])),
                }
                for i in order[:5]
            ],
            "入选列数": int(len(cand)),
            "alpha中位": round(float(np.nanmedian(r["alphas"])), 6),
        }
        for i in order[:10]:
            rows.append({
                "感官维": dim, "化学特征": cols[i], "类": col_kind(cols[i]),
                "排名": int(rank[i]),
                "平均系数": round(float(mean_w[i]), 6),
                "入选折数": int(n_in[i]),
                "符号一致率": round(float(sign_cons[i]), 4),
                "主导符号": int(dom[i]),
                "排名_稳健": (np.nan if not np.isfinite(rank_s[i]) else int(rank_s[i])),
            })

    # ---------------------------------------------------------------- 同名锚点自动检测
    # 目的：证明「通路表没有漏掉明显的同名/近名列」。只做字面匹配，不做语义猜测
    # （语义猜测必须有实测方向佐证，否则就是按名字编故事）。
    lower2col = {}
    for c in cols:
        lower2col.setdefault(c.lower(), []).append(c)
    same_name = []
    for dim in dims:
        key = dim.lower().replace("_", "")
        exact = lower2col.get(dim.lower(), [])
        loose = [c for c in cols if c.lower().replace("_", "").replace(".", "") == key]
        hit = sorted(set(exact) | set(loose))
        if hit:
            same_name.append({"感官维": dim, "同名化学列": hit})
    print(f"    同名锚点（忽略大小写/下划线/点）：{len(same_name)} 条", flush=True)
    for s in same_name:
        print(f"      {s['感官维']:<18}→ {', '.join(s['同名化学列'])}", flush=True)

    # ---------------------------------------------------------------- 通路核验
    check = []
    for dim, feat, layer, expect, why in PATHWAYS:
        base = {"感官维": dim, "化学特征": feat, "层": layer, "通路": why}
        if feat not in cols:
            check.append({**base, "状态": "特征不在 227 列内"})
            continue
        i = cols.index(feat)
        S = STAT[dim]
        n_in = int(S["n_in"][i])
        if n_in == 0:
            check.append({**base, "状态": "25 折均未入选", "入选折数": 0})
            continue
        check.append({
            **base, "状态": "已核", "入选折数": n_in,
            "平均系数": round(float(S["mean_w"][i]), 6),
            "主导符号": int(S["dom"][i]), "预期符号": expect,
            "符号一致率": round(float(S["sign_cons"][i]), 4),
            "排名": int(S["rank"][i]), "候选列数": int(S["n_cand"]),
            "方向符合预期": bool(int(S["dom"][i]) == expect),
        })

    n_l1 = [c for c in check if c["层"] == "L1" and c.get("状态") == "已核"]
    n_ok = [c for c in check if c.get("方向符合预期") is True]
    l1_ok = [c for c in n_l1 if c.get("方向符合预期") is True]

    # ---------------------------------------------------------------- 可解释性的边界
    # 每维 Top-5 的分类计数：250 个位置里有多少不是化合物
    kind_cnt = {"化合物": 0, "带单位指标": 0, "整体指标": 0, "加总派生": 0}
    feat_cnt = {}
    for dim in dims:
        for t in per_dim_top[dim]["top"]:
            kind_cnt[t["类"]] += 1
            feat_cnt[t["特征"]] = feat_cnt.get(t["特征"], 0) + 1
    # 「通用预测子」：在 ≥20 维的 Top-5 里都出现的特征
    generalist = {f: n for f, n in sorted(feat_cnt.items(), key=lambda x: -x[1]) if n >= 20}
    n_generalist_pos = sum(generalist.values())
    n_noncompound = kind_cnt["带单位指标"] + kind_cnt["整体指标"] + kind_cnt["加总派生"]

    # 同义反复危险名单：感官维与化学列**测的几乎是同一件事**，若进 Top-5 不能算独立通路证据。
    # 只列经人工核过的两条（不自动匹配：`alcohol`⊂`isoamyl_alcohol`、`lactic`⊂`lactic_acid`
    # 这类是不同物质，自动子串匹配会大面积误报）。
    TAUTOLOGY = [
        ("bitternes", "bitterness", "感官苦味 ↔ IBU 苦度：同一属性的两种测法"),
        ("co2", "CO2.PSI.", "感官 CO₂ 感 ↔ 溶解 CO₂ 压力：同一属性的两种测法"),
    ]
    taut_hits = []
    for dim, c, why in TAUTOLOGY:
        if dim in per_dim_top and c in cols:
            ranks = {t["特征"]: t["排名_全体"] for t in per_dim_top[dim]["top"]}
            taut_hits.append({"感官维": dim, "化学列": c, "说明": why,
                              "是否进该维Top5": c in ranks,
                              "排名_若进": ranks.get(c)})

    # ---------------------------------------------------------------- 筛选位次（解释「为什么只入选 k 折」）
    # SpearmanTopK 按 |Spearman| 取前 50 ⇒ 某特征在 227 列里的 |rho| 位次直接决定入选概率
    rho_rank = {}
    for dim, feat, layer, expect, why in PATHWAYS:
        if feat not in cols:
            continue
        y = d4[dim].to_numpy(float)
        r = np.array([abs(np.corrcoef(rankdata(X[:, j]), rankdata(y))[0, 1]) for j in range(X.shape[1])])
        i = cols.index(feat)
        rho_rank[f"{dim}|{feat}"] = {
            "abs_rho": round(float(r[i]), 4),
            "位次": int((r > r[i]).sum() + 1),
            "列数": X.shape[1],
            "能否进前50": bool((r > r[i]).sum() < K),
        }
    for c in check:
        key = f"{c['感官维']}|{c['化学特征']}"
        if key in rho_rank:
            c["筛选位次"] = rho_rank[key]

    out = {
        "_meta": {
            "用途": "赛题 §四·一 验收③：至少 1 个化学可解释的 Top 特征方向",
            "阴性对照": bool(is_neg),
            "模型": "M1_k50 = StandardScaler → 折内 SpearmanTopK(50) → RidgeCV",
            "折计划": "RepeatedKFold 5 折 × 5 重复，seed=42（与 q1c 同一份）",
            "系数还原": "w_orig = w_scaled / scaler.scale_，按 sel.idx_ 散回 227 列；未入选记 NaN",
            "符号含义": "X 为 log10 浓度 ⇒ w>0 表示浓度升高、该感官强度升高",
            "判据": "符号方向 + 折间符号一致率；不以「是否进 Top-5」为判据（筛选器按 |Spearman| 选列，排名含同义反复）",
            "量纲限制": "X 是混量纲（A 组 log10 浓度 / C 组 log10 峰面积）⇒ 系数只能读**符号**，"
                        "不能读「浓度每升 10 倍的效应量」。正文不得把 |系数| 当弹性解释。",
            "性质": "只新增产物，不改任何现役数值",
            "幂等": "不含时间戳，seed 固定，重跑逐字节相同",
        },
        "同名锚点": same_name,
        "通路核验": check,
        "Top5分类计数": {**kind_cnt, "总位置": len(dims) * 5,
                         "分类规则": "列名后缀 .mg.L./.g.L./.EBC./.v.v. → 带单位指标；_sum → 加总派生；"
                                     "pH/kcalperc/unfermentables/bitterness → 整体指标；其余 → 化合物。"
                                     "附件 1 数据说明无官方分组标注，故只采列名可核验规则，需斟酌者一律归化合物（宁可漏标）"},
        "通用预测子": {
            "定义": "在 ≥20 维的 Top-5 中都出现的特征（说明它是跨维度的通用预测子，不指向特定通路）",
            "清单": generalist,
            "占据位置数": n_generalist_pos,
            "占总位置比": round(n_generalist_pos / (len(dims) * 5), 4),
        },
        "非化合物占比": round(n_noncompound / (len(dims) * 5), 4),
        "同义反复核验": taut_hits,
        "小结": {
            "通路总数": len(check),
            "已核数": sum(1 for c in check if c.get("状态") == "已核"),
            "方向符合预期数": len(n_ok),
            "L1通路数": len(n_l1),
            "L1方向符合数": len(l1_ok),
            "验收③是否满足": bool(len(n_ok) >= 1),
        },
        "逐维Top5": per_dim_top,
        # 平铺锚点：护照 json_path 按 '.' 分段、取不到数组元素，故把正文要引的标量单列一份
        "登记锚点": {
            "通路方向符合数": len(n_ok),
            "L1方向符合数": len(l1_ok),
            "L1通路数": len(n_l1),
            "X4VG排名": next((c["排名"] for c in check
                             if c["感官维"] == "X4vg" and c.get("状态") == "已核"), None),
            "X4VG系数": next((c["平均系数"] for c in check
                             if c["感官维"] == "X4vg" and c.get("状态") == "已核"), None),
            "非化合物占比": round(n_noncompound / (len(dims) * 5), 4),
            "通用预测子占比": round(n_generalist_pos / (len(dims) * 5), 4),
            "全折入选通路数": sum(1 for c in check
                                if c.get("状态") == "已核" and c["入选折数"] == N_SPLITS * N_REPEATS),
        },
    }
    sfx = "_neg1" if is_neg else ""
    pj = od / (OUT_JSON.replace(".json", sfx + ".json"))
    pc = od / (OUT_CSV.replace(".csv", sfx + ".csv"))
    pj.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pd.DataFrame(rows).to_csv(pc, index=False, encoding="utf-8")

    # ---------------------------------------------------------------- 终端
    print(f"\n[2/3] 通路核验（{len(check)} 条，符号为正 = 浓度升高该感官增强）")
    print(f"{'感官维':<16}{'化学特征':<24}{'层':<4}{'入选':>5}{'系数':>10}{'符号':>5}{'一致':>7}{'排名':>7}  判定")
    for c in check:
        if c.get("状态") != "已核":
            print(f"{c['感官维']:<16}{c['化学特征']:<24}{c['层']:<4}   —— {c['状态']}")
            continue
        flag = "✓ 符合" if c["方向符合预期"] else "✗ 反向"
        print(f"{c['感官维']:<16}{c['化学特征']:<24}{c['层']:<4}{c['入选折数']:>5}"
              f"{c['平均系数']:>10.4f}{c['主导符号']:>5}{c['符号一致率']:>7.2f}"
              f"{str(c['排名']):>7}  {flag}")
    print(f"\n[小结] 方向符合预期 {len(n_ok)}/{len(check)}（L1 {len(l1_ok)}/{len(n_l1)}）"
          f"｜验收③ {'满足' if len(n_ok) >= 1 else '不满足'}")
    print(f"[边界] 50 维 Top-5（{len(dims)*5} 个位置）里：化合物 {kind_cnt['化合物']}、"
          f"带单位指标 {kind_cnt['带单位指标']}、整体指标 {kind_cnt['整体指标']}、加总派生 {kind_cnt['加总派生']}"
          f" ⇒ 非化合物占 {n_noncompound/(len(dims)*5)*100:.1f}%")
    print(f"[通用预测子] {n_generalist_pos} 个位置被 {len(generalist)} 个跨维通用子占据"
          f"（{n_generalist_pos/(len(dims)*5)*100:.1f}%）：{generalist}")
    for h in taut_hits:
        print(f"[同义反复] {h['感官维']:<12}↔ {h['化学列']:<14} 进Top5={h['是否进该维Top5']}"
              f"（排名 {h['排名_若进']}）｜{h['说明']}")
    print("[筛选位次] 只入选少数折的通路，根因是 |Spearman| 位次本就在 50 名外：")
    for k, v in rho_rank.items():
        if not v["能否进前50"] or v["位次"] > K * 0.6:
            print(f"    {k:<34} |rho|={v['abs_rho']:.4f} 位次 {v['位次']}/{v['列数']}")
    print(f"[3/3] [写] {pj.relative_to(comp)}  {pj.stat().st_size} B")
    print(f"      [写] {pc.relative_to(comp)}  {len(rows)} 行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
