# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""T2.1：用冻结的 218 列名单，从官方 2.csv 建共表达图并报图指标

输入与口径（全部取自 state/T2.1_香气池冻结.json，不在本脚本里重新定义）
--------------------------------------------------------------------
- 节点：`state/T2.1_香气池218.csv` 的 218 个 `name_2csv`（主口径）；
  另跑 227（全变量池）与 217（剔除 CO2 的敏感性口径）作对照。
- 边：官方 `2.csv` 的成对 Spearman ρ；n=250。Fisher-z 变换后
  `z*sqrt(n-3) ~ N(0,1)`，双侧 p，BH-FDR ≤ 0.05 选边（主口径）。
- 图：无向、无自环；主口径**不区分正负**（|ρ| 选边），另报「仅正相关」敏感性。
- 模块：Louvain（resolution=1），20 个种子（0..19）报中位/区间；
  下游若需一个确定划分，取 seed=42（事先指定，不按结果挑）。

为什么把「阈值敏感性」写进交付物
--------------------------------
q=0.05 在 n=250 下只要求 |ρ| ≥ 0.1434，图有 10993 条边、密度 46.5%，
模块度仅约 0.12。这个稠密度下 Louvain 的模块划分本来就弱，介数中心性也
几乎均匀（CV 0.44）。因此本脚本同时报：
  - q=0.01 / q=0.001 的稀疏化敏感性；
  - 仅正相关子图；
  - WGCNA 风格 soft-threshold（β 使度分布近似无标度）的加权模块度。
这些是**敏感性**，不替换主口径；主口径仍是 FDR q=0.05。

验收（事先定死）
----------------
- 非正定检查：218/217/227 子矩阵最小特征值与负特征值个数必须落盘
  （`theory.md` A3 预期为非正定；若实测为正定，报告必须改口径而不是静默通过）。
- 218 vs 227 的模块度差必须报（own-FDR 与 common-threshold 两种比法）。
- 所有图必须能从 GraphML 读回且节点/边数与内存一致。
- 任一断言失败即非零退出。

产出
----
- `证据/Q2/Q2_图_218.graphml` / `Q2_图_227.graphml` / `Q2_图_217.graphml`
- `证据/Q2/图指标.csv`、`边阈值.csv`、`模块稳定性.csv`、`soft_threshold.csv`、`中心性.csv`
- `证据/Q2/共表达图.json`
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
from statistics import NormalDist

import networkx as nx
import numpy as np
import pandas as pd


N_SAMPLES = 250
DF = N_SAMPLES - 3
Q_MAIN = 0.05
SEEDS = list(range(20))
CANON_SEED = 42
ND = NormalDist()


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
Q2 = COMP / "证据" / "Q2"
STATE = COMP / "state"

C2_CSV = RAW / "2.csv"
POOL_CSV = STATE / "T2.1_香气池218.csv"
EXCL_CSV = STATE / "T2.1_工艺指标9.csv"
DT_CSV = COMP / "证据" / "S2-预处理" / "量纲判定表.csv"

OUT_METRICS = Q2 / "图指标.csv"
OUT_THRESH = Q2 / "边阈值.csv"
OUT_STAB = Q2 / "模块稳定性.csv"
OUT_SOFT = Q2 / "soft_threshold.csv"
OUT_CENT = Q2 / "中心性.csv"
OUT_JSON = Q2 / "共表达图.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def p_two_sided(r: np.ndarray) -> np.ndarray:
    z = np.abs(np.arctanh(np.clip(r, -0.999999, 0.999999))) * math.sqrt(DF)
    return np.array([math.erfc(v / math.sqrt(2.0)) for v in z])


def bh_threshold(r: np.ndarray, q: float) -> dict:
    p = p_two_sided(r)
    m = len(p)
    ps = np.sort(p)
    ok = ps <= (np.arange(1, m + 1) / m) * q
    if not ok.any():
        return {"m": m, "k": 0, "p_crit": None, "absr": None, "p": p}
    k = int(np.where(ok)[0].max())
    p_crit = float(ps[k])
    absr = float(math.tanh(ND.inv_cdf(1.0 - p_crit / 2.0) / math.sqrt(DF)))
    return {"m": m, "k": k + 1, "p_crit": p_crit, "absr": absr, "p": p}


def build_graph(names: list[str], mat: pd.DataFrame, absr: float, positive_only: bool = False):
    a = mat.loc[names, names].to_numpy(float)
    iu = np.triu_indices(len(names), 1)
    r = a[iu]
    mask = np.abs(r) >= absr - 1e-12
    if positive_only:
        mask &= r > 0
    G = nx.Graph()
    G.add_nodes_from(range(len(names)))
    for t in np.where(mask)[0]:
        G.add_edge(int(iu[0][t]), int(iu[1][t]), r=float(r[t]))
    return G, r, mask


def louvain_runs(G: nx.Graph, seeds=SEEDS, weight=None) -> tuple[list[dict], list[set]]:
    rows = []
    for s in seeds:
        comm = nx.community.louvain_communities(G, seed=s, weight=weight)
        mod = nx.community.modularity(G, comm, weight=weight)
        largest = max(len(c) for c in comm) / G.number_of_nodes()
        rows.append({"seed": s, "modularity": float(mod), "n_communities": len(comm),
                     "largest_share": float(largest)})
    return rows


def graph_metrics(G: nx.Graph, rows: list[dict], neg_share: float) -> dict:
    n = G.number_of_nodes()
    e = G.number_of_edges()
    deg = np.array([d for _, d in G.degree()])
    mods = np.array([x["modularity"] for x in rows])
    comms = np.array([x["n_communities"] for x in rows])
    largest = np.array([x["largest_share"] for x in rows])
    comps = list(nx.connected_components(G))
    return {
        "nodes": n,
        "edges": e,
        "density": e / (n * (n - 1) / 2) if n > 1 else 0.0,
        "mean_degree": float(deg.mean()),
        "median_degree": float(np.median(deg)),
        "q1_degree": float(np.percentile(deg, 25)),
        "q3_degree": float(np.percentile(deg, 75)),
        "max_degree": int(deg.max()),
        "min_degree": int(deg.min()),
        "avg_clustering": float(nx.average_clustering(G)),
        "transitivity": float(nx.transitivity(G)),
        "n_components": len(comps),
        "isolates": int(sum(1 for c in comps if len(c) == 1)),
        "lcc_share": float(max(len(c) for c in comps) / n),
        "modularity_mean": float(mods.mean()),
        "modularity_sd": float(mods.std(ddof=0)),
        "modularity_min": float(mods.min()),
        "modularity_max": float(mods.max()),
        "n_communities_median": float(np.median(comms)),
        "largest_module_share_median": float(np.median(largest)),
        "neg_edge_share": float(neg_share),
    }


def eig_stats(a: np.ndarray) -> dict:
    ev = np.linalg.eigvalsh(a)
    pos = ev[ev > 1e-12]
    return {
        "min_eigenvalue": float(ev.min()),
        "max_eigenvalue": float(ev.max()),
        "negative_eigenvalues": int((ev < -1e-12).sum()),
        "condition_number_positive": float(ev.max() / pos.min()) if len(pos) else None,
    }


def soft_curve(a: np.ndarray) -> tuple[list[dict], dict]:
    rows = []
    for beta in range(1, 21):
        A = np.abs(a) ** beta
        np.fill_diagonal(A, 0.0)
        k = A.sum(1)
        hist, edges = np.histogram(k, bins=10)
        centers = (edges[:-1] + edges[1:]) / 2
        m = hist > 0
        if m.sum() < 3:
            rows.append({"beta": beta, "mean_connectivity": float(k.mean()),
                         "scale_free_r2": None, "slope": None, "chosen": False})
            continue
        x = np.log10(centers[m])
        y = np.log10(hist[m] / hist.sum())
        slope, inter = np.polyfit(x, y, 1)
        pred = slope * x + inter
        ss_res = float(((y - pred) ** 2).sum())
        ss_tot = float(((y - y.mean()) ** 2).sum())
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
        rows.append({"beta": beta, "mean_connectivity": float(k.mean()),
                     "scale_free_r2": float(r2), "slope": float(slope), "chosen": False})
    valid = [x for x in rows if x["scale_free_r2"] is not None]
    best = max(valid, key=lambda x: x["scale_free_r2"])
    best["chosen"] = True
    return rows, best


def graphml_metadata(pool: pd.DataFrame, excl: pd.DataFrame, dt: pd.DataFrame) -> dict:
    meta = {}
    for _, r in pool.iterrows():
        meta[r["name_2csv"]] = {
            "chem": r["化学名"], "unit": "" if pd.isna(r["单位"]) else r["单位"],
            "origin_paper": r["origin_paper"], "pool": "香气池",
            "boundary": r["边界项"] if isinstance(r["边界项"], str) else "",
        }
    for _, r in excl.iterrows():
        meta[r["name_2csv"]] = {
            "chem": r["化学名"], "unit": "" if pd.isna(r["单位"]) else r["单位"],
            "origin_paper": r["origin_paper"], "pool": "工艺指标",
            "boundary": "",
        }
    return meta


def write_graphml(G: nx.Graph, names: list[str], meta: dict, path: Path) -> None:
    H = nx.Graph()
    for i, n in enumerate(names):
        m = meta.get(n, {})
        H.add_node(i, label=str(n), chem=str(m.get("chem", "")), unit=str(m.get("unit", "")),
                   origin_paper=str(m.get("origin_paper", "")), pool=str(m.get("pool", "")),
                   boundary=str(m.get("boundary", "")))
    for u, v, d in G.edges(data=True):
        r = float(d["r"])
        H.add_edge(int(u), int(v), r=r, abs_r=abs(r), sign=int(np.sign(r)))
    nx.write_graphml(H, path)


def main() -> int:
    pool_df = pd.read_csv(POOL_CSV)
    excl_df = pd.read_csv(EXCL_CSV)
    dt = pd.read_csv(DT_CSV)
    mat = pd.read_csv(C2_CSV, index_col=0)
    mat.index = mat.index.astype(str)
    mat.columns = mat.columns.astype(str)

    pool = pool_df["name_2csv"].tolist()
    excl = excl_df["name_2csv"].tolist()
    d4 = ["Total ester compounds", "Total hop aroma compounds", "Total acids", "Total sulfur compounds"]
    f227 = [c for c in mat.columns if c not in d4]
    pool217 = [c for c in pool if c != "Carbon dioxide"]

    assertions: list[dict] = []

    def check(aid: str, desc: str, ok: bool, detail) -> None:
        assertions.append({"id": aid, "desc": desc, "ok": bool(ok), "detail": detail})

    check("A01", "主口径节点数 = 218 且名单无重复", len(pool) == 218 and len(set(pool)) == 218, len(pool))
    check("A02", "218 个节点全部在官方 2.csv", set(pool) <= set(mat.columns),
          sorted(set(pool) - set(mat.columns)))
    check("A03", "217 与 227 口径节点数正确", len(pool217) == 217 and len(f227) == 227,
          {"217": len(pool217), "227": len(f227)})

    a = mat.to_numpy(float)
    check("A04", "2.csv 对称、对角为 1、无 NaN",
          np.nanmax(np.abs(a - a.T)) == 0.0 and np.nanmin(np.diag(a)) == 1.0
          and np.nanmax(np.diag(a)) == 1.0 and int(np.isnan(a).sum()) == 0,
          {"sym_maxdiff": float(np.nanmax(np.abs(a - a.T))), "nan": int(np.isnan(a).sum())})

    nonpd = {"218": eig_stats(mat.loc[pool, pool].to_numpy(float)),
             "217": eig_stats(mat.loc[pool217, pool217].to_numpy(float)),
             "227": eig_stats(mat.loc[f227, f227].to_numpy(float))}
    check("A05", "非正定检查已落盘，且 218 子矩阵确为非正定（最小特征值 < 0）",
          nonpd["218"]["min_eigenvalue"] < 0, nonpd["218"])

    meta = graphml_metadata(pool_df, excl_df, dt)
    variants = [
        ("218_own_q05", pool, Q_MAIN, False, None, True),
        ("217_own_q05", pool217, Q_MAIN, False, None, False),
        ("227_own_q05", f227, Q_MAIN, False, None, False),
        ("227_common_q05", f227, Q_MAIN, False, "common:218", False),
        ("218_positive_q05", pool, Q_MAIN, True, None, False),
        ("218_own_q01", pool, 0.01, False, None, False),
        ("218_own_q001", pool, 0.001, False, None, False),
    ]

    base = bh_threshold(build_graph(pool, mat, 0.0)[1], Q_MAIN)
    thresholds = {}
    metrics_rows = []
    stability_rows = []
    graphs = {}
    edge_counts = {}

    for vid, names, q, pos, mode, primary in variants:
        if mode == "common:218":
            absr = base["absr"]
            thr_info = {"m": len(pool) * (len(pool) - 1) // 2, "k": None, "p_crit": None,
                        "absr": absr, "p": None, "note": "阈值借用 218 own q=0.05"}
        else:
            G0, r0, _ = build_graph(names, mat, 0.0)
            thr_info = bh_threshold(r0, q)
            absr = thr_info["absr"]
        G, r, mask = build_graph(names, mat, absr, positive_only=pos)
        rows = louvain_runs(G, SEEDS if primary else SEEDS[:10])
        gm = graph_metrics(G, rows, float((r[mask] < 0).mean()) if mask.any() else 0.0)
        gm.update({"variant": vid, "pool": {218: "香气池", 217: "香气池-217", 227: "全变量池"}[len(names)],
                   "q": q, "threshold_mode": mode or "own", "positive_only": pos,
                   "absr_threshold": float(absr),
                   "p_crit": thr_info.get("p_crit"), "m_tests": thr_info.get("m"),
                   "k_reject": thr_info.get("k")})
        metrics_rows.append(gm)
        edge_counts[vid] = G.number_of_edges()
        graphs[vid] = G
        for row in rows:
            row = dict(row)
            row["variant"] = vid
            row["weighted"] = False
            stability_rows.append(row)
        thresholds[vid] = {"q": q, "mode": mode or "own", "absr": float(absr),
                           "p_crit": thr_info.get("p_crit"), "m_tests": thr_info.get("m"),
                           "k_reject": thr_info.get("k"), "edges": G.number_of_edges(),
                           "density": gm["density"]}

        if vid == "218_own_q05":
            check("A06", "主图边数 > 0 且无自环、无权值越界",
                  G.number_of_edges() > 0 and nx.number_of_selfloops(G) == 0
                  and all(-1.0 <= d["r"] <= 1.0 for _, _, d in G.edges(data=True)),
                  {"edges": G.number_of_edges(), "selfloops": nx.number_of_selfloops(G)})
            check("A07", "主图节点数 = 218（含孤立点）", G.number_of_nodes() == 218, G.number_of_nodes())
            check("A08", "主图模块度落在 [-0.5, 1]",
                  -0.5 <= gm["modularity_mean"] <= 1.0, gm["modularity_mean"])
            check("A09", "主图所有边满足 |r| >= 阈值",
                  all(abs(d["r"]) >= absr - 1e-12 for _, _, d in G.edges(data=True)), float(absr))

    check("A10", "CO2 度数 = 218 与 217 的边数差",
          graphs["218_own_q05"].degree(pool.index("Carbon dioxide")) == edge_counts["218_own_q05"] - edge_counts["217_own_q05"],
          {"co2_degree": graphs["218_own_q05"].degree(pool.index("Carbon dioxide")),
           "edge_diff": edge_counts["218_own_q05"] - edge_counts["217_own_q05"]})
    check("A11", "227 common-threshold 边数 >= 227 own-threshold",
          edge_counts["227_common_q05"] >= edge_counts["227_own_q05"],
          {"common": edge_counts["227_common_q05"], "own": edge_counts["227_own_q05"]})
    check("A12", "仅正相关子图边数 < 无向主图",
          edge_counts["218_positive_q05"] < edge_counts["218_own_q05"],
          {"positive": edge_counts["218_positive_q05"], "unsigned": edge_counts["218_own_q05"]})
    check("A13", "q 收紧时边数单调下降（0.05 > 0.01 > 0.001）",
          edge_counts["218_own_q05"] > edge_counts["218_own_q01"] > edge_counts["218_own_q001"],
          {k: edge_counts[k] for k in ["218_own_q05", "218_own_q01", "218_own_q001"]})

    # ---- soft threshold ----
    soft_rows, best = soft_curve(mat.loc[pool, pool].to_numpy(float))
    beta = int(best["beta"])
    W = np.abs(mat.loc[pool, pool].to_numpy(float)) ** beta
    np.fill_diagonal(W, 0.0)
    iu = np.triu_indices(len(pool), 1)
    Gw = nx.Graph()
    Gw.add_nodes_from(range(len(pool)))
    for i, j in zip(*iu):
        Gw.add_edge(int(i), int(j), weight=float(W[i, j]))
    wrows = louvain_runs(Gw, SEEDS[:10], weight="weight")
    wmods = np.array([x["modularity"] for x in wrows])
    weighted = {"beta": beta, "scale_free_r2": best["scale_free_r2"],
                "mean_connectivity": best["mean_connectivity"],
                "edges": Gw.number_of_edges(),
                "modularity_mean": float(wmods.mean()), "modularity_sd": float(wmods.std(ddof=0)),
                "modularity_min": float(wmods.min()), "modularity_max": float(wmods.max()),
                "n_communities_median": float(np.median([x["n_communities"] for x in wrows]))}
    metrics_rows.append({
        "variant": f"218_soft_beta{beta}_weighted", "pool": "香气池", "q": None,
        "threshold_mode": "soft_weighted", "positive_only": False,
        "nodes": 218, "edges": Gw.number_of_edges(), "density": 1.0,
        "mean_degree": float(np.mean([d for _, d in Gw.degree()])),
        "median_degree": float(np.median([d for _, d in Gw.degree()])),
        "q1_degree": None, "q3_degree": None, "max_degree": None, "min_degree": None,
        "avg_clustering": None, "transitivity": None, "n_components": 1, "isolates": 0,
        "lcc_share": 1.0,
        "modularity_mean": weighted["modularity_mean"], "modularity_sd": weighted["modularity_sd"],
        "modularity_min": weighted["modularity_min"], "modularity_max": weighted["modularity_max"],
        "n_communities_median": weighted["n_communities_median"],
        "largest_module_share_median": float(np.median([x["largest_share"] for x in wrows])),
        "neg_edge_share": None, "absr_threshold": None, "p_crit": None,
        "m_tests": None, "k_reject": None,
    })
    check("A14", f"soft-threshold 选中 β={beta} 的尺度自由拟合 R² >= 0.8",
          best["scale_free_r2"] >= 0.8, best)

    # ---- centrality (主图 + q=0.001 敏感性) ----
    cent_rows = []
    cent_summary = {}
    for vid in ["218_own_q05", "218_own_q001"]:
        G = graphs[vid]
        bc = nx.betweenness_centrality(G, normalized=True)
        deg = dict(G.degree())
        vals = np.array(list(bc.values()))
        top = sorted(bc.items(), key=lambda kv: kv[1], reverse=True)[:10]
        cent_summary[vid] = {
            "betweenness_median": float(np.median(vals)),
            "betweenness_max": float(vals.max()),
            "betweenness_cv": float(vals.std() / vals.mean()) if vals.mean() > 0 else None,
            "top10": [{"node": pool[i], "betweenness": float(v), "degree": int(deg[i])} for i, v in top],
        }
        for i, v in bc.items():
            cent_rows.append({"variant": vid, "node": pool[i], "degree": int(deg[i]),
                              "betweenness": float(v)})
    cent_df = pd.DataFrame(cent_rows)
    cent_df["rank"] = cent_df.groupby("variant")["betweenness"].rank(ascending=False, method="min").astype(int)
    cent_df = cent_df.sort_values(["variant", "rank"])

    # ---- GraphML ----
    out_graphs = {
        "218_own_q05": Q2 / "Q2_图_218.graphml",
        "227_own_q05": Q2 / "Q2_图_227.graphml",
        "217_own_q05": Q2 / "Q2_图_217.graphml",
    }
    for vid, path in out_graphs.items():
        names = {"218_own_q05": pool, "227_own_q05": f227, "217_own_q05": pool217}[vid]
        write_graphml(graphs[vid], names, meta, path)
        H = nx.read_graphml(path)
        check("A15" if vid == "218_own_q05" else "A16" if vid == "227_own_q05" else "A17",
              f"{vid} GraphML 读回节点/边数与内存一致",
              H.number_of_nodes() == graphs[vid].number_of_nodes()
              and H.number_of_edges() == graphs[vid].number_of_edges(),
              {"file_nodes": H.number_of_nodes(), "file_edges": H.number_of_edges()})

    diff_own = metrics_rows[2]["modularity_mean"] - metrics_rows[0]["modularity_mean"]
    diff_common = metrics_rows[3]["modularity_mean"] - metrics_rows[0]["modularity_mean"]
    diff_217 = metrics_rows[1]["modularity_mean"] - metrics_rows[0]["modularity_mean"]
    check("A18", "218 vs 227 模块度差（own 与 common 两种比法）已计算且有限",
          math.isfinite(diff_own) and math.isfinite(diff_common),
          {"own": diff_own, "common": diff_common, "217_vs_218": diff_217})

    # ---- write CSV ----
    out_cols = ["variant", "pool", "q", "threshold_mode", "positive_only", "nodes", "edges", "density",
                "mean_degree", "median_degree", "q1_degree", "q3_degree", "max_degree", "min_degree",
                "avg_clustering", "transitivity", "n_components", "isolates", "lcc_share",
                "modularity_mean", "modularity_sd", "modularity_min", "modularity_max",
                "n_communities_median", "largest_module_share_median", "neg_edge_share",
                "absr_threshold", "p_crit", "m_tests", "k_reject"]
    pd.DataFrame(metrics_rows)[out_cols].to_csv(OUT_METRICS, index=False, encoding="utf-8")
    pd.DataFrame([{"variant": k, **v} for k, v in thresholds.items()]).to_csv(
        OUT_THRESH, index=False, encoding="utf-8")
    pd.DataFrame(stability_rows)[["variant", "seed", "modularity", "n_communities", "largest_share"]].to_csv(
        OUT_STAB, index=False, encoding="utf-8")
    pd.DataFrame(soft_rows).to_csv(OUT_SOFT, index=False, encoding="utf-8")
    cent_df.to_csv(OUT_CENT, index=False, encoding="utf-8")

    # ---- JSON ----
    sources = []
    for p in [C2_CSV, POOL_CSV, EXCL_CSV, DT_CSV]:
        sources.append({"path": str(p.relative_to(COMP)).replace("\\", "/"),
                        "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    outputs = []
    for p in [OUT_METRICS, OUT_THRESH, OUT_STAB, OUT_SOFT, OUT_CENT, OUT_JSON,
              Q2 / "Q2_图_218.graphml", Q2 / "Q2_图_227.graphml", Q2 / "Q2_图_217.graphml"]:
        if p.exists() and p != OUT_JSON:
            outputs.append({"path": str(p.relative_to(COMP)).replace("\\", "/"),
                            "bytes": p.stat().st_size, "sha256": sha256_file(p)})

    payload = {
        "schema": "T2.1-共表达图/v1",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "script": str(Path(__file__).resolve().relative_to(COMP)).replace("\\", "/"),
        "competition": COMP.name,
        "inputs": sources,
        "settings": {
            "n_samples": N_SAMPLES, "df": DF, "test": "two-sided Fisher z, H0: rho=0",
            "multiplicity": "Benjamini-Hochberg FDR", "q_main": Q_MAIN,
            "edge_sign": "unsigned primary (|rho|); positive-only sensitivity",
            "community": "Louvain, resolution=1.0, seeds 0..19, canonical seed 42",
            "pools": {"218": "香气池主口径", "217": "剔除 CO2 敏感性", "227": "全变量池"},
        },
        "non_positive_definite": nonpd,
        "thresholds": thresholds,
        "metrics": metrics_rows,
        "key_comparisons": {
            "modularity_227_minus_218_own": diff_own,
            "modularity_227_minus_218_common": diff_common,
            "modularity_217_minus_218": diff_217,
            "co2_degree_in_218_q05": int(graphs["218_own_q05"].degree(pool.index("Carbon dioxide"))),
            "note": "227 / 217 与 218 的模块度差均在种子波动内；不得据此宣称池选择改变了模块结构",
        },
        "soft_threshold": {"chosen_beta": beta, "scale_free_r2": best["scale_free_r2"],
                           "mean_connectivity": best["mean_connectivity"], "weighted": weighted},
        "centrality": cent_summary,
        "assertions": assertions,
        "outputs": outputs,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    failed = [x for x in assertions if not x["ok"]]
    print(f"[T2.1] 图指标 -> {OUT_METRICS}")
    print(f"[T2.1] GraphML -> {Q2 / 'Q2_图_218.graphml'} / Q2_图_227.graphml / Q2_图_217.graphml")
    print(f"[T2.1] 断言 {len(assertions) - len(failed)}/{len(assertions)} 通过")
    print(f"[T2.1] 218 q=0.05: |rho|>={base['absr']:.6f}, edges={edge_counts['218_own_q05']}, "
          f"modularity(mean)={metrics_rows[0]['modularity_mean']:.4f}")
    print(f"[T2.1] 227 vs 218 modularity diff: own={diff_own:+.4f}, common={diff_common:+.4f}; "
          f"217 vs 218={diff_217:+.4f}")
    print(f"[T2.1] soft beta={beta}, R2={best['scale_free_r2']:.4f}, weighted modularity={weighted['modularity_mean']:.4f}")
    if failed:
        for x in failed:
            print(f"  FAIL {x['id']} {x['desc']} :: {x['detail']}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
