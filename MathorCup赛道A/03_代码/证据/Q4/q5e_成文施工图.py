#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T4.2 成文施工图：把「护照 + 引用面 + 图件登记表」摊成写作时能逐行取数的表

为什么要有这一步（T4.3 收口时发现的问题）
  1. `paper/` 是空的，**没有任何章节骨架**，而赛题模板要求目录 6 条章级（当时按 6 章理解，
     2026-10-25 已裁决为 7 章，见修订 4）—— 写作时
     「哪一节引哪个数」全靠人记，记错就会把第 6 章的 A1 数带小数抄进正文。
  2. 引用面里 **31 条 `used_in` 是占位符**（`论文 5.x` / `4.x` / `6.x`），全属 T3.6/T3.6b，
     而 T3.6 的图 F6_5 落在**第 6 章** —— 照占位符抽章会把 29 条数排进第 5 章。
  3. 第 5 章有 62 条只标到「论文 5 章」（无节号），成文时要补节。

产物（都是**派生件**，改数只改护照，重跑本脚本即可）
  - `state/T4.2_章节归属体检.csv`：逐条给「现写法 / 解析章 / 是否占位 / 图所在章 / 建议」
  - `state/T4.2_成文施工图.md`：按现写法分组的取数清单 + 红线 + 篇幅预算 + 待裁定清单

本脚本**不改任何 state 文件**，只读三份输入、写两份派生件。

修订（2026-10-24 23:2x，用户要求「先修一致性再动笔」）
  1. `AT` 由写死 `22:10` 改为运行时 `datetime.now()` —— 重跑后头部时间必须等于实际生成时刻。
  2. §1 篇幅预算的「图数 / 引用面条数」两列改为**现算**。原写死 `9 / 124 / 63`，
     而图件改名（`F5_4/F5_5` → `F6_6/F6_7`）后第 5 章只剩 3 张图、第 6 章 7 张 —— 写死的数与实际同时脱钩两次。
  3. §2 由「固定输出三条冲突叙述」改为**三项数据驱动自查**（C1 占位符 / C2 无节号 / C3 章不一致）。
     原写法在占位符归零后仍打印「冲突 1（最要紧）：… 0 条数全写成占位符 …」，自相矛盾；
     新写法在空集时只输出「三项全 0」。

修订（2026-10-25，用户要求「根据最新的版本来裁决与变更」）
  4. §1 篇幅表由 **6 章硬编码改为 7 章裁决版**。骨架 §0b 定：2 = 数据与预处理、
     3 = 模型假设与符号、新增第 7 章「模型评价、改进与推广」。原表把赛题提交要求里的
     「结论与建议」压进第 6 章末节 ⇒ 拿评分点换页数。
     改法：章序收敛为**单一 `BODY` 常量**，章数 / 目录条数 / 正文合计全部派生，并加两条断言
     （章数必须 = 7、正文合计必须 ≤ 30 页）—— 这样下次改回 6 章会直接 AssertionError，
     而不是静默生成一张错的表。

AI 辅助声明：WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-24）辅助生成；
表格内容全部由 `state/numbers.json`、`state/论文引用面.csv`、`state/图件登记表.csv` 机读汇总，
无手抄数值；章节归属的**裁定**留给队内（本脚本只标「建议」并把冲突摆出来）。
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
COMP = Path(__file__).resolve().parents[2]
PASS = COMP / "state/numbers.json"
SURF = COMP / "state/论文引用面.csv"
REG = COMP / "state/图件登记表.csv"
OUT_CSV = COMP / "state/T4.2_章节归属体检.csv"
OUT_MD = COMP / "state/T4.2_成文施工图.md"
GEN = "证据/Q4/q5e_成文施工图.py"


def now() -> str:
    """生成时刻取运行时（2026-10-24 修）：原来 `AT` 写死 22:10，重跑后头部永远停在那一刻。"""
    return datetime.now().astimezone().isoformat(timespec="seconds")


PLACEHOLDER = re.compile(r"论文\s*(\d+)\.x")
CONCRETE = re.compile(r"论文\s*(\d+)(?:\s*章|\s*\.\s*\d+|\s*/\s*\d+)")
TASK = re.compile(r"(T3\.[0-9]b?|T3\.[0-9])")


def paper_labels(used_in) -> list[str]:
    return [u for u in (used_in or []) if "论文" in u]


def parse(labels: list[str]) -> tuple[str, bool, str]:
    """→ (解析章, 是否占位符, 原始写法)。章号取第一个带论文字样的写法。"""
    for u in labels:
        m = PLACEHOLDER.search(u)
        if m:
            return m.group(1), True, u
        m = re.search(r"论文\s*(\d)\s*/\s*(\d)\s*/\s*(\d)", u)
        if m:
            return "/".join(m.groups()), False, u
        m = CONCRETE.search(u)
        if m:
            return m.group(1), False, u
    return "—", False, (labels[0] if labels else "")


def main() -> int:
    entries = {e["id"]: e for e in json.loads(PASS.read_text(encoding="utf-8"))["entries"]}
    rows = list(csv.DictReader(SURF.open(encoding="utf-8-sig")))
    figs = list(csv.DictReader(REG.open(encoding="utf-8-sig")))
    fig_by_ch = defaultdict(list)
    for f in figs:
        fig_by_ch[f["章节"]].append(f["图号"])

    # 同族（id 前缀到第一个 _ 后两段）多数写法，用于给占位符提建议
    fam = defaultdict(list)
    for eid in entries:
        parts = str(eid).split("_")
        fam["_".join(parts[:2])].append(eid)

    # 条目 → 图：靠 T3.x 任务号匹配图件登记表的「源产物」（如 T3.6 → F6_5）
    fig_by_task = defaultdict(list)
    for f in figs:
        for t in set(TASK.findall(f["源产物"])):
            fig_by_task[t].append((f["图号"], f["章节"]))

    audit, groups = [], defaultdict(list)
    for r in rows:
        eid = r["护照id"]
        e = entries[eid]
        labels = paper_labels(e.get("used_in"))
        ch, is_ph, raw = parse(labels)
        chunk = r["章节"]                      # 引用面里已落定的章（含「全文」「4/5/6」）
        fam_major = Counter(
            parse(paper_labels(entries[i].get("used_in")))[0]
            for i in fam["_".join(str(eid).split("_")[:2])]
            if any("论文" in u for u in (entries[i].get("used_in") or []))
        ).most_common(1)
        fam_ch = fam_major[0][0] if fam_major else "—"
        tasks = TASK.findall(str(e.get("source_artifact", "")))
        own_figs = fig_by_task.get(tasks[0], []) if tasks else []
        own_fig_ch = own_figs[0][1] if own_figs else ""
        if is_ph:
            cands = sorted({ch, fam_ch, own_fig_ch} - {""})
            verdict = (f"【待定】占位符指 {ch} 章；族内多数 {fam_ch} 章；"
                       f"本任务图 {','.join(x[0] for x in own_figs) or '无'} 在 {own_fig_ch or '—'} 章"
                       f" → 候选 {','.join(cands)}，需人工裁定")
        else:
            verdict = "保持"
        audit.append({
            "护照id": eid, "现写法": raw, "解析章": ch, "是否占位": "是" if is_ph else "否",
            "族内多数章": fam_ch, "源产物任务": ",".join(tasks),
            "本任务图": ",".join(x[0] for x in own_figs),
            "本任务图章": own_fig_ch, "本组图": ",".join(fig_by_ch.get(chunk, [])),
            "数": e["display"],
            "引用许可": r["引用许可"], "写法约束": r["写法约束"],
            "建议": verdict, "来源报告": ",".join(u for u in (e.get("used_in") or []) if "报告" in u),
        })
        groups[(chunk, is_ph, raw)].append(eid)

    cols = ["护照id", "现写法", "解析章", "是否占位", "族内多数章", "源产物任务",
            "本任务图", "本任务图章", "本组图", "数", "引用许可", "写法约束", "建议", "来源报告"]
    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(sorted(audit, key=lambda a: (a["解析章"], a["护照id"])))
    print(f"[写] {OUT_CSV.relative_to(COMP)}  {len(audit)} 行")

    # ---------- Markdown ----------
    ph_ids = [a["护照id"] for a in audit if a["是否占位"] == "是"]
    per_ch = Counter(r["章节"] for r in rows)          # 按引用面已落定的章（含「全文」）
    a1 = [a for a in audit if a["引用许可"].startswith("不引小数位")]
    a1_ch = Counter(a["解析章"] for a in a1)
    # 篇幅预算的「依据」两列必须现算（2026-10-24 修）：原来写死 9/124/63，
    # 而图件改名 F5_4/F5_5 → F6_6/F6_7 后第 5 章只剩 3 张图、第 6 章 7 张，
    # 写死的数与实际同时脱钩两次。派生统计一律不许手写。
    n_fig_ch = {c: len(fig_by_ch.get(c, [])) for c in ("4", "5", "6")}
    n_ref_ch = {c: per_ch.get(c, 0) for c in ("4", "5", "6")}
    ref_other = len(rows) - sum(n_ref_ch.values())

    L = []
    L.append("# T4.2 成文施工图")
    L.append("")
    L.append(f"> 生成：{now()}　｜　脚本：`{GEN}`　｜　**派生件，勿手改**：改数只改护照，重跑脚本")
    L.append("> 数据源：`state/numbers.json`（护照）+ `state/论文引用面.csv`（引用面）+ `state/图件登记表.csv`（图件）")
    L.append("")
    L.append(f"**引用面 {len(audit)} 条**（含「论文」的全部护照条目）｜按落地章：" +
             "、".join(("全文 1 条" if k == "全文" else f"第 {k} 章 {v} 条")
                       for k, v in sorted(per_ch.items())))
    L.append("")
    L.append("## 0. 红线（写作前必读）")
    L.append("")
    L.append("1. **只引本表里的 id**。表外的数要么没办护照、要么属于别的口径；要引先登记。")
    L.append(f"2. **A1 一律不带小数**（现 {len(a1)} 条：第 5 章 {a1_ch.get('5', 0)} 条、"
             f"第 6 章 {a1_ch.get('6', 0)} 条、其他 {len(a1) - a1_ch.get('5', 0) - a1_ch.get('6', 0)} 条）。"
             "A1 的处置说明写着「不引小数位，只引结论」——写成「迁移后缺陷率不升」而不是「上升 0.0123」。")
    L.append("3. **A4/A5 引值时注明线程口径**：A4 必须用「现役口径」列指向的单线程重算值，"
             "A5 须写「在本样本上实测不变」。")
    L.append("4. **图注里的数也是引用**。13 张图的图注已冻结在 `state/图件登记表.csv`，"
             "正文与图注必须引同一个 display（见 §4）。")
    L.append("5. **同一量只能有一种写法**。表中 `数` 列就是唯一写法；不要写成 0.228 或 22.8%。")
    L.append("6. **AI 声明**：正文 AI 生成处逐段标注；图注/表注须注明 AI 贡献"
             "（`工作报告/2026-10-23-06` 条款 4/8）。")
    L.append("")
    L.append("## 1. 篇幅预算（正文 ≤ 30 页，附录不限）")
    L.append("")
    # 章序按骨架 §0b 的 7 章裁决（2026-10-25）：2 = 数据与预处理、3 = 模型假设与符号、新增第 7 章。
    # 原表是 6 章硬编码（2 = 假设与符号、3 = 数据与预处理、无第 7 章），把赛题提交要求里的
    # 「结论与建议」压进第 6 章末节 ⇒ 已裁决改 7 章，本表随之改。
    # **章序只在这里定义一次**，字数/条数从这里派生；页数是规划值但合计现算并断言上限，
    # 否则下次改页数会静默超过 30 页。
    BODY = [
        ("第 1 章 问题重述与分析", 2, "无数字"),
        ("第 2 章 数据与预处理", 3, "无数字（混量纲 / 缺失的判定细节留给第 4.2 节，不在两章各写一遍）"),
        ("第 3 章 模型假设与符号", 1, "六条假设 + 符号表，两栏排"),
        ("第 4 章 问题一", 7, f"{n_fig_ch['4']} 张图（F4_*）、{n_ref_ch['4']} 条引用面"),
        ("第 5 章 问题二", 7, f"{n_fig_ch['5']} 张图（F5_*）、{n_ref_ch['5']} 条引用面"),
        ("第 6 章 问题三", 6, f"{n_fig_ch['6']} 张图（F6_*）、{n_ref_ch['6']} 条引用面，压图不压论证"),
        ("第 7 章 模型评价、改进与推广", 2, "三问能力边界合并陈述、四处失效判据的共同形状"),
        ("参考文献 + AI 声明", 1, "按正文引用次序编号"),
    ]
    n_ch = sum(1 for k, _, _ in BODY if k.startswith("第"))
    assert n_ch == 7, (
        f"篇幅表列了 {n_ch} 章 ≠ 7：骨架 §0b 已裁决 7 章版（2 = 数据、3 = 假设、含第 7 章），"
        "要改回 6 章必须先改裁决，不能只改表")
    n_toc = n_ch + 2                                   # 7 章 + 参考文献 + 附录
    FRONT = [("题目 / 摘要 / 关键词", 1, "第 1 张纸，**不编页码**"),
             ("目录", 1, f"第 2 张纸，**不编页码**；{n_toc} 条（{n_ch} 章 + 参考文献 + 附录）")]
    body_pages = sum(p for _, p, _ in BODY)
    front_pages = sum(p for _, p, _ in FRONT)
    assert body_pages <= 30, f"正文规划 {body_pages} 页 > 30 页上限（规范硬约束）"
    L.append("| 部分 | 建议页数 | 依据 |")
    L.append("|---|---|---|")
    for name, pg, why in FRONT + BODY:
        L.append(f"| {name} | {pg} | {why} |")
    L.append(f"| **正文合计** | **{body_pages}** | 上限 30 页；首页与目录不编页码、不计入 |")
    L.append(f"| **含首页与目录** | **{body_pages + front_pages}** | 实交纸数 |")
    L.append("")
    L.append(f"> 表内图数与条数由脚本现算（第 4/5/6 章之外还有 {ref_other} 条落在混章与「全文」）；"
             f"页数是规划值，但**正文合计现算并断言 ≤ 30**（现 {body_pages}）。"
             f"第 6 章现承 {n_fig_ch['6']} 张图（`F6_6/F6_7` 由第 5 章移入），6 页偏紧，"
             "排版时优先压图、不压论证。")
    L.append("")
    L.append(f"> 数字密度：第 5 章 {n_ref_ch['5']} 条、第 6 章 {n_ref_ch['6']} 条，"
             "但**不要逐条写进正文**：每节挑 3–5 个承重数，其余进表或附录。")
    L.append("")
    # ---------- §1b 实测版面 ----------
    # 为什么要有这一节：§1 的页数是**规划值**，没有可复核的依据。第 1/3 章「是否偏短」
    # 曾被按行数判断（65 / 56 行），而行数不是版面量 —— 表格密集的一行与散文一行差三倍。
    # 本节按等效版面折算再除以声明的密度；折算权重与密度都是**口径**、不是测量值，
    # 所以全部写在代码里（可替换、可复算），并给出每种密度的「每行字数 × 每页行数」由来。
    CJK = re.compile(r"[\u4e00-\u9fff]")
    LAT = re.compile(r"[A-Za-z]{2,}")
    NMB = re.compile(r"\d+(?:\.\d+)?")

    def _vol(pat: str) -> float:
        tot = 0.0
        for p in sorted((COMP / "paper").glob(pat)):
            s = p.read_text(encoding="utf-8")
            s = re.sub(r"<!--.*?-->", "", s, flags=re.S)        # 注释不进排版
            s = re.sub(r"^#+ .*$", "", s, flags=re.M)            # 标题另计
            s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)           # 图片行不计
            tot += len(CJK.findall(s)) + 0.45 * len(LAT.findall(s)) + 0.5 * len(NMB.findall(s))
        return tot

    CH_FILES = [("第 1 章", "01-*.md"), ("第 2 章", "02-*.md"), ("第 3 章", "03-*.md"),
                ("第 4 章", "04-*.md"), ("第 5 章", "05-*.md"), ("第 6 章", "06-*.md"),
                ("第 7 章", "07-*.md")]
    # 密度 = 每行字数 × 每页行数，均由版式参数算出（A4，文字区宽/高见注释）
    DENS = [("小四 12pt · 1.5 倍行距 · 2.5cm 边距", 38, 39),
            ("小四 12pt · 单倍行距 · 2.2cm 边距", 38, 45),
            ("五号 10.5pt · 单倍行距 · 2.0cm 边距", 46, 54)]
    vol = {k: _vol(g) for k, g in CH_FILES}
    budget = {}
    for _n, _p, _w in BODY:
        _m = re.match(r"(第 \d 章)", _n)
        if _m:
            budget[_m.group(1)] = _p
    assert set(budget) == {k for k, _ in CH_FILES}, f"预算章名与实测章名不齐：{set(budget)}"
    L.append("## 1b. 实测版面（现算）")
    L.append("")
    L.append("§1 的页数是**规划值**。要回答「某章是不是写短了」不能看行数 —— 表格密集的一行"
             "与散文一行差三倍版面。本节按等效版面折算（汉字 1、拉丁词 0.45、数字 0.5；"
             "注释、标题、图片行不计），再除以三种版式口径的密度。密度由「每行字数 × 每页行数」"
             "算出，不是拍脑袋，换版式只改 `DENS` 一处。")
    L.append("")
    L.append("| 版式口径 | 每行字数 | 每页行数 | 密度（版面/页） |")
    L.append("|---|---|---|---|")
    for name, cpl, lpp in DENS:
        L.append(f"| {name} | {cpl} | {lpp} | {cpl * lpp:,} |")
    L.append("")
    L.append("| 章 | 实测等效版面 | 预算页 | 预算隐含版面 | " + " | ".join(f"页@{c*l:,}" for _, c, l in DENS)
             + " | 判定（按规划密度 1,500） |")
    L.append("|---|---|---|---|" + "---|" * len(DENS) + "---|")
    PLAN_DENS = 1500          # §1 的页数当初就是按这个密度估的（ch4：10,555/7≈1,508）
    tot_vol = 0.0
    for k, _ in CH_FILES:
        v = vol[k]
        tot_vol += v
        bp = budget.get(k, 0)
        mid = v / PLAN_DENS
        if bp and mid > bp * 1.15:
            verdict = f"**超 {mid - bp:.1f} 页**"
        elif bp and mid < bp * 0.85:
            verdict = f"余 {bp - mid:.1f} 页"
        else:
            verdict = "达标"
        L.append(f"| {k} | {v:,.0f} | {bp} | {bp * PLAN_DENS:,} | "
                 + " | ".join(f"{v / (c * l):.1f}" for _, c, l in DENS) + f" | {verdict} |")
    L.append("")
    # 图表与参考文献的占位：13 张图按每张 0.35 页（含图题与上下留白）估
    n_fig = sum(len(v) for v in fig_by_ch.values())
    fig_pages = n_fig * 0.35
    pages = [(name, c * l, tot_vol / (c * l) + fig_pages + 1) for name, c, l in DENS]
    fits = [f"{d:,}" for name, d, p in pages if p <= 30]
    fails = [f"{d:,}（{p:.0f} 页）" for name, d, p in pages if p > 30]
    L.append(f"> **纯文字合计 {tot_vol:,.0f} 等效版面**；加 {n_fig} 张图（按每张 0.35 页 ≈ "
             f"{fig_pages:.1f} 页）与参考文献 1 页 ⇒ 三种版式下正文分别约 "
             + "、".join(f"{p:.0f}" for _, _, p in pages) + " 页，上限 30 页。")
    L.append(">")
    L.append(f"> **满足 30 页的版式密度：{'、'.join(fits) if fits else '无'}**；不满足："
             + ("、".join(fails) if fails else "无")
             + "。**排版参数不是审美选择，是硬约束** —— 「某章补不补」必须先看这条账，"
               "否则「补实例」与「压到 30 页」会互相打脸。")
    L.append("")

    L.append("## 2. 三项自查（占位符 / 无节号 / 章落地）")
    L.append("")
    L.append("三项**全部现算**、不写死：(C1) `used_in` 还有没有 `论文 N.x` 占位符；"
             "(C2) 有没有只标到「第 N 章」而没有节号；(C3) `used_in` 解析出的章与引用面落定的章是否一致。")
    L.append("")
    surf_ch = {r["护照id"]: r["章节"] for r in rows}

    def _num(s):
        return s if s in ("4", "5", "6") else None

    no_sec = [a for a in audit if re.fullmatch(r"论文\s*\d+\s*章", str(a["现写法"]).strip())]
    mismatch = [a for a in audit
                if _num(a["解析章"]) and _num(surf_ch.get(a["护照id"], ""))
                and a["解析章"] != surf_ch[a["护照id"]]]
    L.append("| 自查项 | 条数 | 判据 |")
    L.append("|---|---|---|")
    L.append(f"| C1 占位符 | **{len(ph_ids)}** | `used_in` 形如 `论文 N.x`，节号未定 |")
    L.append(f"| C2 无节号 | **{len(no_sec)}** | 只到「第 N 章」，成文时无法定位小节 |")
    L.append(f"| C3 章不一致 | **{len(mismatch)}** | `used_in` 的章 ≠ 引用面落定的章 |")
    L.append("")
    if not (ph_ids or no_sec or mismatch):
        L.append("> **三项全 0**：节号已全部裁定，成文时按 §3 的写法直接引即可。"
                 "新增条目若又出现 `论文 N.x` 或章号漂移，本节会立刻重新亮起来 —— "
                 "**空表不代表通过，代表这一轮没有待裁定项**。")
        L.append("")
    if ph_ids:
        ph_counter = Counter()
        for a in audit:
            if a["是否占位"] == "是":
                ph_counter[a["现写法"]] += 1
        L.append(f"**C1 明细**（{len(ph_ids)} 条占位符，只列候选、不猜章号）：")
        L.append("")
        L.append("| 占位写法 | 条数 | 占位指 | 族内多数 | 源产物任务 | 该任务图 | 图在 | 候选章 |")
        L.append("|---|---|---|---|---|---|---|---|")
        for k, v in sorted(ph_counter.items()):
            ex = next(a for a in audit if a["现写法"] == k and a["是否占位"] == "是")
            cands = sorted({ex["解析章"], ex["族内多数章"], ex["本任务图章"]} - {""})
            L.append(f"| `{k}` | {v} | 第 {ex['解析章']} 章 | 第 {ex['族内多数章']} 章 | "
                     f"{ex['源产物任务'] or '—'} | {ex['本任务图'] or '—'} | "
                     f"{('第 ' + ex['本任务图章'] + ' 章') if ex['本任务图章'] else '—'} | "
                     f"{'/'.join(cands)} |")
        L.append("")
        L.append("> 三者一致时可直接定；不一致时**必须人工裁定**（本脚本只列候选，不替你选）。"
                 "改法：改 `numbers.json` 里那几条的 `used_in`，重跑 `q5d` 再重跑本脚本。")
        L.append("")
    for tag, lst, note in (("C2", no_sec, ""), ("C3", mismatch, "；引用面落定章列在行尾")):
        if lst:
            L.append(f"**{tag} 明细**（{len(lst)} 条，列前 15{note}）：")
            L.append("")
            for a in lst[:15]:
                extra = f"（引用面落定第 {surf_ch.get(a['护照id'])} 章）" if tag == "C3" else ""
                L.append(f"- `{a['护照id']}`：现写法 `{a['现写法']}`{extra}")
            L.append("")
    L.append("> 本表不改任何口径：三项自查只报告，改法一律回 `numbers.json` → `q5d` → 本脚本。")
    L.append("")
    L.append("## 3. 逐节取数清单")
    L.append("")
    def where(c: str) -> str:
        return "全文" if c == "全文" else f"第 {c} 章"

    for key in sorted(groups, key=lambda k: (k[0], k[1], k[2])):
        chunk, is_ph, raw = key
        ids = sorted(groups[key])
        tag = "【占位符·待裁定】" if is_ph else ""
        L.append(f"### {raw or '（无）'} {tag} —— {where(chunk)}，{len(ids)} 条")
        fl = [x for c in chunk.split("/") for x in fig_by_ch.get(c, [])]
        if fl:
            L.append("")
            L.append(f"相关图件：{'、'.join(dict.fromkeys(fl))}")
        L.append("")
        L.append("| 护照 id | 数 | 写法约束 | 来源报告 |")
        L.append("|---|---|---|---|")
        for eid in ids:
            a = next(x for x in audit if x["护照id"] == eid)
            esc = lambda s: str(s).replace("|", "\\|")  # noqa: E731
            L.append(f"| `{eid}` | **{esc(a['数'])}** | {esc(a['写法约束'])} | {esc(a['来源报告']) or '—'} |")
        L.append("")
    L.append("## 4. 图件与图注（13 张，图注已冻结）")
    L.append("")
    for f in figs:
        L.append(f"**{f['图号']}**（第 {f['章节']} 章，`{f['文件名']}`）｜许可：{f['许可']}")
        L.append("")
        L.append(f"> {f['图注']}")
        L.append("")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"[写] {OUT_MD.relative_to(COMP)}  {len(L)} 行")
    print(f"[统计] 占位符 {len(ph_ids)} 条｜A1 {len(a1)} 条｜分组 {len(groups)} 个")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
