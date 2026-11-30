# -*- coding: utf-8 -*-
"""登记 T4.0c（T3.4 单线程补测）的数字进 `state/numbers.json`

做法同 q3e / q3o / q4b / q4d：值一律按 `json_path` 从 `state/T4.0c_汇总.json` 读、幂等 upsert。
display 一律 `str(value)`，避免以后重跑而 display 停在旧值。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）编写；登记项由人工核验。
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUMM = ROOT / "state" / "T4.0c_汇总.json"
PASS = ROOT / "state" / "numbers.json"
GEN = "证据/Q3/q4g_登记T4.0c数字.py"
SRC = "state/T4.0c_汇总.json"
AT = "2026-10-24T14:52:00"   # 真实首次登记时刻（原写 15:02 属超前，2026-10-24 14:57 校正）

SPEC = [
    ("t40c_r0_same", "可重跑.R0等于现役件数",
     "R0（默认线程重跑）与盘上现役逐位一致的件数 ⇒ 「可重跑」成立，R1 的差异才能归因于线程",
     ["报告 38 §2", "论文 6.4 节", "论文 6.4 图注"]),
    ("t40c_total", "可重跑.现役件数", "T3.4 现役产物件数（参与比对的全集）", ["报告 38 §2"]),
    ("t40c_changed", "线程差异.R1异于R0件数",
     "单线程与默认线程之间有差异的件数", ["报告 38 §2"]),
    ("t40c_files", "线程差异.产物件数", "两跑各自落盘的产物件数", ["报告 38 §2"]),
    ("t40c_pmig_r0", "判据.pmig_R0", "C5 的 p_mig 中位（默认线程）",
     ["报告 38 §3", "论文 6.4 节", "论文 6.4 图注"]),
    ("t40c_pmig_r1", "判据.pmig_R1",
     "C5 的 p_mig 中位（单线程，**现役引用口径**）；判据要求 ≥ 0.9",
     ["论文 6.4 节", "论文 6.4 图注", "报告 38 §3"]),
    ("t40c_dis_r0", "判据.离散比_R0", "C5 的离散度比中位（默认线程）",
     ["报告 38 §3", "论文 6.4 节", "论文 6.4 图注"]),
    ("t40c_dis_r1", "判据.离散比_R1",
     "C5 的离散度比中位（单线程，**现役引用口径**）；判据要求 ≥ 0.8",
     ["论文 6.4 节", "论文 6.4 图注", "报告 38 §3"]),
    ("t40c_folds", "判据.达标折数", "C5 在单线程下仍达标（5/5）的折数", ["报告 38 §3"]),
    ("t40c_eta_abs", "位移.eta最大绝对",
     "η 中位的最大绝对位移（跨 6 条路线）；η 无上界，绝对值本身不作判据", ["报告 38 §4"]),
    ("t40c_eta_rel", "位移.eta最大相对", "η 的最大相对位移", ["报告 38 §4"]),
    ("t40c_dis_abs", "位移.离散比最大绝对", "离散度比中位的最大绝对位移", ["报告 38 §4"]),
    ("t40c_mmd_abs", "位移.MMD2最大绝对", "事后诊断 MMD² 的最大绝对位移", ["报告 38 §4"]),
    ("t40c_mmd_rel", "位移.MMD2最大相对", "MMD² 的最大相对位移", ["报告 38 §4"]),
    ("t40c_anchor_abs", "位移.锚最大绝对",
     "缺陷粗筛 5 折均值 28 格（7 路线 × 4 项）里的最大绝对位移",
     ["论文 6.4 节", "论文 6.4 图注", "报告 38 §4"]),
    ("t40c_anchor_cells", "位移.锚格数", "缺陷粗筛比对的格数", ["报告 38 §4"]),
    ("t40c_a04a_old", "A04a推算.默认锚最大残差",
     "「单线程重建 vs 默认线程锚」的 5 折均值最大绝对残差 ⇒ 这就是 T3.5b 记 A04a FAIL 的量",
     ["报告 38 §5", "报告 35"]),
    ("t40c_a04a_new", "A04a推算.单线程锚最大残差",
     "「单线程重建 vs 单线程锚」的 5 折均值最大绝对残差 ⇒ 预计 A04a 转 PASS（**推算，未实跑 T3.5**）",
     ["论文 6.4 节", "报告 38 §5"]),
    ("t40c_c5_dia_r0", "缺陷趋势.C5_Diacetyl_R0", "C5 的 Diacetyl 超阈比例（默认线程）",
     ["报告 38 §4", "论文 6.4 节", "论文 6.4 图注"]),
    ("t40c_c5_dia_r1", "缺陷趋势.C5_Diacetyl_R1",
     "C5 的 Diacetyl 超阈比例（单线程）；**这是 28 格里位移最大的一格**",
     ["论文 6.4 节", "论文 6.4 图注", "报告 38 §4"]),
    ("t40c_c5_t2n_r0", "缺陷趋势.C5_t2n_R0", "C5 的 t2n 超阈比例（默认线程）", ["报告 38 §4"]),
    ("t40c_c5_t2n_r1", "缺陷趋势.C5_t2n_R1", "C5 的 t2n 超阈比例（单线程）", ["报告 38 §4"]),
    ("t40c_assert", "断言数", "q4f 的断言条数（全部通过，见 `证据/Q3/T4.0c_运行日志.txt`）", ["报告 38 §6"]),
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
        print(f"{'UPD' if eid in by_id else 'ADD'} {eid:18s} {jp:22s} = {val!r}")

    PASS.write_text(json.dumps(pas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n条目 {n0} → {len(entries)}（新增 {added}、更新 {updated}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
