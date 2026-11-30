# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""
q4t · 把 4.6 节的引用登记进 paper/_引用对账.csv（幂等 upsert）

4.6 的引用面比以前大：六条通路的系数与入选列内排名、四条反例的读数、
Top-5 构成分析的分母与通用预测子维数、阴性对照的三个读数。
来源许可见该节头注释（q1j 与其阴性对照均为等价 A3）。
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

F46 = "paper/04-06-化学可解释性.md"

M = "\u2212"

SPEC = [
    (F46, "q1_chem_full_folds", "6", "25 折全入选且符号 100% 一致的通路数"),
    (F46, "q1_chem_path_ok", "7/10", "10 条待验通路中方向符合的条数"),
    (F46, "q1_chem_l1_ok", "6/7", "L1（同物异名/同名）通路中方向符合的条数"),

    # 六条全折入选通路：系数 + 入选列内排名
    (F46, "q1_chem_x4vg_w", "+0.3184", "X4VG 对 X4vg 维的平均系数"),
    (F46, "q1_chem_x4vg_rank", "2/89", "X4VG 系数在入选列内的排名/入选列数"),
    (F46, "q4_chem_w_acetic", "+0.3039", "乙酸对 acetic 维的平均系数"),
    (F46, "q4_chem_rank_acetic", "3/91", "乙酸系数在入选列内的排名/入选列数"),
    (F46, "q4_chem_w_lactic", "+0.2746", "乳酸对 lactic 维的平均系数"),
    (F46, "q4_chem_rank_lactic", "2/80", "乳酸系数在入选列内的排名/入选列数"),
    (F46, "q4_chem_w_ethac", "+0.0527", "乙酸乙酯对 A_esters_ethac 维的平均系数"),
    (F46, "q4_chem_rank_ethac", "5/93", "乙酸乙酯系数在入选列内的排名/入选列数"),
    (F46, "q4_chem_w_isoaa", "+0.0507", "乙酸异戊酯对 A_esters_isoaa 维的平均系数"),
    (F46, "q4_chem_rank_isoaa", "12/126", "乙酸异戊酯系数在入选列内的排名/入选列数"),
    (F46, "q4_chem_w_citronellol", "+0.0388", "香茅醇对 A_hops_citrus 维的平均系数"),
    (F46, "q4_chem_rank_citronellol", "4/94", "香茅醇系数在入选列内的排名/入选列数"),

    # 反例：dms 与 diacetyl
    (F46, "q4_dms_absrho", "0.0879", "dms↔DMS 的筛选 |Spearman|（赛题点名通路）"),
    (F46, "q4_dms_rank", "88", "dms↔DMS 在 227 列中的筛选位次"),
    (F46, "q2_pool_all_227", "227", "筛选阶段的候选列总数（227 列全变量池）"),
    (F46, "q4_chem_dms_folds", "2", "dms↔DMS 在 25 折中入选的折数"),
    (F46, "q4_chem_w_diacetyl", "\u22120.0033", "2,3-丁二酮对 diacetyl 维的平均系数（方向相反）"),

    # Top-5 构成
    (F46, "q1_chem_noncompound", "0.532", "250 个 Top-5 位置中非化合物列的占比"),
    (F46, "q4_chem_top5_slots", "250", "50 维 Top-5 的位置总数"),
    (F46, "q4_chem_top5_compound", "117", "Top-5 位置中可核验为具体化合物的个数"),
    (F46, "q4_chem_top5_unit", "49", "Top-5 位置中带单位指标的个数"),
    (F46, "q4_chem_top5_overall", "84", "Top-5 位置中整体指标的个数"),
    (F46, "q4_chem_kcal_dims", "38", "kcalperc 进入 Top-5 的感官维数"),
    (F46, "q4_chem_ph_dims", "35", "pH 进入 Top-5 的感官维数"),
    (F46, "q4_chem_generic_slots", "73", "两个通用预测子合计占据的位置数"),
    (F46, "q4_chem_generic_share", "0.292", "两个通用预测子占 250 个位置的比例"),

    # 阴性对照
    (F46, "q4_chem_neg_path_ok", "2/10", "阴性对照下方向符合的通路数"),
    (F46, "q4_chem_neg_full_folds", "0", "阴性对照下 25 折全入选的通路数（真实为 6）"),
    (F46, "q4_chem_folds_total", "25", "折总数（5 折 × 5 重复）"),
]


def norm(s: str) -> str:
    return s.strip().replace(M, "-").lstrip("+")


def decimals(s: str) -> int:
    s = norm(s)
    if "/" in s:
        s = s.split("/")[0]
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
        num = disp.split("/")[0]
        k = decimals(disp)
        want = round(float(e["value"]), k) if k > 0 else float(round(float(e["value"])))
        if abs(want - float(norm(num))) > 5e-13:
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
