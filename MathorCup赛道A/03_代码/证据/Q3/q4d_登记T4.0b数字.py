# -*- coding: utf-8 -*-
"""登记 T4.0b（A1 定性与论文引用面预检）的数字进 `state/numbers.json`

做法同 q3e / q3g / q3i / q3l / q3o / q4b：值一律按 `json_path` 从产物读、幂等 upsert。
本批全部取自 `state/T4.0b_汇总.json` 的计数块 —— 那份汇总是 q4c 跑完顺手落盘的，
不是手抄；`显示` 一律用 `str(value)`，避免以后改了产物而 display 停在旧值。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）编写；登记项由人工核验。
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUMM = ROOT / "state" / "T4.0b_汇总.json"
PASS = ROOT / "state" / "numbers.json"
GEN = "证据/Q3/q4d_登记T4.0b数字.py"
SRC = "state/T4.0b_汇总.json"
AT = "2026-10-24T14:38:00"

# (id, json_path, meaning, used_in)
SPEC = [
    ("t40b_a1", "A1件数",
     "A1（不引小数位）的件数：T4.0 时 24 → §3.4.3(D) 日志改判 A6 后 23 → T4.0c 补测 T3.4 后 17", ["报告 37 §2", "报告 36 勘误"]),
    ("t40b_p1", "定性计数.P1", "P1 重训族：训练脚本的指标表，单线程复现 = 重训 ⇒ 不可补测", ["论文 6.2 节", "报告 37 §2"]),
    ("t40b_p2", "定性计数.P2", "P2 重解码族：`T3.2_生成样本.csv`，可用同权重单线程重解码救回（属新任务）", ["报告 37 §2"]),
    ("t40b_p3", "定性计数.P3", "P3 依附 P2：T3.3 的产品，生成脚本零解码 ⇒ 只能随 P2 解决", ["报告 37 §2"]),
    ("t40b_p4", "定性计数.P4", "P4 独立可补：T4.0c 之前指 T3.4 的产品；补测完成后本类归零（已按单线程重算，不再是「待补」）", ["报告 37 §2", "论文 6.4 节"]),
    ("t40b_p5", "定性计数.P5", "P5 非数值源：权重 `.pt` 与运行日志（都不作数值引用源）", ["报告 37 §2"]),
    ("t40b_can_fix", "可补测件数",
     "P2+P3+P4 合计：原则上救得回来的件数（但都要另立任务）", ["报告 37 §4"]),
    ("t40b_cannot", "不可补测件数", "P1：永久 A1，只能定性引用的件数", ["报告 37 §4"]),
    ("t40b_ref_total", "引用面条数",
     "引用面条数 = 护照里 `used_in` 含「论文」的全部条目（比「只看第 5 章」更严，第 6 章一并算）", ["论文 6.2 节", "报告 37 §3"]),
    ("t40b_ref_ch4", "章节分布.4", "引用面里标在第 4 章（方法）的条目数", ["报告 37 §3"]),
    ("t40b_ref_ch5", "章节分布.5", "引用面里标在第 5 章（结果）的条目数", ["报告 37 §3"]),
    ("t40b_ref_ch6", "章节分布.6", "引用面里标在第 6 章（讨论/生成模型）的条目数", ["报告 37 §3"]),
    ("t40b_ref_a1", "许可计数.A1",
     "引用面里落在 A1 的数值条数 —— 论文凡引这些一律不带小数位", ["论文 6.2 节", "报告 37 §3"]),
    ("t40b_ref_a2", "许可计数.A2", "引用面里落在 A2 的条数（可引，须注明「跨线程对照缺」）", ["报告 37 §3"]),
    ("t40b_ref_a3", "许可计数.A3", "引用面里落在 A3 的条数（不敏感脚本产物，直接引）", ["报告 37 §3"]),
    ("t40b_ref_a4", "许可计数.A4", "引用面里落在 A4 的条数（T3.5 族，引 R1_单线程 值）", ["报告 37 §3"]),
    ("t40b_ref_a4inh", "许可计数.A4继承",
     "`T3.5b_复核/` 子目录产物：不在 55 件登记表内，按父阶段继承 A4", ["报告 37 §3"]),
    ("t40b_ref_eq_a3", "许可计数.等价A3",
     "Q1/Q2/底座链的产物：在生成链之前、无 CVAE 触点，但未做静态判定 ⇒ 只称「等价 A3」", ["报告 37 §3"]),
    ("t40b_ref_method", "许可计数.方法学",
     "`state/复现性声明.json` 的固定项条目：是声明内容本身，不是被测数值", ["报告 37 §3"]),
    ("t40b_a1_t32", "来源计数.T2", "A1 里来自 `T3.2_汇总.json` 的条数（第 5 章的主要暴露）", ["报告 37 §3"]),
    ("t40b_a1_t33", "来源计数.T3", "A1 里来自 `T3.3_汇总.json` 的条数", ["报告 37 §3"]),
    ("t40b_a1_t34", "来源计数.T4", "A1 里来自 `T3.4_汇总.json` 的条数", ["报告 37 §3"]),
    ("t40b_a1_ch5", "A1按章节.5",
     "**第 5 章**里的 A1 条数：T4.2 纠正 `used_in` 章节标注前为 9（那是 Q3 的数被错标到第 5 章），"
     "纠正后 Q2 的 2 条一条都不落 A1 ⇒ **0**（正文可用「24 条全部在第 6 章」这句）",
     ["论文 6.4 节", "报告 37 §3"]),
    ("t40b_a1_ch6", "A1按章节.6",
     "**第 6 章**里的 A1 条数：T4.0c 补测 T3.4 后减少，但仍是第 5 章的倍数", ["论文 6.4 节", "报告 37 §3"]),
    ("t40b_assert", "断言数", "q4c 的断言条数（全部通过，见 `证据/Q3/T4.0b_运行日志.txt`）", ["报告 37 §6"]),
]


def dig(doc, path: str):
    cur = doc
    for part in path.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def main() -> int:
    art = json.loads(SUMM.read_text(encoding="utf-8"))
    pas = json.loads(PASS.read_text(encoding="utf-8"))
    entries = pas.setdefault("entries", [])
    n0 = len(entries)
    by_id = {str(e.get("id")): e for e in entries}

    added = updated = 0
    for eid, jp, meaning, used in SPEC:
        val = dig(art, jp)
        rec = {"id": eid, "value": val, "display": str(val), "meaning": meaning,
               "source_artifact": SRC, "json_path": jp, "generated_by": GEN,
               "at": AT, "used_in": used}
        if eid in by_id:
            tgt = by_id[eid]
            if tgt.get("value") != val:
                updated += 1
            tgt.clear()
            tgt.update(rec)
        else:
            entries.append(rec)
            added += 1
        print(f"{'UPD' if eid in by_id else 'ADD'} {eid:18s} {jp:20s} = {val!r}")

    PASS.write_text(json.dumps(pas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n条目 {n0} → {len(entries)}（新增 {added}、更新 {updated}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
