# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""
q3p · 把 6.6 节（感官画像保真）的引用登记进 paper/_引用对账.csv

设计要点：
  * 幂等 upsert：以 (文件, 护照id) 为键，已存在则跳过，不重复追加。
  * 写前预检：id 必须在护照里；写法必须满足 round(value, 写法位数) == 写法。
    任一不满足即退出码 1，不写盘 —— 防止「先写表、后发现问题」。
  * 只改对账表，不改 numbers.json、不改正文。
  * 串行执行（不并行），避免「并发读-改-写丢条目」。

用法：
    python 证据/Q3/q3p_登记论文66引用.py            # 写入
    python 证据/Q3/q3p_登记论文66引用.py --check    # 只预检不写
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
DOC = "paper/06-06-画像保真与度量局限.md"

# (护照 id, 正文写法, 说明)
SPEC = [
    ("q36_p1_R", "0.061973", "P1 主判据：C5 与真实 T 的画像距离比"),
    ("q36_p1_lo", "0.057037", "P1 的 95% CI 下界"),
    ("q36_p1_hi", "0.150434", "P1 的 95% CI 上界"),
    ("q36_p1_DC5", "0.059949", "D(C5, 真实T)"),
    ("q36_p1_DC0", "0.968535", "D(C0, 真实T)"),
    ("q36_p0_Dobs", "0.964417", "P0 功效：真实两风格的画像距离"),
    ("q36_p0_q95", "0.341838", "P0 置换零分布 95 分位"),
    ("q36_p0_med", "0.152529", "P0 置换零分布中位"),
    ("q36_p0_p", "0.0", "P0 置换检验 p 值（1000 次无一次达到）"),
    ("q36b_D4_corr", "0.999182", "D4：R 与化学均值标准化欧氏距离的秩相关"),
    ("q36b_D4_C5", "0.237838", "D4：C5 的化学均值标准化距离"),
    ("q36b_D4_C0", "0.676051", "D4：C0 的化学均值标准化距离"),
    ("q36b_D2_J1", "0.886682", "二阶：画像空间离散度比，J1 中位"),
    ("q36b_D2_50", "0.761153", "二阶：画像空间离散度比，50 维中位"),
    ("q36_sens_J2", "0.089133", "敏感性：J2（全部 50 维）的 R"),
    ("q36_sens_J3", "0.217743", "敏感性：J3（不确定 22 维）的 R，只披露"),
    ("q36_sens_C0gen", "0.061929", "敏感性：C0 只取 200 条生成样本时的 R"),
    ("q36_rs_med", "0.781", "13 风格同侪轨 R_s 中位"),
    ("q36_rs_min", "0.6828", "13 风格同侪轨 R_s 最小值"),
    ("q36_rs_max", "0.8338", "13 风格同侪轨 R_s 最大值"),
    ("q36_p1b_Rabs", "0.944182", "绝对标定：C5 抽 14 条与真实半数的比"),
    ("q36_p1b_Dhalf", "0.120183", "绝对标定：真实 Tripel 两半之间的距离"),
    ("q36_band_hit", "50", "档位命中维数"),
    ("q36_dims", "50", "感官维度总数"),
    ("q36_J1_dim", "28", "J1（可预测子集）维数"),
    ("q36_J3_dim", "22", "J3（不确定子集）维数"),
    ("q36_kstar", "1.073483", "0–6 标尺的换算常数 k*（档宽）"),
    ("t43_f65_dmax", "0", "F6_5：档位差最大绝对值"),
    ("t43_f65_ymax", "0.161", "F6_5：标准化连续偏差最大值"),
    ("t43_f65_ymed", "0.048", "F6_5：标准化连续偏差中位"),
    ("t43_f65_rho", "\u22120.0024", "F6_5：偏差与可预测性的秩相关"),
    ("t43_f65_p", "0.99", "F6_5：该秩相关的 p 值"),
]


def norm(s: str) -> str:
    return s.strip().replace("\u2212", "-").lstrip("+")


def decimals(s: str) -> int:
    s = norm(s)
    return len(s.split(".")[1]) if "." in s else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    passport = {}
    ent = json.loads(NUMBERS.read_text(encoding="utf-8"))["entries"]
    for e in ent:
        if e["id"] in passport:
            raise SystemExit(f"[FATAL] 护照重复 id：{e['id']}")
        passport[e["id"]] = e

    # 预检
    errs = []
    for pid, disp, _ in SPEC:
        e = passport.get(pid)
        if e is None:
            errs.append(f"{pid}: 护照无此 id")
            continue
        k = decimals(disp)
        want = round(float(e["value"]), k) if k > 0 else float(round(float(e["value"])))
        got = float(norm(disp))
        if abs(want - got) > 5e-13:
            errs.append(f"{pid}: 写法 {disp} 与 value {e['value']} 不符（应为 {want}）")
        if "6.6" not in str(e.get("used_in", "")):
            errs.append(f"{pid}: used_in 未标 6.6 节（{e.get('used_in')}）")
    if errs:
        print("[FAIL] 预检未过，不写盘：")
        for x in errs:
            print("   ", x)
        return 1
    print(f"[OK] 预检 {len(SPEC)} 条全部通过（id 存在 / 写法与 value 一致 / used_in 含 6.6）")

    if a.check:
        return 0

    # 读现有表（保留 BOM 处理与列序）
    with RECON.open(encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        header = rd.fieldnames
        rows = list(rd)
    before = len(rows)

    have = {(r["文件"].strip(), r["护照id"].strip()): r for r in rows}
    added = updated = 0
    for pid, disp, note in SPEC:
        old = have.get((DOC, pid))
        if old is None:
            rows.append({"文件": DOC, "护照id": pid, "正文写法": disp, "说明": note})
            added += 1
        elif norm(old["正文写法"]) != norm(disp) or old["正文写法"] != disp:
            # 写法更新（例如减号字符不一致）：同 id 同文件只许一种写法，直接改这一行
            print(f"  [UPD] {pid}: {old['正文写法']!r} → {disp!r}")
            old["正文写法"] = disp
            old["说明"] = note
            updated += 1

    if added == 0 and updated == 0:
        print(f"[SKIP] {len(SPEC)} 条均已登记且写法一致（表内 {before} 行），无需写入")
        return 0

    # 校验：同一 id 在同一文件只有一种写法
    seen = {}
    for r in rows:
        if r["文件"].strip() != DOC:
            continue
        seen.setdefault(r["护照id"].strip(), set()).add(norm(r["正文写法"]))
    multi = {k: v for k, v in seen.items() if len(v) > 1}
    if multi:
        print(f"[FAIL] 同一 id 多写法：{multi}")
        return 1

    # 原子写：先写临时文件再替换
    tmp = RECON.with_suffix(".csv.tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(RECON)

    print(f"[WRITE] 新增 {added} 行、更新 {updated} 行，表内 {before} → {len(rows)} 行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
