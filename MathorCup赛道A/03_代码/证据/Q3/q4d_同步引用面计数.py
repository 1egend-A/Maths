# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""
同步「引用面计数」到护照（t40b_ref_*）

为什么需要这个脚本：`t40b_ref_*` 登记的是**引用面的统计量**（条数、章节分布、许可分布）。
引用面本身由 `q4c_A1定性与引用面.py` 从护照的 `used_in` 现算，所以**每次往护照里补登
带「论文」标签的条目，这 8 个计数就会失效**。手改容易漏、漏了 reconcile 会报
VALUE_MISMATCH（8 条），因此做成幂等同步：
  产物现值 → 与护照比对 → 只更新不一致的那几条（删旧 + 追加），其余不动。

删除用「dump 能逐字节复现原文件」这一性质做保险：不能复现就拒绝改（防止把格式改坏）。
追加走 `mmops set number`（它是 append-only，故必须先删后加）。

用法：python 证据/Q3/q4d_同步引用面计数.py [--dry]
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NUMBERS = ROOT / "state" / "numbers.json"
PRODUCT = ROOT / "state" / "T4.0b_汇总.json"
# mmops 是比赛工作区自带的质量工具，**不在支撑包内**：路径可用环境变量 MMOPS_PY 覆盖。
# --root 必须是**工作区根**（工具自己拼 root/competitions/<id>，给比赛目录会 COMP_NOT_FOUND），
# 所以向上找「含 competitions/<本比赛> 的目录」，不写死盘符也不写死层级。
def _workspace_root(comp: Path) -> Path:
    for p in comp.parents:
        if (p / "competitions" / comp.name).is_dir():
            return p
    return comp.parent


WORKSPACE = Path(os.environ.get("MM_ROOT", str(_workspace_root(ROOT))))
MMOPS = Path(os.environ.get("MMOPS_PY",
                            str(WORKSPACE / ".workbuddy/skills/mm-contest-ops/scripts/mmops.py")))
PY = sys.executable
COMP = ROOT.name
if not MMOPS.is_file():
    sys.exit(f"[FATAL] 找不到 mmops（外部质量工具，不在支撑包内）：{MMOPS}\n"
             f"        用环境变量 MMOPS_PY 指向 mmops.py 后重跑；本脚本只同步引用面计数，不参与建模。")

# id -> 产物里的路径（都是整数计数）
MAP = {
    "t40b_ref_total": "引用面条数",
    "t40b_ref_ch4": "章节分布.4",
    "t40b_ref_ch5": "章节分布.5",
    "t40b_ref_ch6": "章节分布.6",
    "t40b_ref_a1": "许可计数.A1",
    "t40b_ref_a2": "许可计数.A2",
    "t40b_ref_a3": "许可计数.A3",
    "t40b_ref_a4": "许可计数.A4",
    "t40b_ref_a4inh": "许可计数.A4继承",
    "t40b_ref_eq_a3": "许可计数.等价A3",
    "t40b_ref_method": "许可计数.方法学",
}


def dig(doc, path):
    cur = doc
    for k in path.split("."):
        cur = cur[k]
    return cur


def main() -> int:
    dry = "--dry" in sys.argv
    raw = NUMBERS.read_text(encoding="utf-8")
    doc = json.loads(raw)
    if json.dumps(doc, ensure_ascii=False, indent=2) + "\n" != raw:
        print("[FATAL] numbers.json 不能按 indent=2 逐字节复现，拒绝改写（先查谁动过格式）")
        return 1
    prod = json.loads(PRODUCT.read_text(encoding="utf-8"))

    by_id = {e["id"]: e for e in doc["entries"]}
    todo = []
    for nid, jp in MAP.items():
        e = by_id.get(nid)
        if e is None:
            print(f"[SKIP] 护照里没有 {nid}")
            continue
        new = dig(prod, jp)
        old = e["value"]
        flag = "" if abs(float(old) - float(new)) < 1e-12 else "  ← 需更新"
        print(f"{nid:18} {old} → {new}{flag}")
        if flag:
            todo.append((nid, new, e))

    if not todo:
        print("\n全部一致，无需改动")
        return 0
    if dry:
        print(f"\n[dry] 待更新 {len(todo)} 条")
        return 0

    drop = {nid for nid, _, _ in todo}
    doc["entries"] = [e for e in doc["entries"] if e["id"] not in drop]
    NUMBERS.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n已移除 {len(drop)} 条旧值，开始按产物重登")

    for nid, new, e in todo:
        cmd = [PY, str(MMOPS), "--root", str(WORKSPACE), "set", COMP, "number", nid,
               "--value", str(new), "--json-value", "--display", str(new),
               "--meaning", e["meaning"], "--source", e["source_artifact"],
               "--json-path", e.get("json_path", ""),
               "--generated-by", e.get("generated_by", "")]
        for u in e.get("used_in", []):
            cmd += ["--used-in", u]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            print(f"[FAIL] {nid}: {r.stdout} {r.stderr}")
            return 1
        print(f"[ok] {nid} = {new}")

    d2 = json.loads(NUMBERS.read_text(encoding="utf-8"))
    ids = [x["id"] for x in d2["entries"]]
    print(f"\n护照 {len(ids)} 条，重复 id：{[i for i in set(ids) if ids.count(i) > 1] or '无'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
