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

F43 = "paper/04-03-逐维可预测性.md"
F44 = "paper/04-04-分级层.md"

M = "\u2212"  # 真减号

SPEC = [
    (F43, "q1_rho_median", "0.3825", "50 维 Spearman ρ 中位"),
    (F43, "q36_pred28", "28", "可预测维数（ρ 的 bootstrap 下界明显高于 0）"),
    (F43, "q36_unc22", "22", "不确定维数（区间跨 0）"),
    (F43, "q1_r2_median", "0.1438", "逐维 R² 中位"),
    (F43, "q1_rmse_grade_median", "0.4568", "档位 RMSE 中位（u/k* 口径）"),
    (F43, "q1_rmse_grade_baseline", "0.5147", "档位 RMSE 的零信息基线中位"),
    (F43, "q1_rmse_improve_median", "0.0363", "档位 RMSE 相对基线的改善中位"),
    (F43, "q1_r2_neg_dims", "2", "R² 为负的维数（同维 RMSE 亦劣于基线）"),
    (F43, "q36_kstar", "1.073483", "档宽 k*（档位 RMSE 的换算分母）"),
    (F43, "q4_span_max", "6.4409", "全表单维最大跨度（定义 k* 的分子）"),
    (F44, "q1_acc_median", "0.6260", "分级层 acc 中位"),
    (F44, "q1_acc_baseline_median", "0.6200", "acc 的众数档基线中位"),
    (F44, "q1_qwk_median", "0.2280", "二次加权 κ 中位（基线 0）"),
    (F44, "q1_f1_macro_median", "0.3925", "macro-F1 中位"),
    (F44, "q4_f1_baseline", "0.2562", "macro-F1 的众数档基线中位（弱基线）"),
    (F44, "q1_adj_median", "0.9900", "相邻一档准确率中位"),
    (F44, "q1_adj_baseline", "0.9760", "相邻一档的基线中位"),
    (F44, "q1_adj_diff", "0.0120", "相邻一档的中位差"),
    (F44, "q1_adj_better_dims", "35", "相邻一档优于基线的维数"),
    (F44, "q1_grade_share_0", "0.4159", "0 档占比"),
    (F44, "q1_grade_share_1", "0.4021", "1 档占比"),
    (F44, "q1_grade_cover_0to2", "0.9729", "0–2 三档覆盖率"),
    (F44, "q4_grade2_share", "0.1549", "2 档占比"),
    (F44, "q4_grade3_share", "0.0248", "3 档占比"),
    (F44, "q4_grade4p_share", "0.0023", "4 档及以上占比"),
    (F44, "q4_adj_i", "0.894", "方案 I 标尺下的相邻一档中位（饱和机制的验证）"),
    (F44, "q4_span_max", "6.4409", "全表单维最大跨度（档宽定义的分子）"),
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
