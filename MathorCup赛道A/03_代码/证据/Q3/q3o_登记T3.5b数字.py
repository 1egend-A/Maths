# -*- coding: utf-8 -*-
"""登记 T3.5b（Track B 单线程复核）的数字进 `state/numbers.json`（数字护照）

做法与 q3e / q3g / q3i / q3l 一致：值一律按 `json_path` 从产物读、幂等 upsert，
不写常量。本批同时登记旧的、R0 的、R1 的三套值，因为 §3.3.11(E)2 要求
「两种线程下不一致的量一律两个值都报」，护照里必须两个都能查到。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）编写；登记项由人工核验。
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "证据" / "Q3" / "T3.5b_复核"
A = BASE / "T3.5b_汇总.json"
B = BASE / "T3.5b_归因.json"
R = BASE / "R1_单线程" / "T3.5_汇总.json"
PASS = ROOT / "state" / "numbers.json"
GA = "证据/Q3/q3m_T3.5b_复核驱动.py"
GB = "证据/Q3/q3n_T3.5b_差异归因.py"
SRC = {"A": "证据/Q3/T3.5b_复核/T3.5b_汇总.json",
       "B": "证据/Q3/T3.5b_复核/T3.5b_归因.json",
       "R": "证据/Q3/T3.5b_复核/R1_单线程/T3.5_汇总.json"}
AT = "2026-10-24T13:52:00"

# (id, 产物, json_path, display, meaning, used_in)
SPEC = [
    # ---- 复现性对照（本轮最重要的正面结论）
    ("q35b_r0_same", "A", "复现性.R0全等文件数", "11",
     "默认线程重跑与盘上旧产物逐文件 md5 全等的件数（分母 11 件非自指产物）", ["报告 35 §2"]),
    ("q35b_r0_total", "A", "复现性.可比值数", "11",
     "可参与 md5 比对的件数（13 件中排除 `T3.5_汇总.json` 的 `产物大小` 自指字段与含耗时的运行日志）", ["报告 35 §2"]),
    ("q35b_r1_diffkey", "B", "D1逐键差异.R1差异条数", "13",
     "单线程跑与旧汇总 JSON 的差异键数（顶层块只有 TrackB 与 断言）", ["报告 35 §3"]),
    ("q35b_r0_diffkey", "B", "D1逐键差异.R0差异条数", "0",
     "默认线程跑与旧汇总 JSON 的差异键数；0 即同线程设置下逐位可重跑", ["报告 35 §2"]),
    # ---- 裁决三件套
    ("q35b_delta", "A", "裁决.δ", "0.223537",
     "冻结的非劣性界 δ（沿用 T3.5，本轮不改）：13 风格真实 E[n_defect] 的 sd/2", ["论文 5.x", "报告 35 §1"]),
    ("q35b_hiT_old", "A", "裁决.旧_hiT", "0.140171",
     "旧 T3.5（默认线程）的 Track B 95% CI 上界", ["报告 35 §1"]),
    ("q35b_hiT_r1", "A", "裁决.R1_hiT", "0.110137",
     "**现役口径**：单线程下 Track B 的 95% CI 上界；判据要求 ≤ δ = 0.223537", ["论文 5.x", "报告 35 §1"]),
    ("q35b_crit", "A", "裁决.临界位移", "0.083366",
     "使裁决翻转所需的最小 CI 上界位移 = δ − 旧 hiT（**跑前**算出的临界值，§3.3.11(E)1）", ["报告 35 §1"]),
    ("q35b_shift", "A", "裁决.hiT位移", "-0.030034",
     "单线程 − 默认的 CI 上界位移；|−0.030034| < 临界 0.083366 ⇒ 裁决不可能翻转", ["报告 35 §1"]),
    ("q35b_dT_old", "A", "裁决.旧_ΔT", "0.010288",
     "旧 T3.5（默认线程）的 Δ_T = C5 − 真实Tripel 的 n_defect4 均值", ["报告 35 §1"]),
    ("q35b_dT_r1", "A", "裁决.R1_ΔT", "-0.032898",
     "**现役口径**：单线程下 Δ_T（由正转负，即生成谱缺陷数略低于真实 Tripel）", ["论文 5.x", "报告 35 §1"]),
    ("q35b_dT_shift", "A", "裁决.ΔT位移", "-0.043186",
     "Δ_T 的线程位移；与旧的 Δ_T 同阶（+0.010288），故旧读数确实不能当稳健结论", ["报告 35 §1"]),
    # ---- A04a 同源锚定
    ("q35b_a04a_old", "A", "A04a最大误差.旧", "1.11e-16",
     "旧 T3.5 在默认线程下用 T3.4 原式复现 `T3.4_缺陷粗筛.csv` 的最大绝对误差（逐位忠实）", ["报告 35 §4"]),
    ("q35b_a04a_r1", "A", "A04a最大误差.R1", "0.1",
     "单线程下同一断言的最大绝对误差 ⇒ A04a 由 PASS 转 FAIL；**不是重建坏了，是被锚对象本身是默认线程产物**", ["报告 35 §4"]),
    # ---- 归因
    ("q35b_d2_moved", "B", "D2易位格.移动格数", "16",
     "原式超阈表 28 格（7 路线 × 4 项）中在默认与单线程间移动的格数", ["报告 35 §4"]),
    ("q35b_d2_mat", "B", "D2易位格.材料性格数", "13",
     "移动量 ≥ 半个计数步长（1/(5·209)）的格数，全部落在生成路线 C0–C5", ["报告 35 §4"]),
    ("q35b_d2_res", "B", "D2易位格.微量格数", "3",
     "移动量只有 1e-5 量级的格数；**不足以用计数翻转解释，机制未定，如实留档**", ["报告 35 §4", "报告 35 §7"]),
    ("q35b_d2_max", "B", "D2易位格.均值层面最大差", "0.03358",
     "5 折均值层面 28 格的最大 |差|", ["报告 35 §4"]),
    ("q35b_d2_realT", "B", "D2易位格.真实T列移动格数", "0",
     "真实T 列的 4 格在两线程下移动的格数；0 即真实侧不经 CVAE、逐位不变", ["报告 35 §3"]),
    ("q35b_d3_t36", "B", "D3交叉验证.T36记录", "0.129808",
     "T3.6 独立记录的「C5 重建 n_defect4 最大偏差」（`T3.6_汇总.json` → 重跑一致性）", ["报告 35 §5"]),
    ("q35b_d3_max", "B", "D3交叉验证.最大位移值", "-0.129808",
     "本轮 Track B 折 2 的 C5 默认→单线程位移；与 T3.6 的 0.129808 **同一个数** ⇒ 线程伪影量级可交叉验证", ["报告 35 §5"]),
    ("q35b_d4_mean", "B", "D4衰减.均值位移", "-0.043186",
     "逐折 C5 位移的 5 折平均（= Δ_T 的位移）", ["报告 35 §5"]),
    ("q35b_d4_med", "B", "D4衰减.绝对中位", "0.019139",
     "逐折 C5 位移的绝对值中位", ["报告 35 §5"]),
    ("q35b_d4_max", "B", "D4衰减.绝对最大", "0.129808",
     "逐折 C5 位移的绝对值最大（折 2）", ["报告 35 §5"]),
    ("q35b_d4_ratio", "B", "D4衰减.衰减比", "0.3327",
     "5 折平均位移 / 单折最大位移 = 33% ⇒ 逐折扰动符号不一致、互相抵消", ["报告 35 §5"]),
    # ---- R1 的逐折原值（裁决的原始证据）
    ("q35b_r1_d1", "R", "TrackB.逐折.0", "0.096734", "单线程 Track B 折 1 Δ", ["报告 35 附录"]),
    ("q35b_r1_d2", "R", "TrackB.逐折.1", "-0.117684", "单线程 Track B 折 2 Δ（位移最大的一折）", ["报告 35 附录"]),
    ("q35b_r1_d3", "R", "TrackB.逐折.2", "0.007177", "单线程 Track B 折 3 Δ", ["报告 35 附录"]),
    ("q35b_r1_d4", "R", "TrackB.逐折.3", "-0.138756", "单线程 Track B 折 4 Δ", ["报告 35 附录"]),
    ("q35b_r1_d5", "R", "TrackB.逐折.4", "-0.011962", "单线程 Track B 折 5 Δ", ["报告 35 附录"]),
    ("q35b_r1_C5", "R", "TrackB.C5均值", "1.431924",
     "单线程下 C5 的 n_defect4 均值（默认为 1.47511）", ["报告 35 §1"]),
    ("q35b_r1_realT", "R", "TrackB.真实T均值", "1.464822",
     "真实 Tripel 的 n_defect4 均值；两线程下**逐位相同**（默认为同一值）", ["报告 35 §3"]),
    ("q35b_r1_C0", "R", "TrackB.C0均值", "0.49413",
     "单线程下 C0 源谱的 n_defect4 均值（默认为 0.484597）", ["报告 35 §3"]),
]


def dig(doc, path: str):
    cur = doc
    for part in path.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def main() -> int:
    art = {"A": json.loads(A.read_text(encoding="utf-8")),
           "B": json.loads(B.read_text(encoding="utf-8")),
           "R": json.loads(R.read_text(encoding="utf-8"))}
    pas = json.loads(PASS.read_text(encoding="utf-8"))
    entries = pas.setdefault("entries", [])
    n0 = len(entries)
    by_id = {str(e.get("id")): e for e in entries}

    added = updated = 0
    for eid, which, jp, disp, meaning, used in SPEC:
        val = dig(art[which], jp)
        rec = {"id": eid, "value": val, "display": disp, "meaning": meaning,
               "source_artifact": SRC[which], "json_path": jp,
               "generated_by": GA if which == "A" else GB,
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
        print(f"{'UPD' if eid in by_id else 'ADD'} {eid:18s} {jp:34s} = {val!r}")

    PASS.write_text(json.dumps(pas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n条目 {n0} → {len(entries)}（新增 {added}、更新 {updated}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
