# -*- coding: utf-8 -*-
"""q2n_登记论文5取数.py  —  把论文 5.1-5.3 要用的派生量登记进数字护照

设计要点
  1. **值一律从 `证据/Q2/论文5取数.json` 按 json_path 现取**，SPEC 里不写常量。
     上一轮踩过「登记 0.030412 / 产物 0.03041187」的 VALUE_MISMATCH，此处从根上避免。
  2. **幂等 upsert**：同 id 已存在则就地更新，不追加重复条目
     （`mmops set number` 是无条件 append，重复调用会造 DUP_ID）。
  3. **改写前先做 dump 逐字节复现断言**：`numbers.json` 只能整体重写，
     行拼接会把文件写坏（2026-10-24 已发生一次，靠 .bak 救回）。
  4. 写完另跑 `mmops reconcile` 复核 —— 本脚本不自我认证。

AI 使用声明
  本脚本由 AI 辅助生成（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-25）。
"""
from __future__ import annotations

import json
from pathlib import Path

COMP = Path(__file__).resolve().parents[2]
ART = COMP / "证据" / "Q2" / "论文5取数.json"
PASS = COMP / "state" / "numbers.json"
ART_REL = "证据/Q2/论文5取数.json"
GEN = "python 证据/Q2/q2m_论文5.1-5.3取数.py"

# (id, 锚点键, display, meaning, used_in)
SPEC: list[tuple[str, str, str, str, list[str]]] = [
    # ---- 5.1 池与口径
    ("q2_pool_all_227", "pool_all", "227",
     "Q2 全变量池节点数（218 香气 + 9 工艺指标）；只用于池敏感性，不作主口径",
     ["论文 5.1 节"]),
    ("q2_pool_no_co2_217", "pool_no_co2", "217",
     "Q2 剔除 CO2 的敏感性池节点数（218 − 1）；用于检验池选择是否改变模块结构",
     ["论文 5.1 节", "论文 5.4 节"]),
    ("q2_pool_process_9", "pool_process", "9",
     "Q2 工艺指标（Color/pH/Iso-alpha acids/Sugars/Protein/Betaglucan/Unfermentables/Caloric value/Iron）条数",
     ["论文 5.1 节"]),
    ("q2_chem_cols_231", "chem_cols", "231",
     "附件 1 的化学列数（37 log10 浓度 + 33 mg/L 原值 + 157 log10 峰面积 + 4 派生）",
     ["论文 5.1 节", "论文 3 章"]),
    ("q2_ts1_compounds", "ts1_compounds", "235",
     "同源补充材料 Supplementary Table S1 的化合物条数（用作类别字典，不入模）",
     ["论文 5.1 节"]),
    ("q2_name_cover_213", "name_cover", "213",
     "Table S1 按名称归一化后对附件 2 的 231 个化学列的覆盖数（213/231 = 92.2%）",
     ["论文 5.1 节"]),
    ("q2_name_cover_miss", "name_cover_miss", "18",
     "Table S1 归一化后仍未覆盖的化学列数（231 − 213），全部是命名变体",
     ["论文 5.1 节"]),
    ("q2_modu_diff_227", "modu_d227", "0.003046",
     "全变量池 227 与香气池 218 的模块度差（落在 20 个种子的波动内 ⇒ 池选择不改变模块结构结论）",
     ["论文 5.1 节"]),
    ("q2_modu_diff_217", "modu_d217", "-0.001044",
     "剔除 CO2 的 217 池与 218 池的模块度差（同样落在种子波动内）",
     ["论文 5.1 节"]),
    ("q2_soft_modu", "soft_modu", "0.5928",
     "软阈值（β=6 加权完全图）下的模块度；与无权的 0.1213 不同口径，不可直接比较",
     ["论文 5.1 节", "论文 5.2 节"]),
    ("q2_soft_ncomm", "soft_ncomm", "9",
     "软阈值加权图 Louvain 的社区数中位（9 个；无权图为 4 个）",
     ["论文 5.1 节"]),
    # ---- 5.2 稠密性
    ("q2_graph_p_crit", "p_crit", "0.0232",
     "BH-FDR q=0.05 在 23653 个检验上折算出的单检验 p 临界值（≠0.05）",
     ["论文 5.2 节"]),
    ("q2_graph_mean_deg_218", "mean_deg", "100.85",
     "218 池共表达图的平均度（= 2 × 10993 / 218），图 5-1 的红色虚线位置",
     ["论文 5.2 节", "图 5-1"]),
    ("q2_fdr_q001", "fdr_q001", "0.001",
     "共表达图的 FDR 收紧口径（阈值敏感性用），对应门槛 |ρ| 0.228085、边 6233",
     ["论文 5.2 节"]),
    ("q2_graph_deg_med_218", "deg_med", "105.5",
     "218 池共表达图的度中位数（节点 218、边 10993）",
     ["论文 5.2 节", "图 5-1"]),
    ("q2_graph_deg_min_218", "deg_min", "12",
     "218 池共表达图的最小度（无孤立点 ⇒ 最小度不为 0）",
     ["论文 5.2 节", "图 5-1"]),
    ("q2_graph_deg_max_218", "deg_max", "150",
     "218 池共表达图的最大度（217 个可能邻居中最高 150）",
     ["论文 5.2 节", "图 5-1"]),
    ("q2_graph_avg_clust_218", "avg_clust", "0.5777",
     "218 池共表达图的平均聚类系数（稠密图的直接后果）",
     ["论文 5.2 节"]),
    ("q2_graph_pos_edges", "pos_edges", "9045",
     "仅保留正相关时的边数（无符号主口径为 10993）",
     ["论文 5.2 节"]),
    ("q2_graph_pos_density", "pos_density", "0.3824",
     "仅保留正相关时的密度（无符号主口径为 0.4648）",
     ["论文 5.2 节"]),
    ("q2_graph_pos_modularity", "pos_modu", "0.192109",
     "仅保留正相关时的模块度（无符号主口径为 0.1213）⇒ 符号处理会改变模块度读数",
     ["论文 5.2 节"]),
    ("q2_graph_pos_ncomm", "pos_ncomm", "3.5",
     "仅保留正相关时的社区数中位（无符号主口径为 4）",
     ["论文 5.2 节"]),
    # ---- 5.3 三路径
    ("q2_p1p2_zero_218", "p1p2_zero", "20",
     "交付版口径（P1 = 官方 6.csv |r| 降序）下 P1↔P2 逐维 Top-3 零重合的维数（49 个可定义维中）",
     ["论文 5.3 节"]),
    ("q2_p1p2_zero_share_dlv", "p1p2_zero_share", "0.4082",
     "交付版口径下 P1↔P2 的零重合占比（20/49）",
     ["论文 5.3 节"]),
    ("q2_p1p2_mean_dlv", "p1p2_mean_j", "0.1490",
     "交付版口径下 P1↔P2 逐维 Jaccard 的均值（中位 0.2）",
     ["论文 5.3 节"]),
    ("q2_p1p2_n1", "p1p2_n1", "24",
     "交付版口径下 P1↔P2 交集恰 1 个成员的维数（交集分布 0:20 / 1:24 / 2:5）",
     ["论文 5.3 节"]),
    ("q2_p1p2_n2", "p1p2_n2", "5",
     "交付版口径下 P1↔P2 交集恰 2 个成员的维数（无一维交集达 3）",
     ["论文 5.3 节"]),
    ("q2_p1p3q05_defined", "p1p3q05_def", "50",
     "P1↔P3(q=0.05) 的逐维可定义维数（P3 在 50 维上全部可定义）",
     ["论文 5.3 节"]),
    ("q2_p2p3q05_defined", "p2p3q05_def", "49",
     "P2↔P3(q=0.05) 的逐维可定义维数（P2 在 A_malt_grain 一维不可定义）",
     ["论文 5.3 节"]),
    ("q2_p2p3q05_zero", "p2p3q05_zero", "48",
     "P2↔P3(q=0.05) 的零重合维数（49 个可定义维中 48 维完全无交集）",
     ["论文 5.3 节"]),
    ("q2_p2p3q05_mean_j", "p2p3q05_mean_j", "0.0041",
     "P2↔P3(q=0.05) 逐维 Jaccard 的均值（仅 1 维非零）",
     ["论文 5.3 节"]),
    ("q2_p1p2_zero_ref", "ref_zero", "19",
     "参考集口径（P1 = 1.csv 复算 Spearman 降序）下 P1↔P2 的零重合维数；与交付版差 1 维，差在 co2",
     ["论文 5.3 节", "论文 5.4 节"]),
    ("q2_p1_distinct_sets", "p1_set", "42",
     "P1 在 50 维上产生的不同成员组合数（无序；有序为 47）",
     ["论文 5.3 节"]),
    ("q2_p2_distinct_sets", "p2_set", "47",
     "P2 在 49 个可定义维上产生的不同成员组合数（无序）",
     ["论文 5.3 节"]),
    ("q2_p1_members", "p1_mem", "31",
     "P1 的 150 个槽位用到的不同化合物数（成员重复率 0.7933）",
     ["论文 5.3 节"]),
    ("q2_p2_members", "p2_mem", "68",
     "P2 的 147 个槽位用到的不同化合物数（成员重复率 0.5374）",
     ["论文 5.3 节"]),
    ("q2_p3_members", "p3_mem", "16",
     "P3(q=0.05) 的 150 个槽位只用到 16 个不同化合物（成员重复率 0.8933，结构性退化）",
     ["论文 5.3 节"]),
    ("q2_p1_rep_rate", "p1_rep", "0.7933",
     "P1 的成员重复率（1 − 不同成员数/槽位数）",
     ["论文 5.3 节"]),
    ("q2_p2_rep_rate", "p2_rep", "0.5374",
     "P2 的成员重复率（三条路径里最低，说明 P2 名单最分散）",
     ["论文 5.3 节"]),
    ("q2_p3_rep_rate", "p3_rep", "0.8933",
     "P3(q=0.05) 的成员重复率（三条路径里最高）",
     ["论文 5.3 节"]),
]


def dig(doc, path: str):
    """点号路径取值；list 用 int 索引，与 mmops 的 dig 同语义。"""
    cur = doc
    for part in path.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def main() -> int:
    raw = PASS.read_text(encoding="utf-8")
    art = json.loads(ART.read_text(encoding="utf-8"))
    pas = json.loads(raw)

    # 改写保险：当前文件必须能被 dump 逐字节复现，否则说明格式已被别的工具改过，
    # 此时整体重写会连带改动他人写入的格式，必须停下来人工确认。
    if json.dumps(pas, ensure_ascii=False, indent=2) + "\n" != raw:
        raise SystemExit("FATAL numbers.json 无法 dump 复现，拒绝改写")

    entries = pas.setdefault("entries", [])
    n0 = len(entries)
    by_id = {str(e.get("id")): e for e in entries}
    added = updated = 0
    for eid, jp, disp, meaning, used in SPEC:
        val = dig(art, "登记锚点." + jp)
        rec = {
            "id": eid,
            "value": val,
            "display": disp,
            "meaning": meaning,
            "source_artifact": ART_REL,
            "json_path": "登记锚点." + jp,
            "generated_by": GEN,
            "at": AT,
            "used_in": used,
        }
        if eid in by_id:
            tgt = by_id[eid]
            if tgt.get("value") != val:
                updated += 1
            tgt.clear()
            tgt.update(rec)
            tag = "UPD"
        else:
            entries.append(rec)
            by_id[eid] = rec
            added += 1
            tag = "ADD"
        print(f"{tag} {eid:26s} 锚点.{jp:18s} = {val!r}")

    with PASS.open("w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(pas, ensure_ascii=False, indent=2) + "\n")

    chk = json.loads(PASS.read_text(encoding="utf-8"))
    ids = [e["id"] for e in chk["entries"]]
    assert len(ids) == len(set(ids)), "写入后出现重复 id"
    print(f"\n条目 {n0} → {len(chk['entries'])}（新增 {added}、更新 {updated}）")
    return 0


AT = "2026-10-25T08:23:47+08:00"   # 由 `date` 现取，勿手写

if __name__ == "__main__":
    raise SystemExit(main())
