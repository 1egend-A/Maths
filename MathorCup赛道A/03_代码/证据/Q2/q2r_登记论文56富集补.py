# -*- coding: utf-8 -*-
"""q2r_登记论文56富集补.py  —  把 5.6 表格与论证还缺的 19 个量登记进数字护照

值一律从 `证据/Q2/论文56富集补.json` 的 `登记锚点` 现取（不手抄）；幂等 upsert；
改写前先做 dump 逐字节复现断言；写完另跑 mmops reconcile 复核。

AI 使用声明
  本脚本由 AI 辅助生成（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-25）。
"""
from __future__ import annotations

import json
from pathlib import Path

COMP = Path(__file__).resolve().parents[2]
ART = COMP / "证据" / "Q2" / "论文56富集补.json"
PASS = COMP / "state" / "numbers.json"
ART_REL = "证据/Q2/论文56富集补.json"
GEN = "python 证据/Q2/q2q_论文56富集补取数.py"
AT = "2026-10-25T08:41:10+08:00"   # 由 `date` 现取

# (id, 锚点键, display, meaning, used_in)
SPEC: list[tuple[str, str, str, str, list[str]]] = [
    ("q2_enr_k_iss", "enr_k_iss", "1",
     "池内 Internal standard solution 来源的化合物数（K<3 ⇒ 三维全中在结构上不可能）",
     ["论文 5.6 节"]),
    ("q2_enr_obs_spices", "enr_obs_spices", "0",
     "150 个槽位里 Spices 来源的个数（候选内 Spices 为 0，故必然为 0）",
     ["论文 5.6 节"]),
    ("q2_enr_obs_iss", "enr_obs_iss", "0",
     "150 个槽位里内标来源的个数", ["论文 5.6 节"]),
    ("q2_enr_oe_pool_spices", "enr_oe_pool_spices", "0.000",
     "Spices 在池零模型下的 O/E（观测 0 / 期望 15.83；是候选集构成所致，不是化学缺失）",
     ["论文 5.6 节"]),
    ("q2_enr_oe_pool_malt", "enr_oe_pool_malt", "0.171",
     "Malt 在池零模型下的 O/E", ["论文 5.6 节"]),
    ("q2_enr_oe_pool_others", "enr_oe_pool_others", "1.111",
     "Others 在池零模型下的 O/E（≈1，无富集也无缺失）", ["论文 5.6 节"]),
    ("q2_enr_oe_pool_wild", "enr_oe_pool_wild", "1.696",
     "Wild flora 在池零模型下的 O/E（观测仅 7 个槽位，p 不显著）", ["论文 5.6 节"]),
    ("q2_enr_oe_pool_iss", "enr_oe_pool_iss", "0.000",
     "内标在池零模型下的 O/E（期望 0.69，观测 0）", ["论文 5.6 节"]),
    ("q2_enr_perm", "enr_perm", "10000",
     "整体置换检验的置换次数（两套零模型各 10000 次，双侧经验 p）", ["论文 5.6 节"]),
    ("q2_enr_perm_floor", "enr_perm_floor", "0.0001",
     "10000 次置换的分辨率下限 1/10000；池零模型下 Yeast/Hops/Spices 的 p 打到该下限（记 0 次达到）",
     ["论文 5.6 节"]),
    ("q2_enr_p_pool_malt", "enr_p_pool_malt", "0.0034",
     "Malt 在池零模型下的双侧置换 p", ["论文 5.6 节"]),
    ("q2_enr_p_pool_others", "enr_p_pool_others", "0.7572",
     "Others 在池零模型下的双侧置换 p（完全无信号）", ["论文 5.6 节"]),
    ("q2_enr_p_pool_wild", "enr_p_pool_wild", "0.2017",
     "Wild flora 在池零模型下的双侧置换 p", ["论文 5.6 节"]),
    ("q2_enr_p_pool_iss", "enr_p_pool_iss", "0.6466",
     "内标在池零模型下的双侧置换 p", ["论文 5.6 节"]),
    ("q2_enr_q_minp", "enr_q_minp", "0.328828",
     "350 个逐维检验里最小的 BH q（对应最小 p 的两个检验；远大于 0.05）",
     ["论文 5.6 节"]),
    ("q2_enr_k3_tests", "enr_k3_tests", "27",
     "三维全中（k=3）的检验个数，全部落在 Yeast 一类",
     ["论文 5.6 节"]),
    ("q2_enr_q_yeast_k3", "enr_q_yeast_k3", "0.504354",
     "Yeast 三维全中时的 BH q（未校正 p=0.0447 看似显著，校正后消失）",
     ["论文 5.6 节"]),
    ("q2_enr_wild_k0", "enr_wild_k0", "45",
     "Wild flora 的 50 个维里一个成员都没进 Top-3 的维数（可达显著却从未命中）",
     ["论文 5.6 节"]),
    ("q2_enr_wild_k2", "enr_wild_k2", "2",
     "Wild flora 的 50 个维里命中 2 个成员的维数（命中 3 个的维为 0）",
     ["论文 5.6 节"]),
    ("q2_enr_bonf_cat", "enr_bonf_cat", "0.007143",
     "整体置换检验按 7 个类别折一次的门槛（0.05/7）；Yeast 0.012 与 Malt 0.0296 都过不了",
     ["论文 5.6 节"]),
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

    # ---------------- 去重：一个量只许留一个 id ----------------
    # q2p 那一轮按 `q2_enr_*` 又登记了一遍下面 5 个量，而它们早已在 `q2_enrich_*` 名下
    # （那 5 条的 json_path 直指 T2.4_汇总.json，used_in 里还带着摘要，provenance 更好）。
    # 同一量两个 id 正是本工作区反复踩过的坑（「同一参数两处默认值 = 没有默认值」），
    # 故此处把后来者删掉，正文一律引 q2_enrich_*。
    DROP = {
        "q2_enr_tests": "q2_enrich_tests",
        "q2_enr_p_yeast": "q2_enrich_yeast_p",
        "q2_enr_oe_cand_yeast": "q2_enrich_yeast_oe",
        "q2_enr_p_malt": "q2_enrich_malt_p",
        "q2_enr_oe_cand_malt": "q2_enrich_malt_oe",
    }
    dropped = 0
    for dup, keep in DROP.items():
        if dup not in by_id:
            continue
        assert keep in by_id, f"{keep} 不存在，不能删 {dup}"
        assert by_id[dup]["value"] == by_id[keep]["value"], f"{dup} 与 {keep} 值不同，不是重复"
        entries.remove(by_id[dup])
        by_id.pop(dup)
        dropped += 1
        print(f"DEL {dup:26s} 与 {keep} 同值 ⇒ 删除后来者")

    with PASS.open("w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(pas, ensure_ascii=False, indent=2) + "\n")

    chk = json.loads(PASS.read_text(encoding="utf-8"))
    ids = [e["id"] for e in chk["entries"]]
    assert len(ids) == len(set(ids)), "写入后出现重复 id"
    print(f"\n条目 {n0} → {len(chk['entries'])}（新增 {added}、更新 {updated}、删除重复 {dropped}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
