# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""
q3r · 把 6.1 / 6.4 两节已写出但未登记的数字补进 paper/_引用对账.csv

背景：6.1–6.5 成文时只写了正文，对账表只登记了 6.5 的两条 ⇒ `_校核引用.py` 的反向
检查报了 37 个「未登记小数」。这些数**在护照里本来就有**（上一轮的取数脚本已登记），
缺的只是「正文写法 ↔ 护照 id」这一层映射。故本脚本只补对账表，不动 numbers.json。

口径：
  * 同值多 id 时，选 **display 与正文写法完全一致** 的那一条 —— 反向扫描不认近似，
    只有写法逐字符相同才算已登记。
  * 幂等 upsert：键 (文件, 护照id)；已存在且写法不同则更新。
  * 写前预检 id 存在 + round(value,k)==写法，任一不过即退出码 1。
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

F61 = "paper/06-01-底座诊断.md"
F64 = "paper/06-04-迁移六路线.md"

SPEC = [
    # ---- 6.1 底座诊断（8 条）
    (F61, "q3_base_silhouette_k2", "0.5061", "全样本 K=2 轮廓系数（假信号的来源）"),
    (F61, "q3_base_silhouette_k3", "0.1267", "全样本 K=3 轮廓系数（K=2 之后的断崖）"),
    (F61, "q3_perm_null_silhouette_k2", "0.0201", "逐特征独立置换后的 K=2 轮廓（噪声底）"),
    (F61, "q3_body_silhouette_k2", "0.0646", "剔除 6 只后主体的 K=2 轮廓"),
    (F61, "q3_body_silhouette_best", "0.0692", "剔除 6 只后主体的最优 K 轮廓"),
    (F61, "q3_base_rand_mean", "0.3009", "随机剔 6 点零模型的轮廓均值（200 次）"),
    (F61, "q3_base_rand_min", "0.0721", "随机剔 6 点零模型的轮廓最小值（200 次）"),
    (F61, "q3_base_minor_maxz", "9.0709", "小簇 6 只逐点最大绝对 z 值的中位"),
    # ---- 6.4 迁移六路线（29 条）
    (F64, "q3_tr_recall_T", "0.3333", "判别器对真实 Tripel 的召回率中位（η 的分母）"),
    (F64, "t40c_pmig_r1", "0.971154", "R1：C5 的 p_mig 中位"),
    (F64, "t40c_pmig_r0", "0.966346", "默认线程：C5 的 p_mig 中位（表 6-4-2 对照列）"),
    (F64, "q3_tr_pmig_c5_real", "0.7778", "真实 Tripel 被判回 Tripel 的比例"),
    (F64, "t40c_dis_r1", "0.988918", "R1：C5 的离散度比中位"),
    (F64, "t40c_dis_r0", "0.985443", "默认线程：C5 的离散度比中位（表 6-4-2 对照列）"),
    (F64, "q3_tr_div_c0_r1", "0.769068", "R1：C0（不迁移）的离散度比中位"),
    (F64, "q3_tr_div_c1_r1", "0.368242", "R1：C1 的离散度比中位"),
    (F64, "q3_tr_div_c2_r1", "0.367728", "R1：C2 的离散度比中位"),
    (F64, "q3_tr_div_c3_r1", "0.366625", "R1：C3 的离散度比中位"),
    (F64, "q3_tr_div_c4_r1", "0.292439", "R1：C4 的离散度比中位（最低）"),
    (F64, "q3_tr_k_c5_r1", "2.654933", "R1：C5 的尺度校准倍数 k 均值"),
    (F64, "q3_tr_k_c5", "2.668319", "默认线程：C5 的 k 均值（表 6-4-2 对照列）"),
    (F64, "q3_tr_mmd_c0_r1", "0.250249", "R1：C0 与真实 T 的 MMD²"),
    (F64, "q3_tr_mmd_c0", "0.250353", "默认线程：C0 与真实 T 的 MMD²（对照列）"),
    (F64, "q3_tr_mmd_c5_r1", "0.018713", "R1：C5 与真实 T 的 MMD²"),
    (F64, "q3_tr_mmd_c5", "0.020011", "默认线程：C5 与真实 T 的 MMD²（对照列）"),
    (F64, "q3_tr_mmd_ref", "0.015864", "同分布参照：真实留出 T vs 真实训练 T"),
    (F64, "t40c_dis_abs", "0.005147", "六条路线离散度比的最大绝对位移（跨线程）"),
    (F64, "t40c_anchor_abs", "0.033580", "缺陷粗筛 28 格的最大绝对位移（跨线程）"),
    (F64, "q3_tr_destyle_drop", "0.014354", "C3−C2 的 η 差（两折各低此值，中位为 0）"),
    (F64, "q3_tr_c5_dms_fix", "0.9751", "C5 的 DMS 超阈率（订正口径）"),
    (F64, "q3_tr_true_dms_fix", "0.8929", "真实 T 的 DMS 超阈率（订正口径）"),
    (F64, "q3_tr_over_dms", "0.082207", "DMS 越界量（C5 − 上界）"),
    (F64, "q3_tr_c5_x4vg_fix", "0.0029", "C5 的 4-VG 超阈率（订正口径）"),
    (F64, "q3_tr_c5_diac_fix", "0.3850", "C5 的双乙酰超阈率（订正口径）"),
    (F64, "q3_tr_true_diac_fix", "0.4644", "真实 T 的双乙酰超阈率（订正口径）"),
    (F64, "q3_tr_c5_t2n_fix", "0.0689", "C5 的 t2n 超阈率（订正口径）"),
    (F64, "q3_tr_true_t2n_fix", "0.1075", "真实 T 的 t2n 超阈率（订正口径）"),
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
    for e in json.loads(NUMBERS.read_text(encoding="utf-8"))["entries"]:
        if e["id"] in passport:
            raise SystemExit(f"[FATAL] 护照重复 id：{e['id']}")
        passport[e["id"]] = e

    errs = []
    for f, pid, disp, _ in SPEC:
        e = passport.get(pid)
        if e is None:
            errs.append(f"{pid}: 护照无此 id")
            continue
        k = decimals(disp)
        want = round(float(e["value"]), k) if k > 0 else float(round(float(e["value"])))
        if abs(want - float(norm(disp))) > 5e-13:
            errs.append(f"{pid}: 写法 {disp} 与 value {e['value']} 不符（应为 {want}）")
        # display 与正文写法不一致时提示（不阻断，但要求人工确认是有意的）
        if norm(e.get("display", "")) != norm(disp):
            print(f"[note] {pid}: 护照 display={e.get('display')!r}，正文写 {disp!r}")
    if errs:
        print("[FAIL] 预检未过，不写盘：")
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
        print(f"[SKIP] 均已登记且写法一致（表内 {before} 行）")
        return 0

    # 同 id 同文件只许一种写法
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
