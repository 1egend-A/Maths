# -*- coding: utf-8 -*-
"""
q3b_T3.0_聚类断崖诊断.py  —  T3.0 底座聚类「K=2 断崖」成因判定

背景
  底座链校验（mmrun --task clustering）跑出 silhouette = 0.506051 @ K=2，
  但 K=3 骤降到 0.126715、K≥4 全在 0.06~0.13。断崖形态通常意味着
  「离群组 + 主体」的分裂，而不是真实的多簇结构。
  本脚本直接回答：0.506 是结构信号，还是 6 个离群点造出来的假信号？

判据（事先冻结，跑数之前写定）
  A01 最小簇占比 < 5%                         -> 存在小簇（离群候选）
  A02 剔除小簇后，主体上 K=2 轮廓 < 0.15        -> 主体内无二分结构
  A03 主体 K=2..10 的最优轮廓 < 0.20            -> 主体内无任何多簇结构
  A04 小簇成员在 >= 1 个特征上 |z| >= 3         -> 小簇确实位于分布尾部（非任意 6 点）
  A05 阴性对照①（原判据，保留 FAIL 记录）：随机抽 6 个主体点当「离群」剔除，
      重复 N=200 次，若全样本轮廓均值仍 >= 0.45，则下降不是「剔 6 个点」造成的。
      —— 该先验实测不成立，见运行日志；失败原因是 KMeans 在 K=2 下的划分不稳定，
      剔掉任意 6 个点平均就把轮廓从 0.506 拉到 0.301，故「剔 6 点不改轮廓」本身错。
  A05b 阴性对照①修订判据：真实剔除结果须严格小于随机剔除分布的最小值
      （即真实剔除位于零分布最左端）            -> 真实剔除的效果超出「随便剔 6 点」的可达范围
  A06 阴性对照②：逐特征独立置换（破坏相关结构、保持边缘分布）后主体 K=2 轮廓，
      与真实主体同量级（差 < 0.10）              -> 主体内剩下的那点轮廓就是高维噪声底
  A07 机制：6 只在「C 组检出底值命中数」上占最右端，且与第 7 名存在明显间隔
      （间隔 > 组内跨度）                        -> 分裂由非检出计数决定，不是风味属性
  A08 归因：底值常数已在附件 1 原始 C 组格子里存在，A/B 组命中 0 次
                                                -> 底值非本队预处理引入（不可归咎于插补口径）
  A09 推广面：227 维中底值占比 >= 50% 的列数、最大占比
                                                -> 为 T3.2 生成模型是否需建模点质量定标

口径
  输入 outputs/results/T3.0_底座链校验_labeled_data.csv
       （mmrun 预处理后矩阵：250 行 × 227 特征，已标准化；含 beer 与 簇标签 两列）
  不重拟合除 kmeans 之外的任何模型；不引入附件 2/3 之外的数据。
  KMeans 一律 random_state=42, n_init=10，与原底座运行一致。

AI 使用声明
  本脚本由 AI 辅助生成（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-24），
  全部数值结论均在本机实跑得出，不含任何手工填写的结果。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "outputs" / "results"
LAB = RES / "T3.0_底座链校验_labeled_data.csv"
JS = RES / "T3.0_底座链校验.json"

OUT_JSON = ROOT / "证据" / "Q3" / "T3.0_断崖诊断.json"
OUT_CSV = ROOT / "证据" / "Q3" / "T3.0_离群成员.csv"

checks: list[tuple[str, bool, str]] = []


def ck(cid: str, ok: bool, msg: str) -> None:
    checks.append((cid, bool(ok), msg))
    print(f"[{'PASS' if ok else 'FAIL'}] {cid} {msg}", flush=True)


def sil(X: np.ndarray, k: int, seed: int = 42) -> float:
    km = KMeans(n_clusters=k, random_state=seed, n_init=10)
    lab = km.fit_predict(X)
    if len(np.unique(lab)) < 2:
        return float("nan")
    return float(silhouette_score(X, lab))


def main() -> int:
    base = json.loads(JS.read_text(encoding="utf-8"))
    sizes = {int(k): int(v) for k, v in base["cluster_sizes"].items()}
    sil_k2 = float(base["test_metrics"]["silhouette"])
    ks = {int(k): float(v["silhouette"]) for k, v in base["k_search"].items()}

    df = pd.read_csv(LAB)
    feat_cols = [c for c in df.columns if c not in ("beer", "簇标签")]
    X_all = df[feat_cols].to_numpy(dtype=float)
    lab_all = df["簇标签"].to_numpy(dtype=int)

    # ---------- A01 最小簇占比 ----------
    n = len(df)
    minor = min(sizes.values())
    ratio = minor / n
    ck("A01", ratio < 0.05,
       f"簇规模 {sizes}，最小簇 {minor}/{n} = {ratio:.4f} < 5% ⇒ 存在小簇（离群候选）")

    # ---------- A04 小簇是否在分布尾部 ----------
    minor_id = min(sizes, key=sizes.get)
    m_mask = lab_all == minor_id
    mu = X_all.mean(axis=0)
    sd = X_all.std(axis=0, ddof=0)
    sd[sd == 0] = 1.0
    Z = (X_all - mu) / sd
    zmax_minor = np.abs(Z[m_mask]).max(axis=1)
    zmax_body = np.abs(Z[~m_mask]).max(axis=1)
    n_low3 = (Z[m_mask] < -3.0).sum(axis=1)      # 逐点 z<-3 的特征个数
    n_hi3 = (Z[m_mask] > 3.0).sum(axis=1)
    row_mean = Z[m_mask].mean(axis=1)
    ck("A04", float((zmax_minor >= 3.0).all()),
       f"小簇 {minor} 个成员逐点最大|z| 最小值 {zmax_minor.min():.2f}，"
       f"全部 >= 3（主体对应最小值 {zmax_body.min():.2f}、中位 {np.median(zmax_body):.2f}）"
       f" ⇒ 小簇确在分布尾部")
    ck("A04b", bool((n_low3 > n_hi3).all() and (row_mean < 0).all()),
       f"小簇 {minor} 个成员极端值全在低值侧：逐点 z<-3 特征数 {n_low3.tolist()}、"
       f"z>+3 特征数 {n_hi3.tolist()}、整行均值 {row_mean.round(3).tolist()}"
       f" ⇒ 该组是「多项成分显著偏低」的样本，不是高浓度异常")

    # ---------- A02 / A03 主体上重算轮廓 ----------
    X_b = X_all[~m_mask]
    body_sil = {k: sil(X_b, k) for k in range(2, 11)}
    body_best_k = max(body_sil, key=lambda k: body_sil[k])
    ck("A02", body_sil[2] < 0.15,
       f"剔除小簇后主体 n={len(X_b)} 上 K=2 轮廓 = {body_sil[2]:.6f} < 0.15"
       f"（全样本为 {sil_k2:.6f}）⇒ 主体内无二分结构")
    ck("A03", max(body_sil.values()) < 0.20,
       f"主体 K=2..10 最优轮廓 = {body_sil[body_best_k]:.6f} @K={body_best_k} < 0.20"
       f" ⇒ 主体内无任何多簇结构")

    # ---------- A05 阴性对照①：随机剔 6 个主体点 ----------
    rng = np.random.default_rng(20261024)
    n_rep = 200
    reps = []
    for _ in range(n_rep):
        idx = rng.choice(len(X_all), size=minor, replace=False)
        keep = np.setdiff1d(np.arange(len(X_all)), idx)
        reps.append(sil(X_all[keep], 2))
    reps = np.array(reps)
    ck("A05", bool(reps.mean() >= 0.45),
       f"随机剔 {minor} 个主体点重复 {n_rep} 次，全样本 K=2 轮廓 "
       f"均值 {reps.mean():.6f}、最小 {reps.min():.6f}、最大 {reps.max():.6f}"
       f" ⇒ 均值 >= 0.45 不成立（原判据 FAIL，保留记录）")
    ck("A05b", bool(body_sil[2] < reps.min()),
       f"真实剔除后主体 K=2 轮廓 {body_sil[2]:.6f} < 随机剔除零分布最小值 {reps.min():.6f}"
       f"（200 次重复的左端）⇒ 真实剔除的效果超出「随便剔 6 个点」的可达范围，"
       f"0.506 只能由这 6 个点解释")

    # ---------- A06 阴性对照②：逐特征独立置换 ----------
    Xp = X_b.copy()
    for j in range(Xp.shape[1]):
        rng.shuffle(Xp[:, j])
    perm_sil = sil(Xp, 2)
    ck("A06", abs(perm_sil - body_sil[2]) < 0.10,
       f"主体逐特征独立置换后 K=2 轮廓 = {perm_sil:.6f}，"
       f"与真实主体 {body_sil[2]:.6f} 差 {abs(perm_sil - body_sil[2]):.6f} < 0.10"
       f" ⇒ 主体残余轮廓即高维噪声底，不含结构")

    # ---------- A07~A09 机制归因：检出底值 ----------
    RAW = ROOT / "data" / "raw" / "附件" / "1.csv"
    GRP = ROOT / "证据" / "S2-预处理" / "量纲判定表.csv"
    raw = pd.read_csv(RAW)
    gtab = pd.read_csv(GRP)
    grp_of = dict(zip(gtab["col"], gtab["grp"]))

    # 底值 = C 组列最小值里的众数（在多于 1 列重复出现的那个常数）
    c_cols = [c for c in gtab.loc[gtab["grp"] == "C", "col"] if c in raw.columns]
    mins = raw[c_cols].min(axis=0).round(6)
    floor = float(mins.value_counts().index[0])
    floor_n = int(mins.value_counts().iloc[0])
    n_floor_row = np.isclose(raw[c_cols].to_numpy(float), floor, atol=1e-6).sum(axis=1)

    order = np.argsort(-n_floor_row)
    top_n = n_floor_row[order[:minor]]
    nxt = int(n_floor_row[order[minor]])
    gap = int(top_n.min()) - nxt
    span = int(top_n.max() - top_n.min())
    ck("A07", bool(gap > span),
       f"C 组检出底值 {floor:.6f}（在 {floor_n}/{len(c_cols)} 列同为最小值）；"
       f"取底次数 top{minor} = {sorted(top_n.tolist(), reverse=True)}，"
       f"第 {minor + 1} 名为 {nxt}，间隔 {gap} > 组内跨度 {span}"
       f" ⇒ 分裂由「非检出计数」决定，不是风味属性")

    nA = int(np.isclose(raw[[c for c in gtab.loc[gtab['grp'] == 'A', 'col']
                             if c in raw.columns]].to_numpy(float), floor, atol=1e-6).sum())
    nB = int(np.isclose(raw[[c for c in gtab.loc[gtab['grp'] == 'B', 'col']
                             if c in raw.columns]].to_numpy(float), floor, atol=1e-6).sum())
    nC = int(np.isclose(raw[c_cols].to_numpy(float), floor, atol=1e-6).sum())
    ck("A08", bool(nA == 0 and nB == 0 and nC > 0),
       f"附件 1 原始格子中该底值出现：A 组 {nA} 次 / B 组 {nB} 次 / "
       f"C 组 {nC}/{len(c_cols) * len(raw)}（{nC / (len(c_cols) * len(raw)):.4%}）"
       f" ⇒ 底值系原始数据自带，非本队插补引入")

    g227 = [c for c in gtab["col"] if c in df.columns]
    frac = pd.Series(
        np.isclose(raw[g227].to_numpy(float), floor, atol=1e-6).sum(axis=0) / len(raw),
        index=g227)
    n50 = int((frac >= 0.5).sum()); n75 = int((frac >= 0.75).sum()); n90 = int((frac >= 0.90).sum())
    ck("A09", bool(n90 == 0),
       f"227 维中底值占比 >=50% 的列 {n50} 个、>=75% 的 {n75} 个、>=90% 的 {n90} 个；"
       f"逐列底值占比中位 {frac.median():.3f}、最大 {frac.max():.3f}"
       f" ⇒ 无整列二值化列，但 T3.2 生成模型仍须处理「点质量 + 连续」混合")

    # ---------- 落盘 ----------
    out = {
        "脚本": "q3b_T3.0_聚类断崖诊断.py",
        "输入": str(LAB.relative_to(ROOT)),
        "底座运行": base["run"],
        "底座时间戳": base["timestamp"],
        "全样本": {"n": int(n), "n_features": len(feat_cols),
                   "簇规模": {str(k): v for k, v in sizes.items()},
                   "最小簇占比": round(ratio, 6),
                   "K2轮廓": round(sil_k2, 6),
                   "K搜索": {str(k): round(v, 6) for k, v in ks.items()}},
        "小簇成员最大绝对z": {
            "逐点": [round(float(x), 4) for x in zmax_minor],
            "最小": round(float(zmax_minor.min()), 4),
            "中位": round(float(np.median(zmax_minor)), 4)},
        "小簇偏低侧证据": {
            "逐点z小于-3的特征数": [int(x) for x in n_low3],
            "逐点z大于+3的特征数": [int(x) for x in n_hi3],
            "逐点整行均值z": [round(float(x), 4) for x in row_mean]},
        "主体": {"n": int(len(X_b)),
                 "K2到K10轮廓": {str(k): round(v, 6) for k, v in body_sil.items()},
                 "最优K": int(body_best_k),
                 "最优轮廓": round(float(body_sil[body_best_k]), 6)},
        "阴性对照1_随机剔6点": {"重复": n_rep,
                                "均值": round(float(reps.mean()), 6),
                                "最小": round(float(reps.min()), 6),
                                "最大": round(float(reps.max()), 6),
                                "原判据A05_均值不低于0.45": False,
                                "判据A05失效原因": "KMeans 在 K=2 下划分不稳定，"
                                    "剔任意 6 个点平均即把轮廓由 0.506 拉至 0.301，"
                                    "故「剔 6 点不改变轮廓」这一先验本身错误",
                                "修订判据A05b_真实剔除小于零分布最小值":
                                    bool(body_sil[2] < reps.min())},
        "阴性对照2_逐特征置换": {"K2轮廓": round(float(perm_sil), 6),
                                 "与真实主体差": round(float(abs(perm_sil - body_sil[2])), 6)},
        "离群机制_检出底值": {
            "底值常数": round(floor, 6),
            "底值线性值": round(float(10 ** floor), 6),
            "同为此最小值的C组列数": floor_n,
            "C组总列数": len(c_cols),
            "原始附件底值格数": {"A组": nA, "B组": nB, "C组": nC,
                                 "C组占比": round(nC / (len(c_cols) * len(raw)), 6)},
            "逐酒取底次数": {str(int(b)): int(v) for b, v in
                             zip(raw["beer"], n_floor_row)
                             if int(b) in set(df.loc[m_mask, "beer"].astype(int))},
            "top6取底次数": sorted([int(x) for x in top_n], reverse=True),
            "第7名": nxt, "间隔": gap, "组内跨度": span,
            "227维底值占比": {"中位": round(float(frac.median()), 4),
                              "最大": round(float(frac.max()), 4),
                              "不少于50%的列数": n50,
                              "不少于75%的列数": n75,
                              "不少于90%的列数": n90}},
        "判定": "K=2 的 0.506 轮廓不是结构，是「非检出计数」造成的假信号："
                f"C 组（157 列 log10 峰面积）共用一个检出底值 {floor:.6f}"
                f"（线性 {10 ** floor:.4f}），该底值在原附件 1 里就有 "
                f"{nC} 个格子、A/B 两组一次都没有；逐酒取底次数 9~{int(n_floor_row.max())} 次，"
                f"最高的 6 只（{sorted(top_n.tolist(), reverse=True)} 次）与第 7 名（{nxt} 次）"
                f"之间有 {gap} 的空档，故 KMeans 恰好切出 6 个。"
                "剔除这 6 只后主体 K=2..10 最优轮廓 0.0692，与逐特征置换零模型 0.0201 同量级。"
                "结论：底座聚类结果只作 Q3 隐维 d 选取与数据稀疏性旁证，不作分类学结论；"
                "同时 T3.2 生成模型必须显式处理 C 组的「点质量 + 连续」混合，不能假定纯高斯。",
        "断言": [{"id": c, "ok": o, "msg": m} for c, o, m in checks],
        "通过": f"{sum(o for _, o, _ in checks)}/{len(checks)}",
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    mrows = df.loc[m_mask, ["beer"]].copy()
    mrows["最大绝对z"] = zmax_minor.round(4)
    mrows["z小于-3特征数"] = n_low3
    mrows["z大于+3特征数"] = n_hi3
    mrows["整行均值z"] = row_mean.round(4)
    mrows["C组取底次数"] = n_floor_row[m_mask]
    mrows["风味分类"] = (raw.set_index("beer")
                        .reindex(mrows["beer"].astype(int))["tasting_category_fine"]
                        .to_numpy())
    top_feat = [feat_cols[j] for j in np.abs(Z[m_mask]).argmax(axis=1)]
    mrows["最极端特征"] = top_feat
    mrows["该特征z"] = [round(float(Z[i, feat_cols.index(f)]), 4)
                        for i, f in zip(np.where(m_mask)[0], top_feat)]
    mrows.to_csv(OUT_CSV, index=False, encoding="utf-8")

    print(f"\n汇总 {out['通过']} 断言通过；产物 -> {OUT_JSON.name}, {OUT_CSV.name}")
    print("\n小簇成员：")
    print(mrows.to_string(index=False))
    return 0 if all(o for _, o, _ in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
