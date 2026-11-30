# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""一次性：把 5.6 正文的数逐条登记进 paper/_引用对账.csv（幂等，重跑不会重复追加）"""
from __future__ import annotations

import csv
from pathlib import Path

COMP = Path(__file__).resolve().parents[2]
RECON = COMP / "paper" / "_引用对账.csv"
F = "paper/05-06-来源富集与负结果.md"

ROWS: list[tuple[str, str, str]] = [
    ("q2_fdr_q", "0.05", "BH 的 FDR 控制水平"),
    ("q2_enrich_tests", "350", "逐维超几何检验总数（50 维 × 7 类）"),
    ("q2_enr_bh_crit", "0.000143", "BH 门槛 0.05/350"),
    ("q2_enr_k_yeast", "78", "池内 Yeast 类化合物数"),
    ("q2_enr_k_hops", "76", "池内 Hops 类化合物数"),
    ("q2_enr_k_spices", "23", "池内 Spices 类化合物数"),
    ("q2_enr_k_malt", "17", "池内 Malt 类化合物数"),
    ("q2_enr_k_wild", "6", "池内 Wild flora 类化合物数"),
    ("q2_enr_k_iss", "1", "池内内标类化合物数"),
    ("q2_enr_minp_yeast", "0.044671", "Yeast 三维全中时的最小可达 p"),
    ("q2_enr_minp_hops", "0.041280", "Hops 三维全中时的最小可达 p"),
    ("q2_enr_minp_spices", "0.001040", "Spices 三维全中时的最小可达 p"),
    ("q2_enr_minp_malt", "0.000399", "K=17 两类三维全中时的最小可达 p"),
    ("q2_enr_minp_wild", "0.000012", "Wild flora 三维全中时的最小可达 p"),
    ("q2_enrich_bh_sig", "0", "BH 校正后显著的检验数"),
    ("q2_enr_minp", "0.00187902", "350 个检验里的最小 p"),
    ("q2_enr_q_minp", "0.328828", "最小 p 对应的 BH q"),
    ("q2_enr_k3_tests", "27", "三维全中（k=3）的检验数"),
    ("q2_enr_q_yeast_k3", "0.504354", "Yeast 三维全中时的 BH q"),
    ("q2_pool_aroma_218", "218", "香气池规模"),
    ("q2_dims", "50", "感官维数"),
    ("t26_slots", "150", "Top-3 槽位总数"),
    ("q2_enr_obs_yeast", "107", "槽位里 Yeast 来源的个数"),
    ("q2_enr_wild_k0", "45", "Wild flora 一个成员都没进的维数"),
    ("q2_enr_wild_k2", "2", "Wild flora 命中 2 个成员的维数"),
    ("q2_enr_sig_pool", "4", "池零模型下显著的类别数"),
    ("q2_enr_sig_cand", "2", "候选零模型下显著的类别数"),
    ("q2_p1_candidates_218", "36", "P1 候选化合物数"),
    ("q2_enr_perm", "10000", "整体置换次数"),
    ("q2_enr_perm_floor", "0.0001", "置换检验分辨率下限"),
    ("q2_enr_oe_pool_yeast", "1.994", "Yeast 在池零模型下的 O/E"),
    ("q2_enr_oe_pool_hops", "0.402", "Hops 在池零模型下的 O/E"),
    ("q2_enr_oe_pool_spices", "0.000", "Spices 在池零模型下的 O/E"),
    ("q2_enr_oe_pool_malt", "0.171", "Malt 在池零模型下的 O/E"),
    ("q2_enr_oe_pool_others", "1.111", "Others 在池零模型下的 O/E"),
    ("q2_enr_oe_pool_wild", "1.696", "Wild flora 在池零模型下的 O/E"),
    ("q2_enr_oe_pool_iss", "0.000", "内标在池零模型下的 O/E"),
    ("q2_enr_p_pool_malt", "0.0034", "Malt 在池零模型下的置换 p"),
    ("q2_enr_p_pool_others", "0.7572", "Others 在池零模型下的置换 p"),
    ("q2_enr_p_pool_wild", "0.2017", "Wild flora 在池零模型下的置换 p"),
    ("q2_enr_p_pool_iss", "0.6466", "内标在池零模型下的置换 p"),
    ("q2_enr_obs_hops", "21", "槽位里 Hops 来源的个数"),
    ("q2_enr_obs_spices", "0", "槽位里 Spices 来源的个数"),
    ("q2_enr_obs_malt", "2", "槽位里 Malt 来源的个数"),
    ("q2_enr_obs_others", "13", "槽位里 Others 来源的个数"),
    ("q2_enr_obs_wild", "7", "槽位里 Wild flora 来源的个数"),
    ("q2_enr_obs_iss", "0", "槽位里内标来源的个数"),
    ("q2_enrich_yeast_oe", "1.167", "Yeast 在候选零模型下的 O/E"),
    ("q2_enrich_yeast_p", "0.0120", "Yeast 在候选零模型下的置换 p"),
    ("q2_enr_oe_cand_hops", "0.72", "Hops 在候选零模型下的 O/E"),
    ("q2_enr_oe_cand_others", "1.04", "Others 在候选零模型下的 O/E"),
    ("q2_enr_oe_cand_wild", "0.84", "Wild flora 在候选零模型下的 O/E"),
    ("q2_enrich_malt_oe", "0.240", "Malt 在候选零模型下的 O/E"),
    ("q2_enrich_malt_p", "0.0296", "Malt 在候选零模型下的置换 p"),
    ("q2_enr_p_hops", "0.0983", "Hops 在候选零模型下的置换 p"),
    ("q2_enr_p_others", "1.0", "Others 在候选零模型下的置换 p"),
    ("q2_enr_p_wild", "0.7295", "Wild flora 在候选零模型下的置换 p"),
    ("q2_enr_bonf_cat", "0.007143", "整体检验按 7 类折一次的门槛"),
    ("q2_grade_line", "0.6", "A/B/C 分档的分级线"),
]

# ---- 5.7（复述，不引新数）
F7 = "paper/05-07-本章小结.md"
ROWS_57: list[tuple[str, str, str]] = [
    ("q2_grade_line", "0.6", "A/B/C 分档的分级线"),
    ("q2_stab_line", "0.8", "赛题给的稳定划线"),
    ("q2_p1_A_dims_218", "4", "A 档维数"),
    ("q2_p1_B_dims_218", "36", "B 档维数"),
    ("q2_p1_C_dims_218", "10", "C 档维数"),
    ("q2_oav_compounds", "39", "可算 OAV 的化合物数"),
    ("q2_oav_pool_share", "0.1789", "池内 OAV 可算率"),
    ("q2_oav_slot_share", "0.9533", "槽位 OAV 可算率"),
    ("t43_f51_density", "0.4648", "共表达图密度"),
    ("t43_f51_modularity", "0.1213", "共表达图模块度"),
    ("q2_dims", "50", "感官维数"),
    ("q2_pool_aroma_218", "218", "香气池规模"),
    ("t26_slots", "150", "Top-3 槽位总数"),
    ("q2_p1p2_zero_218", "20", "P1↔P2 零重合维数（交付版口径）"),
    ("q2_p1p2_zero_ref", "19", "P1↔P2 零重合维数（参考集口径）"),
]


def main() -> int:
    raw = RECON.read_text(encoding="utf-8-sig")
    have = {(r["文件"], r["护照id"], r["正文写法"])
            for r in csv.DictReader(raw.splitlines()) if (r.get("护照id") or "").strip()}
    add = [(F, *r) for r in ROWS if (F, r[0], r[1]) not in have]
    add += [(F7, *r) for r in ROWS_57 if (F7, r[0], r[1]) not in have]
    if not add:
        print("无需追加（全部已在表内）")
        return 0
    with RECON.open("a", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, lineterminator="\n")
        for fname, pid, disp, note in add:
            w.writerow([fname, pid, disp, note])
    print(f"已追加 {len(add)} 行（原有 {len(have)} 行）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
