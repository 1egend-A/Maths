# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""T2.2 三条独立路径的 Top-3：P1 官方交叉 / P2 稀疏回归 / P3 图结构

口径全部来自 state/model_plan.md §3.2.4（2026-10-24 08:32 冻结），本脚本不回改：

  P1  官方 6.csv 的 44x50 交叉 Spearman，|r| 降序，并列按 6.csv 行序。
      按池约束候选：218->36（香气池）、217->35（剔除 CO2）、227->44（含 8 个工艺指标）。
  P2  chem_log_noNAN.csv（250x227）按池取列重新拟合。
      RidgeCV 作平行对照；主路径 ElasticNetCV(l1_ratio=0.5, 20 alphas, 5 折)。
      Top-3 按 |beta| 降序、并列按池内列序；ENet 非零 <3 记「无定义」，不补位。
  P3  只在 218/217 共表达图上定义：锚点 = 该维 P1 受池 Top-1；
      候选 = 锚点 1 跳邻居（排除自身），按介数降序、并列按度降序、再按名称升序。
      双阈值 q=0.05（主）/ q=0.001（敏感性）两套都报；同邻居集内按度取 Top-3 作对照。

227 池只出 P1/P2（P3 不适用，因为图上只有香气池），另报 9 个工艺指标的槽位占位。

产物（证据/Q2/）：
  T2.2_候选表_218.csv / _217.csv / _227.csv
  T2.2_P3_双阈值.csv / T2.2_P3成员.csv
  T2.2_P2诊断.csv
  T2.2_三路径.json

复现：
  python 证据/Q2/q2e_Top3三路径.py
  （该环境 numpy 2.5.3 / scipy 1.18.1 / sklearn 1.9.0 / networkx 3.6.1；
    anaconda base 的 scipy/sklearn 与 numpy 2.5.2 存在 ABI 冲突，故不用。）
"""

from __future__ import annotations

import csv
import hashlib
import json
import time
from pathlib import Path

import networkx as nx
import numpy as np
from sklearn.linear_model import ElasticNetCV, RidgeCV

TOP_K = 3
ALPHAS = np.logspace(-1, 3, 20)
N_ALPHA_ENET = 20
L1_RATIO = 0.5
SEED = 20261024
RHO_Q05 = 0.14341127545862792
RHO_Q001 = 0.22808544742341397
CO2_COL = "CO2.PSI."
CO2_NAME = "Carbon dioxide"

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


def topk(beta: np.ndarray, k: int = TOP_K) -> list[int]:
    """|beta| 降序；并列按池内列序升序（确定性）。"""
    return list(np.lexsort((np.arange(len(beta)), -np.abs(beta)))[:k])


def build_graph(names: list[str], R: np.ndarray, thr: float) -> nx.Graph:
    G = nx.Graph()
    G.add_nodes_from(names)
    n = len(names)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(R[i, j]) >= thr - 1e-12:
                G.add_edge(names[i], names[j])
    return G


def p3_rank(G: nx.Graph, anchor: str, bc: dict, deg: dict) -> tuple[list[str], list[str], int]:
    """返回 (介数 Top-3, 度数 Top-3, 邻居数)；两套都排除锚点自身。"""
    nbrs = [v for v in G.neighbors(anchor) if v != anchor]
    by_bc = sorted(nbrs, key=lambda v: (-bc[v], -deg[v], v))[:TOP_K]
    by_deg = sorted(nbrs, key=lambda v: (-deg[v], -bc[v], v))[:TOP_K]
    return by_bc, by_deg, len(nbrs)


def jaccard(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb) if (sa | sb) else float("nan")


def main() -> int:
    t0 = time.time()
    comp = find_comp_dir()
    raw = comp / "data" / "raw" / "附件"
    q2 = comp / "证据" / "Q2"
    print(f"COMP_DIR = {comp}", flush=True)

    # ---------------- 0) 名单、数据、映射 ----------------
    st = read_rows(comp / "state" / "T2.1_香气池218.csv")
    sh = st[0]
    i_name, i_col = sh.index("name_2csv"), sh.index("列名")
    aroma = [{"name": r[i_name], "col": r[i_col]} for r in st[1:]]
    p9 = read_rows(comp / "state" / "T2.1_工艺指标9.csv")
    ph = p9[0]
    proc = [{"name": r[ph.index("name_2csv")], "col": r[ph.index("列名")]} for r in p9[1:]]

    check("A01 名单计数", len(aroma) == 218 and len(proc) == 9 and len(aroma) + len(proc) == 227,
          f"香气池 {len(aroma)} + 工艺 {len(proc)} = {len(aroma) + len(proc)}")

    n2c = {x["name"]: x["col"] for x in aroma + proc}
    c2n = {x["col"]: x["name"] for x in aroma + proc}
    proc_names = {x["name"] for x in proc}
    check("A02 名称映射唯一", len(n2c) == 227 and len(c2n) == 227,
          f"name_2csv<->列名 双向 {len(n2c)}/{len(c2n)}")

    clu_rows = read_rows(q2 / "共线簇.csv")
    clu_of: dict[str, str] = {}
    for r in clu_rows[1:]:
        for member in r[8].split(";"):
            clu_of[member] = r[0]
    check("A02b 共线簇可映射", all(c in c2n for c in clu_of),
          f"多成员共线簇覆盖 {len(clu_of)} 个特征（{len(clu_rows) - 1} 个簇），全部可映射")

    def annotate(names: list[str]) -> tuple[int, str, str]:
        cls = [clu_of.get(n2c[n]) for n in names]
        cnt: dict[str, int] = {}
        for c in cls:
            if c is not None:
                cnt[c] = cnt.get(c, 0) + 1
        mult = max(cnt.values()) if cnt else 1
        same = []
        for c, k in cnt.items():
            if k >= 2:
                same += [n for n, cc in zip(names, cls) if cc == c]
        return mult, ";".join(same), ";".join(n for n in names if n in proc_names)

    chem_rows = read_rows(comp / "data" / "processed" / "chem_log_noNAN.csv")
    feat_cols = chem_rows[0][1:]
    X = np.array([[float(v) for v in r[1:]] for r in chem_rows[1:]], dtype=float)
    beer_chem = [r[0] for r in chem_rows[1:]]

    d4 = read_rows(raw / "4.csv")
    dims = d4[0][3:]
    U = np.array([[float(v) for v in r[3:]] for r in d4[1:]], dtype=float)
    beer_4 = [r[0] for r in d4[1:]]

    check("A03 化学矩阵", X.shape == (250, 227) and not np.isnan(X).any() and len(feat_cols) == 227,
          f"X {X.shape}，NaN {int(np.isnan(X).sum())}")
    check("A04 感官矩阵对齐", U.shape == (250, 50) and beer_chem == beer_4,
          f"U {U.shape}，beer 顺序一致={beer_chem == beer_4}，维度 {len(dims)}")
    check("A05 227 列覆盖", set(feat_cols) == set(c2n),
          f"化学列 {len(feat_cols)}，名单列 {len(c2n)}，差集 {sorted(set(feat_cols) ^ set(c2n))[:5]}")

    r6_rows = read_rows(raw / "6.csv")
    names6 = [r[0] for r in r6_rows[1:]]
    R6 = np.array([[float(v) for v in r[1:]] for r in r6_rows[1:]], dtype=float)
    check("A06 官方 6.csv", R6.shape == (44, 50) and np.isfinite(R6).all(),
          f"6.csv {R6.shape}，值域 [{R6.min():.4f}, {R6.max():.4f}]，无 NaN")
    check("A07 6.csv 名称可映射", all(n in n2c for n in names6),
          f"44 个名称中可映射 {sum(n in n2c for n in names6)}")

    def rank_cols(M: np.ndarray) -> np.ndarray:
        Rk = np.empty_like(M)
        for j in range(M.shape[1]):
            order = np.argsort(M[:, j], kind="mergesort")
            Rk[order, j] = np.arange(M.shape[0], dtype=float)
        return Rk

    RX = rank_cols(X)
    RU = rank_cols(U)
    RX = (RX - RX.mean(0)) / RX.std(0)
    RU = (RU - RU.mean(0)) / RU.std(0)
    S6 = (RX.T @ RU) / (len(X) - 1)
    idx6 = [feat_cols.index(n2c[n]) for n in names6]
    D6 = S6[idx6, :] - R6
    med6 = float(np.median(np.abs(D6)))
    col_corr = [float(np.corrcoef(S6[idx6, j], R6[:, j])[0, 1]) for j in range(50)]
    row_corr = [float(np.corrcoef(S6[idx6[i], :], R6[i, :])[0, 1]) for i in range(44)]
    low_rows = [names6[i] for i in range(44) if row_corr[i] < 0.9]
    check("A07b 6.csv 列序与口径核验", med6 < 0.01 and float(np.median(col_corr)) > 0.97,
          f"列向中位相关 {np.median(col_corr):.4f}（50 维），|差| 中位 {med6:.5f}；"
          f"行向一致性 <0.9 的 {len(low_rows)} 行：{low_rows}。"
          f"6.csv 并非逐格可由处理后数据复现（CS2/4VG 无缺失值，不能全归因于填补），"
          f"P1 仍以官方 6.csv 为准，差异写入报告")

    r2_rows = read_rows(raw / "2.csv")
    names2 = r2_rows[0][1:]
    R2 = np.array([[float(v) for v in r[1:]] for r in r2_rows[1:]], dtype=float)
    check("A08 相关矩阵", R2.shape == (231, 231) and np.allclose(R2, R2.T, atol=1e-10),
          f"2.csv {R2.shape}，对称，对角 {np.diag(R2).min():.6f}..{np.diag(R2).max():.6f}")
    name2idx = {n: i for i, n in enumerate(names2)}
    check("A09 图节点可映射", all(x["name"] in name2idx for x in aroma),
          f"218 个 name_2csv 全在 2.csv={all(x['name'] in name2idx for x in aroma)}")

    # 池定义：218 主、217 剔 CO2、227 全变量
    pools = {
        "218": {"names": [x["name"] for x in aroma],
                "cols": [x["col"] for x in aroma]},
        "217": {"names": [x["name"] for x in aroma if x["col"] != CO2_COL],
                "cols": [x["col"] for x in aroma if x["col"] != CO2_COL]},
        "227": {"names": [x["name"] for x in aroma + proc],
                "cols": [x["col"] for x in aroma + proc]},
    }
    check("A10 三套池大小", [len(pools[k]["names"]) for k in ("218", "217", "227")] == [218, 217, 227],
          f"218/217/227 = {[len(pools[k]['names']) for k in ('218','217','227')]}")

    # ---------------- 1) P1 官方交叉 ----------------
    print("\n[1/4] P1 官方 6.csv", flush=True)
    p1_by_pool: dict[str, list[list[dict]]] = {}
    for pk in ("218", "217", "227"):
        allowed = set(pools[pk]["names"])
        cand = [(i, names6[i]) for i in range(len(names6)) if names6[i] in allowed]
        expect = {"218": 36, "217": 35, "227": 44}[pk]
        check(f"A11 P1 候选数 {pk}", len(cand) == expect, f"{len(cand)}（期望 {expect}）")
        per_dim = []
        for j in range(50):
            order = sorted(cand, key=lambda t: (-abs(R6[t[0], j]), t[0]))[:TOP_K]
            per_dim.append([{"name": n, "r": float(R6[i, j])} for i, n in order])
        p1_by_pool[pk] = per_dim
        assert all(len(x) == TOP_K for x in per_dim)
        assert all(len({m["name"] for m in x}) == TOP_K for x in per_dim)
    print(f"      候选数 218/217/227 = 36/35/44；50 维 × 3 槽全部可定义", flush=True)

    # ---------------- 2) P2 稀疏回归 ----------------
    print("\n[2/4] P2 Ridge + ElasticNet（三套池）", flush=True)
    p2: dict[str, dict[str, list[dict]]] = {}
    p2_diag_rows: list[list] = []
    ridge_match = {"hit": 0, "total": 0}
    for pk in ("218", "217", "227"):
        cols = pools[pk]["cols"]
        idx = [feat_cols.index(c) for c in cols]
        Xp = X[:, idx]
        mu, sd = Xp.mean(0), Xp.std(0, ddof=0)
        sd[sd == 0] = 1.0
        Z = (Xp - mu) / sd
        out = {"Ridge": [], "ENet": []}
        t1 = time.time()
        for j in range(50):
            y = U[:, j]
            mr = RidgeCV(alphas=ALPHAS, cv=5).fit(Z, y)
            beta_r = mr.coef_
            me = ElasticNetCV(l1_ratio=L1_RATIO, alphas=N_ALPHA_ENET, cv=5,
                              max_iter=5000, random_state=SEED, n_jobs=1).fit(Z, y)
            beta_e = me.coef_
            for sel, beta, alpha in (("Ridge", beta_r, float(mr.alpha_)),
                                     ("ENet", beta_e, float(me.alpha_))):
                nz = int((np.abs(beta) > 1e-12).sum())
                if nz < TOP_K:
                    top = []
                    ok = False
                else:
                    top = topk(beta)
                    ok = True
                out[sel].append({"top": [{"name": c2n[cols[t]], "col": cols[t],
                                          "beta": float(beta[t])} for t in top],
                                 "nz": nz, "alpha": alpha, "defined": ok})
                p2_diag_rows.append([pk, j + 1, dims[j], sel, f"{alpha:.6g}", nz,
                                     "是" if ok else "否"]
                                    + [c2n[cols[t]] for t in top]
                                    + [""] * (TOP_K - len(top)))
        p2[pk] = out
        print(f"      {pk}: {time.time() - t1:.1f} s；"
              f"ENet 非零中位 {int(np.median([x['nz'] for x in out['ENet']]))}；"
              f"无定义 {sum(not x['defined'] for x in out['ENet'])} 维", flush=True)

    # 与 q2b 的 Ridge 结果对账（q2b 的 227 池）
    q2b_path = q2 / "Top3占位诊断.csv"
    if q2b_path.exists():
        q2b_rows = read_rows(q2b_path)
        qh = q2b_rows[0]
        q2b_ridge = {}
        for r in q2b_rows[1:]:
            if r[qh.index("选择器")] == "Ridge":
                q2b_ridge[int(r[qh.index("维序")])] = [r[qh.index(f"top{k}")] for k in (1, 2, 3)]
        hit = 0
        for j in range(50):
            ours = [m["col"] for m in p2["227"]["Ridge"][j]["top"]]
            hit += int(ours == q2b_ridge.get(j + 1))
        ridge_match = {"hit": hit, "total": 50}
        check("A12 Ridge 对账 q2b", hit >= 45,
              f"227 池 Ridge Top-3 与 q2b 逐维一致 {hit}/50（期望 ≥45）")

    enet_undef = {pk: [j + 1 for j, x in enumerate(p2[pk]["ENet"]) if not x["defined"]]
                  for pk in ("218", "217", "227")}
    check("A13 ENet 无定义维已登记",
          all(len(enet_undef[pk]) == sum(1 for x in p2[pk]["ENet"] if not x["defined"])
              for pk in ("218", "217", "227")) and sum(len(v) for v in enet_undef.values()) >= 1,
          f"218 {enet_undef['218']}；217 {enet_undef['217']}；227 {enet_undef['227']}")
    p2_ok = True
    for pk in ("218", "217", "227"):
        for x in p2[pk]["ENet"]:
            if x["defined"]:
                p2_ok &= (x["nz"] >= TOP_K and len(x["top"]) == TOP_K
                          and all(abs(m["beta"]) > 1e-12 for m in x["top"]))
            else:
                p2_ok &= (x["nz"] < TOP_K and x["top"] == [])
    check("A14 ENet 定义与 Top-3 一致", p2_ok,
          "可定义维 Top-3 全为非零成员；无定义维未补位")

    # ---------------- 3) P3 图结构 ----------------
    print("\n[3/4] P3 图 1 跳邻居 + 双阈值", flush=True)
    graphs = {}
    bcs = {}
    edge_expect = {("218", "q05"): 10993, ("218", "q001"): 6233, ("217", "q05"): 10892}
    for pk in ("218", "217"):
        names = pools[pk]["names"]
        idx = [name2idx[n] for n in names]
        sub = R2[np.ix_(idx, idx)]
        for tag, thr in (("q05", RHO_Q05), ("q001", RHO_Q001)):
            G = build_graph(names, sub, thr)
            key = f"{pk}_{tag}"
            graphs[key] = G
            bcs[key] = nx.betweenness_centrality(G, normalized=True)
            if (pk, tag) in edge_expect:
                check(f"A15 边数 {key}", G.number_of_edges() == edge_expect[(pk, tag)],
                      f"{G.number_of_edges()}（期望 {edge_expect[(pk, tag)]}）")

    # 与 q2d 的中心性对账
    cen_path = q2 / "中心性.csv"
    cen_rows = read_rows(cen_path)
    ch = cen_rows[0]
    cen = {r[ch.index("node")]: float(r[ch.index("betweenness")])
           for r in cen_rows[1:] if r[ch.index("variant")] == "218_own_q05"}
    diff = max(abs(bcs["218_q05"][n] - cen[n]) for n in pools["218"]["names"])
    check("A16 介数与 q2d 对账", diff < 1e-9, f"218 q=0.05 逐节点最大差 {diff:.2e}")

    p3_rows: list[list] = []
    p3_member_rows: list[list] = []
    dual_overlap = []
    deg_jacc = []
    for pk in ("218", "217"):
        names = pools[pk]["names"]
        for j in range(50):
            anchor = p1_by_pool[pk][j][0]["name"]
            G5, G1 = graphs[f"{pk}_q05"], graphs[f"{pk}_q001"]
            bc5, bc1 = bcs[f"{pk}_q05"], bcs[f"{pk}_q001"]
            deg5 = dict(G5.degree())
            deg1 = dict(G1.degree())
            top5, dtop5, n5 = p3_rank(G5, anchor, bc5, deg5)
            top1, _, n1 = p3_rank(G1, anchor, bc1, deg1)
            ov = len(set(top5) & set(top1))
            jd = jaccard(top5, dtop5)
            dual_overlap.append(ov)
            deg_jacc.append(jd)
            p3_rows.append([
                pk, j + 1, dims[j], anchor, n5, *top5,
                n1, *(top1 + [""] * (TOP_K - len(top1))),
                ov, jd, *dtop5,
                "是" if n1 >= TOP_K else f"否（q=0.001 邻居仅 {n1}）",
            ])
            for tag, top, bc, deg in (("q05", top5, bc5, deg5), ("q001", top1, bc1, deg1)):
                rank_bc = {v: i + 1 for i, v in enumerate(sorted(
                    [x for x in (G5 if tag == "q05" else G1).neighbors(anchor)],
                    key=lambda v: (-bc[v], -deg[v], v)))}
                rank_deg = {v: i + 1 for i, v in enumerate(sorted(
                    [x for x in (G5 if tag == "q05" else G1).neighbors(anchor)],
                    key=lambda v: (-deg[v], -bc[v], v)))}
                for rk, v in enumerate(top, 1):
                    p3_member_rows.append([pk, j + 1, dims[j], tag, rk, v,
                                           deg5.get(v, deg1.get(v, 0)), bc[v],
                                           rank_deg.get(v, ""), rank_bc.get(v, "")])
    expected_members = 100 * TOP_K + sum(min(TOP_K, int(r[8])) for r in p3_rows)
    check("A17 P3 行齐全", len(p3_rows) == 100 and len(p3_member_rows) == expected_members,
          f"P3 汇总 {len(p3_rows)} 行（50×2 池），成员 {len(p3_member_rows)} 行"
          f"（q=0.05 固定 300 + q=0.001 按可用邻居 {expected_members - 300}）")
    check("A18 P3 候选均属邻居", all(
        all(v in graphs[f"{r[0]}_q05"].neighbors(r[3]) and v != r[3] for v in r[5:8])
        for r in p3_rows), "218/217 两池 50 维的 q=0.05 Top-3 全部是锚点邻居且不含锚点")
    check("A19 双阈值已计算", len(dual_overlap) == 100 and all(0 <= x <= 3 for x in dual_overlap),
          f"重合数分布 { {k: dual_overlap.count(k) for k in sorted(set(dual_overlap))} }")
    check("A20 度数对照已计算", all(np.isfinite(x) for x in deg_jacc),
          f"介数 vs 度数 Jaccard 中位 {np.median(deg_jacc):.3f}，范围 "
          f"[{min(deg_jacc):.3f}, {max(deg_jacc):.3f}]")

    # ---------------- 4) 写候选表与汇总 ----------------
    print("\n[4/4] 写产物", flush=True)
    cand_header = ["池", "维序", "维度", "路径", "top1", "top2", "top3",
                   "分数1", "分数2", "分数3", "定义", "备注",
                   "同簇重数", "同簇成员", "工艺指标成员"]
    p3_lookup = {(r[0], int(r[1])): r for r in p3_rows}
    for pk in ("218", "217", "227"):
        rows = []
        for j in range(50):
            p1t = p1_by_pool[pk][j]
            p1n = [m["name"] for m in p1t]
            rows.append([pk, j + 1, dims[j], "P1", *p1n,
                         *[f"{m['r']:.6f}" for m in p1t], "是", "6.csv |r| 降序",
                         *annotate(p1n)])
            et = p2[pk]["ENet"][j]
            if et["defined"]:
                p2n = [m["name"] for m in et["top"]]
                rows.append([pk, j + 1, dims[j], "P2", *p2n,
                             *[f"{m['beta']:.6g}" for m in et["top"]], "是",
                             f"ENet 非零 {et['nz']}，α={et['alpha']:.4g}",
                             *annotate(p2n)])
            else:
                rows.append([pk, j + 1, dims[j], "P2", "", "", "", "", "", "",
                             "否", f"ENet 非零 {et['nz']} <3，Top-3 无定义，不补位",
                             "", "", ""])
            if pk == "227":
                rows.append([pk, j + 1, dims[j], "P3", "", "", "", "", "", "",
                             "不适用", "图仅香气池（218/217）", "", "", ""])
            else:
                pr = p3_lookup[(pk, j + 1)]
                bc = bcs[f"{pk}_q05"]
                p3n = list(pr[5:8])
                rows.append([pk, j + 1, dims[j], "P3", *p3n,
                             *[f"{bc[v]:.6g}" for v in p3n], "是",
                             f"锚点 {pr[3]}；q05/q001 重合 {pr[12]}/3；"
                             f"介数vs度数 Jaccard {pr[13]}",
                             *annotate(p3n)])
        write_csv(q2 / f"T2.2_候选表_{pk}.csv", cand_header, rows)
        print(f"      T2.2_候选表_{pk}.csv：{len(rows)} 行", flush=True)

    counts = {pk: len(read_rows(q2 / f"T2.2_候选表_{pk}.csv")) - 1 for pk in ("218", "217", "227")}
    p3_defined = {pk: sum(1 for r in read_rows(q2 / f"T2.2_候选表_{pk}.csv")[1:]
                          if r[3] == "P3" and r[10] == "是") for pk in ("218", "217", "227")}
    check("A23 候选表行数", counts == {"218": 150, "217": 150, "227": 150}
          and p3_defined == {"218": 50, "217": 50, "227": 0},
          f"行数 {counts}；P3 可定义 {p3_defined}")

    tbl = {pk: [dict(zip(cand_header, r)) for r in read_rows(q2 / f"T2.2_候选表_{pk}.csv")[1:]]
           for pk in ("218", "217", "227")}
    ann_ok = all(r["同簇重数"] in ("1", "2", "3")
                 and (r["同簇重数"] == "1" or r["同簇成员"] != "")
                 for pk in tbl for r in tbl[pk] if r["定义"] == "是")
    no_proc_218 = all(r["工艺指标成员"] == "" for r in tbl["218"] if r["定义"] == "是")
    proc_227 = sum(r["工艺指标成员"] != "" for r in tbl["227"] if r["定义"] == "是")
    check("A24 同簇与工艺指标标注", ann_ok and no_proc_218 and proc_227 > 0,
          f"同簇标注完整={ann_ok}；218 表工艺指标命中 0={no_proc_218}；"
          f"227 表含工艺指标的行 {proc_227}")

    diversity = {}
    for pk in ("218", "217", "227"):
        s1 = [tuple(m["name"] for m in p1_by_pool[pk][j]) for j in range(50)]
        s2 = [tuple(m["name"] for m in p2[pk]["ENet"][j]["top"]) for j in range(50)
              if p2[pk]["ENet"][j]["defined"]]
        s3 = ([tuple(p3_lookup[(pk, j + 1)][5:8]) for j in range(50)] if pk != "227" else [])
        diversity[pk] = {"P1_distinct_top3": len(set(s1)), "P1_defined": len(s1),
                         "P2_distinct_top3": len(set(s2)), "P2_defined": len(s2),
                         "P3_distinct_top3": len(set(s3)), "P3_defined": len(s3)}
    print(f"      跨维重复度：{diversity}", flush=True)

    write_csv(q2 / "T2.2_P3_双阈值.csv",
              ["池", "维序", "维度", "锚点P1top1", "邻居数q05",
               "q05_top1", "q05_top2", "q05_top3", "邻居数q001",
               "q001_top1", "q001_top2", "q001_top3",
               "双阈值重合数", "介数vs度数Jaccard",
               "度数_top1", "度数_top2", "度数_top3", "q001可定义"],
              p3_rows)
    write_csv(q2 / "T2.2_P3成员.csv",
              ["池", "维序", "维度", "阈值", "排名", "节点", "度数q05", "介数",
               "度数排名", "介数排名"], p3_member_rows)
    write_csv(q2 / "T2.2_P2诊断.csv",
              ["池", "维序", "维度", "选择器", "alpha", "非零个数", "可定义",
               "top1", "top2", "top3"], p2_diag_rows)

    # 227 工艺指标占位
    occ = {}
    for sel in ("P1", "Ridge", "ENet"):
        slots = []
        for j in range(50):
            if sel == "P1":
                members = [m["name"] for m in p1_by_pool["227"][j]]
            else:
                members = [m["name"] for m in p2["227"][sel][j]["top"]]
            slots.extend(members)
        occ[sel] = {"occupied": sum(m in proc_names for m in slots), "total": len(slots)}
    check("A21 227 工艺指标占位", occ["P1"]["total"] == 150 and occ["Ridge"]["total"] == 150,
          f"P1 {occ['P1']['occupied']}/150、Ridge {occ['Ridge']['occupied']}/150、"
          f"ENet {occ['ENet']['occupied']}/{occ['ENet']['total']}（含无定义维）")

    # 218 表不含工艺指标
    bad218 = []
    for r in read_rows(q2 / "T2.2_候选表_218.csv")[1:]:
        bad218 += [x for x in r[4:7] if x in proc_names]
    check("A22 218 表无工艺指标", not bad218, f"命中 {len(bad218)} 个")

    srcs = [comp / "state" / "T2.1_香气池218.csv", comp / "state" / "T2.1_工艺指标9.csv",
            comp / "data" / "processed" / "chem_log_noNAN.csv", raw / "4.csv",
            raw / "6.csv", raw / "2.csv"]
    outs = [q2 / f"T2.2_候选表_{pk}.csv" for pk in ("218", "217", "227")] + [
        q2 / "T2.2_P3_双阈值.csv", q2 / "T2.2_P3成员.csv", q2 / "T2.2_P2诊断.csv"]
    summary = {
        "schema": "mm-t22-three-paths@1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
        "method": {
            "P1": "6.csv 44x50 cross Spearman; |r| desc; tie by 6.csv row order",
            "P2": "ElasticNetCV l1_ratio=0.5, 20 alphas, 5-fold; RidgeCV control",
            "P3": "1-hop neighbors of P1 top1; betweenness desc; q=0.05 primary + q=0.001 sensitivity; degree control",
            "pools": {"218": 218, "217": 217, "227": 227},
            "thresholds": {"q05": RHO_Q05, "q001": RHO_Q001},
        },
        "counts": {"p1_candidates": {"218": 36, "217": 35, "227": 44},
                   "enet_undefined_dims": enet_undef,
                   "p3_dual_overlap_dist": {str(k): dual_overlap.count(k)
                                            for k in sorted(set(dual_overlap))},
                   "p3_deg_jaccard_median": float(np.median(deg_jacc)),
                   "process_occupancy_227": occ},
        "path_diversity": diversity,
        "ridge_vs_q2b": ridge_match,
        "assertions": assertions,
        "sources": {str(p.relative_to(comp)): sha256(p) for p in srcs},
        "outputs": {str(p.relative_to(comp)): sha256(p) for p in outs},
    }
    (q2 / "T2.2_三路径.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n断言 {sum(a['ok'] for a in assertions)}/{len(assertions)} 通过；"
          f"耗时 {time.time() - t0:.1f} s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
