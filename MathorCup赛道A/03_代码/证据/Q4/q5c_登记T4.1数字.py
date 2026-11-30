# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（Claude 系列模型，Anthropic，2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""T4.1 数字登记：把图件的计数与版式常量写进数字护照。

口径：state/model_plan.md §3.4.7（2026-10-24 15:15 冻结）
说明：断言数/失败数不在 q5a 的汇总里（那是 q5b 的产物），故本脚本
      从复核日志里解析，另写 state/T4.1_复核.json，护照指向它。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUMM = ROOT / "state" / "T4.1_汇总.json"
LOG = ROOT / "证据" / "Q4" / "T4.1_复核日志.txt"
CHK = ROOT / "state" / "T4.1_复核.json"
PASS = ROOT / "state" / "numbers.json"
GEN = "证据/Q4/q5c_登记T4.1数字.py"
AT = "2026-10-24T18:00:00"
SUMSRC = "state/T4.1_汇总.json"
CHKSRC = "state/T4.1_复核.json"

SPEC = [
    ("t41_figs", SUMSRC, "图件数", "T4.1 产出的图件张数（每张一个 PNG + 一个 PDF）",
     ["论文 4 / 5 / 6 章图注", "报告 39 §2"]),
    ("t41_png", SUMSRC, "PNG数", "PNG 文件数（300 dpi）", ["报告 39 §1"]),
    ("t41_pdf", SUMSRC, "PDF数", "PDF 文件数（矢量，去时间戳元数据）", ["报告 39 §1"]),
    ("t41_files", SUMSRC, "文件总数", "outputs/figures 下的文件总数（PNG + PDF）", ["报告 39 §1"]),
    ("t41_citable", SUMSRC, "许可分布.可引", "许可为「可引」的图件数（源产物与声明固定项一致）",
     ["报告 39 §2"]),
    ("t41_a1", SUMSRC, "许可分布.A1", "许可为 A1 的图件数（只引方向、不引小数位）", ["报告 39 §2"]),
    ("t41_a2", SUMSRC, "许可分布.A2", "许可为 A2 的图件数（可引，须注明跨线程对照缺）", ["报告 39 §2"]),
    ("t41_a4", SUMSRC, "许可分布.A4", "许可为 A4 的图件数（引单线程重算值并注明另一线程）", ["报告 39 §2"]),
    ("t41_w_in", SUMSRC, "图宽in", "图宽（英寸）＝15.0 cm，1:1 作图不缩放", ["论文排版口径"]),
    ("t41_px_w", SUMSRC, "PNG像素宽", "PNG 像素宽＝int(宽in×300)（matplotlib 向下取整，故 1771 而非 1772）",
     ["报告 39 §3①"]),
    ("t41_fs", SUMSRC, "字号pt", "图内字号（pt）＝纸面字号，因 1:1 不缩放", ["报告 39 §1"]),
    ("t41_min_b", SUMSRC, "PNG最小字节", "最小 PNG 体积（B），用于下游「图件非空占位」判据", ["报告 39 §2"]),
    ("t41_max_b", SUMSRC, "PNG最大字节", "最大 PNG 体积（B）", ["报告 39 §2"]),
    ("t41_glyph", SUMSRC, "缺字形警告数", "跑图全程缺字形警告数；YaHei 无「⇒」「↔」字形，图内已避开", ["报告 39 §1"]),
    ("t41_ch4", SUMSRC, "章节分布.4", "落在第 4 章的图件数", ["报告 39 §2"]),
    ("t41_ch5", SUMSRC, "章节分布.5", "落在第 5 章的图件数", ["报告 39 §2"]),
    ("t41_ch6", SUMSRC, "章节分布.6", "落在第 6 章的图件数", ["报告 39 §2"]),
    ("t41_assert", CHKSRC, "断言数", "q5b 复核断言条数（F01–F13，含重跑幂等与缺字形实跑判据）",
     ["报告 39 §7"]),
    ("t41_assert_fail", CHKSRC, "失败数", "复核失败条数（0 表示全过；阴性对照下单次可升至 2）", ["报告 39 §7"]),
]


def dig(doc, path: str):
    cur = doc
    for part in path.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def main() -> int:
    # 从复核日志解析断言计数，落成独立产物（护照的 json_path 必须能取回）
    text = LOG.read_text(encoding="utf-8")
    m = re.search(r"断言 (\d+) 条，通过 (\d+)，失败 (\d+)", text)
    assert m, "复核日志里找不到断言计数"
    chk = {"来源": "证据/Q4/T4.1_复核日志.txt", "断言数": int(m.group(1)),
           "通过数": int(m.group(2)), "失败数": int(m.group(3))}
    CHK.write_text(json.dumps(chk, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"复核块 {chk}")

    art = json.loads(SUMM.read_text(encoding="utf-8"))
    chkdoc = json.loads(CHK.read_text(encoding="utf-8"))
    pas = json.loads(PASS.read_text(encoding="utf-8"))
    entries = pas.setdefault("entries", [])
    n0 = len(entries)
    by_id = {str(e.get("id")): e for e in entries}

    added = updated = 0
    for eid, src, jp, meaning, used in SPEC:
        doc = chkdoc if src == CHKSRC else art
        val = dig(doc, jp)
        rec = {"id": eid, "value": val, "display": str(val), "meaning": meaning,
               "source_artifact": src, "json_path": jp, "generated_by": GEN,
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
        print(f"{'UPD' if eid in by_id else 'ADD'} {eid:16s} {jp:18s} = {val!r}")

    PASS.write_text(json.dumps(pas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n条目 {n0} → {len(entries)}（新增 {added}、更新 {updated}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
