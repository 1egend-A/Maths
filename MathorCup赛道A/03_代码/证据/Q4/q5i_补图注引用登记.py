#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""q5i · 补登 13 张图注进正文后新增的引用面

背景
  `q5h` 把 13 张图的**冻结图注**原样贴进正文后，`_校核引用.py` 反向报 10 个未登记小数。
  逐条查过：其中 7 个护照里已有条目（只是对账表缺行），3 个是真缺口。

处置（两条原则）
  1. **不因为图注难登就改图注**。图注是 T4.3 逐条审计过的冻结件，改字即作废那次审计。
     所以一律「让引用面适配图注」，不是反过来。
  2. **一个量一个 id**。已存在的量绝不新建 id，只补对账表行。真缺口才新建，且
     `meaning` 里必须写清它和谁同源。

本脚本做三件事
  A. `05-02` 的 `0.1434` → `0.143`：同一个 id（`t43_f51_absr`）在同一文件里出现了两种写法，
     而护照 `display` 是 `0.143`。按「display 是唯一写法」统一到 3 位，对账表那一行同步改。
  B. 追加 9 行对账（4 个文件：04-04 两条、05-02 一条、06-04 六条）。
  C. 新建 3 条护照：`t43_f51_sig_share_pct`（46.5，百分数口径）、
     `q3_thr_pmig_a`（0.30 判据 A 下限）、`q3_thr_dis_b`（0.60 判据 B 下限）。

安全措施
  - 写护照前断言 `json.dumps(indent=2)+"\\n"` 能**逐字节复现**原文，否则拒绝改写转人工；
  - 写前备份 `.numbers.json.bak_<ts>`；
  - 写后复查：条目数、无重复 id、**既有条目的 value 指纹逐条不变**；
  - 对账表按文本级追加（含 BOM 与 CRLF），不用 `csv.writer` 整体重写 —— 它是不可重建数据。

AI 辅助声明：WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-25）辅助生成；
全部数值由 `state/numbers.json` 与 `state/图件登记表.csv` 机读核对，无手抄。
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

COMP = Path(__file__).resolve().parents[2]
NUMBERS = COMP / "state" / "numbers.json"
ACC = COMP / "paper" / "_引用对账.csv"
GEN = "证据/Q4/q5i_补图注引用登记.py"

F52 = "paper/05-02-共表达图稠密性.md"
F44 = "paper/04-04-分级层.md"
F64 = "paper/06-04-迁移六路线.md"

# ---------------------------------------------------------------- A. 统一写法
# (文件, id, 旧写法, 新写法)
REWRITE = [(F52, "t43_f51_absr", "0.1434", "0.143")]

# ---------------------------------------------------------------- B. 追加对账行
# (文件, id, 写法, 说明)
APPEND = [
    (F44, "t43_f43_ii_qwk", "0.2793", "图 4-3 标尺 II 的 QWK 中位（该标尺 QWK 最高）"),
    (F44, "t43_f43_ii_acc", "0.3420", "图 4-3 标尺 II 的 acc 中位（该标尺 acc 最低）"),
    (F52, "t43_f51_sig_share_pct", "46.5", "图 5-1 图注：边密度的百分数表述（46.5% = 0.4648×100）"),
    (F64, "t43_f61_c14_min", "0.990", "图 6-1 图注：C1–C4 五折 p_mig 的最小值"),
    (F64, "t43_f61_pmig_top", "1.0", "图 6-1 图注：p_mig 上界（C2/C4 恒取）"),
    (F64, "t40c_c5_dia_r1", "0.384059", "图 6-2 图注：C5 的 Diacetyl 超阈比例（单线程）"),
    (F64, "t40c_c5_dia_r0", "0.417639", "图 6-2 图注：C5 的 Diacetyl 超阈比例（默认线程）"),
    (F64, "q3_thr_pmig_a", "0.30", "图 6-1 图注：判据 A 的 p_mig 下限"),
    (F64, "q3_thr_dis_b", "0.60", "图 6-1 图注：判据 B 的离散度比下限"),
]

# ---------------------------------------------------------------- C. 新建护照条目
# (id, value, display, meaning, source_artifact, json_path, used_in)
NEW = [
    ("t43_f51_sig_share_pct", 46.5, "46.5",
     "边密度的百分数表述 46.5%（源值为比例 0.46476134105610284，×100 后取 1 位）；"
     "与 t43_f51_sig_share 同源同量，图 5-1 图注用百分数写法，故单列一条以便逐字对账",
     "state/T4.3_图注数字.json", "", "论文 5.2 节（图 5-1 图注）"),
    ("q3_thr_pmig_a", 0.30, "0.30",
     "Q3 主判据 A 的 p_mig 下限（判据全文：η≥0.60 且 p_mig≥0.30，5 折中 ≥4 折成立）；"
     "正文按「三成」文字化，图 6-1 图注写 0.30",
     "state/model_plan.md", "", "论文 6.4 节（图 6-1 图注）"),
    ("q3_thr_dis_b", 0.60, "0.60",
     "Q3 主判据 B 的离散度比下限（迁移谱风格内逐维 sd / 真实 T 的 sd ≥0.60）；"
     "判据 A 的 η 下限也取 0.60，但属另一判据、不共用本 id",
     "state/model_plan.md", "", "论文 6.4 节（图 6-1 图注）"),
]


def decimals_of(s: str) -> int:
    return len(s.split(".")[1]) if "." in s else 0


def main() -> int:
    # ---------------- 护照：先做写前断言
    raw = NUMBERS.read_text(encoding="utf-8")
    d = json.loads(raw)
    if json.dumps(d, ensure_ascii=False, indent=2) + "\n" != raw:
        print("[FATAL] numbers.json 不能被 indent=2 + 换行逐字节复现，拒绝改写")
        return 1
    E = d["entries"]
    by = {e["id"]: e for e in E}
    fp_before = {e["id"]: e["value"] for e in E}
    n_before = len(E)

    # 新条目必须满足 round(value, k) == float(display)；已存在则核对后跳过（幂等）
    to_add = []
    for pid, val, disp, *_ in NEW:
        k = decimals_of(disp)
        assert round(float(val), k) == float(disp), f"{pid} 的 display 与 value 不自洽"
        if pid in by:
            e = by[pid]
            assert float(e["value"]) == float(val) and e["display"] == disp, \
                f"{pid} 已存在但值/写法不同（{e['value']}/{e['display']}），拒绝覆盖"
            print(f"[skip] 护照已有 {pid}（值/写法一致）")
            continue
        to_add.append((pid, val, disp, *_))

    # 追加行引用的 id 必须在护照里（含 3 条新条目）
    known = set(by) | {x[0] for x in NEW}
    for f, pid, disp, _ in APPEND:
        assert pid in known, f"{pid} 不在护照里"
        e = by.get(pid)
        if e:  # 既有条目：写法必须等于按该位数四舍五入
            k = decimals_of(disp)
            assert round(float(e["value"]), k) == float(disp), \
                f"{pid} 写 {disp} 与 value={e['value']} 不符"

    added = 0
    if to_add:
        at = datetime.now().astimezone().isoformat(timespec="seconds")
        bak = NUMBERS.with_name(f".numbers.json.bak_{datetime.now():%Y%m%d_%H%M%S}")
        shutil.copy2(NUMBERS, bak)
        for pid, val, disp, meaning, src, jp, used in to_add:
            E.append({
                "id": pid, "value": val, "display": disp, "meaning": meaning,
                "source_artifact": src, "json_path": jp, "generated_by": GEN,
                "at": at, "used_in": [used],
            })
            added += 1
        NUMBERS.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[护照] 写入 {added} 条，备份 {bak.name}")
    else:
        print("[护照] 无需新增（幂等）")

    # ---------------- 写后复查
    d2 = json.loads(NUMBERS.read_text(encoding="utf-8"))
    E2 = d2["entries"]
    ids2 = [e["id"] for e in E2]
    assert len(ids2) == len(set(ids2)), "写后出现重复 id"
    assert len(E2) == n_before + added, f"条目数 {len(E2)} ≠ {n_before}+{added}"
    for k, v in fp_before.items():
        got = next(e["value"] for e in E2 if e["id"] == k)
        assert got == v, f"{k} 的 value 被改动：{v} → {got}"
    tail = f"备份 {bak.name}" if added else "无新增、未写盘"
    print(f"[护照] {n_before} → {len(E2)}（新增 {added}），既有值指纹逐条一致，{tail}")

    # ---------------- 对账表：文本级改写（保留 BOM + CRLF）
    blob = ACC.read_bytes()
    assert blob.startswith(b"\xef\xbb\xbf"), "对账表应带 BOM"
    body = blob.decode("utf-8-sig")
    assert "\r\n" in body, "对账表应为 CRLF"
    lines = body.split("\r\n")
    assert "" not in lines[:-1], "对账表中段出现空行，拒绝改写"
    header = lines[0]
    assert header.startswith("文件,护照id,正文写法,说明"), header

    # A：改写写法（同 id 同文件只许一种写法）
    n_rw = 0
    for f, pid, old, new in REWRITE:
        hit_old = [i for i, ln in enumerate(lines)
                   if ln.startswith(f + "," + pid + "," + old + ",")]
        hit_new = [i for i, ln in enumerate(lines)
                   if ln.startswith(f + "," + pid + "," + new + ",")]
        if not hit_old and len(hit_new) == 1:
            print(f"[skip] {f} {pid} 已是 {new}")
            continue
        assert len(hit_old) == 1 and not hit_new, \
            f"{f} / {pid}: 旧写法命中 {len(hit_old)} 行、新写法 {len(hit_new)} 行"
        lines[hit_old[0]] = lines[hit_old[0]].replace(
            pid + "," + old + ",", pid + "," + new + ",", 1)
        n_rw += 1
        print(f"[改写] {f} {pid}: {old} → {new}")

    # B：追加（幂等：同 (文件,id,写法) 已存在则跳过）
    have = set()
    for ln in lines[1:]:
        p = ln.split(",")
        if len(p) >= 3:
            have.add((p[0], p[1], p[2]))
    n_add = 0
    for f, pid, disp, why in APPEND:
        if (f, pid, disp) in have:
            continue
        assert (f, pid, disp) not in have
        lines.insert(-1, f"{f},{pid},{disp},{why}")
        have.add((f, pid, disp))
        n_add += 1
    rows_after = len([l for l in lines[1:] if l.strip()])
    if n_rw or n_add:
        ACC.write_bytes(b"\xef\xbb\xbf" + "\r\n".join(lines).encode("utf-8"))
        print(f"[对账] 改写 {n_rw} 行、追加 {n_add} 行，现 {rows_after} 行")
    else:
        print(f"[对账] 无需改动（幂等），现 {rows_after} 行")

    # ---------------- 对账表写后复查：一个 (文件,id) 只能有一种写法
    seen: dict = {}
    for ln in lines[1:]:
        p = ln.split(",")
        if len(p) >= 3:
            seen.setdefault((p[0], p[1]), set()).add(p[2])
    multi = {k: v for k, v in seen.items() if len(v) > 1}
    assert not multi, f"仍有多写法：{multi}"
    print("[复查] 无 (文件,id) 多写法；BOM 与 CRLF 已保留")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
