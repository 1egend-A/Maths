# -*- coding: utf-8 -*-
"""登记 T3.6 / T3.6b 的数字进 `state/numbers.json`（数字护照）

做法与 q3e / q3g / q3i 一致：值一律按 `json_path` 从产物读、幂等 upsert。
本批全部取自**单线程**那一次运行（见 `T3.6_汇总.json` 的 `运行环境` 块），
与工作报告 34 §6 的口径一致。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）编写；登记项由人工核验。
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
A36 = ROOT / "证据" / "Q3" / "T3.6_汇总.json"
B36 = ROOT / "证据" / "Q3" / "T3.6b_事后诊断.json"
PASS = ROOT / "state" / "numbers.json"
GEN = "证据/Q3/q3j_T3.6_感官画像.py"
GENB = "证据/Q3/q3k_T3.6_事后诊断.py"
AT = "2026-10-24T13:33:00"

# (id, 产物, json_path, display, meaning, used_in)
SPEC = [
    # ---- 尺度与接口
    ("q36_kstar", "A", "尺度.k_star", "1.073483", "档位尺度 k*（全表最大跨度 6.44 / 6）；「→0–6」= clip(rint((u−u_min)/k*),0,6)", ["论文 5.x", "报告 34"]),
    ("q36_u_min", "A", "尺度.u_min", "-2.150729", "50 维感官真值最小值（4.csv 是连续实数，不是整数 0–6）", ["论文 4.x"]),
    ("q36_u_max", "A", "尺度.u_max", "6.172383", "50 维感官真值最大值", ["论文 4.x"]),
    ("q36_unique", "A", "尺度.unique值数", "10690", "50 维 × 250 条的取值集合大小；> 1000 即证明不是整数刻度", ["报告 34 §1"]),
    # ---- 维度子集与分级
    ("q36_J1_dim", "A", "维度子集.J1维数", "28", "主判据维度子集：可预测 28 维 − stale_hops", ["论文 5.x", "报告 34 §4"]),
    ("q36_J3_dim", "A", "维度子集.J3维数", "22", "只披露子集：不确定 22 维 + stale_hops，不作判据", ["论文 5.x"]),
    ("q36_pred28", "A", "分级来源.可预测", "28", "Q1 逐维可预测性分级（继承 T1.6）", ["论文 5.x"]),
    ("q36_unc22", "A", "分级来源.不确定", "22", "Q1 逐维不确定级数（继承 T1.6）", ["论文 5.x"]),
    ("q36_rho_med", "A", "分级来源.rho中位", "0.382472", "Q1 的 50 维 ρ 中位（T1.6 口径）", ["论文 5.x"]),
    # ---- P0 功效门槛
    ("q36_p0_Dobs", "A", "P0功效.D_obs", "0.964417", "真实 Pils/Lager(11) vs 真实 Tripel(28) 的 J1 画像距离（σ 单位）", ["论文 5.x", "报告 34 §3"]),
    ("q36_p0_q95", "A", "P0功效.零分布95分位", "0.341838", "1000 次 11/28 随机重分的 95 分位", ["论文 5.x"]),
    ("q36_p0_med", "A", "P0功效.零分布中位", "0.152529", "置换零分布中位", ["论文 5.x"]),
    ("q36_p0_p", "A", "P0功效.p", "0.0", "置换 p 值（0/1000）", ["论文 5.x"]),
    ("q36_p0_DC0T", "A", "P0功效.D_C0_真实T", "0.968535", "C0 源谱 vs 真实 Tripel 的 J1 画像距离", ["报告 34 §3"]),
    # ---- P1 主判据
    ("q36_p1_R", "A", "P1主判据.R", "0.061973", "画像接近度比 R = D(C5,T)/D(C0,T)，J1 28 维", ["论文 5.x", "报告 34 §3"]),
    ("q36_p1_lo", "A", "P1主判据.CI下", "0.057037", "R 的两级 bootstrap 95% CI 下界（B=2000）", ["论文 5.x"]),
    ("q36_p1_hi", "A", "P1主判据.CI上", "0.150434", "R 的 95% CI 上界；判据要求 ≤ 1", ["论文 5.x"]),
    ("q36_p1_DC5", "A", "P1主判据.D_C5_真实T", "0.059949", "D(C5, 真实T)，J1", ["论文 5.x"]),
    ("q36_p1_DC0", "A", "P1主判据.D_C0_真实T", "0.968535", "D(C0, 真实T)，J1（R 的分母）", ["论文 5.x"]),
    # ---- P1b 绝对标定
    ("q36_p1b_Rabs", "A", "P1b绝对标定.R_abs", "0.944182", "C5 抽 14 条与真实 Tripel 半数的距离 / 真实自身两半距离", ["论文 5.x"]),
    ("q36_p1b_Dhalf", "A", "P1b绝对标定.D_half", "0.120183", "真实 Tripel 劈成 14/14 的画像距离（50 次中位）", ["论文 5.x"]),
    # ---- P2 档位
    ("q36_p2_maeC5", "A", "P2档位MAE.C5_50维", "0.0", "C5 与真实 Tripel 的 50 维档位 MAE；**=0 因分档无分辨率，非完美**", ["报告 34 §1"]),
    ("q36_p2_maeC0", "A", "P2档位MAE.C0_50维", "0.28", "C0 与真实 Tripel 的 50 维档位 MAE（参照）", ["报告 34 §1"]),
    ("q36_p2_maeC5J1", "A", "P2档位MAE.C5_J1", "0.0", "J1 内 C5 档位 MAE", ["报告 34 §1"]),
    ("q36_p2_maeC0J1", "A", "P2档位MAE.C0_J1", "0.357143", "J1 内 C0 档位 MAE", ["报告 34 §1"]),
    # ---- 敏感性
    ("q36_sens_J2", "A", "敏感性.J2_R", "0.089133", "50 维全集的 R（敏感性）", ["论文 5.x 附录"]),
    ("q36_sens_J3", "A", "敏感性.J3_R", "0.217743", "22 个不确定维的 R；**只披露，不作判据**", ["论文 5.x 附录"]),
    ("q36_sens_C0gen", "A", "敏感性.C0只取生成_R", "0.061929", "C0 只取 200 条基线生成时的 R", ["论文 5.x 附录"]),
    # ---- 13 风格同侪
    ("q36_rs_med", "A", "13风格R_s.中位", "0.781", "13 个 A 档风格基线生成谱的 R_s 中位", ["论文 5.x"]),
    ("q36_rs_min", "A", "13风格R_s.最小", "0.6828", "R_s 最小（Lambic）", ["论文 5.x"]),
    ("q36_rs_max", "A", "13风格R_s.最大", "0.8338", "R_s 最大（Tripel）", ["论文 5.x"]),
    # ---- 重跑一致性
    ("q36_repro_defect4", "A", "重跑一致性.C5重建n_defect4最大偏差", "0.129808", "C5 重建与 T3.5 TrackB 逐折表的 n_defect4 最大偏差；默认线程为 0（逐位忠实），单线程因掩码头 0.5 阈值翻转 199 格而偏 0.13", ["报告 34 §8"]),
    # ---- 事后诊断
    ("q36b_D1", "B", "D1仿射性.Φ组均值在逐列置换下最大相对差", "5e-15", "逐列独立置换后 Φ 组均值的最大相对变化；机器精度 ⇒ R 只测一阶矩", ["论文 5.x 局限", "报告 34 §2"]),
    ("q36b_D2_J1", "B", "D2二阶sd比.J1中位", "0.886682", "画像空间 sd(C5)/sd(真实T)，J1 中位（依赖协方差）", ["论文 5.x"]),
    ("q36b_D2_50", "B", "D2二阶sd比.50维中位", "0.761153", "同上，50 维中位", ["论文 5.x"]),
    ("q36b_D3_span1", "B", "D3档位.跨1档维数", "16", "真实 Tripel 只跨 1 档的维数（50 维中）", ["报告 34 §1"]),
    ("q36b_D3_span2", "B", "D3档位.跨≥2档维数", "34", "真实 Tripel 跨 ≥2 档的维数", ["报告 34 §1"]),
    ("q36b_D4_corr", "B", "D4化学均值.相关系数", "0.999182", "R 与「227 维化学均值标准化距离」在 10 点上的相关系数", ["报告 34 §2"]),
    ("q36b_D4_C5", "B", "D4化学均值.C5距离", "0.237838", "C5 的化学均值到 Tripel 的距离", ["报告 34 §2"]),
    ("q36b_D4_C0", "B", "D4化学均值.C0距离", "0.676051", "C0 的化学均值到 Tripel 的距离", ["报告 34 §2"]),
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
    art = {"A": json.loads(A36.read_text(encoding="utf-8")),
           "B": json.loads(B36.read_text(encoding="utf-8"))}
    pas = json.loads(PASS.read_text(encoding="utf-8"))
    entries = pas.setdefault("entries", [])
    n0 = len(entries)
    by_id = {str(e.get("id")): e for e in entries}

    added = updated = 0
    for eid, which, jp, disp, meaning, used in SPEC:
        val = dig(art[which], jp)
        rec = {"id": eid, "value": val, "display": disp, "meaning": meaning,
               "source_artifact": ("证据/Q3/T3.6_汇总.json" if which == "A"
                                   else "证据/Q3/T3.6b_事后诊断.json"),
               "json_path": jp, "generated_by": (GEN if which == "A" else GENB),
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
        print(f"{'UPD' if eid in by_id else 'ADD'} {eid:22s} {jp:44s} = {val!r}")

    PASS.write_text(json.dumps(pas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n条目 {n0} → {len(entries)}（新增 {added}、更新 {updated}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
