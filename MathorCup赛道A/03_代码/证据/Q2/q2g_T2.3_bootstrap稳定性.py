# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""T2.3 bootstrap 稳定性（B=1000，三路径 + 双阈值）

口径全部来自 state/model_plan.md §3.2.6（2026-10-24 冻结），本脚本不回改定义：

  重采样：对 250 款有放回抽 250，numpy.random.default_rng(20261024).choice；
          一次索引在 P1/P2/P3 间共用，X 与 U 同步抽。
  P1：6.csv 是固定汇总表，无法重采样 ⇒ 每次由原始数据复算 44×50 Spearman。
      秩一律用均秩（bootstrap 重复行产生大量并列）；总体标准差标准化后除以 n
      （真实 Spearman）。按池约束 36/35/44、|r| 降序、并列按 6.csv 行序取 3。
      参考集 = 全样本复算 Top-3；官方 6.csv 版另报、不混算。
  P2：ENet 超参与 α 固定为 q2e 全样本 CV 值；每次重新标准化（ddof=0）；
      非零 <3 该次无定义、不补位；分母 = 该 pool×dim 的有定义次数。
      全样本固定 α 重拟合须与 q2e 候选表逐行一致。
  P3：锚点 = 该次 P1 复算 Top-1；阈值固定为全样本 FDR 值，不在重采样内重估；
      1 跳邻居排除自身；介数降序、并列度降序、再名称升序；邻居 <3 无定义。
      参考图 = 复算图（bootstrap 唯一可行）；交付图 = 2.csv 图，差异逐维报。

产物（证据/Q2/）：
  T2.3_入选频率.csv / T2.3_频率矩阵_218.csv / _217.csv / _227.csv
  T2.3_参考成员留存.csv / T2.3_维级分级.csv
  T2.3_Jaccard_每bootstrap.csv / T2.3_Jaccard_逐维.csv
  T2.3_P3稳定性.csv / T2.3_阈值漂移.csv / T2.3_汇总.json

复现：
  python 证据/Q2/q2g_T2.3_bootstrap稳定性.py
冒烟（B=5，产物落 _tmp_T23_smoke/）：
  T23_B=5 ... 同上

执行层说明（不改变任何分析口径）：networkx 3.6.1 的 betweenness_centrality 在
本机长循环中两次崩溃（段错误 / sigma 成 float 的 TypeError）⇒ 介数改由本脚本
自写 Brandes 计算；A16b 在 218/217 × q05/q001 × 交付/复算 共 8 张全样本图上
与 networkx 逐节点对账（实测最大差 0）。建议单线程 BLAS 运行：
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
断点续跑：重采样索引在循环前一次性预生成（与逐次 rng.choice 序列相同）；每
25 次迭代把累加器写入 _tmp_T23_checkpoint.pkl（含 B/seed/脚本哈希），崩溃后
置 T23_RESUME=1 自动续跑。全样本 ElasticNetCV 的 α 结果缓存于
_tmp_T23_alpha_cache.json（键=数据+常量哈希），仅跳过重复 CV，A11 仍逐行对账。
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import pickle
import time
import warnings
from collections import Counter, deque
from pathlib import Path

import networkx as nx
import numpy as np
import scipy
import sklearn
from scipy.special import erfc
from scipy.stats import rankdata
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import ElasticNet, ElasticNetCV

warnings.filterwarnings("ignore", category=ConvergenceWarning)

B = int(os.environ.get("T23_B", "1000"))
PRODUCTION = B == 1000
SEED = 20261024
TOP_K = 3
FREQ_CUT = 0.6
L1_RATIO = 0.5
MAX_ITER = 5000
N_ALPHA_ENET = 20
CO2_COL = "CO2.PSI."
RHO_Q05 = 0.14341127545862792
RHO_Q001 = 0.22808544742341397
DF_FISHER = 250 - 3

assertions: list[dict] = []


def check(name: str, ok: bool, detail: str) -> None:
    assertions.append({"id": name, "ok": bool(ok), "detail": detail})
    print(f"  [{'OK' if ok else 'FAIL'}] {name}: {detail}", flush=True)
    if not ok:
        raise AssertionError(f"{name}: {detail}")


def find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录")


def read_rows(path: Path) -> list[list[str]]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return [r for r in csv.reader(fh) if r]


def read_table(path: Path) -> tuple[list[str], list[dict]]:
    rows = read_rows(path)
    h = rows[0]
    return h, [dict(zip(h, r)) for r in rows[1:]]


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def std_rank(M: np.ndarray) -> np.ndarray:
    """均秩 + 总体标准差标准化（真实 Spearman 的分子部分）。"""
    R = rankdata(M, axis=0, method="average")
    R = R - R.mean(axis=0)
    sd = R.std(axis=0, ddof=0)
    sd[sd == 0] = 1.0
    return R / sd


def topk_beta(beta: np.ndarray, k: int = TOP_K) -> list[int]:
    """|β| 降序；并列按特征列序升序（确定性）。"""
    return list(np.lexsort((np.arange(len(beta)), -np.abs(beta)))[:k])


def jaccard(a, b) -> float:
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb) if (sa | sb) else float("nan")


def build_graph(C: np.ndarray, thr: float) -> tuple[nx.Graph, int]:
    p = C.shape[0]
    G = nx.Graph()
    G.add_nodes_from(range(p))
    iu = np.triu_indices(p, 1)
    v = C[iu]
    sel = np.where(np.abs(v) >= thr - 1e-12)[0]
    for t in sel:
        G.add_edge(int(iu[0][t]), int(iu[1][t]))
    return G, int(sel.size)


def brandes_betweenness(G: nx.Graph) -> dict:
    """Brandes 无权无向介数，归一化与 networkx 3.6.1 逐节点相等（A16b 实测差 0）。

    不用 nx.betweenness_centrality：该版本在长循环中偶发崩溃（一次段错误、一次
    sigma 成 float 的 TypeError），自写版无此问题且口径不变。
    """
    nodes = list(G)
    n = len(nodes)
    bc = dict.fromkeys(nodes, 0.0)
    adj = {v: list(G[v]) for v in nodes}
    for s in nodes:
        S = []
        P = {v: [] for v in nodes}
        sigma = dict.fromkeys(nodes, 0.0)
        sigma[s] = 1.0
        D = {s: 0}
        Q = deque([s])
        while Q:
            v = Q.popleft()
            S.append(v)
            Dv = D[v]
            sv = sigma[v]
            for w in adj[v]:
                if w not in D:
                    D[w] = Dv + 1
                    Q.append(w)
                if D[w] == Dv + 1:
                    sigma[w] += sv
                    P[w].append(v)
        delta = dict.fromkeys(nodes, 0.0)
        while S:
            w = S.pop()
            c = (1.0 + delta[w]) / sigma[w]
            for v in P[w]:
                delta[v] += sigma[v] * c
            if w != s:
                bc[w] += delta[w]
    if n > 2:
        scale = 1.0 / ((n - 1) * (n - 2))
        bc = {v: x * scale for v, x in bc.items()}
    return bc


def p3_rank(G: nx.Graph, anchor: int, bc: dict, deg: dict,
            names: list[str], k: int = TOP_K) -> tuple[list[int], int]:
    nbrs = [v for v in G.neighbors(anchor) if v != anchor]
    out = sorted(nbrs, key=lambda v: (-bc[v], -deg[v], names[v]))[:k]
    return out, len(nbrs)


def bh_q05(vals: np.ndarray, q: float = 0.05, df: int = DF_FISHER):
    """BH step-up：p 升序；返回 (阈值, k, p_crit)。"""
    a = np.abs(vals)
    order = np.argsort(-a, kind="mergesort")
    asort = a[order]
    ps = erfc(np.abs(np.arctanh(np.clip(asort, 0.0, 1.0 - 1e-15)))
              * math.sqrt(df) / math.sqrt(2.0))
    m = len(ps)
    ok = ps <= q * np.arange(1, m + 1) / m
    if not ok.any():
        return float("inf"), 0, float("nan")
    k = int(np.max(np.where(ok)[0])) + 1
    return float(asort[k - 1]), k, float(ps[k - 1])


def safe_median(a: np.ndarray):
    x = np.asarray(a, dtype=float)
    x = x[np.isfinite(x)]
    return float(np.median(x)) if x.size else None


def fmt(v, nd=6) -> str:
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return ""
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    return f"{float(v):.{nd}f}"


def main() -> int:
    t0 = time.time()
    comp = find_comp_dir()
    raw = comp / "data" / "raw" / "附件"
    q2 = comp / "证据" / "Q2"
    outdir = (Path(os.environ["T23_OUTDIR"]) if os.environ.get("T23_OUTDIR")
              else q2 if PRODUCTION else q2 / "_tmp_T23_smoke")
    outdir.mkdir(parents=True, exist_ok=True)
    print(f"COMP_DIR = {comp}", flush=True)
    print(f"B = {B} ({'production' if PRODUCTION else 'SMOKE'}), outdir = {outdir.name}", flush=True)

    # ---------------- 0) 名单、数据、映射 ----------------
    st = read_rows(comp / "state" / "T2.1_香气池218.csv")
    sh = st[0]
    aroma = [{"name": r[sh.index("name_2csv")], "col": r[sh.index("列名")]} for r in st[1:]]
    p9 = read_rows(comp / "state" / "T2.1_工艺指标9.csv")
    ph = p9[0]
    proc = [{"name": r[ph.index("name_2csv")], "col": r[ph.index("列名")]} for r in p9[1:]]
    n2c = {x["name"]: x["col"] for x in aroma + proc}
    c2n = {x["col"]: x["name"] for x in aroma + proc}
    check("A01 名单计数", len(aroma) == 218 and len(proc) == 9
          and len(aroma) + len(proc) == 227,
          f"香气 {len(aroma)} + 工艺 {len(proc)} = 227")
    check("A02 名称映射唯一", len(n2c) == 227 and len(c2n) == 227,
          f"n2c {len(n2c)} / c2n {len(c2n)}")

    chem_rows = read_rows(comp / "data" / "processed" / "chem_log_noNAN.csv")
    feats = chem_rows[0][1:]
    X = np.array([[float(v) for v in r[1:]] for r in chem_rows[1:]], dtype=float)
    beer_chem = [r[0] for r in chem_rows[1:]]
    d4 = read_rows(raw / "4.csv")
    dims = d4[0][3:]
    U = np.array([[float(v) for v in r[3:]] for r in d4[1:]], dtype=float)
    beer_4 = [r[0] for r in d4[1:]]
    check("A03 数据矩阵", X.shape == (250, 227) and U.shape == (250, 50)
          and beer_chem == beer_4 and not np.isnan(X).any() and not np.isnan(U).any(),
          f"X {X.shape} U {U.shape}；beer 顺序一致={beer_chem == beer_4}")
    check("A04 列覆盖", set(feats) == set(c2n),
          f"化学列 {len(feats)} 与名单列一致")

    r6_rows = read_rows(raw / "6.csv")
    names6 = [r[0] for r in r6_rows[1:]]
    R6 = np.array([[float(v) for v in r[1:]] for r in r6_rows[1:]], dtype=float)
    check("A05 官方 6.csv", R6.shape == (44, 50) and all(n in n2c for n in names6),
          f"{R6.shape}，44 名全部可映射")

    r2_rows = read_rows(raw / "2.csv")
    names2 = r2_rows[0][1:]
    R2 = np.array([[float(v) for v in r[1:]] for r in r2_rows[1:]], dtype=float)
    pos2 = {n: i for i, n in enumerate(names2)}
    check("A06 2.csv 图源", R2.shape == (231, 231)
          and all(x["name"] in pos2 for x in aroma),
          f"{R2.shape}，218 节点可映射")

    pools = {
        "218": [x["name"] for x in aroma],
        "217": [x["name"] for x in aroma if x["col"] != CO2_COL],
        "227": [x["name"] for x in aroma + proc],
    }
    pool_cols = {pk: [n2c[n] for n in ns] for pk, ns in pools.items()}
    pool_idx = {pk: [feats.index(c) for c in cols] for pk, cols in pool_cols.items()}
    pool_pos = {pk: {n: i for i, n in enumerate(ns)} for pk, ns in pools.items()}
    paths = {pk: (["P1", "P2"] if pk == "227" else ["P1", "P2", "P3q05", "P3q001"])
             for pk in pools}
    check("A07 三池与路径", [len(pools[k]) for k in ("218", "217", "227")] == [218, 217, 227]
          and all(len(paths[pk]) == (2 if pk == "227" else 4) for pk in pools),
          f"218/217/227 = 218/217/227；227 只算 P1/P2")

    # q2e 交付表（对账用）
    cand_tab = {}
    for pk in pools:
        _, rows = read_table(q2 / f"T2.2_候选表_{pk}.csv")
        cand_tab[pk] = rows
    _, dual_rows = read_table(q2 / "T2.2_P3_双阈值.csv")
    dual = {(r["池"], int(r["维序"])): r for r in dual_rows}
    _, enet_diag_rows = read_table(q2 / "T2.2_P2诊断.csv")
    enet_diag = {(r["池"], int(r["维序"])): r
                 for r in enet_diag_rows if r["选择器"] == "ENet"}

    # P1 候选：受池约束的 6.csv 行
    cand = {}
    for pk in pools:
        allowed = set(pools[pk])
        cand[pk] = [(i, names6[i]) for i in range(len(names6)) if names6[i] in allowed]
        expect = {"218": 36, "217": 35, "227": 44}[pk]
        check(f"A08 P1 候选数 {pk}", len(cand[pk]) == expect,
              f"{len(cand[pk])}（期望 {expect}）")

    # ---------------- 1) 全样本：三路径参考集 ----------------
    print("\n[1/5] 全样本复算（P1 均秩 / P2 固定 α / P3 复算图）", flush=True)
    full_R = std_rank(X)
    full_RU = std_rank(U)
    ref: dict[str, dict[str, list]] = {}
    ref_def: dict[str, dict[str, list[bool]]] = {}
    official: dict[str, dict[str, list]] = {}
    p2_alpha: dict[str, np.ndarray] = {}
    p2_ref_nz: dict[str, list[int]] = {}

    # P1 官方（6.csv）
    for pk in pools:
        official.setdefault(pk, {})["P1"] = []
        for j in range(50):
            order = sorted(cand[pk], key=lambda t: (-abs(R6[t[0], j]), t[0]))[:TOP_K]
            official[pk]["P1"].append([n for _, n in order])
    # P1 官方表与 q2e 对账
    p1_bad = []
    for pk in pools:
        q2e_p1 = {int(r["维序"]): [r["top1"], r["top2"], r["top3"]]
                  for r in cand_tab[pk] if r["路径"] == "P1"}
        for j in range(50):
            if official[pk]["P1"][j] != q2e_p1[j + 1]:
                p1_bad.append((pk, j + 1))
    check("A09 P1 官方复现 q2e", not p1_bad,
          f"150 行 Top-3 与 T2.2 候选表逐行一致（失配 {len(p1_bad)}）")

    # P1 复算参考集
    for pk in pools:
        cidx = [feats.index(n2c[n]) for _, n in cand[pk]]
        S1 = (full_R[:, cidx].T @ full_RU) / len(X)
        order6 = np.array([i for i, _ in cand[pk]])
        ref.setdefault(pk, {})["P1"] = []
        for j in range(50):
            sel = np.lexsort((order6, -np.abs(S1[:, j])))[:TOP_K]
            ref[pk]["P1"].append([cand[pk][t][1] for t in sel])
        ref_def.setdefault(pk, {})["P1"] = [True] * 50

    p1_cmp = {}
    for pk in pools:
        set_eq = sum(set(ref[pk]["P1"][j]) == set(official[pk]["P1"][j])
                     for j in range(50))
        ord_eq = sum(ref[pk]["P1"][j] == official[pk]["P1"][j] for j in range(50))
        ov = Counter(len(set(ref[pk]["P1"][j]) & set(official[pk]["P1"][j]))
                     for j in range(50))
        p1_cmp[pk] = {"集合一致": set_eq, "有序一致": ord_eq,
                      "重合数分布": {str(k): ov[k] for k in sorted(ov)}}
    check("A10 P1 官方 vs 复算一致率",
          [p1_cmp[pk]["集合一致"] for pk in ("218", "217", "227")] == [47, 47, 47]
          and [p1_cmp[pk]["有序一致"] for pk in ("218", "217", "227")] == [46, 46, 45],
          "集合级 47/47/47（50 维）；有序 46/46/45；"
          f"218 重合分布 {p1_cmp['218']['重合数分布']}")

    # P2 全样本 CV + 固定 α 重拟合（参考集）
    # 执行层缓存：ElasticNetCV 占全样本阶段大部分耗时，结果只依赖数据与下列常量；
    # 键含二者哈希，命中时跳过 CV，α 取值与现算逐位相同（A11 仍逐行对账）。
    alpha_cache_path = q2 / "_tmp_T23_alpha_cache.json"
    alpha_key = hashlib.sha256(
        np.ascontiguousarray(X).tobytes() + np.ascontiguousarray(U).tobytes()
        + repr((L1_RATIO, N_ALPHA_ENET, MAX_ITER, SEED, TOP_K, "alpha-v1")).encode()
    ).hexdigest()
    alpha_cache = {}
    if alpha_cache_path.exists():
        try:
            ac = json.loads(alpha_cache_path.read_text(encoding="utf-8"))
            if ac.get("key") == alpha_key:
                alpha_cache = ac.get("alpha", {})
        except (json.JSONDecodeError, OSError):
            alpha_cache = {}
    alpha_hit = bool(alpha_cache)
    if alpha_hit:
        print(f"      α 缓存命中：{sorted(alpha_cache)}（跳过 ElasticNetCV）", flush=True)

    for pk in pools:
        idx = pool_idx[pk]
        cols = pool_cols[pk]
        Xp = X[:, idx]
        mu, sd = Xp.mean(0), Xp.std(0, ddof=0)
        sd[sd == 0] = 1.0
        Z = (Xp - mu) / sd
        alphas = np.zeros(50)
        nzs = []
        tops = []
        for j in range(50):
            if pk in alpha_cache:
                alphas[j] = float(alpha_cache[pk][j])
            else:
                me = ElasticNetCV(l1_ratio=L1_RATIO, alphas=N_ALPHA_ENET, cv=5,
                                  max_iter=MAX_ITER, random_state=SEED,
                                  n_jobs=1).fit(Z, U[:, j])
                alphas[j] = float(me.alpha_)
            m = ElasticNet(alpha=alphas[j], l1_ratio=L1_RATIO,
                           max_iter=MAX_ITER, random_state=SEED).fit(Z, U[:, j])
            beta = m.coef_
            nz = int((np.abs(beta) > 1e-12).sum())
            nzs.append(nz)
            if nz < TOP_K:
                tops.append(None)
            else:
                tops.append([cols[t] for t in topk_beta(beta)])
        p2_alpha[pk] = alphas
        p2_ref_nz[pk] = nzs
        ref.setdefault(pk, {})["P2"] = [None if t is None else [c2n[c] for c in t]
                                        for t in tops]
        ref_def.setdefault(pk, {})["P2"] = [t is not None for t in tops]
        print(f"      {pk}: α 中位 {np.median(alphas):.4g}；"
              f"无定义 {sum(t is None for t in tops)} 维", flush=True)

    if set(alpha_cache) != set(pools):
        alpha_cache = {pk: p2_alpha[pk].tolist() for pk in pools}
        tmp = alpha_cache_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"key": alpha_key, "alpha": alpha_cache},
                                  ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, alpha_cache_path)

    # P2 与 q2e 逐行对账（名字用 c2n 展示名）
    p2_bad = []
    for pk in pools:
        for j in range(50):
            d = enet_diag[(pk, j + 1)]
            nz = p2_ref_nz[pk][j]
            ours = ref[pk]["P2"][j] or []
            theirs = [] if d["可定义"] == "否" else [d["top1"], d["top2"], d["top3"]]
            a_ok = abs(float(d["alpha"]) - p2_alpha[pk][j]) <= 5e-6 * max(1.0, p2_alpha[pk][j])
            if nz != int(d["非零个数"]) or ours != theirs or not a_ok:
                p2_bad.append((pk, j + 1))
    check("A11 P2 固定 α 重拟合对账 q2e", not p2_bad,
          f"150 行 nz/Top-3/α 全部一致（失配 {len(p2_bad)}）")

    # P3：交付图复现 + 复算参考图
    official.setdefault("218", {})
    official.setdefault("217", {})
    p3_delivered = {}
    p3_ref_graphs = {}
    graph_stats = {}
    bc_eq = []
    for pk in ("218", "217"):
        names = pools[pk]
        sub = R2[np.ix_([pos2[n] for n in names], [pos2[n] for n in names])]
        C_ref = (full_R[:, pool_idx[pk]].T @ full_R[:, pool_idx[pk]]) / len(X)
        for tag, thr in (("q05", RHO_Q05), ("q001", RHO_Q001)):
            G_del, e_del = build_graph(sub, thr)
            G_ref, e_ref = build_graph(C_ref, thr)
            bc_d_nx = nx.betweenness_centrality(G_del, normalized=True)
            bc_d = brandes_betweenness(G_del)
            deg_d = dict(G_del.degree())
            bc_r_nx = nx.betweenness_centrality(G_ref, normalized=True)
            bc_r = brandes_betweenness(G_ref)
            deg_r = dict(G_ref.degree())
            bc_eq.append(max(abs(bc_d_nx[v] - bc_d[v]) for v in bc_d_nx))
            bc_eq.append(max(abs(bc_r_nx[v] - bc_r[v]) for v in bc_r_nx))
            p3_delivered[(pk, tag)] = (G_del, bc_d, deg_d, names)
            p3_ref_graphs[(pk, tag)] = (G_ref, bc_r, deg_r, names)
            iu = np.triu_indices(len(names), 1)
            A = set(np.where(np.abs(sub[iu]) >= thr - 1e-12)[0])
            Bs = set(np.where(np.abs(C_ref[iu]) >= thr - 1e-12)[0])
            graph_stats[(pk, tag)] = {
                "交付边数": e_del, "复算边数": e_ref,
                "交集": len(A & Bs),
                "Jaccard": len(A & Bs) / len(A | Bs),
            }

    # 交付 P3 复现 q2e（锚点 = 官方 P1 top1）；邻居 <3 时保留可用子集，
    # 以便与 q2e 表逐位对账；「定义」仍按 nn>=3（见 diag_tops）
    for tag in ("q05", "q001"):
        for pk in ("218", "217"):
            G, bc, deg, names = p3_delivered[(pk, tag)]
            official[pk][f"P3{tag}"] = []
            for j in range(50):
                anchor = pool_pos[pk][official[pk]["P1"][j][0]]
                top, nn = p3_rank(G, anchor, bc, deg, names)
                official[pk][f"P3{tag}"].append([names[t] for t in top])
    p3_bad = []
    for pk in ("218", "217"):
        for j in range(50):
            d = dual[(pk, j + 1)]
            for tag in ("q05", "q001"):
                theirs = [d[f"{tag}_top1"], d[f"{tag}_top2"], d[f"{tag}_top3"]]
                theirs = [x for x in theirs if x != ""]
                ours = official[pk][f"P3{tag}"][j]
                if ours != theirs:
                    p3_bad.append((pk, tag, j + 1))
    check("A12 P3 交付版复现 q2e（2.csv 图）", not p3_bad,
          f"218/217 × q05/q001 × 50 维全部一致（失配 {len(p3_bad)}）")

    # 复算图边数与 Jaccard（冻结值）
    exp_graph = {
        ("218", "q05"): (11016, 0.9941), ("218", "q001"): (6226, 0.9941),
        ("217", "q05"): (10915, 0.9941), ("217", "q001"): (6177, 0.9940),
    }
    g_ok = True
    g_detail = []
    for key, (e_exp, j_exp) in exp_graph.items():
        g = graph_stats[key]
        g_ok &= g["复算边数"] == e_exp and round(g["Jaccard"], 4) == j_exp
        g_detail.append(f"{key[0]}_{key[1]} {g['复算边数']}/{g['交付边数']} "
                        f"J={g['Jaccard']:.4f}")
    check("A13 复算图对账", g_ok, "；".join(g_detail))

    check("A16b 自写 Brandes 与 networkx 等价", max(bc_eq) <= 1e-12,
          f"218/217 × q05/q001 × 交付/复算 共 {len(bc_eq)} 张图，"
          f"逐节点最大差 {max(bc_eq):.3e}")

    # BH 实现核验（2.csv 218，q=0.05）
    sub218 = R2[np.ix_([pos2[n] for n in pools["218"]],
                       [pos2[n] for n in pools["218"]])]
    iu218 = np.triu_indices(218, 1)
    thr_bh, k_bh, pc_bh = bh_q05(sub218[iu218])
    check("A14 BH-FDR 核验", k_bh == 10993
          and abs(thr_bh - RHO_Q05) < 1e-12
          and abs(pc_bh - 0.023236092834865767) < 1e-12,
          f"k={k_bh}，阈值={thr_bh:.15f}，p_crit={pc_bh:.15f}")

    # P3 复算参考集（锚点 = P1 复算 top1）
    for pk in ("218", "217"):
        for tag in ("q05", "q001"):
            G, bc, deg, names = p3_ref_graphs[(pk, tag)]
            ref[pk][f"P3{tag}"] = []
            for j in range(50):
                anchor = pool_pos[pk][ref[pk]["P1"][j][0]]
                top, nn = p3_rank(G, anchor, bc, deg, names)
                ref[pk][f"P3{tag}"].append(
                    [names[t] for t in top] if nn >= TOP_K else None)
            ref_def[pk][f"P3{tag}"] = [x is not None for x in ref[pk][f"P3{tag}"]]

    # 参考定义率
    def_rate_full = {pk: {p: sum(ref_def[pk][p]) / 50 for p in paths[pk]}
                     for pk in pools}
    print("      参考集定义率：" + "；".join(
        f"{pk} " + ",".join(f"{p}={def_rate_full[pk][p]:.0%}" for p in paths[pk])
        for pk in pools), flush=True)

    # 全样本诊断（交付 vs 复算）
    def diag_tops(tops_list):
        defined = [tuple(x) for x in tops_list if x is not None and len(x) == TOP_K]
        sets = {frozenset(x) for x in defined}
        top1 = Counter(x[0] for x in defined)
        mode = top1.most_common(1)[0] if top1 else ("", 0)
        return {"可定义": len(defined), "组合数": len(sets),
                "首位众数": mode[0], "众数次数": mode[1],
                "首位分布": dict(top1.most_common())}

    full_diag = {}
    for pk in ("218", "217"):
        for tag in ("q05", "q001"):
            G, bc, deg, names = p3_delivered[(pk, tag)]
            anchors = [official[pk]["P1"][j][0] for j in range(50)]
            d_del = diag_tops(official[pk][f"P3{tag}"])
            d_ref = diag_tops(ref[pk][f"P3{tag}"])
            full_diag[f"{pk}_delivered_{tag}"] = {**d_del, "锚点数": len(set(anchors))}
            full_diag[f"{pk}_reference_{tag}"] = {
                **d_ref, "锚点数": len({ref[pk]["P1"][j][0] for j in range(50)})}
    check("A15 交付 P3 全样本诊断复现 T2.2",
          full_diag["218_delivered_q05"]["组合数"] == 15
          and full_diag["218_delivered_q001"]["组合数"] == 11
          and full_diag["218_delivered_q05"]["首位众数"] == "Isoborneol"
          and full_diag["218_delivered_q05"]["众数次数"] == 35,
          f"218 交付 q05 {full_diag['218_delivered_q05']['组合数']} 套 / "
          f"{full_diag['218_delivered_q05']['首位众数']} "
          f"{full_diag['218_delivered_q05']['众数次数']}/50；"
          f"q001 {full_diag['218_delivered_q001']['组合数']} 套")

    # 参考成员必须是锚点邻居且不含锚点
    nb_ok = True
    for pk in ("218", "217"):
        for tag in ("q05", "q001"):
            G = p3_ref_graphs[(pk, tag)][0]
            for j in range(50):
                anchor = pool_pos[pk][ref[pk]["P1"][j][0]]
                members = ref[pk][f"P3{tag}"][j]
                if members:
                    nbrs = set(G.neighbors(anchor))
                    nb_ok &= all(pool_pos[pk][m] in nbrs and m != ref[pk]["P1"][j][0]
                                 for m in members)
    check("A16 P3 参考成员合法性", nb_ok,
          "218/217 的 q05/q001 参考 Top-3 全为锚点邻居且不含锚点")

    # ---------------- 2) bootstrap ----------------
    print(f"\n[2/5] bootstrap B={B}", flush=True)
    cnt = {pk: {p: [Counter() for _ in range(50)] for p in paths[pk]} for pk in pools}
    defc = {pk: {p: np.zeros(50, dtype=int) for p in paths[pk]} for pk in pools}
    setcnt = {pk: {p: [Counter() for _ in range(50)] for p in paths[pk]} for pk in pools}
    pairs = {pk: ([("P1", "P2")] if pk == "227" else
                  [("P1", "P2"), ("P1", "P3q05"), ("P2", "P3q05"),
                   ("P1", "P3q001"), ("P2", "P3q001"), ("P3q05", "P3q001")])
             for pk in pools}
    jacc = {pk: {pr: np.full((B, 50), np.nan, dtype=np.float32) for pr in pairs[pk]}
            for pk in pools}
    p3stab_rows = []
    drift_rows = []
    rng = np.random.default_rng(SEED)
    n = X.shape[0]
    # 一次性预生成全部重采样索引：与原「边算边抽」逐次 rng.choice 的序列完全一致，
    # 只是把请求提前到循环前，使断点续跑不改变任何一次重采样的样本。
    IDX = [rng.choice(n, size=n, replace=True) for _ in range(B)]

    ckpt_path = outdir / "_tmp_T23_checkpoint.pkl"
    script_sha = sha256(Path(__file__))
    b_start = 0
    resumed = False
    if os.environ.get("T23_RESUME") == "1" and ckpt_path.exists():
        with open(ckpt_path, "rb") as fh:
            ck = pickle.load(fh)
        if (ck.get("schema") == 1 and ck.get("B") == B
                and ck.get("seed") == SEED and ck.get("script_sha") == script_sha):
            cnt, defc, setcnt, jacc = ck["cnt"], ck["defc"], ck["setcnt"], ck["jacc"]
            p3stab_rows, drift_rows = ck["p3stab_rows"], ck["drift_rows"]
            b_start = int(ck["b_done"])
            resumed = True
            print(f"      [RESUME] checkpoint 有效：已完成 {b_start}/{B}，"
                  f"从 iter {b_start + 1} 继续", flush=True)
        else:
            print("      [RESUME] checkpoint 与本次 B/seed/脚本哈希不匹配，忽略并重跑",
                  flush=True)
    save_every = max(int(os.environ.get("T23_SAVE_EVERY", "25")), 1)

    for b in range(b_start, B):
        if os.environ.get("T23_CRASH_AT") and b + 1 == int(os.environ["T23_CRASH_AT"]):
            raise RuntimeError(f"[TEST] 注入崩溃 @ iter {b + 1}")
        idx = IDX[b]
        Xb = X[idx]
        Ub = U[idx]
        Rb = std_rank(Xb)
        RUb = std_rank(Ub)
        tops: dict[str, dict[str, list]] = {}
        anchors: dict[str, list[str]] = {}
        Cpool: dict[str, np.ndarray] = {}
        for pk in pools:
            idxp = pool_idx[pk]
            names = pools[pk]
            tops[pk] = {}
            # P1
            cidx = [feats.index(n2c[nm]) for _, nm in cand[pk]]
            S1 = (Rb[:, cidx].T @ RUb) / n
            order6 = np.array([i for i, _ in cand[pk]])
            p1_names = []
            for j in range(50):
                sel = np.lexsort((order6, -np.abs(S1[:, j])))[:TOP_K]
                p1_names.append(tuple(cand[pk][t][1] for t in sel))
            tops[pk]["P1"] = p1_names
            anchors[pk] = [x[0] for x in p1_names]
            for j, top in enumerate(p1_names):
                defc[pk]["P1"][j] += 1
                for m in top:
                    cnt[pk]["P1"][j][m] += 1
                setcnt[pk]["P1"][j][frozenset(top)] += 1
            # P2
            Xp = Xb[:, idxp]
            mu, sd = Xp.mean(0), Xp.std(0, ddof=0)
            sd[sd == 0] = 1.0
            Z = (Xp - mu) / sd
            p2_tops = []
            for j in range(50):
                beta = ElasticNet(alpha=p2_alpha[pk][j], l1_ratio=L1_RATIO,
                                  max_iter=MAX_ITER,
                                  random_state=SEED).fit(Z, Ub[:, j]).coef_
                nz = int((np.abs(beta) > 1e-12).sum())
                if nz < TOP_K:
                    p2_tops.append(None)
                    continue
                top = tuple(c2n[pool_cols[pk][t]] for t in topk_beta(beta))
                p2_tops.append(top)
                defc[pk]["P2"][j] += 1
                for m in top:
                    cnt[pk]["P2"][j][m] += 1
                setcnt[pk]["P2"][j][frozenset(top)] += 1
            tops[pk]["P2"] = p2_tops
            # P3
            if pk != "227":
                C = (Rb[:, idxp].T @ Rb[:, idxp]) / n
                Cpool[pk] = C
                for tag, thr in (("q05", RHO_Q05), ("q001", RHO_Q001)):
                    G, _ = build_graph(C, thr)
                    bc = brandes_betweenness(G)
                    deg = dict(G.degree())
                    tags = []
                    for j in range(50):
                        a = pool_pos[pk][anchors[pk][j]]
                        top, nn = p3_rank(G, a, bc, deg, names)
                        if nn < TOP_K:
                            tags.append(None)
                            continue
                        tt = tuple(names[t] for t in top)
                        tags.append(tt)
                        defc[pk][f"P3{tag}"][j] += 1
                        for m in tt:
                            cnt[pk][f"P3{tag}"][j][m] += 1
                        setcnt[pk][f"P3{tag}"][j][frozenset(tt)] += 1
                    tops[pk][f"P3{tag}"] = tags
            # Jaccard
            for pr in pairs[pk]:
                a_path, b_path = pr
                for j in range(50):
                    ta, tb = tops[pk][a_path][j], tops[pk][b_path][j]
                    if ta is not None and tb is not None:
                        jacc[pk][pr][b, j] = jaccard(ta, tb)
        # P3 diagnostics + threshold drift
        for pk in ("218", "217"):
            row = [pk, b + 1]
            for tag in ("q05", "q001"):
                defined = [tops[pk][f"P3{tag}"][j] for j in range(50)
                           if tops[pk][f"P3{tag}"][j] is not None]
                sets = {frozenset(x) for x in defined}
                t1 = Counter(x[0] for x in defined)
                mode = t1.most_common(1)[0] if t1 else ("", 0)
                row += [len(defined), len(sets), len(set(anchors[pk])),
                        mode[0], mode[1]]
            ov = Counter()
            both = 0
            for j in range(50):
                a, c = tops[pk]["P3q05"][j], tops[pk]["P3q001"][j]
                if a is not None and c is not None:
                    both += 1
                    ov[len(set(a) & set(c))] += 1
            row += [ov.get(0, 0), ov.get(1, 0), ov.get(2, 0), ov.get(3, 0), both]
            p3stab_rows.append(row)
            C = Cpool[pk]
            p = C.shape[0]
            iu = np.triu_indices(p, 1)
            a = C[iu]
            thr_d, k_d, _ = bh_q05(a)
            e5 = int((np.abs(a) >= RHO_Q05 - 1e-12).sum())
            e1 = int((np.abs(a) >= RHO_Q001 - 1e-12).sum())
            drift_rows.append([pk, b + 1, fmt(thr_d, 12), k_d, e5, e1])
        if (b + 1) % save_every == 0 and (b + 1) < B:
            tmp = ckpt_path.with_suffix(".tmp")
            with open(tmp, "wb") as fh:
                pickle.dump({"schema": 1, "B": B, "seed": SEED,
                             "script_sha": script_sha, "b_done": b + 1,
                             "cnt": cnt, "defc": defc, "setcnt": setcnt,
                             "jacc": jacc, "p3stab_rows": p3stab_rows,
                             "drift_rows": drift_rows}, fh, protocol=5)
            os.replace(tmp, ckpt_path)
        if (b + 1) % 50 == 0 or b == 0:
            el = time.time() - t0
            eta = el / (b + 1) * (B - b - 1)
            print(f"      iter {b + 1}/{B}  elapsed {el:.0f}s  eta {eta:.0f}s",
                  flush=True)

    # ---------------- 3) 频率与分级 ----------------
    print("\n[3/5] 汇总频率与 A/B/C 分级", flush=True)
    # 全样本参考集的 Jaccard（用于逐维表）
    fs_jacc = {pk: {} for pk in pools}
    for pk in pools:
        for pr in pairs[pk]:
            a_path, b_path = pr
            vals = [jaccard(ref[pk][a_path][j], ref[pk][b_path][j])
                    if (ref[pk][a_path][j] is not None
                        and ref[pk][b_path][j] is not None) else None
                    for j in range(50)]
            fs_jacc[pk][pr] = vals

    grade_rows = []
    grade_summary = {}
    for pk in pools:
        grade_summary[pk] = {}
        for p in paths[pk]:
            tag = p[2:] if p.startswith("P3") else ""
            counts = Counter()
            for j in range(50):
                members = ref[pk][p][j]
                if members is None:
                    grade_rows.append([pk, "P3" if tag else p, tag, j + 1, dims[j],
                                       "", "", "", "", "", "",
                                       "无定义", fmt(defc[pk][p][j] / B, 4),
                                       "参考集无定义（邻居/非零不足）"])
                    counts["无定义"] += 1
                    continue
                fr = []
                for m in members:
                    d = defc[pk][p][j]
                    fr.append(cnt[pk][p][j][m] / d if d else float("nan"))
                g = ("A" if all(x >= FREQ_CUT for x in fr)
                     else "C" if all(x < FREQ_CUT for x in fr) else "B")
                counts[g] += 1
                grade_rows.append([pk, "P3" if tag else p, tag, j + 1, dims[j],
                                   *members, *[fmt(x, 4) for x in fr], g,
                                   fmt(defc[pk][p][j] / B, 4),
                                   f"参考组合频率 {fmt(setcnt[pk][p][j][frozenset(members)] / defc[pk][p][j], 4)}"])
            grade_summary[pk][p] = {
                "A": counts["A"], "B": counts["B"], "C": counts["C"],
                "无定义": counts["无定义"],
                "定义率": round(float(np.mean([ref_def[pk][p][j] for j in range(50)])), 6),
            }
            print(f"      {pk} {p}: A {counts['A']} / B {counts['B']} / "
                  f"C {counts['C']} / 无定义 {counts['无定义']}", flush=True)

    # 频率长表
    freq_rows = []
    for pk in pools:
        for p in paths[pk]:
            tag = p[2:] if p.startswith("P3") else ""
            for j in range(50):
                d = defc[pk][p][j]
                refset = set(ref[pk][p][j] or [])
                off_src = official[pk].get(p, ref[pk][p])
                offset = set((off_src or [None] * 50)[j] or [])
                feats_here = set(cnt[pk][p][j]) | refset | offset
                for m in sorted(feats_here,
                                key=lambda x: (-cnt[pk][p][j][x], x)):
                    freq_rows.append([
                        pk, "P3" if tag else p, tag, j + 1, dims[j], m,
                        cnt[pk][p][j][m], d, fmt(cnt[pk][p][j][m] / d, 6) if d else "",
                        "是" if m in refset else "否",
                        "是" if m in offset else "否",
                    ])

    # 宽表
    for pk in pools:
        header = ["池", "路径", "阈值", "维序", "维度"] + pools[pk]
        rows = []
        for p in paths[pk]:
            tag = p[2:] if p.startswith("P3") else ""
            for j in range(50):
                d = defc[pk][p][j]
                rows.append([pk, "P3" if tag else p, tag, j + 1, dims[j]]
                            + [fmt(cnt[pk][p][j][m] / d, 6) if d else ""
                               for m in pools[pk]])
        write_csv(outdir / f"T2.3_频率矩阵_{pk}.csv", header, rows)

    # 参考成员留存
    ret_rows = []
    for pk in pools:
        for p in paths[pk]:
            tag = p[2:] if p.startswith("P3") else ""
            off_list = official[pk].get(p, ref[pk][p])
            for j in range(50):
                members = ref[pk][p][j]
                off = off_list[j]
                d = defc[pk][p][j]
                set_eq = (members is not None and off is not None
                          and set(members) == set(off))
                ord_eq = members == off
                note = ""
                if members is None:
                    note = "参考集无定义"
                elif off is None:
                    note = "交付版无定义"
                elif p.startswith("P3") and ref[pk]["P1"][j][0] != official[pk]["P1"][j][0]:
                    note = (f"锚点不同（交付 {official[pk]['P1'][j][0]} / "
                            f"参考 {ref[pk]['P1'][j][0]}）")
                if members is None:
                    ret_rows.append([pk, "P3" if tag else p, tag, j + 1, dims[j],
                                     "", "", "", "", "", "", "", note])
                    continue
                for rk, m in enumerate(members, 1):
                    ret_rows.append([
                        pk, "P3" if tag else p, tag, j + 1, dims[j], rk, m,
                        fmt(cnt[pk][p][j][m] / d, 6) if d else "",
                        fmt(setcnt[pk][p][j][frozenset(members)] / d, 6) if d else "",
                        (off[rk - 1] if off is not None and len(off) >= rk else ""),
                        "是" if set_eq else ("否" if off is not None else ""),
                        "是" if ord_eq else ("否" if off is not None else ""),
                        note,
                    ])

    # ---------------- 4) Jaccard 输出 ----------------
    print("\n[4/5] Jaccard 与 P3 稳定性汇总", flush=True)
    jb_rows = []
    jd_rows = []
    jacc_summary = {}
    for pk in pools:
        for pr in pairs[pk]:
            key = f"{pk}|{pr[0]}↔{pr[1]}"
            mat = jacc[pk][pr]
            med_each = np.array([safe_median(mat[b]) for b in range(B)], dtype=float)
            for b in range(B):
                valid = int(np.isfinite(mat[b]).sum())
                med = safe_median(mat[b])
                jb_rows.append([pk, f"{pr[0]}↔{pr[1]}", b + 1, valid,
                                fmt(med, 6)])
            for j in range(50):
                vals = mat[:, j]
                v = vals[np.isfinite(vals)]
                jd_rows.append([
                    pk, f"{pr[0]}↔{pr[1]}", j + 1, dims[j],
                    fmt(fs_jacc[pk][pr][j], 6) if j < len(fs_jacc[pk][pr]) else "",
                    fmt(np.median(v), 6) if v.size else "",
                    fmt(np.percentile(v, 25), 6) if v.size else "",
                    fmt(np.percentile(v, 75), 6) if v.size else "",
                    fmt(float((v == 0).mean()), 6) if v.size else "",
                    int(v.size),
                ])
            allv = mat[np.isfinite(mat)]
            fsv = [x for x in fs_jacc[pk][pr] if x is not None]
            jacc_summary[key] = {
                "全样本中位": round(float(np.median(fsv)), 6) if fsv else None,
                "bootstrap每bootstrap中位的中位": round(float(safe_median(med_each)), 6)
                if safe_median(med_each) is not None else None,
                "bootstrap每bootstrap中位的Q25": round(float(np.percentile(
                    med_each[np.isfinite(med_each)], 25)), 6)
                if np.isfinite(med_each).any() else None,
                "bootstrap每bootstrap中位的Q75": round(float(np.percentile(
                    med_each[np.isfinite(med_each)], 75)), 6)
                if np.isfinite(med_each).any() else None,
                "逐维值中位": round(float(np.median(allv)), 6) if allv.size else None,
                "逐维零重合占比": round(float((allv == 0).mean()), 6) if allv.size else None,
                "有效维次": int(allv.size),
            }

    # P3 稳定性汇总
    p3_summary = {}
    for pk in ("218", "217"):
        rows = [r for r in p3stab_rows if r[0] == pk]
        d = {}
        for idx, tag in ((2, "q05"), (7, "q001")):
            sets = [r[idx + 1] for r in rows]
            anchors_n = [r[idx + 2] for r in rows]
            top1 = Counter(r[idx + 3] for r in rows)
            d[tag] = {
                "组合数中位": int(np.median(sets)),
                "组合数范围": [int(min(sets)), int(max(sets))],
                "锚点数中位": int(np.median(anchors_n)),
                "锚点数范围": [int(min(anchors_n)), int(max(anchors_n))],
                "每bootstrap首位众数的众数": top1.most_common(1)[0][0],
                "该众数出现bootstrap数": top1.most_common(1)[0][1],
                "全样本交付": {k: full_diag[f"{pk}_delivered_{tag}"][k]
                          for k in ("可定义", "组合数", "首位众数", "众数次数", "锚点数")},
                "全样本参考": {k: full_diag[f"{pk}_reference_{tag}"][k]
                          for k in ("可定义", "组合数", "首位众数", "众数次数", "锚点数")},
            }
        d["双阈值重合"] = {
            "0": int(sum(r[12] for r in rows)),
            "1": int(sum(r[13] for r in rows)),
            "2": int(sum(r[14] for r in rows)),
            "3": int(sum(r[15] for r in rows)),
            "双阈值可定义维次": int(sum(r[16] for r in rows)),
        }
        p3_summary[pk] = d

    # 阈值漂移
    drift_summary = {}
    for pk in ("218", "217"):
        rows = [r for r in drift_rows if r[0] == pk]
        ths = np.array([float(r[2]) for r in rows])
        ks = np.array([int(r[3]) for r in rows])
        e5 = np.array([int(r[4]) for r in rows])
        e1 = np.array([int(r[5]) for r in rows])
        drift_summary[pk] = {
            "BH阈值中位": round(float(np.median(ths)), 12),
            "BH阈值范围": [round(float(ths.min()), 12), round(float(ths.max()), 12)],
            "BH边数中位": int(np.median(ks)),
            "BH边数范围": [int(ks.min()), int(ks.max())],
            "固定q05边数中位": int(np.median(e5)),
            "固定q001边数中位": int(np.median(e1)),
            "全样本固定边数": {"q05": graph_stats[(pk, "q05")]["复算边数"],
                         "q001": graph_stats[(pk, "q001")]["复算边数"]},
        }

    # ---------------- 5) 写产物 + 断言 ----------------
    print("\n[5/5] 写产物与完整性断言", flush=True)
    write_csv(outdir / "T2.3_入选频率.csv",
              ["池", "路径", "阈值", "维序", "维度", "特征", "出现次数",
               "有定义次数", "频率", "是否参考成员", "是否交付版成员"], freq_rows)
    write_csv(outdir / "T2.3_参考成员留存.csv",
              ["池", "路径", "阈值", "维序", "维度", "排名", "参考成员", "频率",
               "参考组合频率", "交付版同序成员", "交付版集合一致",
               "交付版有序一致", "备注"], ret_rows)
    write_csv(outdir / "T2.3_维级分级.csv",
              ["池", "路径", "阈值", "维序", "维度", "top1", "top2", "top3",
               "freq1", "freq2", "freq3", "等级", "定义率", "备注"], grade_rows)
    write_csv(outdir / "T2.3_Jaccard_每bootstrap.csv",
              ["池", "配对", "bootstrap", "可定义维数", "中位Jaccard"], jb_rows)
    write_csv(outdir / "T2.3_Jaccard_逐维.csv",
              ["池", "配对", "维序", "维度", "全样本Jaccard", "bootstrap中位",
               "Q25", "Q75", "零重合占比", "有效bootstrap数"], jd_rows)
    write_csv(outdir / "T2.3_P3稳定性.csv",
              ["池", "bootstrap", "可定义q05", "q05组合数", "q05锚点数",
               "q05首位", "q05首位次数", "可定义q001", "q001组合数", "q001锚点数",
               "q001首位", "q001首位次数", "重叠0", "重叠1", "重叠2", "重叠3",
               "双阈值可定义维数"], p3stab_rows)
    write_csv(outdir / "T2.3_阈值漂移.csv",
              ["池", "bootstrap", "BH阈值q05", "BH边数q05", "固定阈值边数q05",
               "固定阈值边数q001"], drift_rows)

    # 完整性断言
    sum_ok = True
    for pk in pools:
        for p in paths[pk]:
            for j in range(50):
                tot = sum(cnt[pk][p][j].values())
                sum_ok &= (tot == TOP_K * defc[pk][p][j])
    check("A17 频率计数守恒", sum_ok,
          "每个 pool×path×dim 的入榜计数 = 3 × 有定义次数")
    fr_ok = all(0.0 <= v / defc[pk][p][j] <= 1.0
                for pk in pools for p in paths[pk] for j in range(50)
                if defc[pk][p][j] and (v := max(cnt[pk][p][j].values(), default=0)) >= 0)
    check("A18 频率范围", fr_ok, "所有频率 ∈ [0,1]")
    check("A19 分级守恒",
          all(sum(v[k] for k in ("A", "B", "C", "无定义")) == 50
              for pk in grade_summary for v in grade_summary[pk].values()),
          "每个 pool×path 的 A+B+C+无定义 = 50")
    j_ok = all(np.nanmin(jacc[pk][pr]) >= 0 and np.nanmax(jacc[pk][pr]) <= 1
               for pk in pools for pr in pairs[pk])
    check("A20 Jaccard 范围", j_ok, "所有 Jaccard ∈ [0,1]（NaN 表示该次无共同可定义维）")
    check("A21 P3 稳定性行数", len(p3stab_rows) == 2 * B,
          f"{len(p3stab_rows)} = 2 池 × {B}")
    check("A22 Jaccard 每bootstrap 行数",
          len(jb_rows) == B * sum(len(pairs[pk]) for pk in pools),
          f"{len(jb_rows)} = {B} × 13 配对")
    check("A23 频率长表非空", len(freq_rows) > 0, f"{len(freq_rows)} 行")
    check("A24 交付版 P1 成员进入频率表",
          all(any(r[0] == "218" and r[1] == "P1" and r[5] == m for r in freq_rows)
              for m in official["218"]["P1"][0]),
          f"dim1 官方成员 {official['218']['P1'][0]} 均可在长表中查到")

    # 交付版 vs 参考集的一致率（P1/P3）
    off_ref = {}
    for pk in pools:
        for p in paths[pk]:
            off_list = official[pk].get(p, ref[pk][p])
            s_eq = sum(1 for j in range(50)
                       if off_list[j] is not None and ref[pk][p][j] is not None
                       and set(off_list[j]) == set(ref[pk][p][j]))
            o_eq = sum(1 for j in range(50) if off_list[j] == ref[pk][p][j])
            den = sum(1 for j in range(50)
                      if off_list[j] is not None and ref[pk][p][j] is not None)
            off_ref[f"{pk}|{p}"] = {"集合一致": s_eq, "有序一致": o_eq,
                                    "可比维数": den}

    # 产物哈希
    out_files = ["T2.3_入选频率.csv", "T2.3_频率矩阵_218.csv",
                 "T2.3_频率矩阵_217.csv", "T2.3_频率矩阵_227.csv",
                 "T2.3_参考成员留存.csv", "T2.3_维级分级.csv",
                 "T2.3_Jaccard_每bootstrap.csv", "T2.3_Jaccard_逐维.csv",
                 "T2.3_P3稳定性.csv", "T2.3_阈值漂移.csv"]
    out_meta = {}
    for f in out_files:
        p = outdir / f
        nrow = max(len(read_rows(p)) - 1, 0)
        out_meta[f] = {"rows": nrow, "sha256": sha256(p)}
    in_files = [comp / "data" / "processed" / "chem_log_noNAN.csv",
                raw / "2.csv", raw / "4.csv", raw / "6.csv",
                comp / "state" / "T2.1_香气池218.csv",
                comp / "state" / "T2.1_工艺指标9.csv",
                q2 / "T2.2_候选表_218.csv", q2 / "T2.2_候选表_217.csv",
                q2 / "T2.2_候选表_227.csv", q2 / "T2.2_P3_双阈值.csv",
                q2 / "T2.2_P2诊断.csv"]
    in_meta = {str(p.relative_to(comp)): sha256(p) for p in in_files}
    in_meta["证据/Q2/q2g_T2.3_bootstrap稳定性.py"] = sha256(Path(__file__))

    out = {
        "_meta": {
            "任务": "T2.3 bootstrap 稳定性（三路径 + 双阈值）",
            "B": B,
            "seed": SEED,
            "分级线": FREQ_CUT,
            "重采样": "numpy.random.default_rng(seed).choice(250,250,replace=True)，"
                      "一次索引三路径共用，X/U 同步",
            "P1口径": "原始数据复算 Spearman（均秩、真实 Spearman）；参考集=全样本复算；"
                      "官方 6.csv 另报、不混算",
            "P2口径": "ElasticNetCV alpha 固定；每次重新标准化；非零<3 无定义不补位",
            "P3口径": "锚点=该次 P1 复算 top1；阈值固定 q05/q001；复算图；"
                      "1 跳邻居、介数降序/度降序/名称升序",
            "环境": {"numpy": np.__version__, "scipy": scipy.__version__,
                     "sklearn": sklearn.__version__, "networkx": nx.__version__,
                     "介数实现": "自写 Brandes（A16b 与 networkx 逐节点相等）；"
                                 "因 networkx 3.6.1 betweenness 本机长循环两次崩溃",
                     "BLAS线程": os.environ.get("OPENBLAS_NUM_THREADS", "default")},
            "耗时秒": None,
            "口径声明": "本脚本严格执行 model_plan.md §3.2.6；未改 B、分级线、阈值、"
                        "路径或分母",
        },
        "断言": assertions,
        "全样本": {
            "P1官方vs复算": p1_cmp,
            "P2对账": {"失配数": len(p2_bad)},
            "P3交付复现": {"失配数": len(p3_bad)},
            "图复算对账": {f"{k[0]}_{k[1]}": v for k, v in graph_stats.items()},
            "BH核验": {"k": k_bh, "阈值": thr_bh, "p_crit": pc_bh},
            "P3诊断": full_diag,
            "参考定义率": def_rate_full,
            "交付vs参考": off_ref,
        },
        "bootstrap": {
            "分级": grade_summary,
            "Jaccard": jacc_summary,
            "P3稳定性": p3_summary,
            "阈值漂移": drift_summary,
            "参考成员频率摘要": {
                pk: {p: {
                    "参考成员频率中位": safe_median([
                        cnt[pk][p][j][m] / defc[pk][p][j]
                        for j in range(50) if ref[pk][p][j]
                        for m in ref[pk][p][j] if defc[pk][p][j]]),
                    "A级维数": grade_summary[pk][p]["A"],
                    "C级维数": grade_summary[pk][p]["C"],
                } for p in paths[pk]}
                for pk in pools
            },
        },
        "产物": out_meta,
        "输入哈希": in_meta,
    }
    out["_meta"]["耗时秒"] = round(time.time() - t0, 1)
    out["_meta"]["执行形态"] = {
        "checkpoint恢复": resumed,
        "本次进程起点iter": b_start + 1,
        "checkpoint间隔": save_every,
        "alpha缓存命中": alpha_hit,
    }
    out_path = outdir / "T2.3_汇总.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2),
                        encoding="utf-8")

    print("\n产物：")
    for f, m in out_meta.items():
        print(f"  {f}: {m['rows']} 行  {m['sha256'][:12]}")
    print(f"  T2.3_汇总.json: {out_path.stat().st_size} bytes")
    print(f"\n总耗时 {time.time() - t0:.1f} s")
    if ckpt_path.exists():
        ckpt_path.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
