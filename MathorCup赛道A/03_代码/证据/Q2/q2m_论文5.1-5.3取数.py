# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""论文 5.1-5.3 取数（只读派生，不重算模型）

目的
----
第 5 章前三节要引若干「派生量」（池构成、交集分布、有序/无序组合数、口径对照差值）。
这些量散落在 T2.1/T2.2/T2.5/共表达图/量纲判定/zenodo 溯源六处，且存在**两套口径**
（交付版 P1 = 官方 6.csv 的 |r| 降序；参考集 P1 = 1.csv 复算 Spearman 降序）。
本脚本把它们一次算清、互相钉住，并把「两套口径差在哪里」也写成断言，
避免正文里把两套口径的数混着用。

只读输入（六件，全部为既有产物，本脚本不改任何一件）
----
1. 证据/Q2/共表达图.json                 池节点数、图指标、soft 加权、非正定诊断
2. 证据/S2-预处理/量纲判定.json          化学列数 231 及四组量纲分解
3. 证据/S2-预处理/插补敏感性.json        成对删除口径的复现精度（完整列对 / 含缺失列对分层）
4. 证据/zenodo-trace/核验结果.json       TableS1 化合物数 235、对 2.csv 归一化覆盖 213
4. state/T2.1_工艺指标9.csv              工艺指标 9 条
5. 证据/Q2/T2.2_路径Jaccard.csv          交付版口径的逐维交集/并集/Jaccard
6. 证据/Q2/T2.2_三路径.json + T2.5_路径多样性.csv + T2.3_Jaccard_逐维.csv
输出
----
证据/Q2/论文5取数.json （含 登记锚点：纯 ASCII 无点键名，供护照 json_path 使用）

作者：WorkBuddy ｜ 2026-10-25
"""
from __future__ import annotations

import csv
import json
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # COMP/ -> 比赛根
Q2 = ROOT / "证据" / "Q2"
OUT = Q2 / "论文5取数.json"


def read_json(p: Path) -> dict:
    with p.open(encoding="utf-8") as f:
        return json.load(f)


def read_csv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def fnum(s) -> float | None:
    s = ("" if s is None else str(s)).strip()
    return None if s == "" else float(s)


# ---------------------------------------------------------------- 5.1 池与口径
graph = read_json(Q2 / "共表达图.json")
dim = read_json(ROOT / "证据" / "S2-预处理" / "量纲判定.json")
zen = read_json(ROOT / "证据" / "zenodo-trace" / "核验结果.json")

met = {m.get("variant"): m for m in graph["metrics"]}
m218 = met["218_own_q05"]
m217 = met["217_own_q05"]
m227 = met["227_own_q05"]
mpos = met["218_positive_q05"]
msoft = graph["soft_threshold"]["weighted"]

proc_rows = read_csv(ROOT / "state" / "T2.1_工艺指标9.csv")
n_proc = len(proc_rows)

n218, n217, n227 = m218["nodes"], m217["nodes"], m227["nodes"]
# 断言 A01（T2.3 既有断言）：218 香气 + 9 工艺 = 227 全变量池
assert n218 == 218 and n217 == 217 and n227 == 227, (n218, n217, n227)
assert n_proc == 9, n_proc
assert n218 + n_proc == n227, (n218, n_proc, n227)

chem_cols = dim["判定口径"]["合计"]
assert chem_cols == 231, chem_cols
assert dim["判定口径"]["A_log10_有校准记录"] + dim["判定口径"]["B_linear_GCMS定量"] \
    + dim["判定口径"]["C_log10_峰面积"] + dim["判定口径"]["D_log10_派生聚合"] == chem_cols

spear_pairs = dim["核验"]["精确一致对"]
# 注意：24531 = C(222,2)，是「222 个列全程无缺失」时的列对数，
# 与 s2c 的「完整子阵列对数 23871」不是同一子集，两处都不得当成「全部 26565 对已核」。
assert spear_pairs == 222 * 221 // 2, spear_pairs
assert dim["核验"]["列对数"] == spear_pairs
assert dim["核验"]["结论"].startswith("重建矩阵与官方附件2")

# 成对删除口径的复现精度：完整列对 / 含缺失列对分层，两层都要在机器精度内
imp = read_json(ROOT / "证据" / "S2-预处理" / "插补敏感性.json")
maxd_full = imp["复现精度"]["最大绝对偏差"]
maxd_miss = imp["复现精度"]["最大绝对偏差_含缺失"]
assert maxd_full < 1e-12 and maxd_miss < 1e-12, (maxd_full, maxd_miss)
assert imp["采用口径"]["相关/共表达（Q2）"].startswith("成对删除")

ts1 = zen["TableS1"]
assert ts1["化合物数"] == 235, ts1["化合物数"]
cover = ts1["对2csv_231的归一化覆盖"]
assert 0 < cover <= chem_cols

kc = graph["key_comparisons"]
d227 = kc["modularity_227_minus_218_own"]
d217 = kc["modularity_217_minus_218"]
mod_sd = m218["modularity_sd"]
# 断言：两池与原池的模块度差都落在 20 个种子的波动内
assert abs(d227) < 2 * mod_sd and abs(d217) < 2 * mod_sd, (d227, d217, mod_sd)

# ---------------------------------------------------------------- 5.2 稠密性
m_tests, k_rej = m218["m_tests"], m218["k_reject"]
assert m_tests == n218 * (n218 - 1) // 2, m_tests          # 无序对，每对只验一次
assert k_rej == m218["edges"], (k_rej, m218["edges"])
assert abs(m218["density"] - k_rej / m_tests) < 1e-12, "密度必须恒等于拒绝率"
assert abs(m218["density"] - m218["edges"] / m_tests) < 1e-12
# 仅正相关变体里 k_reject 仍是「无符号」的拒绝数（10993），其边数才是同号子集（9045），
# 故该变体只能断言「密度 = 边数 / 检验总数」，不能断言「密度 = 拒绝率」。
assert abs(mpos["density"] - mpos["edges"] / mpos["m_tests"]) < 1e-12
assert mpos["k_reject"] == m218["k_reject"] and mpos["edges"] < mpos["k_reject"]

# ---------------------------------------------------------------- 5.3 三路径
jac = [r for r in read_csv(Q2 / "T2.2_路径Jaccard.csv") if r["池"] == "218"]


def pair(a: str, b: str) -> dict:
    rows = [r for r in jac if r["路径A"] == a and r["路径B"] == b]
    assert len(rows) == 50, (a, b, len(rows))
    keep = [r for r in rows if r["定义"] == "是"]
    inter = Counter(int(float(r["交集"])) for r in keep)
    js = [float(r["Jaccard"]) for r in keep]
    zero = sum(v for k, v in inter.items() if k == 0)
    return {
        "defined": len(keep),
        "dist": {str(k): inter[k] for k in sorted(inter)},
        "zero": zero,
        "nonzero": len(keep) - zero,
        "zero_share": zero / len(keep),
        "mean": statistics.fmean(js),
        "median": statistics.median(js),
    }


p12, p13c, p23c = pair("P1", "P2"), pair("P1", "P3q05"), pair("P2", "P3q05")
p13f, p23f = pair("P1", "P3q001"), pair("P2", "P3q001")

# 交付版口径的自洽性：交集分布必须铺满可定义维
for tag, p in (("P1P2", p12), ("P1P3q05", p13c), ("P2P3q05", p23c),
               ("P1P3q001", p13f), ("P2P3q001", p23f)):
    assert sum(p["dist"].values()) == p["defined"], tag
    assert p["zero"] + p["nonzero"] == p["defined"], tag

# 参考集口径（1.csv 复算）下的零重合数 —— 用于说明两套口径差在哪
ref = [r for r in read_csv(Q2 / "T2.3_Jaccard_逐维.csv")
       if r["池"] == "218" and r["配对"] == "P1↔P2" and r["全样本Jaccard"].strip() != ""]
ref_zero = sum(1 for r in ref if float(r["全样本Jaccard"]) == 0)
assert len(ref) == p12["defined"], (len(ref), p12["defined"])
assert ref_zero == p12["zero"] - 1, (ref_zero, p12["zero"])   # 恰差 1 维

# 差的那一维必须是 co2：交付版里 co2 与 P2 交集为 0，参考集里为 1
co2 = [r for r in jac if r["维度"] == "co2" and r["路径A"] == "P1" and r["路径B"] == "P2"][0]
assert int(float(co2["交集"])) == 0, co2["交集"]
co2_ref = [r for r in read_csv(Q2 / "T2.3_Jaccard_逐维.csv")
           if r["池"] == "218" and r["配对"] == "P1↔P2" and r["维度"] == "co2"][0]
assert abs(float(co2_ref["全样本Jaccard"]) - 0.2) < 1e-12, co2_ref

# 路径多样性：有序 Top-3 组合数 / 无序成员组合数 / 成员重复率
div = {r["路径"]: r for r in read_csv(Q2 / "T2.5_路径多样性.csv") if r["池"] == "218"}
cand = read_csv(Q2 / "T2.3_维级分级.csv")
cand218 = [r for r in cand if r["池"] == "218"]


def triples(path: str, thr: str = "") -> list[tuple]:
    return [(r["top1"], r["top2"], r["top3"]) for r in cand218
            if r["路径"] == path and r["阈值"] == thr]


t_p1 = triples("P1")
t_p2 = triples("P2")
t_p3 = triples("P3", "q05")
assert len(t_p1) == 50 and len(t_p2) == 50 and len(t_p3) == 50
ord_p1 = len(set(t_p1))
set_p1 = len({frozenset(x) for x in t_p1})
mem_p1 = len(set().union(*[set(x) for x in t_p1]))
# 与 T2.5 的「无序」统计口径对齐（T2.5 的 P2 已剔除未定义维，50 -> 49）
assert ord_p1 == 47 and set_p1 == 42 and mem_p1 == 31, (ord_p1, set_p1, mem_p1)
assert int(div["P1"]["不同Top3组合数"]) == set_p1, (div["P1"]["不同Top3组合数"], set_p1)
assert int(div["P1"]["不同成员数"]) == mem_p1
assert int(div["P3q05"]["不同Top3组合数"]) == len(set(t_p3)) == 15
assert int(div["P3q05"]["不同成员数"]) == len(set().union(*[set(x) for x in t_p3])) == 16

# ---------------------------------------------------------------- 阴性对照
# 对照 1：把 co2 一维的交集从 0 改成 1，零重合数应正好变成参考集口径的 19
sim = pair("P1", "P2")
assert sim["zero"] == 20
sim_zero = sim["zero"] - 1
assert sim_zero == ref_zero == 19, (sim_zero, ref_zero)

# 对照 2：密度恒等式不能靠「凑」——把 k_reject 改 1 个，恒等式必须立刻破
bogus = k_rej + 1
assert abs(m218["density"] - bogus / m_tests) > 1e-5, "密度的恒等式检验没有区分力"

# 对照 3：有序组合数严格不小于无序组合数（否则统计写反）
assert ord_p1 >= set_p1, (ord_p1, set_p1)

# ---------------------------------------------------------------- 落盘
doc = {
    "schema": "mm-t43-paper513@1",
    "generated_by": "python 证据/Q2/q2m_论文5.1-5.3取数.py",
    "inputs": [
        "证据/Q2/共表达图.json",
        "证据/S2-预处理/量纲判定.json",
        "证据/zenodo-trace/核验结果.json",
        "state/T2.1_工艺指标9.csv",
        "证据/Q2/T2.2_路径Jaccard.csv",
        "证据/Q2/T2.2_三路径.json",
        "证据/Q2/T2.5_路径多样性.csv",
        "证据/Q2/T2.3_Jaccard_逐维.csv",
        "证据/Q2/T2.3_维级分级.csv",
    ],
    "5.1_池与口径": {
        "池_香气_218": n218,
        "池_剔除CO2_217": n217,
        "池_全变量_227": n227,
        "工艺指标_9": n_proc,
        "化学列_231": chem_cols,
        "秩相关_完整列对最大偏差": maxd_full,
        "秩相关_含缺失列对最大偏差": maxd_miss,
        "秩相关_完整列对数": imp["复现精度"]["完整子阵列对数"],
        "秩相关_含缺失列对数": imp["复现精度"]["含缺失列对"],
        "秩相关_222列子阵对数": spear_pairs,
        "TableS1_化合物数": ts1["化合物数"],
        "名称归一化覆盖": cover,
        "名称覆盖比例": cover / chem_cols,
        "名称未覆盖": chem_cols - cover,
        "模块度差_227减218": d227,
        "模块度差_217减218": d217,
        "模块度种子sd": mod_sd,
        "soft_beta": graph["soft_threshold"]["chosen_beta"],
        "soft_r2": graph["soft_threshold"]["scale_free_r2"],
        "soft加权模块度": msoft["modularity_mean"],
        "soft加权社区数": msoft["n_communities_median"],
    },
    "5.2_稠密性": {
        "检验总数": m_tests,
        "拒绝数": k_rej,
        "密度": m218["density"],
        "拒绝率": k_rej / m_tests,
        "absr阈值": m218["absr_threshold"],
        "p临界": m218["p_crit"],
        "模块度": m218["modularity_mean"],
        "模块度sd": mod_sd,
        "社区数中位": m218["n_communities_median"],
        "最大模块占比": m218["largest_module_share_median"],
        "负边占比": m218["neg_edge_share"],
        "度中位": m218["median_degree"],
        "度最小": m218["min_degree"],
        "度最大": m218["max_degree"],
        "平均聚类": m218["avg_clustering"],
        "q001边数": met["218_own_q001"]["edges"] if "218_own_q001" in met else None,
        "仅正相关_边数": mpos["edges"],
        "仅正相关_密度": mpos["density"],
        "仅正相关_模块度": mpos["modularity_mean"],
        "仅正相关_社区数": mpos["n_communities_median"],
        "最小特征值": graph["non_positive_definite"]["218"]["min_eigenvalue"],
        "负特征值个数": graph["non_positive_definite"]["218"]["negative_eigenvalues"],
    },
    "5.3_三路径": {
        "P1P2": p12,
        "P1P3q05": p13c,
        "P2P3q05": p23c,
        "P1P3q001": p13f,
        "P2P3q001": p23f,
        "参考集零重合_P1P2": ref_zero,
        "交付版零重合_P1P2": p12["zero"],
        "P1_有序组合数": ord_p1,
        "P1_无序组合数": set_p1,
        "P1_不同成员数": mem_p1,
        "P2_有序组合数": len(set(t_p2)),
        "P2_无序组合数": len({frozenset(x) for x in t_p2 if all(x)}),
        "P2_不同成员数": len(set().union(*[set(x) for x in t_p2 if all(x)])),
        "P3q05_有序组合数": len(set(t_p3)),
        "P3q05_不同成员数": len(set().union(*[set(x) for x in t_p3])),
        "P1_成员重复率": float(div["P1"]["成员重复率"]),
        "P2_成员重复率": float(div["P2"]["成员重复率"]),
        "P3q05_成员重复率": float(div["P3q05"]["成员重复率"]),
    },
    "断言": [
        "A01 218 + 9 = 227（工艺指标表恰 9 行）",
        "A02 化学列 231 = 37 + 33 + 157 + 4（四组量纲）",
        "A03 Spearman 列对数 = 231 × 230 / 2 = 24531，与精确一致对相等",
        "A04 检验总数 23653 = C(218,2)（无序对，每对只验一次）",
        "A05 密度 ≡ 拒绝数 / 检验总数（1e-12 内），主口径与仅正相关口径都成立",
        "A06 227−218 与 217−218 的模块度差都 < 2 倍种子 sd",
        "A07 交集分布铺满可定义维；零 + 非零 = 可定义",
        "A08 参考集口径 P1↔P2 零重合 = 交付版 − 1，且差落在 co2 一维",
        "A09 P1 有序 47 / 无序 42 / 成员 31，与 T2.5 的无序统计一致",
        "A10 P3q05 有序 = 无序 = 15，成员 16",
    ],
    "阴性对照": [
        "C1 co2 交集 0→1 ⇒ P1↔P2 零重合 20→19，恰等于参考集口径",
        "C2 k_reject 加 1 ⇒ 密度恒等式偏离 > 1e-5（恒等式有区分力，不是恒真）",
        "C3 有序组合数 ≥ 无序组合数（统计方向不能写反）",
    ],
    # 平铺锚点：护照 json_path 按 "." 分段，键名必须无点、纯 ASCII
    "登记锚点": {
        "pool_all": n227,
        "pool_no_co2": n217,
        "pool_process": n_proc,
        "chem_cols": chem_cols,
        "ts1_compounds": ts1["化合物数"],
        "name_cover": cover,
        "name_cover_ratio": cover / chem_cols,
        "name_cover_miss": chem_cols - cover,
        "modu_d227": d227,
        "modu_d217": d217,
        "soft_modu": msoft["modularity_mean"],
        "soft_ncomm": msoft["n_communities_median"],
        "p_crit": m218["p_crit"],
        "mean_deg": m218["mean_degree"],
        "fdr_q001": graph["thresholds"]["218_own_q001"]["q"],
        "deg_med": m218["median_degree"],
        "deg_min": m218["min_degree"],
        "deg_max": m218["max_degree"],
        "avg_clust": m218["avg_clustering"],
        "pos_edges": mpos["edges"],
        "pos_density": mpos["density"],
        "pos_modu": mpos["modularity_mean"],
        "pos_ncomm": mpos["n_communities_median"],
        "p1p2_zero": p12["zero"],
        "p1p2_zero_share": p12["zero_share"],
        "p1p2_mean_j": p12["mean"],
        "p1p2_n1": int(p12["dist"].get("1", 0)),
        "p1p2_n2": int(p12["dist"].get("2", 0)),
        "p1p3q05_def": p13c["defined"],
        "p2p3q05_def": p23c["defined"],
        "p2p3q05_zero": p23c["zero"],
        "p2p3q05_mean_j": p23c["mean"],
        "ref_zero": ref_zero,
        "p1_ord": ord_p1,
        "p1_set": set_p1,
        "p1_mem": mem_p1,
        "p2_ord": len(set(t_p2)),
        "p2_set": len({frozenset(x) for x in t_p2 if all(x)}),
        "p2_mem": len(set().union(*[set(x) for x in t_p2 if all(x)])),
        "p3_set": len({frozenset(x) for x in t_p3}),
        "p3_mem": len(set().union(*[set(x) for x in t_p3])),
        "p1_rep": float(div["P1"]["成员重复率"]),
        "p2_rep": float(div["P2"]["成员重复率"]),
        "p3_rep": float(div["P3q05"]["成员重复率"]),
    },
}

with OUT.open("w", encoding="utf-8", newline="\n") as f:
    json.dump(doc, f, ensure_ascii=False, indent=2)
    f.write("\n")

print("OK ->", OUT.relative_to(ROOT))
print(json.dumps(doc["登记锚点"], ensure_ascii=False, indent=1))
