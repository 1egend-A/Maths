# -*- coding: utf-8 -*-
"""
q3g_登记T3.4数字.py  —  把 T3.4 的关键数值登记进数字护照（state/numbers.json）

与 q3e 同一套做法（值按 json_path 从产物读、幂等 upsert），只是清单不同。

AI 使用声明
  本脚本由 AI 辅助生成（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-24）。
"""
from __future__ import annotations

import json
from pathlib import Path

COMP = Path(__file__).resolve().parents[2]
ART = COMP / "证据" / "Q3" / "T3.4_汇总.json"
PASS = COMP / "state" / "numbers.json"
AT = "2026-10-24T12:56:30+08:00"
GEN = "python 证据/Q3/q3f_T3.4_跨风格迁移.py"

SPEC: list[tuple[str, str, str, str, list[str]]] = [
    ("q3_tr_recall_T", "判别器.recall_T_中位", "0.3333",
     "Q3 T3.4 目标风格判别器在留出折上的 Tripel recall 中位（判据的分母，也是可信度上界）",
     ["论文 6.4 节", "工作报告 32"]),
    ("q3_tr_fpr", "判别器.fpr_中位", "0.0625",
     "Q3 T3.4 判别器在留出折其他 A 档上的假阳率中位",
     ["工作报告 32"]),
    ("q3_tr_p_c0", "判别器.p_C0_中位", "0.0000",
     "Q3 T3.4 源风格（Pils/Lager）谱被判为 Tripel 的比例中位（迁移下界）",
     ["论文 6.4 节", "工作报告 32"]),
    ("q3_tr_eta_max", "裁决.eta最大值", "5.0000",
     "Q3 T3.4 归一化提升 η 的最大值（5.00 ⇒ η 无上界，主判据 A 失效，保留 FAIL）",
     ["论文 6.4 节", "工作报告 32"]),
    ("q3_tr_div_c1", "各路线.C1.离散度比_中位", "0.3719",
     "Q3 T3.4 仅换条件（C1）的离散度比：塌到真实 Tripel 的 37%（后验均值二次收缩）",
     ["论文 6.4 节", "工作报告 32"]),
    ("q3_tr_div_c4", "各路线.C4.离散度比_中位", "0.2922",
     "Q3 T3.4 entropic OT（C4）的离散度比：0.292，最低（对目标后验均值做凸组合，收缩更重）",
     ["论文 6.4 节", "工作报告 32"]),
    ("q3_tr_div_c5", "各路线.C5.离散度比_中位", "0.9854",
     "Q3 T3.4 去风格化+尺度校准（C5）的离散度比：0.985，逐折 0.984–0.988",
     ["论文 6.4 节", "摘要", "工作报告 32"]),
    ("q3_tr_k_c5", "C5尺度校准k.均值", "2.6683",
     "Q3 T3.4 C5 的尺度放大倍数均值（折内交叉拟合估计，非 oracle）；2.67 倍说明迁移把谱压塌了",
     ["论文 6.4 节", "工作报告 32"]),
    ("q3_tr_pmig_c5", "各路线.C5.p_mig_中位", "0.9663",
     "Q3 T3.4 C5 迁移谱被判为 Tripel 的比例中位（全部源）",
     ["工作报告 32"]),
    ("q3_tr_pmig_c5_real", "各路线.C5.p_mig_真实源_中位", "0.7778",
     "Q3 T3.4 C5 在**真实源**子集（11 条 Pils/Lager）上的 p_mig 中位",
     ["论文 6.4 节", "工作报告 32"]),
    ("q3_tr_mmd_c0", "事后诊断_与真实T的MMD2.C0", "0.250353",
     "Q3 T3.4 源谱（不迁移）与真实 Tripel 的同核宽 MMD² 中位",
     ["论文 6.4 节", "工作报告 32"]),
    ("q3_tr_mmd_c5", "事后诊断_与真实T的MMD2.C5", "0.020011",
     "Q3 T3.4 C5 迁移谱与真实 Tripel 的同核宽 MMD² 中位（比源谱小一个量级）",
     ["论文 6.4 节", "摘要", "工作报告 32"]),
    ("q3_tr_mmd_ref", "事后诊断_与真实T的MMD2.真实留出T", "0.015864",
     "Q3 T3.4 同分布参照：真实留出 Tripel vs 真实训练 Tripel 的同核宽 MMD² 中位",
     ["论文 6.4 节", "工作报告 32"]),
    ("q3_tr_destyle_delta", "去风格化增量.中位", "0.0000",
     "Q3 T3.4 C3−C2 的 η 差中位（0.000 ⇒ 「必须先去风格化」的推论撤回）",
     ["论文 6.4 节", "工作报告 32"]),
    ("q3_tr_defect_c5_dms", "缺陷粗筛_5折均值.C5.DMS", "0.234615",
     "Q3 T3.4 C5 迁移谱的 DMS 超阈值比例（真实 Tripel 为 0.215，超出 0.020 < 1 个标准误）",
     ["论文 6.4 节", "工作报告 32"]),
    ("q3_tr_defect_real_dms", "缺陷粗筛_5折均值.真实T.DMS", "0.214625",
     "Q3 T3.4 真实 Tripel 的 DMS 超阈值比例（判据 D 的上限之一）",
     ["工作报告 32"]),
    ("q3_tr_defect_c5_t2n", "缺陷粗筛_5折均值.C5.t2n", "0.948289",
     "Q3 T3.4 C5 的 E-2-nonenal 超阈值比例（阈值取样本内 P90；真实 Tripel 0.929）",
     ["论文 6.4 节", "工作报告 32"]),
    ("q3_tr_defect_real_x4vg", "缺陷粗筛_5折均值.真实T.X4VG", "1.000000",
     "Q3 T3.4 真实 Tripel 的 4VG 超阈值比例 = 100%（目标风格自带缺陷，非迁移伪影）",
     ["论文 6.4 节", "工作报告 32"]),
]


def dig(doc, path: str):
    cur = doc
    for part in path.split("."):
        if isinstance(cur, list):
            cur = cur[int(part)]
        else:
            cur = cur[part]
    return cur


def main() -> int:
    art = json.loads(ART.read_text(encoding="utf-8"))
    pas = json.loads(PASS.read_text(encoding="utf-8"))
    entries = pas.setdefault("entries", [])
    n0 = len(entries)
    by_id = {str(e.get("id")): e for e in entries}
    added = updated = 0
    for eid, jp, disp, meaning, used in SPEC:
        val = dig(art, jp)
        rec = {"id": eid, "value": val, "display": disp, "meaning": meaning,
               "source_artifact": "证据/Q3/T3.4_汇总.json", "json_path": jp,
               "generated_by": GEN, "at": AT, "used_in": used}
        if eid in by_id:
            tgt = by_id[eid]
            if tgt.get("value") != val:
                updated += 1
            tgt.clear()
            tgt.update(rec)
        else:
            entries.append(rec)
            added += 1
        print(f"{'UPD' if eid in by_id else 'ADD'} {eid:26s} {jp:42s} = {val!r}")
    PASS.write_text(json.dumps(pas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n条目 {n0} → {len(entries)}（新增 {added}、更新 {updated}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
