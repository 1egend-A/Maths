# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；列宽规则与上下限由人工确定。口径、判据与数值结论由参赛队复核。
"""q5k · 表格列宽自动优化（只改分隔线的破折号数量，不动一个字的正文）

为什么要做：pandoc 把 pipe table 的列宽按**分隔线里破折号的相对数量**分配。
正文里所有表都写成 `|---|---|---|---|`（等宽）⇒ 4 列各 25%。
结果是「#」这种一字符列占掉 4 cm、「实测依据」这种几十字的列也被压到 4 cm，
表格高度由最长列决定 ⇒ 一张 5 行的表能吃掉 0.6 页。

实测依据：同样的表若写成 `|--:|:-----|:-----------|:-------|`，
pandoc 生成 `\real{0.1034}/\real{0.2069}/\real{0.4138}/\real{0.2759}`。

做法：按每列的**显示宽度**（汉字记 2、ASCII 记 1）定权重，用 w^0.7 压极端值，
夹在 [0.07, 0.42]，再把权重写成破折号数量。表头宽度参与保护（短数字列不至于挤爆表头）。

幂等：处理前先判断该表是否已优化（当前比例与目标比例的偏差 < 5 个百分点即视为已优化）。

用法：
  python q5k_表格列宽.py --dry      # 只报会改哪些表
  python q5k_表格列宽.py --write    # 改写 md
  python q5k_表格列宽.py --check    # 校验：所有表的列宽偏差是否都在 5 个百分点内
"""
import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMP = HERE.parent.parent
PAPER = COMP / "paper"

LO, HI, GAMMA, TOTAL = 0.07, 0.42, 0.7, 100
SEP = re.compile(r"^\s*\|(\s*:?-{2,}:?\s*\|)+\s*$")


def disp_width(s: str) -> int:
    """显示宽度：CJK 与全角标点记 2，其余记 1。"""
    w = 0
    for ch in s:
        o = ord(ch)
        if 0x4E00 <= o <= 0x9FFF or 0x3000 <= o <= 0x303F or 0xFF00 <= o <= 0xFFEF:
            w += 2
        else:
            w += 1
    return w


SENT = "\x00"   # 转义竖线 \| 的占位符（表格里可能写 |r| 这种绝对值符号）


def split_cells(line: str) -> list:
    s = line.strip().replace("\\|", SENT)
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.replace(SENT, "\\|").strip() for c in s.split("|")]


def n_pipes(line: str) -> int:
    """真正的列分隔竖线数（不数转义的 \\|）。"""
    return line.count("|") - line.count("\\|")


def parse_align(sep_line: str) -> list:
    """从原分隔线读出每列对齐：left / right / center。"""
    out = []
    for c in split_cells(sep_line):
        l, r = c.startswith(":"), c.endswith(":")
        out.append("center" if (l and r) else "right" if r else "left")
    return out


def target_ratios(rows: list, align: list, ncol: int) -> list:
    """按内容显示宽度定列宽比例。"""
    w = [1.0] * ncol
    for j in range(ncol):
        cells = [rows[i][j] if j < len(rows[i]) else "" for i in range(len(rows))]
        body = cells[1:] or cells
        wmax = max((disp_width(c) for c in body), default=1)
        whead = disp_width(cells[0]) if cells else 1
        # 表头保护：短数字列也要放得下表头；再给 2 字符余量避免贴边折行
        w[j] = max(wmax, whead * 1.2, 4.0)
    p = [x ** GAMMA for x in w]
    tot = sum(p)
    p = [x / tot for x in p]
    # 夹逼后重新归一
    for _ in range(3):
        p = [min(max(x, LO), HI) for x in p]
        tot = sum(p)
        p = [x / tot for x in p]
    return p


def build_sep(ratios: list, align: list) -> str:
    parts = []
    for p, a in zip(ratios, align):
        d = max(3, round(p * TOTAL))
        if a == "right":
            parts.append("-" * d + ":")
        elif a == "center":
            parts.append(":" + "-" * d + ":")
        else:
            parts.append(":" + "-" * d)
    return "|" + "|".join(parts) + "|"


def current_ratios(sep_line: str) -> list:
    ds = [len(re.sub(r"[:\s]", "", c)) for c in split_cells(sep_line)]
    t = sum(ds) or 1
    return [d / t for d in ds]


def process_file(path: Path, write: bool) -> tuple:
    lines = path.read_text(encoding="utf-8").split("\n")
    changed, skipped, total = [], 0, 0
    for i in range(1, len(lines)):
        if not SEP.match(lines[i]):
            continue
        # 上一行是表头，下一行起是内容
        head = lines[i - 1]
        if not head.strip().startswith("|"):
            continue
        total += 1
        j = i + 1
        body = []
        while j < len(lines) and lines[j].strip().startswith("|"):
            body.append(lines[j]); j += 1
        ncol = len(split_cells(lines[i]))
        rows = [split_cells(head)] + [split_cells(b) for b in body]
        if any(len(r) != ncol for r in rows):
            skipped += 1
            continue                     # 列数不齐的表不动（可能是坏表）
        align = parse_align(lines[i])
        tgt = target_ratios(rows, align, ncol)
        cur = current_ratios(lines[i])
        dev = max(abs(a - b) for a, b in zip(sorted(tgt), sorted(cur)))
        if dev < 0.05:
            continue                     # 已足够接近，幂等
        new = build_sep(tgt, align)
        if n_pipes(new) != n_pipes(lines[i]):
            skipped += 1
            continue                     # 分隔竖线数必须不变，否则破坏表格
        changed.append((i + 1, lines[i].strip(), new, round(dev, 3)))
        if write:
            lines[i] = new
    if write and changed:
        path.write_text("\n".join(lines), encoding="utf-8")
    return total, changed, skipped


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if not (args.write or args.dry or args.check):
        args.dry = True

    files = sorted(PAPER.glob("*.md"))
    n_tab = n_chg = n_skip = 0
    detail = []
    for f in files:
        tot, chg, skip = process_file(f, write=args.write)
        n_tab += tot; n_chg += len(chg); n_skip += skip
        if chg:
            detail.append((f.name, len(chg)))
        if args.write and chg:
            print(f"[改写] {f.name}: {len(chg)} 张表")
            for ln, old, new, dev in chg[:2]:
                print(f"        L{ln} 偏差 {dev}\n          {old[:88]}\n       →  {new[:88]}")
    print(f"\n扫描表格 {n_tab} 张｜需优化 {n_chg} 张｜跳过（列数不齐）{n_skip} 张")
    if detail:
        print("按文件:", ", ".join(f"{k}×{v}" for k, v in detail))
    if args.check:
        bad = n_chg
        print("[CHECK]", "全部表列宽已收敛" if bad == 0 else f"{bad} 张表的列宽偏离目标 >5 个百分点")
        return 0 if bad == 0 else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
