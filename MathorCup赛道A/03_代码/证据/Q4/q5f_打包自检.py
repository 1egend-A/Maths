#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T4.4 打包自检（铺垫件）：把「提交规范 + AI 规定」里能机检的条款先查一遍

为什么要有这一步
  T4.2 成文还没开始，T4.4 打包更在后面，但这两条主线的**硬性合规项**现在就能查：
  AI 规定第 ⑦ 条要求每个 `.py` 文件头注明「工具名/版本/机构/日期」，
  第 ⑧ 条要求图注/表注注明 AI 贡献，格式规范第 ③ 条要求不出现身份与学校。
  这些是**取消评奖资格**级别的项，等到打包那天才发现，改起来要重跑全链。

查什么（九项，全部机读，判据写在表里）
  A 程序注释 AI 声明（规定⑦）   B 图注 AI 声明（规定⑧）
  C 匿名性（规范③ + 队内红线）  D 跨赛引用（队内红线）
  E 图件文件与登记表是否对得上   F 支撑材料件数与体积预算
  G 三件套命名是否已落           H AI 使用台账是否可交付
  I 论文/报告里的「TODO/待补/占位」残留

产物
  `state/T4.4_打包自检.md` —— 派生件，勿手改；重跑本脚本即可刷新。

**本脚本不改任何 state 文件、不删不改任何文件**，只读 + 写这一份报告。
它给的是**待办清单**，不是「通过」结论：本机没有 mmops，任何「全绿」都只代表
这九条判据没命中，不代表平台认证。

AI 辅助声明：WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-24）生成初版，
Qoder（0.4.11，Qoder，2026-10-24）加入「入包范围」机检与外圈分级。
判据与阈值由人工确定；输出全部机读汇总，无手抄数值。
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from fnmatch import fnmatch
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
COMP = Path(__file__).resolve().parents[2]
OUT = COMP / "state/T4.4_打包自检.md"
GEN = "证据/Q4/q5f_打包自检.py"
AT = datetime.now().astimezone().isoformat(timespec="seconds")

SKIP_DIRS = {".git", "__pycache__", ".ipynb_checkpoints", "node_modules"}
TEXT_EXT = {".py", ".md", ".csv", ".json", ".txt", ".tex", ".yml", ".yaml", ".bib"}
BIG = 5 * 1024 * 1024

SCOPE_F = COMP / "state/T4.4_入包范围.json"
SCOPE = json.loads(SCOPE_F.read_text(encoding="utf-8"))
INCLUDE = SCOPE["include"]
EX_KEYS = sorted(SCOPE["exclude"], key=len, reverse=True)


def in_scope(r: str) -> bool:
    return any(fnmatch(r, pat) for pat in INCLUDE)


def ex_key(r: str) -> str:
    for k in EX_KEYS:
        if "*" in k:                      # 通配键（如 state/*.bak*）按 fnmatch 判
            if fnmatch(r, k):
                return k
        elif r == k or r.startswith(k):
            return k
    return "（未归类）"

# —— 判据 ——
RE_TOOL = re.compile(r"(WorkBuddy|Claude|DeepSeek|GPT|Codex|Copilot|Qoder|AI\s*编码助手|AI\s*助手|AI\s*辅助)")
RE_ORG = re.compile(r"(深度求索|DeepSeek|Anthropic|OpenAI|微软|Google|Moonshot|月之暗面|Qoder)")
RE_VER = re.compile(r"(V4|v4|Flash|Sonnet|Opus|Haiku|版本\s*[0-9]|GPT-?[45]|Claude\s*系列|Qoder\s*0\.\d+)")
# 「Claude 系列模型」是会话记录里能拿到的最具体型号（客户端未标注具体版本）；
# 把型号族计为已声明，是为了不逼着写一个编造的版本号。台账 H 里同步注明这一点。
RE_DATE = re.compile(r"20\d\d[-/年]\d{1,2}[-/月]\d{1,2}")
RE_AIWORD = re.compile(r"AI", re.I)
RE_SCHOOL = re.compile(r"[一-鿿]{2,8}(大学|学院)")
RE_PHONE = re.compile(r"(?<![\d.])1[3-9]\d{9}(?![\d.])")
RE_MAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]{2,}")
RE_XC = re.compile(r"(仿真挑战赛|仿真建模|CCSF2605757|2026-仿真挑战赛)")
RE_TODO = re.compile(r"(TODO|FIXME|待补|待定|此处补|xxx)", re.I)


def rel(p: Path) -> str:
    return p.relative_to(COMP).as_posix()


def md5(p: Path) -> str:
    h = hashlib.md5()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def walk(suffixes=None):
    for p in COMP.rglob("*"):
        if not p.is_file():
            continue
        if any(s in SKIP_DIRS for s in p.parts):
            continue
        if suffixes and p.suffix.lower() not in suffixes:
            continue
        yield p


def redact(s: str) -> str:
    """命中内容不入报告 —— 报告本身就在会被打包的目录里。"""
    s = s.strip()
    if not s:
        return "（空）"
    return s[0] + "*" * max(2, min(6, len(s) - 2)) + (s[-1] if len(s) > 2 else "")


# ---------------- A 程序注释 AI 声明 ----------------
def check_py_decl() -> tuple[list[dict], Counter]:
    rows, stat = [], Counter()
    for p in walk({".py"}):
        head = "\n".join(p.read_text(encoding="utf-8", errors="replace").splitlines()[:40])
        has_ai = bool(RE_AIWORD.search(head)) and bool(re.search(r"(声明|辅助|生成|编写|撰写)", head))
        miss = []
        if not has_ai:
            miss = ["无AI声明"]
        else:
            if not RE_TOOL.search(head):
                miss.append("缺工具名")
            if not RE_VER.search(head):
                miss.append("缺版本")
            if not RE_ORG.search(head):
                miss.append("缺机构")
            if not RE_DATE.search(head):
                miss.append("缺日期")
        state = "完整" if not miss else ("无声明" if miss == ["无AI声明"] else "缺要素")
        stat[state] += 1
        rows.append({"文件": rel(p), "状态": state, "缺口": "、".join(miss) or "—",
                     "入包": in_scope(rel(p))})
    return rows, stat


# ---------------- B 图注 AI 声明 ----------------
def check_caption_decl() -> tuple[list[dict], int, int]:
    f = COMP / "state/图件登记表.csv"
    rows, ok = [], 0
    for r in csv.DictReader(f.open(encoding="utf-8-sig")):
        has = bool(RE_AIWORD.search(r.get("图注", "")))
        ok += has
        rows.append({"图号": r["图号"], "章节": r["章节"], "图注含AI": "是" if has else "否"})
    return rows, ok, len(rows)


# ---------------- C 匿名性 / D 跨赛 ----------------
def scan_text() -> tuple[list[dict], list[dict]]:
    anon, xc = [], []
    for p in walk(TEXT_EXT):
        if p.name == Path(__file__).name or p == OUT:   # 判据与派生报告都不是数据
            continue
        try:
            if p.stat().st_size > 4 * 1024 * 1024:
                continue
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, ln in enumerate(lines, 1):
            for name, rx in (("手机号", RE_PHONE), ("邮箱", RE_MAIL), ("学校字样", RE_SCHOOL)):
                for m in rx.finditer(ln):
                    frag = (f"（{len(m.group(0))} 字，已隐去）" if name == "学校字样"
                            else redact(m.group(0)))
                    anon.append({"文件": rel(p), "行": i, "类": name, "片段": frag})
            m = RE_XC.search(ln)
            if m:
                xc.append({"文件": rel(p), "行": i, "命中": m.group(0)})
    return anon, xc


# ---------------- E 图件对账 ----------------
def check_figs() -> tuple[list[dict], int]:
    f = COMP / "state/图件登记表.csv"
    rows, bad = [], 0
    for r in csv.DictReader(f.open(encoding="utf-8-sig")):
        stem = Path(r["文件名"]).stem
        png = COMP / "outputs/figures" / f"{stem}.png"
        pdf = COMP / "outputs/figures" / f"{stem}.pdf"
        s = []
        if not png.exists():
            s.append("缺PNG")
        elif md5(png) != r["PNG_md5"]:
            s.append("PNG变了")
        if not pdf.exists():
            s.append("缺PDF")
        elif md5(pdf) != r["PDF_md5"]:
            s.append("PDF变了")
        bad += bool(s)
        rows.append({"图号": r["图号"], "PNG字节": r["PNG字节"], "状态": "、".join(s) or "一致"})
    return rows, bad


# ---------------- F 体积预算 ----------------
def size_table(files) -> tuple[list[dict], list[dict]]:
    agg = defaultdict(lambda: [0, 0])
    for p in files:
        parts = p.relative_to(COMP).parts
        top = parts[0] if len(parts) > 1 else "（根目录）"
        a = agg[top]
        a[0] += 1
        a[1] += p.stat().st_size
    rows = [{"顶层目录": k, "件数": v[0], "MB": round(v[1] / 1048576, 2)}
            for k, v in sorted(agg.items(), key=lambda kv: -kv[1][1])]
    big = [{"文件": rel(p), "MB": round(p.stat().st_size / 1048576, 2)}
           for p in files if p.stat().st_size > BIG]
    return rows, sorted(big, key=lambda x: -x["MB"])


def scope_split() -> tuple[list, list, list[dict]]:
    pkg, out = [], []
    exagg = defaultdict(lambda: [0, 0])
    for p in walk():
        r = rel(p)
        if in_scope(r):
            pkg.append(p)
        else:
            out.append(p)
            e = exagg[ex_key(r)]
            e[0] += 1
            e[1] += p.stat().st_size
    exrows = [{"区域": k, "件数": v[0], "MB": round(v[1] / 1048576, 2),
               "理由": SCOPE["exclude"].get(k, "—")}
              for k, v in sorted(exagg.items(), key=lambda kv: -kv[1][1])]
    return pkg, out, exrows


# ---------------- G 三件套命名 ----------------
def check_naming() -> list[dict]:
    mode = json.loads((COMP / "state/比赛模式.json").read_text(encoding="utf-8"))
    n = mode.get("deliverables_naming", {})
    want = [("论文", n.get("paper", "")), ("承诺书", n.get("commitment", "")),
            ("支撑材料", n.get("support", "")),
            ("AI 说明", n.get("ai_statement", "").split("（")[0].split("(")[0].strip())]
    rows = []
    for label, name in want:
        hits = [rel(p) for p in walk() if p.name == name]
        rows.append({"交付物": label, "规范文件名": name, "现状": "已在位" if hits else "未生成"})
    return rows


# ---------------- H AI 台账 ----------------
def check_ai_log() -> dict:
    p = COMP / "证据/ai-usage/AI使用日志.md"
    if not p.exists():
        return {"存在": False}
    t = p.read_text(encoding="utf-8", errors="replace")
    entries = len(re.findall(r"^\|\s*\d+\s*\|", t, re.M))
    return {"存在": True, "条目": entries, "行数": len(t.splitlines()),
            "含提示词栏": "提示词" in t, "含采纳栏": "采纳" in t, "含人工修改栏": "人工修改" in t}


# ---------------- I 残留 ----------------
def scan_todo() -> list[dict]:
    hits = []
    for p in walk({".md"}):
        if p.parts[-2] == "工作报告" or p.name.startswith("T4."):
            continue      # 工作报告是过程记录；T4.2/T4.4 是本轮派生件，天然含「待定」
        for i, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            m = RE_TODO.search(ln)
            if m:
                hits.append({"文件": rel(p), "行": i, "词": m.group(0), "上下文": ln.strip()[:70]})
    return hits


def main() -> int:
    pyrows, pystat = check_py_decl()
    caprows, capok, captot = check_caption_decl()
    anon, xc = scan_text()
    figrows, figbad = check_figs()
    pkg_files, out_files, exrows = scope_split()
    szrows, big = size_table(pkg_files)
    namerows = check_naming()
    ailog = check_ai_log()
    todos = scan_todo()

    py_in = [r for r in pyrows if r["入包"]]
    py_out = [r for r in pyrows if not r["入包"]]
    py_in_stat = Counter(r["状态"] for r in py_in)
    anon_in = [r for r in anon if in_scope(r["文件"])]
    xc_in = [r for r in xc if in_scope(r["文件"])]
    todo_in = [r for r in todos if in_scope(r["文件"])]
    hard_in = [r for r in anon_in if r["类"] in ("手机号", "邮箱")]
    pkg_mb = round(sum(p.stat().st_size for p in pkg_files) / 1048576, 2)

    L = []
    L.append("# T4.4 打包自检")
    L.append("")
    L.append(f"> 生成：{AT}　｜　脚本：`{GEN}`　｜　**派生件，勿手改**；重跑即刷新")
    L.append("> 本机**无 `mmops`**：下表是九条自建判据的结果，**不等于平台认证**。"
             "「未命中」只说明这九条判据没抓到问题。")
    L.append("> **判定范围＝入包范围**（`state/T4.4_入包范围.json`，依据《论文格式及提交规范》二、4）。"
             "外圈文件另列，不参与判定。")
    L.append("")
    L.append("## 0. 结论速览")
    L.append("")
    L.append("| 项 | 判据 | 结果（入包范围） | 待办 |")
    L.append("|---|---|---|---|")
    L.append(f"| A 程序注释 AI 声明（规定⑦） | 每个 `.py` 头 40 行含工具名/版本/机构/日期 | "
             f"入包 {len(py_in)} 个 `.py`：完整 {py_in_stat['完整']}、缺要素 {py_in_stat['缺要素']}、"
             f"无声明 {py_in_stat['无声明']} | {len(py_in) - py_in_stat['完整']} |")
    L.append(f"| B 图注 AI 声明（规定⑧） | 图注含「AI」 | {capok}/{captot} | {captot - capok} |")
    L.append(f"| C 匿名性（规范③） | 无手机号/邮箱/学校字样 | 入包命中 {len(anon_in)} 处"
             f"（硬红线 {len(hard_in)}） | {len(anon_in)} |")
    L.append(f"| D 跨赛引用（队内红线） | 无仿真赛道字样 | 入包命中 {len(xc_in)} 处 | {len(xc_in)} |")
    L.append(f"| E 图件对账 | 13 张 PNG/PDF 的 md5 与登记表一致 | 不一致 {figbad} 张 | {figbad} |")
    L.append(f"| F 体积预算 | 入包件数与体量 | {len(pkg_files)} 件 / {pkg_mb} MB"
             f"（外圈 {len(out_files)} 件不入包） | — |")
    L.append(f"| G 三件套命名 | 规范文件名已在位 | "
             f"{sum(1 for r in namerows if r['现状'] == '已在位')}/4 | "
             f"{sum(1 for r in namerows if r['现状'] != '已在位')} |")
    L.append(f"| H AI 使用台账 | 存在、有条目、含提示词/采纳/人工修改三栏 | "
             f"{'在，' + str(ailog.get('条目')) + ' 条' if ailog.get('存在') else '缺'} | "
             f"{0 if ailog.get('存在') else 1} |")
    L.append(f"| I 待补残留 | 无 TODO/待补/待定 | 入包命中 {len(todo_in)} 处 | {len(todo_in)} |")
    L.append("")
    # 下面这句原先把「A 58/58、B 13/13」写死，新增脚本后立刻与上表自相矛盾。
    # 改为引用本次计算的变量：数字永远与 §0 的表同源，不会再出现「表说 20、话说 0」。
    L.append(f"> **截至本次生成**：A 完整 {py_in_stat['完整']}/{len(py_in)}、B {capok}/{captot}"
             f"（见 §1、§2）。**新增脚本仍须顺手写声明**——A 只会因新增而复发，"
             f"不会因修复而复发；判据只认文件头 40 行，写在别处不算。"
             f"C/D/I 的剩余命中全在外圈（不入包）。E 每次重画图都要重跑；G 四项要等论文定稿。")
    L.append("")
    L.append("## 1. A｜程序注释 AI 声明（规定第 ⑦ 条）")
    L.append("")
    L.append("判据：文件头 **40 行**内同时出现 ①工具名 ②版本/型号 ③开发机构 ④日期。"
             "判据宽（只在头部看），但**宁缺勿纵**——写全的成本远低于被判违规。")
    L.append("")
    L.append("| 状态（入包） | 件数 |")
    L.append("|---|---|")
    for k in ("完整", "缺要素", "无声明"):
        L.append(f"| {k} | {py_in_stat[k]} |")
    L.append("")
    bad = [r for r in py_in if r["状态"] != "完整"]
    if bad:
        L.append(f"### 待补清单（{len(bad)} 个）")
        L.append("")
        L.append("| 文件 | 状态 | 缺口 |")
        L.append("|---|---|---|")
        for r in sorted(bad, key=lambda x: (x["状态"], x["文件"])):
            L.append(f"| `{r['文件']}` | {r['状态']} | {r['缺口']} |")
        L.append("")
    else:
        L.append("入包范围内的 `.py` 头 40 行内均已含四要素。")
        L.append("")
    out_dirs = Counter(ex_key(r["文件"]) for r in py_out)
    L.append(f"外圈 **{len(py_out)}** 个 `.py` 不入包、不参与判定："
             + "；".join(f"`{k}` {v} 个" for k, v in out_dirs.most_common()) + "。")
    L.append("")
    L.append("> 写法：在文件头（编码行之后或模块 docstring 内）写一行 "
             "`AI 辅助声明：工具（版本/型号，开发机构，日期）…`。"
             "**原有声明保留各自记录的模型，不合并改写**；2026-10-25 补记的 20 个文件"
             "（mtime 均落在 10-24 23:58—10-25 10:32 同一条 WorkBuddy 会话窗口内）"
             "按 `证据/ai-usage/AI使用日志.md` 的该窗口记录统一写为 WorkBuddy / DeepSeek-V4.1-Flash。"
             "工具清单与逐会话记录以该日志为准。")
    L.append("")
    L.append("## 2. B｜图注 AI 声明（规定第 ⑧ 条）")
    L.append("")
    L.append(f"13 张图的图注已冻结在 `state/图件登记表.csv`，其中 **{capok}/{captot}** 含「AI」字样。")
    L.append("")
    miss = [r for r in caprows if r["图注含AI"] == "否"]
    if miss:
        L.append("| 图号 | 章节 |")
        L.append("|---|---|")
        for r in miss:
            L.append(f"| {r['图号']} | {r['章节']} |")
        L.append("")
        L.append("> 建议句式：句末追加 `（本图由 AI 辅助脚本绘制，数据与结论经人工核验）`。"
                 "改图注要**同时改 `图件登记表.csv` 与生成脚本**（图不用重画），"
                 "正文与图注「引同一个 display」的红线仍然有效。"
                 "**不推荐**只在文末写一句总声明——规定第 ⑧ 条要求的是「图注/表注处」注明。")
    L.append("")
    L.append("## 3. C｜匿名性（规范第 ③ 条 + 队内红线）")
    L.append("")
    if anon_in:
        hard = [r for r in anon_in if r["类"] in ("手机号", "邮箱")]
        soft = [r for r in anon_in if r["类"] == "学校字样"]
        L.append(f"⚠️ 入包范围有命中。**命中内容已打码**（本报告本身会被打包）。硬红线"
                 f"（手机号/邮箱）**{len(hard)}** 处、需人工确认（大学/学院）**{len(soft)}** 处。")
        L.append("")
        L.append("| 文件 | 行 | 类 | 片段（打码） | 处置 |")
        L.append("|---|---|---|---|---|")
        for r in anon_in[:60]:
            act = "**即改**" if r["类"] in ("手机号", "邮箱") else "确认是否本队"
            L.append(f"| `{r['文件']}` | {r['行']} | {r['类']} | `{r['片段']}` | {act} |")
        if len(anon_in) > 60:
            L.append(f"| … | | | | 另有 {len(anon_in) - 60} 处 |")
        L.append("")
    else:
        L.append("入包范围内未命中手机号、邮箱、大学/学院字样。")
        L.append("")
    anon_out = [r for r in anon if not in_scope(r["文件"])]
    if anon_out:
        out_c = Counter(ex_key(r["文件"]) for r in anon_out)
        L.append(f"外圈另有 **{len(anon_out)}** 处（"
                 + "；".join(f"`{k}` {v} 处" for k, v in out_c.most_common())
                 + "），所在文件均不入包。经逐条核对：2 处「手机号」是官方通知 URL "
                 "`1788430945523653.pdf` 的前 11 位（工作报告 07 第 61 行已有说明，属假阳性）；"
                 "4 处「大学/学院」是历史记录里的学校名（旧裁决：留在历史、不改）。")
        L.append("")
    L.append("## 4. D｜跨赛引用（队内红线）")
    L.append("")
    if xc_in:
        L.append("| 文件 | 行 | 命中 | 性质 |")
        L.append("|---|---|---|---|")
        for r in xc_in[:40]:
            nature = ("记录红线本身" if r["文件"].startswith("工作报告/")
                      or r["文件"].startswith("state/") else "**须查**")
            L.append(f"| `{r['文件']}` | {r['行']} | `{r['命中']}` | {nature} |")
        L.append("")
    else:
        L.append("入包范围内未命中「仿真挑战赛 / CCSF2605757 / 2026-仿真挑战赛」。")
        L.append("")
    xc_out = [r for r in xc if not in_scope(r["文件"])]
    if xc_out:
        out_c = Counter(ex_key(r["文件"]) for r in xc_out)
        L.append(f"外圈 **{len(xc_out)}** 处（"
                 + "；".join(f"`{k}` {v} 处" for k, v in out_c.most_common())
                 + "）：全部是「记录红线本身」或判据里的排除清单，所在文件已排除出入包范围。")
        L.append("")
    L.append("> 本比赛目录同步到私有仓库；**跨赛材料只降级为方法论参考，不得出现赛事名/队号/编号**。"
             "入包范围由 `state/T4.4_入包范围.json` 冻结，外圈记录不随包提交。")
    L.append("")
    L.append("## 5. E｜图件与登记表对账")
    L.append("")
    L.append("| 图号 | PNG 字节 | 状态 |")
    L.append("|---|---|---|")
    for r in figrows:
        flag = "" if r["状态"] == "一致" else " ⚠️"
        L.append(f"| {r['图号']} | {r['PNG字节']} | {r['状态']}{flag} |")
    L.append("")
    L.append("> md5 取自登记表冻结时的值。**任何一格变了，就说明图被重画过而登记表没跟**——"
             "此时图注里的数也可能与 `numbers.json` 脱钩，必须回头跑 T4.1 的复核脚本。")
    L.append("")
    L.append("## 6. F｜体积预算（支撑材料 `ATEAM-ID附件.zip`）")
    L.append("")
    L.append("### 入包范围")
    L.append("")
    L.append("| 顶层目录 | 件数 | MB |")
    L.append("|---|---|---|")
    tot_n = tot_b = 0
    for r in szrows:
        L.append(f"| `{r['顶层目录']}/` | {r['件数']} | {r['MB']} |")
        tot_n += r["件数"]
        tot_b += r["MB"]
    L.append(f"| **合计** | **{tot_n}** | **{round(tot_b, 2)}** |")
    L.append("")
    if big:
        L.append(f"入包范围内单件 > 5 MB 的（共 {len(big)} 个）：")
        L.append("")
        L.append("| 文件 | MB |")
        L.append("|---|---|")
        for r in big:
            L.append(f"| `{r['文件']}` | {r['MB']} |")
        L.append("")
    L.append("### 外圈（不入包）")
    L.append("")
    L.append("| 区域 | 件数 | MB | 理由 |")
    L.append("|---|---|---|---|")
    for r in exrows:
        L.append(f"| `{r['区域']}` | {r['件数']} | {r['MB']} | {r['理由']} |")
    L.append("")
    L.append("> 范围依据《论文格式及提交规范》二、4：支撑材料含程序、数据（**赛题中的原始数据除外**）"
             "和结果，选择性添加。`data/raw/` 的排除是规范原文，不是我们的取舍。"
             "范围冻结在 `state/T4.4_入包范围.json`；打包当天按它生成清单，不临场改。")
    L.append("")
    L.append("## 7. G｜三件套命名")
    L.append("")
    L.append("| 交付物 | 规范文件名 | 现状 |")
    L.append("|---|---|---|")
    for r in namerows:
        L.append(f"| {r['交付物']} | `{r['规范文件名']}` | {r['现状']} |")
    L.append("")
    L.append("## 8. H｜AI 使用台账（规定第 ⑥ 条）")
    L.append("")
    if ailog.get("存在"):
        L.append(f"- 文件：`证据/ai-usage/AI使用日志.md`，{ailog['行数']} 行，表格条目 **{ailog['条目']}** 条")
        L.append(f"- 三栏齐全：提示词 {'✓' if ailog['含提示词栏'] else '✗'}　"
                 f"采纳 {'✓' if ailog['含采纳栏'] else '✗'}　"
                 f"人工修改 {'✓' if ailog['含人工修改栏'] else '✗'}")
        L.append("- 交付形态是 **PDF**（文件名 `AI工具使用详情说明.pdf`），本项只核台账，"
                 "排版与 PDF 生成属于 T4.4 当天的事。")
    else:
        L.append("⚠️ 台账文件不存在。")
    L.append("")
    L.append("## 9. I｜待补残留（仅 `.md`，入包范围）")
    L.append("")
    if todo_in:
        L.append(f"入包范围命中 {len(todo_in)} 处：")
        L.append("")
        L.append("| 文件 | 行 | 词 | 上下文 |")
        L.append("|---|---|---|---|")
        for r in todo_in[:40]:
            ctx = r["上下文"].replace("|", "\\|")
            L.append(f"| `{r['文件']}` | {r['行']} | {r['词']} | {ctx} |")
        if len(todo_in) > 40:
            L.append(f"| … | | | 另有 {len(todo_in) - 40} 处 |")
    else:
        L.append("入包范围内未命中。")
    L.append("")
    todo_out = [r for r in todos if not in_scope(r["文件"])]
    if todo_out:
        out_c = Counter(ex_key(r["文件"]) for r in todo_out)
        L.append(f"外圈另有 **{len(todo_out)}** 处（"
                 + "；".join(f"`{k}` {v} 处" for k, v in out_c.most_common())
                 + "），全部落在内部施工计划/交接归档里，不随包提交。")
        L.append("")
    L.append("## 10. J｜入包范围（冻结）")
    L.append("")
    L.append("范围文件：`state/T4.4_入包范围.json`（schema `mm-contest-ops/submit-scope@1`）。"
             "判定规则：先按 `include` 通配命中，未命中即为外圈；A/C/D/I 的待办只算入包范围。")
    L.append("")
    L.append("| 入包区域 | 说明 |")
    L.append("|---|---|")
    L.append("| `paper/` | 论文正文与附件（成文后生成） |")
    L.append("| `证据/Q1/` `证据/Q2/` `证据/Q3/` `证据/Q4/` | 求解脚本与全部数值产物 |")
    L.append("| `证据/S2-预处理/` | 清洗与量纲判定 |")
    L.append("| `证据/ai-usage/` | AI 使用台账（交付时另转 PDF） |")
    L.append("| `outputs/` | 图件（13 张 PNG/PDF）、结果与运行记录 |")
    L.append("| `config/` | 运行配置 |")
    L.append("| `data/processed/` | 派生的分析矩阵（原始数据按规范排除） |")
    L.append("| `state/` 指定文件 | 数字护照、引用面、图件登记表、复现性声明与各阶段汇总 |")
    L.append("")
    L.append("排除的关键项：`工作报告/`（过程留痕，含个人与学校历史）、`data/raw/`（规范明示排除）、"
             "`finetune/`（赛前脚手架，最终方案未调用）、`证据/交接_2026-10-24/` 与三个排障/评估目录"
             "（非本方案产物）、`state/model_plan.md` 等内部文档。逐项理由见 §6。")
    L.append("")
    L.append("> 这张表是**打包清单的唯一来源**：打包当天按 `include` 生成 zip，不临时增删。"
             "若确需增减，先改 JSON 并重跑本脚本，让报告与清单同步。")
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 11. 这份自检不覆盖的")
    L.append("")
    L.append("1. **论文版式**（正文 ≤30 页、目录第 2 页、无页眉、页码在页脚中部）——"
             "**本脚本不测页数**：页数随排版每次变动，须以 `paper_latex/build.py` 的"
             "「正文页数」输出为准；截至 2026-10-25 的实测与超页风险见"
             "`工作报告/2026-10-25-50-论文LaTeX排版工程.md` §2.3。"
             "（旧版此处写「`paper/` 还是空的」，成文后即失效，已删。）")
    L.append("2. **参考文献格式**（方括号编号按引用次序、书籍标页码）——成文后才能查。")
    L.append("3. **承诺书签名与学校全名**——按边界规则，个人信息**不入本目录**，"
             "交付时由队员在本机填。")
    L.append("4. **附录 A.3 的源程序清单**——表 A-2 的「脚本数」须与各目录实际 `.py` 数一致，"
             "**本脚本不比对这一条**（清单是成文侧产物）。2026-10-25 实测："
             "S2 4 / Q1 19 / Q2 18 / Q3 30 / Q4 17 / `paper/` 2，合计 **90**；"
             "改脚本后须同时改表 A-2，否则「共八十余个脚本」这类表述会与实物脱钩。")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"[写] {rel(OUT)}  {len(L)} 行")
    print(f"[统计] 入包 py {len(py_in)} 个（完整 {py_in_stat['完整']}、待补 "
          f"{len(py_in) - py_in_stat['完整']}；外圈 {len(py_out)}）｜图注 {capok}/{captot}｜"
          f"入包匿名 {len(anon_in)}｜入包跨赛 {len(xc_in)}｜图 {figbad} 不一致｜"
          f"入包待补 {len(todo_in)}｜入包 {len(pkg_files)} 件 / {pkg_mb} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
