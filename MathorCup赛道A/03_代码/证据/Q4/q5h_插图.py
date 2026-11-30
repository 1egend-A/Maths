#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""q5h · 把 13 张图以 Markdown 图片语法插进正文对应小节

背景
  `outputs/figures/` 有 13 张图（PNG + PDF），`state/图件登记表.csv` 有它们的图号、
  冻结图注与许可；但 `paper/*.md` 里**只有「图 4-1」这样的文字，一张图都没嵌**。
  这一轮把图嵌入正文，并且只用一处映射表定义「哪张图进哪个文件的哪一小节」。

三条硬约定
  1. **图注一字不改**：正文里的图注必须与 `state/图件登记表.csv` 的 `图注` 列**逐字节相等**，
     只加 `**图 X-Y**` 前缀。T4.3 已对图注数字逐条审计（`state/T4.3_图注数字.json`），
     改字即作废那次审计。
  2. **图件不复制**：路径写 `../outputs/figures/<文件名>`，单一来源。复制出 `paper/figures/`
     会多一份会漂的副本（本工作区已有过一次「两处图件目录 md5 不一致」的教训）。
  3. **落位＝首次读它的那一小节末尾**（该小节最后一个 `## ` 之前），不在论证中间打断。
     图 4-3 落在 4.4.6 而不是 4.5：骨架规定它只在第 4.4 节出图，第 4.5 节回指不复用。

用法
  python 证据/Q4/q5h_插图.py          # 插入（幂等：已插过的图跳过）
  python 证据/Q4/q5h_插图.py --check  # 只校验，不写盘

校验项（--check 与写后自检共用）
  C1 每张图在正文里恰好出现一次
  C2 图片指向的文件真实存在
  C3 正文图注与登记表逐字节相同
  C4 登记表 13 张图全部有落位

AI 辅助声明：WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-25）辅助生成；
落位与图注文本全部由 `state/图件登记表.csv` 机读，无手抄。
"""
from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

COMP = Path(__file__).resolve().parents[2]
PAPER = COMP / "paper"
FIGDIR = COMP / "outputs" / "figures"
REG = COMP / "state" / "图件登记表.csv"
REL = "../outputs/figures"          # 相对 paper/ 的图件目录

# (图号, 目标文件, 落位小节号) —— 唯一一处落位定义
PLACEMENT = [
    ("F4_1", "04-03-逐维可预测性.md", "4.3.3"),
    ("F4_2", "04-04-分级层.md", "4.4.2"),
    ("F4_3", "04-04-分级层.md", "4.4.6"),
    ("F5_1", "05-02-共表达图稠密性.md", "5.2.7"),
    ("F5_3", "05-03-三路径与名单分歧.md", "5.3.4"),
    ("F5_2", "05-04-Top3稳定性.md", "5.4.3"),
    ("F6_6", "06-03-生成质量与欠离散.md", "6.3.7"),
    ("F6_7", "06-03-生成质量与欠离散.md", "6.3.7"),
    ("F6_1", "06-04-迁移六路线.md", "6.4.3"),
    ("F6_2", "06-04-迁移六路线.md", "6.4.6"),
    ("F6_3", "06-05-缺陷不恶化.md", "6.5.4"),
    ("F6_4", "06-05-缺陷不恶化.md", "6.5.5"),
    ("F6_5", "06-06-画像保真与度量局限.md", "6.6.7"),
]


def load_registry() -> dict:
    with io.open(REG, encoding="utf-8-sig") as f:
        return {r["图号"]: r for r in csv.DictReader(f)}


def fig_label(tag: str) -> str:
    """F4_1 → 图 4-1"""
    ch, no = tag[1:].split("_")
    return f"图 {ch}-{no}"


def block(tag: str, row: dict) -> str:
    label = fig_label(tag)
    return (f"![{label}]({REL}/{row['文件名']})\n"
            f"\n"
            f"**{label} {row['图注']}**")


def section_span(text: str, sec: str) -> tuple[int, int]:
    """返回 `## <sec> ` 这一小节的 [start, end) 字符区间。"""
    lines = text.split("\n")
    start = None
    for i, ln in enumerate(lines):
        if ln.startswith("## ") and ln[3:].startswith(sec + " "):
            start = i
            break
    if start is None:
        raise KeyError(f"找不到小节 ## {sec}")
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("## "):
            end = j
            break
    # 换算成字符偏移
    off = [0]
    for ln in lines:
        off.append(off[-1] + len(ln) + 1)
    return off[start], off[end]


def check() -> int:
    reg = load_registry()
    bad = []
    for tag, fname, sec in PLACEMENT:
        p = PAPER / fname
        text = p.read_text(encoding="utf-8")
        label = fig_label(tag)
        n = text.count(f"![{label}](")
        if n != 1:
            bad.append(f"C1 {tag} 在 {fname} 出现 {n} 次（应为 1）")
        img = COMP / "paper" / REL / reg[tag]["文件名"]
        if not img.exists():
            bad.append(f"C2 {tag} 图件不存在：{img}")
        want = f"**{label} {reg[tag]['图注']}**"
        if want not in text:
            bad.append(f"C3 {tag} 图注与登记表不一致（{fname}）")
    covered = {t for t, _, _ in PLACEMENT}
    for tag in reg:
        if tag not in covered:
            bad.append(f"C4 {tag} 未落位")
    print(f"[check] 落位 {len(PLACEMENT)} 张 / 登记表 {len(reg)} 张")
    if bad:
        print(f"[check] FAIL {len(bad)} 项")
        for b in bad:
            print("  -", b)
        return 1
    print("[check] PASS（C1 唯一性 / C2 路径 / C3 图注逐字节 / C4 全覆盖）")
    return 0


def insert() -> int:
    reg = load_registry()
    changed = 0
    for tag, fname, sec in PLACEMENT:
        p = PAPER / fname
        text = p.read_text(encoding="utf-8")
        label = fig_label(tag)
        if f"![{label}](" in text:
            print(f"[skip] {tag} 已在 {fname}")
            continue
        assert tag in reg, f"{tag} 不在登记表"
        start, end = section_span(text, sec)
        seg = text[start:end].rstrip("\n")
        seg = seg + "\n\n" + block(tag, reg[tag]) + "\n\n"
        new = text[:start] + seg + text[end:]
        assert new != text
        p.write_text(new, encoding="utf-8")
        changed += 1
        print(f"[插入] {tag} → {fname} §{sec}")
    print(f"[写] 插入 {changed} 张")
    return 0


def main() -> int:
    if "--check" in sys.argv:
        return check()
    insert()
    return check()


if __name__ == "__main__":
    raise SystemExit(main())
