# -*- coding: utf-8 -*-
"""q2p_登记论文56取数.py  —  把 5.5 / 5.6 要用的派生量登记进数字护照

设计要点同 q2n：值一律从 `证据/Q2/论文56取数.json` 的 `登记锚点` 现取；幂等 upsert；
改写前先做 dump 逐字节复现断言；写完另跑 mmops reconcile 复核。

AI 使用声明
  本脚本由 AI 辅助生成（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-25）。
"""
from __future__ import annotations

import json
from pathlib import Path

COMP = Path(__file__).resolve().parents[2]
ART = COMP / "证据" / "Q2" / "论文56取数.json"
PASS = COMP / "state" / "numbers.json"
ART_REL = "证据/Q2/论文56取数.json"
GEN = "python 证据/Q2/q2o_论文5.5-5.6取数.py"
AT = "2026-10-25T08:35:27+08:00"   # 由 `date` 现取

# (id, 锚点键, display, meaning, used_in)
SPEC: list[tuple[str, str, str, str, list[str]]] = [
    # ---- 5.5 OAV 可算率
    ("q2_oav_compounds", "oav_compounds", "39",
     "218 池内同时拿得到浓度与阈值的化合物数（能算 OAV 的全部）",
     ["论文 5.5 节", "工作报告 41"]),
    ("q2_oav_pool_share", "oav_pool_share", "0.1789",
     "218 池内可算 OAV 的比例（39/218）；不是「名单问题」，是全池性质",
     ["论文 5.5 节"]),
    ("q2_oav_median_gt1", "oav_median_gt1", "12",
     "按每款样本算 OAV 后取化合物中位，中位 >1 的化合物数",
     ["论文 5.5 节"]),
    ("q2_oav_sample_share", "oav_sample_share", "0.2759",
     "款级 OAV>1 的比例（250 款 × 39 个可算化合物的样本级占比）",
     ["论文 5.5 节"]),
    ("q2_oav_slots", "oav_slots", "143",
     "Top-3 的 150 个槽位里可算 OAV 的槽位数（交付版口径）",
     ["论文 5.5 节"]),
    ("q2_oav_slot_share", "oav_slot_share", "0.9533",
     "Top-3 槽位可算率（143/150）；P1 候选集效应所致，不代表全池",
     ["论文 5.5 节", "论文 5.7 节"]),
    ("q2_oav_slot_share_p2", "oav_slot_share_p2", "0.415",
     "P2 路径的槽位 OAV 可算率（与 P1 的 0.9533 对照 ⇒ 可算率随路径变）",
     ["论文 5.5 节"]),
    ("q2_oav_slot_share_p3", "oav_slot_share_p3", "0.0067",
     "P3 路径的槽位 OAV 可算率（150 个槽位只有 1 个可算）",
     ["论文 5.5 节"]),
    ("q2_oav_missing", "oav_missing", "179",
     "218 池内没有 OAV 的化合物数（218 − 39）；是数据可得性问题，不是「OAV 低」",
     ["论文 5.5 节"]),
    ("q2_oav_cand_with_thr", "oav_cand_with_thr", "34",
     "P1 的 36 个候选化合物中有阈值的个数",
     ["论文 5.5 节"]),
    ("q2_oav_cand", "oav_cand", "36",
     "P1 候选化合物数（218 池内被 6.csv 覆盖到的化合物）",
     ["论文 5.5 节"]),
    ("q2_oav_cand_share", "oav_cand_share", "0.9444",
     "P1 候选内的 OAV 可算率（34/36），与槽位率 0.9533 同量 ⇒ 95% 来自候选集本身",
     ["论文 5.5 节"]),
    ("q2_oav_top1_med", "oav_top1_med", "13.583",
     "OAV 中位最高的化合物（Linalool）的 OAV 中位数",
     ["论文 5.5 节"]),
    ("q2_oav_top1_p90", "oav_top1_p90", "249.323",
     "Linalool 的 OAV 90 分位（中位 13.583 与 P90 249.323 并存 ⇒ OAV 极度右偏）",
     ["论文 5.5 节"]),
    ("q2_oav_top1_gt1", "oav_top1_gt1", "0.984",
     "Linalool 的样本中 OAV>1 的比例",
     ["论文 5.5 节"]),
    ("q2_oav_top2_med", "oav_top2_med", "8.789",
     "OAV 中位第 2 的化合物（Citronellol）的 OAV 中位数",
     ["论文 5.5 节"]),
    ("q2_oav_top3_med", "oav_top3_med", "4.378",
     "OAV 中位第 3 的化合物（Geraniol）的 OAV 中位数",
     ["论文 5.5 节"]),
    # ---- 5.6 富集：检验规模与判据
    # 2026-10-25 去重：350 / 0.012 / 1.167 / 0.0296 / 0.24 五个量早已在 `q2_enrich_*` 名下
    # （json_path 直指 T2.4_汇总.json，used_in 含摘要），故本表不再重复登记；
    # 已写进护照的重复条目由 `q2r_登记论文56富集补.py` 的 DROP 段删除。一个量只留一个 id。
    ("q2_enr_minp", "enr_minp", "0.0019",
     "350 个逐维超几何检验里的最小 p；BH 校正后显著数为 0",
     ["论文 5.6 节"]),
    ("q2_enr_bh_crit", "enr_bh_crit", "0.000143",
     "BH 门槛 q/350（q=0.05）；用来判断哪些类别「结构上不可能显著」",
     ["论文 5.6 节"]),
    ("q2_enr_sig_pool", "enr_sig_pool", "4",
     "池零模型（从 218 池抽）下整体置换检验显著的类别数",
     ["论文 5.6 节"]),
    ("q2_enr_sig_cand", "enr_sig_cand", "2",
     "候选零模型（从 36 个 P1 候选抽）下显著的类别数；差额由候选集构成吸收",
     ["论文 5.6 节"]),
    # ---- 5.6 功效上限
    ("q2_enr_k_yeast", "enr_k_yeast", "78", "池内 Yeast 来源化合物数（K）", ["论文 5.6 节"]),
    ("q2_enr_k_hops", "enr_k_hops", "76", "池内 Hops 来源化合物数（K）", ["论文 5.6 节"]),
    ("q2_enr_k_spices", "enr_k_spices", "23", "池内 Spices 来源化合物数（K）", ["论文 5.6 节"]),
    ("q2_enr_k_malt", "enr_k_malt", "17", "池内 Malt 来源化合物数（K）", ["论文 5.6 节"]),
    ("q2_enr_k_wild", "enr_k_wild", "6", "池内 Wild flora 来源化合物数（K）", ["论文 5.6 节"]),
    ("q2_enr_minp_yeast", "enr_minp_yeast", "0.0447",
     "Yeast 三维全中时的最小可达 p（远大于 BH 门槛 0.000143）",
     ["论文 5.6 节"]),
    ("q2_enr_minp_hops", "enr_minp_hops", "0.0413",
     "Hops 三维全中时的最小可达 p（同样不可达）", ["论文 5.6 节"]),
    ("q2_enr_minp_spices", "enr_minp_spices", "0.00104",
     "Spices 三维全中时的最小可达 p（仍高于门槛）", ["论文 5.6 节"]),
    ("q2_enr_minp_malt", "enr_minp_malt", "0.000399",
     "K=17 两类（Malt / Others）三维全中时的最小可达 p（仍高于门槛）",
     ["论文 5.6 节"]),
    ("q2_enr_minp_wild", "enr_minp_wild", "0.000012",
     "Wild flora 三维全中时的最小可达 p（唯一低于门槛的类别，实测却未命中）",
     ["论文 5.6 节"]),
    # ---- 5.6 两套零模型
    ("q2_enr_obs_yeast", "enr_obs_yeast", "107", "150 个槽位里 Yeast 来源的个数", ["论文 5.6 节"]),
    ("q2_enr_obs_hops", "enr_obs_hops", "21", "150 个槽位里 Hops 来源的个数", ["论文 5.6 节"]),
    ("q2_enr_obs_malt", "enr_obs_malt", "2", "150 个槽位里 Malt 来源的个数", ["论文 5.6 节"]),
    ("q2_enr_obs_others", "enr_obs_others", "13", "150 个槽位里 Others 来源的个数", ["论文 5.6 节"]),
    ("q2_enr_obs_wild", "enr_obs_wild", "7", "150 个槽位里 Wild flora 来源的个数", ["论文 5.6 节"]),
    ("q2_enr_oe_pool_yeast", "enr_oe_pool_yeast", "1.994",
     "Yeast 在池零模型下的观测/期望比（虚高，因为池内只占 0.3578）",
     ["论文 5.6 节"]),
    ("q2_enr_oe_pool_hops", "enr_oe_pool_hops", "0.402",
     "Hops 在池零模型下的 O/E（看似显著缺失，换零模型后消失）",
     ["论文 5.6 节"]),
    ("q2_enr_oe_cand_yeast", "enr_oe_cand_yeast", "1.167",
     "Yeast 在候选零模型下的 O/E（1.994 → 1.167，富集大部分来自候选集构成）",
     ["论文 5.6 节"]),
    ("q2_enr_oe_cand_hops", "enr_oe_cand_hops", "0.72",
     "Hops 在候选零模型下的 O/E（0.402 → 0.72，缺失不再成立）",
     ["论文 5.6 节"]),
    ("q2_enr_oe_cand_malt", "enr_oe_cand_malt", "0.24",
     "Malt 在候选零模型下的 O/E", ["论文 5.6 节"]),
    ("q2_enr_oe_cand_others", "enr_oe_cand_others", "1.04",
     "Others 在候选零模型下的 O/E（≈1，无富集）", ["论文 5.6 节"]),
    ("q2_enr_oe_cand_wild", "enr_oe_cand_wild", "0.84",
     "Wild flora 在候选零模型下的 O/E", ["论文 5.6 节"]),
    ("q2_enr_p_yeast", "enr_p_yeast", "0.012",
     "Yeast 在候选零模型下的双侧置换 p（唯一仍显著的类别）",
     ["论文 5.6 节"]),
    ("q2_enr_p_hops", "enr_p_hops", "0.0983",
     "Hops 在候选零模型下的双侧置换 p（不再显著）",
     ["论文 5.6 节"]),
    ("q2_enr_p_malt", "enr_p_malt", "0.0296",
     "Malt 在候选零模型下的双侧置换 p（显著，方向为缺失）",
     ["论文 5.6 节"]),
    ("q2_enr_p_others", "enr_p_others", "1.0",
     "Others 在候选零模型下的双侧置换 p（完全无信号）",
     ["论文 5.6 节"]),
    ("q2_enr_p_wild", "enr_p_wild", "0.7295",
     "Wild flora 在候选零模型下的双侧置换 p",
     ["论文 5.6 节"]),
    ("q2_enr_cand_yeast", "enr_cand_yeast", "22",
     "P1 的 36 个候选里 Yeast 来源的个数（候选内占比 0.6111）",
     ["论文 5.6 节"]),
    ("q2_enr_cand_hops", "enr_cand_hops", "7",
     "P1 的 36 个候选里 Hops 来源的个数（远低于池内占比，故池零模型必然误判）",
     ["论文 5.6 节"]),
    ("q2_enr_base_pool_yeast", "enr_base_pool_yeast", "0.3578",
     "池内 Yeast 占比（218 池的基准比例）", ["论文 5.6 节"]),
    ("q2_enr_base_pool_hops", "enr_base_pool_hops", "0.3486",
     "池内 Hops 占比（76/218）；候选里只剩 7 个，故池零模型必判「缺失」",
     ["论文 5.6 节"]),
    ("q2_enr_base_cand_yeast", "enr_base_cand_yeast", "0.6111",
     "候选内 Yeast 占比（36 个候选的基准比例）", ["论文 5.6 节"]),
]


def dig(doc, path: str):
    cur = doc
    for part in path.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def main() -> int:
    raw = PASS.read_text(encoding="utf-8")
    art = json.loads(ART.read_text(encoding="utf-8"))
    pas = json.loads(raw)
    if json.dumps(pas, ensure_ascii=False, indent=2) + "\n" != raw:
        raise SystemExit("FATAL numbers.json 无法 dump 复现，拒绝改写")

    entries = pas.setdefault("entries", [])
    n0 = len(entries)
    by_id = {str(e.get("id")): e for e in entries}
    added = updated = 0
    for eid, jp, disp, meaning, used in SPEC:
        val = dig(art, "登记锚点." + jp)
        if val is None:
            raise SystemExit(f"{eid}: 锚点 {jp} 为 null，不可登记")
        rec = {
            "id": eid, "value": val, "display": disp, "meaning": meaning,
            "source_artifact": ART_REL, "json_path": "登记锚点." + jp,
            "generated_by": GEN, "at": AT, "used_in": used,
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
        print(f"{tag} {eid:26s} 锚点.{jp:22s} = {val!r}")

    with PASS.open("w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(pas, ensure_ascii=False, indent=2) + "\n")

    chk = json.loads(PASS.read_text(encoding="utf-8"))
    ids = [e["id"] for e in chk["entries"]]
    assert len(ids) == len(set(ids)), "写入后出现重复 id"
    print(f"\n条目 {n0} → {len(chk['entries'])}（新增 {added}、更新 {updated}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
