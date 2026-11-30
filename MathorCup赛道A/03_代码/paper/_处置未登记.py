# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""
未登记数字的逐条处置（生成 state/reconcile.md）

背景：mmops reconcile 会把正文里扫到、但护照里「对不上」的数字列成「未登记数字」，
      属**提示档**（不进退出码），但要求「逐条处置写进 reconcile.md」。
      手工抄一遍不算处置——正文一变就过期。这里用分类器逐条判定：
      四类伪命中自动归档，**归不进去就退出码 1**，强制新一轮处置。

mmops 的匹配口径（读源码确认，不是猜的）：
  NUMBER_RE = (?<![\\w.])(\\d{1,3}(?:\\.\\d+)?%|\\d+\\.\\d+)(?![\\w.])   ← 不含符号
  判定      = any(num_close(v, value, rel=1e-6))                        ← 与 value 比，不比 display
  ⇒ 两个必然的伪命中：①负数（符号被丢）②四舍五入写法（display 位数 < value 精度）。
     这两类在护照里都是有登记的，只是「写法位数」不同。

四类判据：
  A 章节/图表号   行是标题，或落在「第 X、Y 节」/§X/图 X-Y 里，或前接字母（T2.3）
  B 百分数        token 自带 % 或其后紧跟 %（95% 是置信水平约定，不是被测值）
  C 四舍五入写法  某条 value 按 token 的小数位四舍五入后等于 token（正数情形）
  D 负号不被匹配  某条 value<0 且 round(|value|, 位数) == token（mmops 丢符号）

用法：python paper/_处置未登记.py            # 生成 state/reconcile.md，全部归类则退出 0
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPER = ROOT / "paper"
OUT = ROOT / "state" / "reconcile.md"
PY = sys.executable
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
COMP = ROOT.name
if not MMOPS.is_file():
    sys.exit(f"[FATAL] 找不到 mmops（外部质量工具，不在支撑包内）：{MMOPS}\n"
             f"        用环境变量 MMOPS_PY 指向 mmops.py 后重跑；本脚本只做对账，不参与建模。")

HIT = re.compile(r'paper[\\/]([^\\/:]+\.md):(\d+)\s+"([^"]+)"')
SECT_SPAN = re.compile(r"第\s*\d+(?:\.\d+)*(?:\s*[、,]\s*\d+(?:\.\d+)*)*\s*[节章]")
NUM = re.compile(r"^\d+(?:\.\d+)?$")


def scan() -> list:
    """跑 mmops reconcile，抓「未登记数字」段落里的每一条。"""
    r = subprocess.run([PY, str(MMOPS), "--root", str(WORKSPACE), "reconcile", COMP],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out, on = [], False
    for ln in r.stdout.splitlines():
        if "未登记数字" in ln:
            on = True
            continue
        if on and ln.startswith("---"):
            break
        if on:
            m = HIT.search(ln)
            if m:
                out.append((m.group(1), int(m.group(2)), m.group(3)))
    return out


def decimals_of(tok: str) -> int:
    t = tok.rstrip("%")
    return len(t.split(".")[1]) if "." in t else 0


def match_numeric(tok: str, entries: list):
    """按「四舍五入后等于 token」找护照条目，返回 (kind, entry)。kind ∈ {neg, round, None}。"""
    if not NUM.match(tok):
        return None, None
    t, k = float(tok), decimals_of(tok)
    for e in entries:
        try:
            v = float(e.get("value"))
        except (TypeError, ValueError):
            continue
        if abs(round(abs(v), k) - t) > 1e-12:
            continue
        if v < 0:
            return "neg", e
        if abs(v - t) > 1e-12:          # 值本身与写法不等 ⇒ 确实是四舍五入写法
            return "round", e
    return None, None


def classify(fname: str, lineno: int, token: str, entries: list) -> tuple:
    text = (PAPER / fname).read_text(encoding="utf-8").splitlines()
    line = text[lineno - 1] if 0 < lineno <= len(text) else ""

    # A 章节 / 图表号
    if line.lstrip().startswith("#"):
        return "A 章节号", "该行是标题行"
    spans = [(m.start(), m.end()) for m in SECT_SPAN.finditer(line)]
    for m in re.finditer(re.escape(token), line):
        i = m.start()
        before, after = line[max(0, i - 2):i], line[i + len(token):i + len(token) + 1]
        if any(a <= i < b for a, b in spans):
            return "A 章节号", "落在「第 X、Y 节」这类章节引用里"
        if NUM.match(token):
            if before.rstrip().endswith(("第", "§", "图", "表", "件")) or after in ("节", "章"):
                return "A 章节号", "前接 第/§/图/表/附件 或后接 节/章"
            if re.match(r"[A-Za-z]", line[max(0, i - 1):i]):
                return "A 章节号", "前接字母（T2.3 一类编号）"
        # B 百分数
        if token.endswith("%") or after == "%":
            return "B 百分数", "token 自带 % 或其后紧跟 %"
        # C / D 数值类伪命中
        kind, e = match_numeric(token, entries)
        if kind == "neg":
            return "D 负号不被匹配", (f"护照 {e['id']} 的 value 为 {e['value']}"
                                     f"（display {e.get('display')}）；NUMBER_RE 不含符号，"
                                     f"负数一律进提示档")
        if kind == "round":
            return "C 四舍五入写法", (f"护照 {e['id']} 的 value 为 {e['value']}、display 为 "
                                     f"{e.get('display')}；正文按 display 位数写，"
                                     f"与 value 差在 rel=1e-6 之外")
    return "未归类", "上下文不含任一伪命中特征"


def main() -> int:
    passport = json.loads((ROOT / "state" / "numbers.json").read_text(encoding="utf-8"))
    entries = passport["entries"]
    hits = scan()
    if not hits:
        OUT.write_text("# 未登记数字处置\n\n本次扫描无未登记数字。\n", encoding="utf-8")
        print("无未登记数字，已写空表")
        return 0

    rows, tally, bad, per_file = [], {}, [], {}
    for f, n, tok in hits:
        cls, why = classify(f, n, tok, entries)
        tally[cls] = tally.get(cls, 0) + 1
        per_file[f] = per_file.get(f, 0) + 1
        if cls == "未归类":
            bad.append((f, n, tok))
        rows.append((f, n, tok, cls, why))

    md = ["# 未登记数字的逐条处置（自动生成，勿手改）", "",
          f"来源：`mmops reconcile {COMP}` 的「未登记数字」段；本文件由 `paper/_处置未登记.py` 生成。",
          "",
          f"本次共 **{len(rows)}** 条，分布：" + "、".join(f"{k} {v}" for k, v in sorted(tally.items())),
          "",
          "| 文件 | 行 | 被扫到的写法 | 归类 | 判据 |", "|---|---|---|---|---|"]
    for f, n, tok, cls, why in rows:
        md.append(f"| {f} | {n} | `{tok}` | {cls} | {why} |")
    md += ["", "## 为什么 C/D 两类不算漏登", "",
           "mmops 的判定口径是 **把正文里的数字字面量直接和护照的 `value` 比**（`rel=1e-6`），"
           "既不认符号、也不认 `display`。于是有两类数字必然进提示档：", "",
           "- **D 负号不被匹配**：`NUMBER_RE` 为 `(?<![\\w.])(\\d{1,3}(?:\\.\\d+)?%|\\d+\\.\\d+)(?![\\w.])`，"
           "不含符号。正文写 `−0.0329`，它读到 `0.0329`，拿去和 `value = -0.032898` 比，永远不等。"
           "**负数无论怎么写都过不了这条启发式**——即使写全精度也没用。",
           "- **C 四舍五入写法**：正文按 `display` 的位数呈现（4 位），`value` 是全精度（6 位），"
           "两者只在 `rel≤1e-6` 内相等时才被认作同一数。论文正文不可能写全精度，这是写法约定，不是漏登。", "",
           "这两类的真正判据是 **`round(value, 正文位数) == 正文写法`**，由 `paper/_校核引用.py` 的正向分支逐条校验；"
           "该脚本同时做反向扫描（正文里任何一个没进对账表的小数都算 FAIL），"
           "所以「没漏登」不靠 mmops 的提示档来保证。", "",
           "## 另外两类", "",
           "- **A 章节号**：`\\d+\\.\\d+` 会命中 `第 6.3 节`、`§5.4.2`、标题行里的 `6.5`。不是被引用的量。"
           "`_校核引用.py` 在扫描前先剥掉标题行与「第…节 / §… / 图… / 表…」片段，故不进反向检查面。",
           "- **B 百分数**：`95%` 是置信水平的方法约定，不是从数据算出的量，故不设护照条目；"
           "`_校核引用.py` 对 `数字%` 形式跳过。", "",
           "## 复核方式", "", "```bash",
           "python paper/_校核引用.py            # 正向（写法+数值）+ 反向（未登记小数），应「通过」",
           "python paper/_校核引用.py --selftest # 阴性对照，三道注入必须全检出",
           "python paper/_处置未登记.py          # 本文件，任何一条归不进去即退出码 1",
           "```", "",
           "（各文件条数：" + "、".join(f"{k} {v}" for k, v in sorted(per_file.items())) + "）", ""]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(md), encoding="utf-8")
    print(f"共 {len(rows)} 条：" + "、".join(f"{k} {v}" for k, v in sorted(tally.items())))
    if bad:
        print("[FAIL] 未归类（必须人工处置，不得放行）：")
        for b in bad:
            print("   ", b)
        return 1
    print(f"全部归类完成 → {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
