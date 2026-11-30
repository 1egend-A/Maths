# -*- coding: utf-8 -*-
"""
q3i_登记T3.5数字.py  —  把 T3.5 的关键数值登记进数字护照（state/numbers.json）

与 q3e / q3g 同一套做法（值按 json_path 从产物读、幂等 upsert）。
本次多做一件事：把 T3.4 那 5 条**基于 Z 空间误用**的缺陷读数标注口径作废（CORRIGENDA），
值与原 json_path 一律保留（仍可被重算核对），但 meaning 打上作废标记、used_in 清空，
防止被后续文稿误引。

AI 使用声明
  本脚本由 AI 辅助生成（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-24）。
"""
from __future__ import annotations

import json
from pathlib import Path

COMP = Path(__file__).resolve().parents[2]
ART = COMP / "证据" / "Q3" / "T3.5_汇总.json"
PASS = COMP / "state" / "numbers.json"
AT = "2026-10-24T12:52:59+08:00"
GEN = "python 证据/Q3/q3h_T3.5_缺陷不恶化约束.py"

SPEC: list[tuple[str, str, str, str, list[str]]] = [
    # ---- 口径 ----
    ("q3_t5_delta", "delta", "0.223537",
     "Q3 T3.5 非劣性容差 δ = 13 个 A 档风格真实 E[n_defect] 的 sd(0.447074)/2；只由真实数据定",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_thr_dms", "阈值.DMS.thr", "17.25",
     "Q3 T3.5 DMS 阈值 17.25 ug/L（附件8 threshold_mean；判在线性物理域）",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_thr_x4vg", "阈值.X4VG.thr", "0.206333333",
     "Q3 T3.5 4VG 阈值 0.206333 mg/L（附件8 threshold_mean）",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_thr_diacetyl", "阈值.Diacetyl.thr", "0.29925",
     "Q3 T3.5 二乙酰阈值 0.29925 mg/L（附件8 threshold_mean）",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_thr_t2n", "阈值.t2n.thr", "0.088272489",
     "Q3 T3.5 E-2-nonenal 阈值 0.0882725 mg/L：附件8 两列皆空 ⇒ A 档 195 条真实样本 P90",
     ["论文 6.5 节", "工作报告 33"]),
    # ---- 第 5 项（stale_hops）的模型能力 ----
    ("q3_t5_d5_acc", "D5.acc", "0.7712",
     "Q3 T3.5 Q1 模型（M1_k50）对 stale_hops 的 OOF acc，低于零信息基线 0.784 ⇒ 无判别力",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_d5_base_acc", "D5.基线acc", "0.784",
     "Q3 T3.5 stale_hops 的零信息基线（全判 0 档）acc，与模型 acc 并列报",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_d5_qwk", "D5.qwk", "0.043219",
     "Q3 T3.5 stale_hops 分级层 QWK 中位（0.043，几乎无分级能力）",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_d5_rho", "D5.rho", "0.217861",
     "Q3 T3.5 stale_hops 连续层 Spearman rho 中位（0.218，解释方差约 4.8%）",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_d5_ge3", "D5.ge3", "1",
     "Q3 T3.5 stale_hops 真实样本里 >=3 档的条数（全 250 款只有 1 条）⇒ 高档无从验证",
     ["工作报告 33"]),
    # ---- 真实侧缺陷水平 ----
    ("q3_t5_real_tripel_nd", "TrackA.逐风格.Tripel.E真实", "1.464286",
     "Q3 T3.5 真实 Tripel 的期望缺陷数 E[n_defect]（4 项版，n=28）",
     ["论文 6.5 节", "摘要", "工作报告 33"]),
    ("q3_t5_real_pils_nd", "TrackA.逐风格.Pils/Lager.E真实", "0.363636",
     "Q3 T3.5 真实 Pils/Lager 的期望缺陷数（源风格，n=11）",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_literal_gap", "字面判据.差", "1.100649",
     "Q3 T3.5 「迁移谱 <= 源谱」按字面要求的差距：真实 Tripel 自身就比源谱高 1.10（> δ）"
     "⇒ 完美复刻也会失败，该字面判据不作裁决",
     ["论文 6.5 节", "工作报告 33"]),
    # ---- Track A（同风格生成） ----
    ("q3_t5_A_pass", "TrackA.通过", "2",
     "Q3 T3.5 Track A 达到冻结非劣性判据的风格数（13 个里 2 个）—— 判据无功效，见 q3_t5_power_nofail",
     ["工作报告 33"]),
    ("q3_t5_A_median", "TrackA.delta中位", "-0.007419",
     "Q3 T3.5 Track A 的 Δ 中位（-0.0074，13 风格里 7 个 <= 0）⇒ 点估计无系统性升高",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_power_nofail", "功效诊断.无法通过风格数", "13",
     "Q3 T3.5 事后功效诊断：H0（生成器完美）下，13/13 个风格的 CI 上界仍 > δ ⇒ 判据无法判定",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_meta_mean", "元分析.加权均值", "-0.0284",
     "Q3 T3.5 13 个 A 档风格 Δ 的逆方差加权合并值（-0.0284）⇒ 合起来看没有系统性升高",
     ["论文 6.5 节", "摘要", "工作报告 33"]),
    ("q3_t5_meta_ci_hi", "元分析.CI.1", "0.0708",
     "Q3 T3.5 元分析 95% CI 上界（+0.0708），远小于 δ（0.2235）",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_meta_i2", "元分析.I2", "0.0",
     "Q3 T3.5 元分析 I² = 0.0%（Cochran Q=4.2, df=12, p=0.980）⇒ 风格间异质性不显著，可合并",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_sat", "饱和.格数", "15",
     "Q3 T3.5 52 个（13 风格 × 4 项）格里，真实基率为 0 或 1 的饱和格数 = 15（29%）⇒ 无判别力",
     ["论文 6.5 节", "工作报告 33"]),
    # ---- Track B（跨风格迁移） ----
    ("q3_t5_B_mean", "TrackB.均值", "0.010288",
     "Q3 T3.5 Track B（C5 迁移谱 vs 真实 Tripel）的逐折 Δ 均值 +0.0103",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_B_ci_hi", "TrackB.CI.1", "0.140171",
     "Q3 T3.5 Track B 两级 bootstrap 95% CI 上界 +0.1402 <= δ ⇒ 非劣性成立",
     ["论文 6.5 节", "摘要", "工作报告 33"]),
    ("q3_t5_B_c0", "TrackB.C0均值", "0.484597",
     "Q3 T3.5 不迁移（C0 源谱）的 E[n_defect] 均值",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_B_c5", "TrackB.C5均值", "1.47511",
     "Q3 T3.5 C5 迁移谱的 E[n_defect] 均值（1.475）",
     ["论文 6.5 节", "工作报告 33"]),
    ("q3_t5_B_realT", "TrackB.真实T均值", "1.464822",
     "Q3 T3.5 真实 Tripel（训练折）的 E[n_defect] 均值（1.465）—— C5 与之相差 0.010",
     ["论文 6.5 节", "工作报告 33"]),
    # ---- 口径订正后的正确值 ----
    ("q3_t5_fix_real_dms", "订正.真实T_修正.DMS", "0.892885",
     "Q3 T3.5 口径订正后真实 Tripel 的 DMS 超阈值比例（原式给出 0.2146，偏低 0.678）",
     ["论文 6.5 节", "摘要", "工作报告 33"]),
    ("q3_t5_fix_real_x4vg", "订正.真实T_修正.X4VG", "0.0",
     "Q3 T3.5 口径订正后真实 Tripel 的 4VG 超阈值比例 = 0（原式给出 1.000，偏高 1.000）"
     "⇒ T3.4「目标风格 4VG 超标 100%」的说法作废",
     ["论文 6.5 节", "摘要", "工作报告 33"]),
    ("q3_t5_fix_real_diacetyl", "订正.真实T_修正.Diacetyl", "0.464427",
     "Q3 T3.5 口径订正后真实 Tripel 的二乙酰超阈值比例（与原式 0.4644 一致，属巧合）",
     ["工作报告 33"]),
    ("q3_t5_fix_real_t2n", "订正.真实T_修正.t2n", "0.10751",
     "Q3 T3.5 口径订正后真实 Tripel 的 E-2-nonenal 超阈值比例（原式给出 0.9289，偏高 0.821）",
     ["论文 6.5 节", "工作报告 33"]),
]

# T3.4 里基于「Z 空间误用」的读数：值保留、标记作废、清空引用
CORRIGENDA = {
    "q3_tr_defect_c5_dms": "【口径作废】原式把 Z 空间的值当浓度比物理阈值，DMS 等效阈值偏高 0.576 dex；"
                           "正确口径见 q3_t5_fix_real_dms",
    "q3_tr_defect_real_dms": "【口径作废】同上；正确口径见 q3_t5_fix_real_dms",
    "q3_tr_defect_c5_t2n": "【口径作废】原式 t2n 等效阈值偏低 1.671 dex；正确口径见 q3_t5_fix_real_t2n",
    "q3_tr_defect_real_x4vg": "【口径作废】原式 4VG 等效阈值偏低 1.346 dex；正确口径见 q3_t5_fix_real_x4vg",
}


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
               "source_artifact": "证据/Q3/T3.5_汇总.json", "json_path": jp,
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
        print(f"{'UPD' if eid in by_id else 'ADD'} {eid:26s} {jp:36s} = {val!r}")

    print("\n--- CORRIGENDA（T3.4 口径作废）---")
    for eid, note in CORRIGENDA.items():
        if eid not in by_id:
            print(f"MISS {eid} —— 护照里没有这条，跳过")
            continue
        tgt = by_id[eid]
        tgt["meaning"] = note
        tgt["used_in"] = []
        tgt["口径作废"] = True
        print(f"MARK {eid:26s} 值保留 {tgt.get('display')}，已标作废")

    PASS.write_text(json.dumps(pas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n条目 {n0} → {len(entries)}（新增 {added}、更新 {updated}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
