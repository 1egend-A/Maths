# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""
q3q · 给 6.6 节要引用的三条 D4 量补 used_in（不改 value / display）

为什么不用 mmops set number：它是纯 append、不 upsert（mmops.py 的 entries.append），
对已有条目再 set 一次会产生 DUP_ID。故按 MEMORY 的纪律走「整体重写 + 逐字节可复现断言」。

安全措施：
  1. 写前断言 json.dumps(..., indent=2) + "\n" 能逐字节复现原文件（不能复现即拒绝改写）。
  2. 只改指定 id 的 used_in 字段，其余键原样保留；写前记录这三条的 value 指纹，写后逐条比对。
  3. 写后 json.load：条数不变、无重复 id。
  4. 幂等：已含「论文 6.6 节」则跳过，再跑应 0 改动。
  5. 先备份到 state/.numbers.json.bak_<时间戳>。

用法：
    python 证据/Q3/q3q_补used_in_66.py --check
    python 证据/Q3/q3q_补used_in_66.py
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NUMBERS = ROOT / "state" / "numbers.json"
TAG = "论文 6.6 节"
TARGETS = ["q36b_D4_corr", "q36b_D4_C5", "q36b_D4_C0"]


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

    entries = d["entries"]
    n_before = len(entries)
    fp_before = {e["id"]: e.get("value") for e in entries}

    todo = []
    for e in entries:
        if e["id"] in TARGETS and TAG not in (e.get("used_in") or []):
            todo.append(e)

    if not todo:
        print(f"[SKIP] 三条均已含「{TAG}」，无需改动（共 {n_before} 条）")
        return 0

    for e in todo:
        old = list(e.get("used_in") or [])
        e["used_in"] = [TAG] + old
        print(f"  {e['id']}: {old} → {e['used_in']}")

    if a.check:
        print(f"[CHECK] 待改 {len(todo)} 条，未写盘")
        return 0

    # 备份
    bak = NUMBERS.with_name(f".numbers.json.bak_{__import__('datetime').datetime.now():%Y%m%d_%H%M%S}")
    shutil.copy2(NUMBERS, bak)

    NUMBERS.write_text(dump(d), encoding="utf-8")

    # 复核
    d2 = json.loads(NUMBERS.read_text(encoding="utf-8"))
    e2 = d2["entries"]
    assert len(e2) == n_before, f"条数变化 {n_before} → {len(e2)}"
    ids = [x["id"] for x in e2]
    assert len(ids) == len(set(ids)), "写后出现重复 id"
    for x in e2:
        if x["id"] in fp_before:
            assert x.get("value") == fp_before[x["id"]], f"{x['id']} 的 value 被改动"
    print(f"[WRITE] 改 {len(todo)} 条，条数 {n_before} 不变，value 指纹全部一致，备份 {bak.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
