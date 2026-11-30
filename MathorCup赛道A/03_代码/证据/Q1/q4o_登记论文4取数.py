# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""
q4o · 登记第 4 章取数（论文4取数.json）的 11 条新锚点

不新增重复量：`dim_total=231` 复用既有 `q2_chem_cols_231`；`kstar_fold_max`
等于既有 `q36_kstar`（全样本 k*），故不另立条目，正文引 `q36_kstar`。

安全措施同 q3q：
  1. 写前断言 indent=2 + 换行能逐字节复现原文件；
  2. 幂等 upsert（按 id）：已存在则只在该条目 value 不同时报错，不覆盖；
  3. 写后验条数、无重复 id、其余条目 value 指纹不变；
  4. 先备份。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NUMBERS = ROOT / "state" / "numbers.json"
SRC = "证据/Q1/论文4取数.json"
GEN = "python 证据/Q1/q4n_论文4取数.py"
AT = "2026-10-25T09:25:17+08:00"

SPEC = [
    ("q4_dim_a_log10", 37, "37", "A 组：log10 浓度（附件 8 有校准记录可反解）列数", "dim_A_log10_cal", "论文 4.2 节"),
    ("q4_dim_b_linear", 33, "33", "B 组：线性 GC-MS 定量（mg/L 原值）列数", "dim_B_linear_gcms", "论文 4.2 节"),
    ("q4_dim_c_area", 157, "157", "C 组：log10 峰面积列数", "dim_C_log10_area", "论文 4.2 节"),
    ("q4_dim_d_derived", 4, "4", "D 组：log10 派生聚合列数（合计 231）", "dim_D_log10_derived", "论文 4.2 节"),
    ("q4_chem_neg_cols", 175, "175", "1.csv 含负值的化学列数（/231）——混量纲的直接证据", "chem_neg_cols", "论文 4.2 节"),
    ("q4_chem_miss_cells", 73, "73", "1.csv 缺失格数", "chem_missing_cells", "论文 4.2 节"),
    ("q4_chem_miss_cols", 9, "9", "1.csv 含缺失列数", "chem_missing_cols", "论文 4.2 节"),
    ("q4_dl_fill_cols", 142, "142", "共用同一检出限代填值的列数", "dl_fill_cols", "论文 4.2 节"),
    ("q4_dl_fill_cells", 6807, "6807", "检出限代填的格子数（属非随机缺失）", "dl_fill_cells", "论文 4.2 节"),
    ("q4_dl_fill_log", -1.81781854, "\u22121.81781854", "检出限代填值（对数值）", "dl_fill_log", "论文 4.2 节"),
    ("q4_dl_fill_linear", 0.015212, "0.015212", "检出限代填值对应的线性浓度", "dl_fill_linear", "论文 4.2 节"),
    ("q4_label_neg_share", 0.60936, "0.6094", "4.csv 感官格中为负的比例（per-taster 标准化的签名）", "label_neg_share", "论文 4.1 节"),
    ("q4_kstar_fold_min", 0.802329, "0.802329", "k* 的折内范围下界（全样本值为 1.073483，见 q36_kstar）", "kstar_fold_min", "论文 4.1 节"),
    ("q4_span_max", 6.4409, "6.4409", "全表单维最大跨度（clove），k* 的分子", "span_max", "论文 4.1 节"),
    ("q4_label_sd_min", 0.3697, "0.3697", "4.csv 列标准差的最小值（远小于 z 分数的 1）", "sd_min", "论文 4.1 节"),
    ("q4_label_sd_max", 0.8585, "0.8585", "4.csv 列标准差的最大值", "sd_max", "论文 4.1 节"),
    ("q4_iii_vs_i_exact", 0.3776, "0.3776", "方案 III 与方案 I 的逐格档位完全一致率", "iii_vs_i_exact", "论文 4.5 节"),
    ("q4_iii_vs_i_within1", 0.83712, "0.83712", "方案 III 与方案 I 的档位相差 ≤1 档率", "iii_vs_i_within1", "论文 4.5 节"),
    ("q4_iii_fold_exact", 0.98776, "0.98776", "全样本 k* 与折内 k* 的逐格档位完全一致率", "iii_fold_exact", "论文 4.1 节"),
    ("q4_iii_fold_within1", 1.0, "1.0", "全样本 k* 与折内 k* 的档位相差 ≤1 档率", "iii_fold_within1", "论文 4.1 节"),
    ("q4_grade2_share", 0.15488, "0.1549", "4.csv 分级后 2 档占全部格子的比例", "grade2_share", "论文 4.4 节"),
    ("q4_grade3_share", 0.0248, "0.0248", "3 档占比", "grade3_share", "论文 4.4 节"),
    ("q4_grade4p_share", 0.00232, "0.0023", "4 档及以上占比（稀有档）", "grade4p_share", "论文 4.4 节"),
    ("q4_adj_i", 0.894, "0.894", "方案 I 标尺下的相邻一档中位（验证饱和机制的推论）", "adj_i_median", "论文 4.4 节"),
    ("q4_dms_absrho", 0.0879, "0.0879", "dms↔DMS 的 |Spearman|（赛题点名的通路）", "dms_absrho", "论文 4.6 节"),
    ("q4_dms_rank", 88, "88", "dms↔DMS 在 227 列中的筛选位次（进不了前 50）", "dms_rank", "论文 4.6 节"),
    ("q4_f1_baseline", 0.256158, "0.2562", "零信息基线的 macro-F1 中位（弱基线，须与模型的 0.3925 同时报）", "f1_baseline_median", "论文 4.4 节"),
]


def dump(d) -> str:
    return json.dumps(d, ensure_ascii=False, indent=2) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    raw = NUMBERS.read_text(encoding="utf-8")
    d = json.loads(raw)
    if dump(d) != raw:
        print("[FATAL] numbers.json 不能被 indent=2 + 换行逐字节复现，拒绝改写")
        return 1

    anchors = json.loads((ROOT / SRC).read_text(encoding="utf-8"))["登记锚点"]
    E = d["entries"]
    idx = {e["id"]: e for e in E}

    added = fixed = 0
    for pid, val, disp, meaning, key, used in SPEC:
        # 与锚点产物对账：登记的 value 必须等于产物里的值
        assert abs(float(anchors[key]) - float(val)) < 5e-12, f"{pid} 与产物不符：{anchors[key]} vs {val}"
        if pid in idx:
            old = idx[pid]
            if float(old["value"]) != float(val):
                print(f"[FAIL] {pid} 已存在且值不同：{old['value']} vs {val} —— 不改既有条目")
                return 1
            if old.get("used_in") != [used]:
                print(f"  [FIX] {pid}: used_in {old.get('used_in')} → {[used]}")
                old["used_in"] = [used]
                fixed += 1
            continue
        e = {
            "id": pid,
            "value": val,
            "display": disp,
            "meaning": meaning,
            "source_artifact": SRC,
            "json_path": "登记锚点." + key,
            "generated_by": GEN,
            "at": AT,
            "used_in": [used],
        }
        E.append(e)
        idx[pid] = e
        added += 1

    # 4.4 要引既有的三条分级占比：display 是百分数、正文写小数，故把 display 改成小数
    # （值不变，只改呈现位数；改后仍满足 round(value, 4) == 新写法）
    for pid, nd in [("q1_grade_share_0", "0.4159"), ("q1_grade_share_1", "0.4021"),
                    ("q1_grade_cover_0to2", "0.9729")]:
        if pid in idx and idx[pid].get("display") != nd:
            print(f"  [DISP] {pid}: {idx[pid].get('display')} → {nd}")
            idx[pid]["display"] = nd
            fixed += 1

    # 4.2 还要引既有的「231 化学列」条目：只补 used_in，不动值、不另立 id
    for pid, tag in [("q2_chem_cols_231", "论文 4.2 节")]:
        if pid in idx and tag not in (idx[pid].get("used_in") or []):
            idx[pid]["used_in"] = list(idx[pid].get("used_in") or []) + [tag]
            print(f"  [FIX] {pid}: used_in += {tag}")
            fixed += 1

    if added == 0 and fixed == 0:
        print(f"[SKIP] {len(SPEC)} 条均已登记，无需写入")
        return 0

    if a.check:
        print(f"[CHECK] 待新增 {added} 条、修 used_in {fixed} 条，未写盘")
        return 0

    n_before = len(E) - added
    fp = {e["id"]: e.get("value") for e in E}

    bak = NUMBERS.with_name(f".numbers.json.bak_{datetime.now():%Y%m%d_%H%M%S}")
    shutil.copy2(NUMBERS, bak)
    NUMBERS.write_text(dump(d), encoding="utf-8")

    d2 = json.loads(NUMBERS.read_text(encoding="utf-8"))
    E2 = d2["entries"]
    ids = [x["id"] for x in E2]
    assert len(ids) == len(set(ids)), "写后出现重复 id"
    assert len(E2) == n_before + added, f"条数异常 {len(E2)}"
    for x in E2:
        if x["id"] in fp and fp[x["id"]] is not None:
            assert x.get("value") == fp[x["id"]], f"{x['id']} 的 value 被改动"
    print(f"[WRITE] 新增 {added} 条、修 used_in {fixed} 条，{n_before} → {len(E2)}，value 指纹一致，备份 {bak.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
