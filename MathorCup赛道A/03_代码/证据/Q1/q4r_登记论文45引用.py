# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""
q4r · 把 4.5 节的引用登记进 paper/_引用对账.csv（幂等 upsert）

与 q4p / q4q 同构。4.5 有两类引用来源，已在本节头注释里声明：
  * t43_f43_*      —— 逐值继承（与图 4-4-3 同源，A4 口径）
  * q4_iii_vs_i_* / q4_iii_fold_* / q4_adj_i —— 全样本真值逐格比对，不经 CVAE（等价 A3）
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

F45 = "paper/04-05-标尺敏感性.md"

M = "\u2212"

SPEC = [
    (F45, "t43_f43_iii_full_acc", "0.6260", "标尺 III（主口径）acc 中位"),
    (F45, "t43_f43_iii_full_qwk", "0.2280", "标尺 III（主口径）QWK 中位"),
    (F45, "t43_f43_ii_acc", "0.3420", "标尺 II acc 中位（QWK 最高但 acc 掉半）"),
    (F45, "t43_f43_ii_qwk", "0.2793", "标尺 II QWK 中位（六种标尺中最高）"),
    (F45, "q1_grade_cover_0to2", "0.9729", "0–2 三档覆盖率（acc 被众数档喂饱的原因）"),
    (F45, "q4_iii_vs_i_exact", "0.3776", "III 与 I 两套档位的逐格完全一致率"),
    (F45, "q4_iii_vs_i_within1", "0.83712", "III 与 I 的逐格相差 ≤1 档率"),
    (F45, "q1_adj_median", "0.9900", "相邻一档准确率中位（标尺 III 下饱和）"),
    (F45, "q4_adj_i", "0.894", "方案 I 标尺下的相邻一档中位（饱和消失）"),
    (F45, "q4_iii_fold_exact", "0.98776", "折内标尺与全样本标尺的档位完全一致率"),
    (F45, "q4_iii_fold_within1", "1.0", "折内标尺与全样本标尺的相差 ≤1 档率"),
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
