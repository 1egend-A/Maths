# -*- coding: utf-8 -*-
"""
q3e_登记T3.3数字.py  —  把 T3.3 的 15 个数值登记进数字护照（state/numbers.json）

设计要点
  1. **值一律从产物按 json_path 读取**，脚本里不写常量 —— 避免「手抄四舍五入值」这类
     VALUE_MISMATCH（上一轮就踩过：登记 0.030412、产物 0.03041187）。
  2. **幂等 upsert**：同 id 已存在则就地更新值与时间戳，不追加重复条目。
     （`mmops set number` 是**无条件 append**，重复调用会造出 DUP_ID，故本脚本自己 upsert。）
  3. 只写 entries 里属于本任务前缀 `q3_` 且出现在 SPEC 里的 id；其它条目原样保留。
  4. 写完必须跑 `mmops reconcile` 复核 —— 本脚本不自我认证。

AI 使用声明
  本脚本由 AI 辅助生成（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-24）。
"""
from __future__ import annotations

import json
from pathlib import Path

COMP = Path(__file__).resolve().parents[2]
ART = COMP / "证据" / "Q3" / "T3.3_汇总.json"
PASS = COMP / "state" / "numbers.json"
AT = "2026-10-24T12:16:45+08:00"
GEN = "python 证据/Q3/q3d_T3.3_生成质量评估.py"

# (id, json_path, display, meaning, used_in)
SPEC: list[tuple[str, str, str, str, list[str]]] = [
    ("q3_sd_real_within", "机制诊断.0.真实", "0.7283",
     "Q3 风格内逐维标准差的真实侧（13 个 A 档风格平均，检测值空间）",
     ["论文 6.3 节", "工作报告 31"]),
    ("q3_sd_cvae_within", "机制诊断.0.CVAE", "0.5462",
     "Q3 T3.2 CVAE 生成样本的风格内逐维标准差（= 真实的 75.0%，欠离散）",
     ["论文 6.3 节", "摘要", "工作报告 30/31"]),
    ("q3_sd_base_within", "机制诊断.0.基线", "0.7176",
     "Q3 每风格高斯基线生成样本的风格内逐维标准差（落盘那一次抽样）",
     ["论文 6.3 节", "工作报告 31"]),
    ("q3_sd_base_band_low", "基线离散度抽样.最小", "0.7176",
     "Q3 基线 sd_base 在 10 次独立重采样下的下界（报区间不报单点）",
     ["论文 6.3 节", "工作报告 31"]),
    ("q3_sd_base_band_high", "基线离散度抽样.最大", "0.7198",
     "Q3 基线 sd_base 在 10 次独立重采样下的上界",
     ["论文 6.3 节", "工作报告 31"]),
    ("q3_sd_base_ratio_min", "基线离散度抽样.对真实的比值最低", "0.9852",
     "Q3 基线 sd_base / 真实 sd 在 10 次重采样下的最小值（判「基线离散度≈真实」的稳健性）",
     ["工作报告 31"]),
    ("q3_corr_rms_cvae", "机制诊断.1.CVAE", "0.0888",
     "Q3 CVAE 生成样本与真实的相关矩阵非对角元 RMS 差（227 维 ⇒ 25551 对）",
     ["论文 6.3 节", "工作报告 30/31"]),
    ("q3_corr_rms_base", "机制诊断.1.基线", "0.0884",
     "Q3 每风格高斯基线的相关矩阵非对角元 RMS 差（与 CVAE 实质打平）",
     ["论文 6.3 节", "工作报告 30/31"]),
    ("q3_spec_l1_cvae", "机制诊断.2.CVAE", "0.0774",
     "Q3 CVAE 前 10 特征值占比与真实的 L1 距离（比基线更近）",
     ["论文 6.3 节", "工作报告 30/31"]),
    ("q3_spec_l1_base", "机制诊断.2.基线", "0.0990",
     "Q3 每风格高斯基线的前 10 特征值谱 L1 距离",
     ["论文 6.3 节", "工作报告 30/31"]),
    ("q3_between_sd_real", "机制诊断.3.真实", "0.4120",
     "Q3 风格间均值逐维标准差的真实侧（风格间差异幅度，用于对照风格内）",
     ["工作报告 31"]),
    ("q3_between_sd_cvae", "机制诊断.3.CVAE", "0.3979",
     "Q3 CVAE 生成样本的风格间均值逐维标准差",
     ["工作报告 31"]),
    ("q3_between_sd_base", "机制诊断.3.基线", "0.3911",
     "Q3 每风格高斯基线的风格间均值逐维标准差",
     ["工作报告 31"]),
    ("q3_base_diversity_ratio", "五项指标_中位.多样性比.基线", "0.9045",
     "Q3 基线的多样性比（同风格成对距离中位之比，基线/真实）",
     ["论文 6.3 节", "工作报告 31"]),
    ("q3_null_mmd2_poolsplit", "阴性对照_池内对半.MMD2中位", "-0.000098",
     "Q3 阴性对照：真实与生成混合后随机对半切 50 次的 MMD² 中位（≈0 ⇒ 指标在测分布）",
     ["工作报告 31"]),
    ("q3_cf_k", "反事实_补齐离散度.k", "1.3333",
     "Q3 反事实补齐离散度的放大倍数 k = 真实 sd / CVAE sd（用了 oracle 量，仅作诊断）",
     ["论文 6.3 节", "工作报告 31"]),
    ("q3_cf_mmd2_raw", "反事实_补齐离散度.MMD2_CVAE_原始", "0.0185",
     "Q3 反事实：补齐前 CVAE 与真实的池级 MMD²（固定核宽 gamma=0.00311788）",
     ["论文 6.3 节", "工作报告 31"]),
    ("q3_cf_mmd2_repaired", "反事实_补齐离散度.MMD2_CVAE_补齐后", "0.0024",
     "Q3 反事实：把 CVAE 逐风格偏差放大 1.3333 倍后同一核宽下的 MMD²",
     ["论文 6.3 节", "工作报告 31"]),
    ("q3_cf_mmd2_base", "反事实_补齐离散度.MMD2_基线_同核宽", "0.00081",
     "Q3 反事实：同核宽下每风格高斯基线的 MMD²（作为「同分布水平」参照）",
     ["论文 6.3 节", "工作报告 31"]),
    ("q3_cf_residual_share", "反事实_补齐离散度.残差占原始差距", "0.0892",
     "Q3 反事实：补齐离散度后残留的 MMD² 差距占原始差距的比例（8.9% ⇒ 欠离散解释了 91.1%）",
     ["论文 6.3 节", "摘要", "工作报告 31"]),
]


def dig(doc, path: str):
    """点号路径取值；list 用 int 索引。与 mmops 的 dig 同语义。"""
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
    old = sum(len(entries) for _ in [0])

    by_id = {str(e.get("id")): e for e in entries}
    added, updated = 0, 0
    for eid, jp, disp, meaning, used in SPEC:
        val = dig(art, jp)
        rec = {
            "id": eid,
            "value": val,
            "display": disp,
            "meaning": meaning,
            "source_artifact": "证据/Q3/T3.3_汇总.json",
            "json_path": jp,
            "generated_by": GEN,
            "at": AT,
            "used_in": used,
        }
        if eid in by_id:
            tgt = by_id[eid]
            if tgt.get("value") != val:
                updated += 1
            tgt.clear()
            tgt.update(rec)
        else:
            entries.append(rec)
            added += 1
        print(f"{'UPD' if eid in by_id else 'ADD'} {eid:26s} {jp:34s} = {val!r}")

    PASS.write_text(json.dumps(pas, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    print(f"\n条目 {old} → {len(entries)}（新增 {added}、更新 {updated}）")
    print(f"写入 {PASS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
