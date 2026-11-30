#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T4.4 补 AI 声明（规定第 ⑦ 条）：把入包范围内缺要素/无声明的脚本补齐

为什么要有这一步
  规定第 ⑦ 条要求每个 `.py` 文件头注明「工具名/版本/机构/日期」。
  T4.4 自检把入包范围逐文件扫了一遍，仍有 46 个缺要素/无声明。
  本脚本只改**文件头声明**，不动任何计算逻辑；每处改动落一行清单，
  可逐条回查。

分组依据（不臆造模型版本）
  - Q1 / S2 / Q2a（2026-10-23）：WorkBuddy（DeepSeek-V4-Flash）
  - Q2b–Q2g（2026-10-24 上午）：WorkBuddy（DeepSeek-V4-Flash）
  - Q3 部分脚本：按原声明保留 DeepSeek-V4.1-Flash
  - Q3/Q4 的 Claude 会话脚本：WorkBuddy（Claude 系列模型，Anthropic）；
    客户端未标注具体版本，不编版本号（台账同步登记）
  - 本轮由 Qoder 修订的 q5a/q5b/q6a：追加 Qoder 0.4.11
  - q2k 原声明只写「AI 助手」，未记模型：按 WorkBuddy 双模型合并声明

产物
  `state/T4.4_AI声明补全.csv` —— 逐文件动作清单（派生件，重跑可复现）。

AI 辅助声明：本脚本由 Qoder（0.4.11，Qoder，2026-10-24）编写；
分组依据来自脚本原有记录与 `证据/ai-usage/AI使用日志.md`，未臆造模型版本。
"""
from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
COMP = Path(__file__).resolve().parents[2]
OUT = COMP / "state/T4.4_AI声明补全.csv"

CANON_D23 = ("AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-23）"
             "辅助生成；口径、判据与数值结论由参赛队复核。")
CANON_D24 = ("AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-24）"
             "辅助生成；口径、判据与数值结论由参赛队复核。")
CANON_C = ("AI 辅助声明：本脚本由 WorkBuddy（Claude 系列模型，Anthropic，2026-10-24）"
           "辅助生成；口径、判据与数值结论由参赛队复核。")
CANON_CQ = ("AI 辅助声明：本脚本由 WorkBuddy（Claude 系列模型，Anthropic，2026-10-24）生成初版，"
            "Qoder（0.4.11，Qoder，2026-10-24）修订；口径、判据与数值结论由参赛队复核。")
CANON_M = ("AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash／Claude 系列模型，"
           "深度求索（DeepSeek）／Anthropic，2026-10-24）辅助生成；"
           "口径、判据与数值结论由参赛队复核。")

DEEP_1023 = [
    "证据/Q1/q1a_维度对齐表.py", "证据/Q1/q1b_零信息基线.py",
    "证据/Q1/q1c_M1M3_正则回归.py", "证据/Q1/q1d_分级层.py",
    "证据/Q1/q1e_M2M4M5.py", "证据/Q1/q1f_标尺敏感性.py",
    "证据/Q1/q1g_逐维结论.py", "证据/Q1/q1h_M5稀疏性诊断.py",
    "证据/Q2/q2a_共线结构与分组一致性.py",
    "证据/S2-预处理/s2a_量纲判定.py", "证据/S2-预处理/s2b_感官侧核验.py",
    "证据/S2-预处理/s2c_插补敏感性.py", "证据/S2-预处理/s2d_维度与缺陷项核查.py",
]
DEEP_1024 = [
    "证据/Q2/q2b_Top3占位与去冗余代价.py", "证据/Q2/q2c_香气池218冻结.py",
    "证据/Q2/q2d_共表达图218.py", "证据/Q2/q2e_Top3三路径.py",
    "证据/Q2/q2f_T2.2汇总.py", "证据/Q2/q2g_T2.3_bootstrap稳定性.py",
]
CLAUDE = [
    "证据/Q4/q5b_复核T4.1.py", "证据/Q4/q5c_图注不落图核验.py",
    "证据/Q4/q5c_登记T4.1数字.py", "证据/Q4/q6b_复核T4.3.py",
    "证据/Q4/q7a_used_in章节纠正.py",
]
CLAUDE_QODER = ["证据/Q4/q5a_论文图件.py", "证据/Q4/q6a_数字冻结.py"]
COMBINED = ["证据/Q2/q2k_T2.6_稳定性按位次.py"]

PAT_CLAUDE = [
    "证据/Q3/q3h_T3.5_缺陷不恶化约束.py", "证据/Q3/q3j_T3.6_感官画像.py",
    "证据/Q3/q3k_T3.6_事后诊断.py", "证据/Q3/q3l_登记T3.6数字.py",
    "证据/Q3/q3m_T3.5b_复核驱动.py", "证据/Q3/q3m_run_one.py",
    "证据/Q3/q3n_T3.5b_差异归因.py", "证据/Q3/q3o_登记T3.5b数字.py",
    "证据/Q3/q4a_线程归属审计.py", "证据/Q3/q4b_登记T4.0数字.py",
    "证据/Q3/q4c_A1定性与引用面.py", "证据/Q3/q4d_登记T4.0b数字.py",
    "证据/Q3/q4e_run_one.py", "证据/Q3/q4f_T4.0c_复核.py",
    "证据/Q3/q4g_登记T4.0c数字.py",
]
PAT_DEEP = [
    "证据/Q3/q3b_T3.0_聚类断崖诊断.py", "证据/Q3/q3c_T3.2_生成模型.py",
    "证据/Q3/q3d_T3.3_生成质量评估.py", "证据/Q3/q3e_登记T3.3数字.py",
    "证据/Q3/q3f_T3.4_跨风格迁移.py", "证据/Q3/q3g_登记T3.4数字.py",
    "证据/Q3/q3i_登记T3.5数字.py",
]

OLD_CLAUDE = "（WorkBuddy / Claude）"
NEW_CLAUDE = "（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）"
OLD_DEEP = "（WorkBuddy / DeepSeek-V4.1-Flash）"
NEW_DEEP = "（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-24）"
OLD_Q9A = "（WorkBuddy，2026-10-24）"
NEW_Q9A = "（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）"
OLD_Q2K = "AI 辅助声明：本脚本由 WorkBuddy（AI 助手，2026-10-24）辅助生成，口径与判据由参赛队确定与复核。"


def read_lines(p: Path) -> list[str]:
    with p.open("r", encoding="utf-8", newline="") as f:
        return f.read().split("\n")


def write_lines(p: Path, lines: list[str]) -> None:
    with p.open("w", encoding="utf-8", newline="") as f:
        f.write("\n".join(lines))


def insert_at(lines: list[str]) -> int:
    i = 0
    if i < len(lines) and lines[i].startswith("#!"):
        i += 1
    if i < len(lines) and lines[i].lstrip().startswith("#") and "coding" in lines[i]:
        i += 1
    return i


def has_decl(lines: list[str]) -> bool:
    return any(ln.lstrip("# ").startswith("AI 辅助声明：") for ln in lines[:40])


def insert_decl(p: Path, canon: str, log: list[dict]) -> None:
    lines = read_lines(p)
    if has_decl(lines):
        log.append({"文件": p.relative_to(COMP).as_posix(), "动作": "跳过", "摘要": "头 40 行已有声明",
                    "_mark": canon})
        return
    i = insert_at(lines)
    lines[i:i] = ["# " + canon]
    write_lines(p, lines)
    log.append({"文件": p.relative_to(COMP).as_posix(), "动作": "插入声明",
                "摘要": f"第 {i + 1} 行：" + canon[:60] + "…", "_mark": canon})


def replace_decl(p: Path, old: str, new: str, log: list[dict]) -> None:
    lines = read_lines(p)
    n_old = sum(ln.count(old) for ln in lines)
    n_new = sum(ln.count(new) for ln in lines)
    if n_old == 0 and n_new >= 1:
        log.append({"文件": p.relative_to(COMP).as_posix(), "动作": "跳过", "摘要": "已含补全后的声明",
                    "_mark": new})
        return
    if n_old != 1:
        raise SystemExit(f"[FAIL] {p}: 旧串出现 {n_old} 次，拒绝盲改")
    lines = [ln.replace(old, new) for ln in lines]
    write_lines(p, lines)
    log.append({"文件": p.relative_to(COMP).as_posix(), "动作": "补全要素",
                "摘要": f"{old} → {new}", "_mark": new})


def move_q2k(p: Path, log: list[dict]) -> None:
    lines = read_lines(p)
    if OLD_Q2K not in lines:
        if has_decl(lines):
            log.append({"文件": p.relative_to(COMP).as_posix(), "动作": "跳过",
                        "摘要": "已含补全后的声明", "_mark": CANON_M})
            return
        raise SystemExit(f"[FAIL] {p}: 未找到原声明，拒绝盲改")
    lines.remove(OLD_Q2K)
    i = insert_at(lines)
    lines[i:i] = ["# " + CANON_M]
    write_lines(p, lines)
    log.append({"文件": p.relative_to(COMP).as_posix(), "动作": "移动并补全",
                "摘要": "原声明在第 40 行外，移到文件头并补模型/机构", "_mark": CANON_M})


def main() -> int:
    log: list[dict] = []
    for rel in DEEP_1023:
        insert_decl(COMP / rel, CANON_D23, log)
    for rel in DEEP_1024:
        insert_decl(COMP / rel, CANON_D24, log)
    for rel in CLAUDE:
        insert_decl(COMP / rel, CANON_C, log)
    for rel in CLAUDE_QODER:
        insert_decl(COMP / rel, CANON_CQ, log)
    for rel in COMBINED:
        move_q2k(COMP / rel, log)
    for rel in PAT_CLAUDE:
        replace_decl(COMP / rel, OLD_CLAUDE, NEW_CLAUDE, log)
    for rel in PAT_DEEP:
        replace_decl(COMP / rel, OLD_DEEP, NEW_DEEP, log)
    replace_decl(COMP / "证据/Q4/q9a_used_in节号裁定.py", OLD_Q9A, NEW_Q9A, log)

    acted = any(r["动作"] != "跳过" for r in log)
    if acted:
        with OUT.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["文件", "动作", "摘要"])
            w.writeheader()
            w.writerows({k: v for k, v in r.items() if not k.startswith("_")} for r in log)
        print(f"[写] {OUT.relative_to(COMP).as_posix()}  {len(log)} 行")
    else:
        print("[跳过] 本轮无实际改动，保留已有动作清单")

    from collections import Counter

    c = Counter(r["动作"] for r in log)
    print("[统计] " + "｜".join(f"{k} {v}" for k, v in c.most_common()))

    # 断言：每个目标文件里确实落了本轮应有的声明文本
    bad = []
    for r in log:
        text = (COMP / r["文件"]).read_text(encoding="utf-8", errors="replace")
        if r["_mark"] and r["_mark"] not in text:
            bad.append(r["文件"])
    if bad:
        print("[FAIL] 以下文件未落预期声明文本：" + "、".join(bad))
        return 1
    print(f"[PASS] {len(log)} 个目标文件均已落预期声明文本")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
