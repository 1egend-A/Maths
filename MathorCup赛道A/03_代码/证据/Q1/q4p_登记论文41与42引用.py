# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""
q4p · 把 4.1 / 4.2 两节的引用登记进 paper/_引用对账.csv（幂等 upsert）

与 q3p / q3r 同构，区别只是 SPEC 换成本章的两节。写前预检：
  * id 必须在护照里；
  * round(value, 写法位数) == 写法（负数用真减号 U+2212，与表内既有负数行一致）。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECON = ROOT / "paper" / "_引用对账.csv"
NUMBERS = ROOT / "state" / "numbers.json"

F41 = "paper/04-01-标签的实质.md"
F42 = "paper/04-02-混量纲与缺失.md"

M = "\u2212"  # 真减号

SPEC = [
    (F41, "q4_label_neg_share", "0.6094", "4.csv 负值格占比（per-taster 标准化的签名）"),
    (F41, "q4_label_sd_min", "0.3697", "4.csv 列标准差最小值"),
    (F41, "q4_label_sd_max", "0.8585", "4.csv 列标准差最大值"),
    (F41, "q36_u_min", "-2.150729", "4.csv 全表最小值（正文写于行内公式，故用 ASCII 减号）"),
    (F41, "q36_u_max", "6.172383", "4.csv 全表最大值"),
    (F41, "q4_span_max", "6.4409", "全表单维最大跨度（clove）"),
    (F41, "q36_kstar", "1.073483", "档宽 k*（= 6.4409/6）"),
    (F41, "q4_kstar_fold_min", "0.802329", "k* 的折内估计下界"),
    (F41, "q4_iii_fold_exact", "0.98776", "全样本 k* vs 折内 k*：档位完全一致率"),
    (F41, "q4_iii_fold_within1", "1.0", "全样本 k* vs 折内 k*：相差 ≤1 档率"),
    (F41, "q4_iii_vs_i_exact", "0.3776", "方案 III vs 方案 I：档位完全一致率"),
    (F41, "q4_iii_vs_i_within1", "0.83712", "方案 III vs 方案 I：相差 ≤1 档率"),
    (F42, "q2_chem_cols_231", "231", "化学列总数"),
    (F42, "q4_chem_neg_cols", "175", "含负值的化学列数"),
    (F42, "q4_dim_a_log10", "37", "A 组列数（log10 浓度）"),
    (F42, "q4_dim_b_linear", "33", "B 组列数（线性 GC-MS 定量）"),
    (F42, "q4_dim_c_area", "157", "C 组列数（log10 峰面积）"),
    (F42, "q4_dim_d_derived", "4", "D 组列数（log10 派生聚合）"),
    (F42, "q4_chem_miss_cells", "73", "缺失格数"),
    (F42, "q4_chem_miss_cols", "9", "含缺失列数"),
    (F42, "q4_dl_fill_cols", "142", "共用同一代填值的列数"),
    (F42, "q4_dl_fill_cells", "6807", "代填格数"),
    (F42, "q4_dl_fill_log", M + "1.81781854", "代填值（对数域）"),
    (F42, "q4_dl_fill_linear", "0.015212", "代填值对应的线性浓度"),
]


def norm(s: str) -> str:
    return s.strip().replace(M, "-").lstrip("+")


def decimals(s: str) -> int:
    s = norm(s)
    return len(s.split(".")[1]) if "." in s else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    pass_ = {}
    for e in json.loads(NUMBERS.read_text(encoding="utf-8"))["entries"]:
        pass_[e["id"]] = e

    errs = []
    for f, pid, disp, _ in SPEC:
        e = pass_.get(pid)
        if e is None:
            errs.append(f"{pid}: 护照无此 id")
            continue
        k = decimals(disp)
        want = round(float(e["value"]), k) if k > 0 else float(round(float(e["value"])))
        if abs(want - float(norm(disp))) > 5e-13:
            errs.append(f"{pid}: 写法 {disp} 与 value {e['value']} 不符（应为 {want}）")
    if errs:
        print("[FAIL] 预检未过：")
        for x in errs:
            print("   ", x)
        return 1
    print(f"[OK] 预检 {len(SPEC)} 条通过")
    if a.check:
        return 0

    with RECON.open(encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        header = rd.fieldnames
        rows = list(rd)
    before = len(rows)
    idx = {(r["文件"].strip(), r["护照id"].strip()): r for r in rows}

    added = updated = 0
    for f, pid, disp, note in SPEC:
        old = idx.get((f, pid))
        if old is None:
            r = {"文件": f, "护照id": pid, "正文写法": disp, "说明": note}
            rows.append(r)
            idx[(f, pid)] = r
            added += 1
        elif old["正文写法"] != disp:
            print(f"  [UPD] {f} {pid}: {old['正文写法']!r} → {disp!r}")
            old["正文写法"] = disp
            updated += 1
    if added == 0 and updated == 0:
        print(f"[SKIP] 均已登记（表内 {before} 行）")
        return 0

    seen = {}
    for r in rows:
        seen.setdefault((r["文件"].strip(), r["护照id"].strip()), set()).add(norm(r["正文写法"]))
    multi = {k: v for k, v in seen.items() if len(v) > 1}
    if multi:
        print(f"[FAIL] 同一 id 多写法：{multi}")
        return 1

    tmp = RECON.with_suffix(".csv.tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(RECON)
    print(f"[WRITE] 新增 {added}、更新 {updated}，表内 {before} → {len(rows)} 行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
