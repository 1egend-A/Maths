# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；排版引擎参数与页数判据由人工确定。口径、判据与数值结论由参赛队复核。
"""q5j · 真实排版数页（规范合规性判定）

背景：篇幅此前一直用「等效版面 ÷ 每页容量」估算，误差 ±15%，无法作为
「正文 ≤ 30 页」这一硬判据的依据。本脚本把 paper/*.md 按骨架章序合并，
经 pandoc + xelatex 真实排版成 PDF，再用 pypdf 数页。

规范（data/raw/论文格式与提交规范.pdf）的原文要求只有四条可执行：
  · 第一页 = 题目/摘要/关键词；第二页 = 目录；之后正文，页码从 1 起（页脚中部）
  · 不能有页眉、不能出现身份信息
  · **用可读的字体**，中文
  · **正文控制在 30 页以内**，附录页数不限
第 7 条明写「排版格式（字号、字体、行距、颜色等）不做统一要求，但要保持页面美观」
⇒ 字号由参赛方自定，合规判据是「可读 + 美观 + ≤30 页」。

用法：
  python q5j_排版数页.py                    # 按默认版式（小四/单倍）排一次，报页数
  python q5j_排版数页.py --zihao -4 --linespread 1.5
  python q5j_排版数页.py --matrix           # 六种版式全排，给出合规矩阵

输出：证据/Q4/排版数页.json（每次覆盖，含每档版式的实测页数）
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

try:
    from pypdf import PdfReader
except ImportError:
    print("[FATAL] 需要 pypdf 才能数页：pip install pypdf")
    sys.exit(2)

HERE = Path(__file__).resolve().parent
COMP = HERE.parent.parent
PAPER = COMP / "paper"
OUT = HERE / "排版数页.json"

# 排版引擎按 PATH 查找（xelatex / pandoc）；未配 PATH 时用环境变量指到 bin 目录即可。
# 代码里不写盘符：换机只需装 MiKTeX + pandoc，或置 MIKTEX_BIN / PANDOC_BIN_DIR。
MIKTEX = Path(os.environ["MIKTEX_BIN"]) if os.environ.get("MIKTEX_BIN") else None
PANDOC_DIR = Path(os.environ["PANDOC_BIN_DIR"]) if os.environ.get("PANDOC_BIN_DIR") else None
for _bin in (MIKTEX, PANDOC_DIR):
    if _bin is not None and not _bin.is_dir():
        print(f"[WARN] 环境变量指定的引擎目录不存在：{_bin}（将退回 PATH 查找）")

# 骨架 §0b 的 7 章顺序（正文部分，附录单独排、不计入 30 页）
BODY_ORDER = [
    "00-摘要.md",
    "01-问题重述与分析.md",
    "02-数据与预处理.md",
    "03-模型假设与符号.md",
    "04-01-标签的实质.md",
    "04-02-混量纲与缺失.md",
    "04-03-逐维可预测性.md",
    "04-04-分级层.md",
    "04-05-标尺敏感性.md",
    "04-06-化学可解释性.md",
    "04-07-本章小结.md",
    "05-01-共表达图与池冻结.md",
    "05-02-共表达图稠密性.md",
    "05-03-三路径与名单分歧.md",
    "05-04-Top3稳定性.md",
    "05-05-OAV与可算率.md",
    "05-06-来源富集与负结果.md",
    "05-07-本章小结.md",
    "06-01-底座诊断.md",
    "06-02-条件生成与退化方案.md",
    "06-03-生成质量与欠离散.md",
    "06-04-迁移六路线.md",
    "06-05-缺陷不恶化.md",
    "06-06-画像保真与度量局限.md",
    "06-07-本章小结.md",
    "07-模型评价与推广.md",
    "08-参考文献与AI声明.md",
]
APPENDIX = "09-附录.md"

TITLE = "基于化学指纹的啤酒风味预测、关键化合物识别与风格条件生成"
TEAM = "TEAM-ID"

# LaTeX 头：ctex + 页码页脚居中 + 无页眉 + 固定页边距
# ★ 行距必须用 setspace 显式设：pandoc 的 `-V linestretch` 在 ctexart 下不进 tex
#   （实测 preamble 里既无 setspace 也无 linespread，ctexart 的 \linespread{1.3}
#   直接生效 ⇒ 17.7pt 而行距，页数被虚增三成）。\AtBeginDocument 保证盖过 ctex 的初值。
HEADER_TMPL = r"""
\usepackage{{fancyhdr}}
\pagestyle{{fancy}}
\fancyhf{{}}
\fancyfoot[C]{{\thepage}}
\renewcommand{{\headrulewidth}}{{0pt}}
\setlength{{\parindent}}{{2em}}
\usepackage{{setspace}}
\AtBeginDocument{{\setstretch{{{stretch}}}}}
\usepackage{{booktabs,longtable,array}}
\usepackage{{graphicx}}
\setkeys{{Gin}}{{width=\linewidth,keepaspectratio}}
"""


def build_md(files, workdir: Path) -> tuple[Path, int, int]:
    """把若干 md 合并成一个文件；返回 (路径, 汉字数, 等效版面)。"""
    CJK = re.compile(r"[\u4e00-\u9fff]")
    LAT = re.compile(r"[A-Za-z]{2,}")
    NUM = re.compile(r"\d+(?:\.\d+)?")
    parts, cjk_tot, eq_tot, n_img = [], 0, 0, 0
    for name in files:
        p = PAPER / name
        if not p.exists():
            raise SystemExit(f"[FATAL] 缺文件：{p}")
        s = p.read_text(encoding="utf-8")
        plain = re.sub(r"<!--.*?-->", "", s, flags=re.S)
        plain = re.sub(r"^#+ .*$", "", plain, flags=re.M)
        n_img += len(re.findall(r"!\[[^\]]*\]\(([^)]+)\)", s))
        plain_noimg = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", plain)
        cjk = len(CJK.findall(plain_noimg))
        cjk_tot += cjk
        eq_tot += cjk + 0.45 * len(LAT.findall(plain_noimg)) + 0.5 * len(NUM.findall(plain_noimg))

        # 图片相对路径 → 绝对路径（正斜杠）：xelatex 在临时目录编译，相对路径会失效
        def _abs(mo):
            alt, src = mo.group(1), mo.group(2)
            if src.startswith(("http", "/", "\\")) or re.match(r"^[A-Za-z]:", src):
                return mo.group(0)
            abs_p = (PAPER / src).resolve()
            if not abs_p.exists():
                raise SystemExit(f"[FATAL] 图件不存在：{src} → {abs_p}")
            return f"![{alt}]({abs_p.as_posix()})"

        s = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", _abs, s)

        # ---- 标题层级归位：正文的 md 用 `#` 写章/节、`##` 写小节，层级混在一起。
        #   `# 4.1 标签的实质` 与 `# 第 4 章` 同为 h1 ⇒ 都排成 \section；
        #   `## 4.1.1` 排成 \subsection（大标题 + 大间距），一页 4–5 个就吃掉三分之一版心
        #   （实测每页只排 28 行、版心可容 49 行，页数虚增近一倍）。
        #   规则：h1 且标题以「数字.数字」开头 ⇒ 降为 h2（节）；h2 ⇒ h3（小节）。
        def _demote(mo):
            hashes, text = mo.group(1), mo.group(2)
            n = len(hashes)
            if n == 1 and re.match(r"^\d+\.\d+", text):
                return "## " + text
            if n == 2:
                return "### " + text
            return mo.group(0)
        s = re.sub(r"^(#{1,2}) (.+)$", _demote, s, flags=re.M)
        parts.append(s.rstrip("\n"))
    body = "\n\n".join(parts) + "\n"
    # 摘要文件只有 "# 摘要"，规范要求第一页有题目 ⇒ 插入题目。
    # ★ 必须用花括号成组：LaTeX 字号命令是声明式的，不加组会泄漏到全文
    #   （实测不加组时全文被放大成 \Large = 17.77pt，页数 148 页）。
    body = body.replace(
        "# 摘要",
        "\\begin{center}\n{\\bfseries\\LARGE " + TITLE + "}\n\\end{center}\n\n# 摘要", 1)
    f = workdir / "body.md"
    f.write_text(body, encoding="utf-8")
    return f, cjk_tot, eq_tot


def render(md: Path, out_pdf: Path, zihao: str, linespread: float, toc: bool,
           workdir: Path) -> int:
    """pandoc 出 .tex → 自己调 xelatex 跑两次 → PDF，返回页数。

    不用 pandoc 的 --pdf-engine：实测在 Windows + MiKTeX 下它静默失败
    （退出码 0 但不产出 PDF，只停在 `[1`）。两步法可控，且目录需要二次编译。
    """
    import os
    env = dict(os.environ)
    extra = [str(p) for p in (MIKTEX, PANDOC_DIR) if p is not None]
    if extra:
        env["PATH"] = ";".join(extra + [env.get("PATH", "")])

    hdr = workdir / "header.tex"
    hdr.write_text(HEADER_TMPL.format(stretch=linespread), encoding="utf-8")

    tex = workdir / "body.tex"
    cmd = [
        "pandoc", str(md), "-o", str(tex), "-s",
        "--pdf-engine=xelatex",
        "-V", "documentclass=ctexart",
        "-V", "classoption=zihao=" + zihao + ",a4paper",
        "-V", "geometry:margin=2.54cm",
        "-V", "CJKmainfont=SimSun",
        "-V", "CJKsansfont=SimHei",
        "-V", "mainfont=Times New Roman",
        "-V", "fontsize=12pt",
        "-V", "linestretch=" + str(linespread),
        "-V", "CJKoptions=AutoFakeBold=true",
        "--include-in-header=" + str(hdr),
        "--resource-path=" + str(PAPER),
    ]
    if toc:
        cmd += ["--toc", "--toc-depth=1"]     # 规范：第二页为目录（1 页）⇒ 只列章级
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, cwd=str(md.parent))
    if r.returncode != 0 or not tex.exists():
        print("[pandoc 生成 tex 失败]")
        for l in (r.stderr or "").strip().splitlines()[-15:]:
            print("   ", l)
        return -1

    # ---- 病灶修复：pandoc 3.10 把 longtable 的**表头**单元格包进
    #      \begin{minipage}[b]{\linewidth}，而列宽只有 \linewidth/n
    #      ⇒ 表头排版宽度 = 列宽的 n 倍，严重溢出，一个表头吃掉大半页
    #      （实测未修时 148 页、每页仅 355 等效版面）。表头都是单段落，
    #      去掉包裹不影响语义；正文单元格里的 minipage 不动（多段落需要它）。
    src = tex.read_text(encoding="utf-8")
    pat = re.compile(r"(\\begin\{longtable\}.*?\\endhead)", re.S)
    def _strip_head(mo: "re.Match") -> str:
        seg = mo.group(1)
        seg = seg.replace("\\begin{minipage}[b]{\\linewidth}\\raggedright\n", "")
        seg = seg.replace("\\end{minipage}", "")
        return seg
    n_head = len(pat.findall(src))
    src2 = pat.sub(_strip_head, src)
    if src2 != src:
        tex.write_text(src2, encoding="utf-8")
    print(f"   [表头 minipage] 处理 {n_head} 张表", end="")

    # xelatex 跑两次：第一次出 .aux/.toc，第二次目录才填上
    for i in range(2):
        rr = subprocess.run(
            ["xelatex", "-interaction=nonstopmode", "-halt-on-error", tex.name],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=env, cwd=str(workdir))
        log = workdir / "body.log"
        if rr.returncode != 0:
            print(f"[xelatex 第 {i + 1} 次失败]")
            if log.exists():
                err = log.read_text(encoding="utf-8", errors="replace").splitlines()
                for j, l in enumerate(err):
                    if l.startswith("!"):
                        for k in range(j, min(j + 6, len(err))):
                            print("   ", err[k])
                        break
                else:
                    for l in err[-12:]:
                        print("   ", l)
            return -1

    pdf = workdir / "body.pdf"
    if not pdf.exists():
        print("[FATAL] xelatex 退出码 0 但未产出 PDF")
        return -1
    n = len(PdfReader(str(pdf)).pages)
    if out_pdf and out_pdf != pdf:
        shutil.copy2(pdf, out_pdf)
    return n
    return len(PdfReader(str(out_pdf)).pages)


def run_one(name: str, zihao: str, linespread: float, toc: bool, keep: bool = False) -> dict:
    workdir = Path(tempfile.mkdtemp(prefix="q5j_"))
    try:
        md, cjk, eq = build_md(BODY_ORDER, workdir)
        pdf = workdir / f"body_{name}.pdf"
        n = render(md, pdf, zihao, linespread, toc, workdir)
        rec = {"版式": name, "zihao": zihao, "linestretch": linespread, "目录": toc,
               "汉字": cjk, "等效版面": round(eq), "正文页数": n,
               "合规(≤30)": (n != -1 and n <= 30)}
        if keep and n != -1:
            dst = HERE / f"排版样本_{name}.pdf"
            shutil.copy2(pdf, dst)
            rec["样本"] = dst.name
        return rec
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def run_appendix() -> dict:
    workdir = Path(tempfile.mkdtemp(prefix="q5j_ap_"))
    try:
        md, cjk, eq = build_md([APPENDIX], workdir)
        pdf = workdir / "appendix.pdf"
        n = render(md, pdf, "-4", 1.0, False, workdir)
        return {"汉字": cjk, "等效版面": round(eq), "附录页数": n}
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


# 小四=zihao -4；五号=zihao 5
MATRIX = [
    ("小四·1.5倍", "-4", 1.5, True),
    ("小四·单倍", "-4", 1.0, True),
    ("小四·1.25倍", "-4", 1.25, True),
    ("五号·1.5倍", "5", 1.5, True),
    ("五号·单倍", "5", 1.0, True),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zihao", default="5",
                    help="五号=5（本项目采用口径，与 paper/09-附录、工作报告 50 一致）；小四=-4")
    ap.add_argument("--linespread", type=float, default=1.0)
    ap.add_argument("--no-toc", action="store_true", help="不生成目录（规范要求有目录，仅调试用）")
    ap.add_argument("--matrix", action="store_true", help="五种版式全排")
    ap.add_argument("--keep", action="store_true", help="保留 PDF 样本")
    args = ap.parse_args()

    # 引擎定位：优先环境变量指定的 bin 目录，否则按 PATH 查（不写死盘符）
    xel = (MIKTEX / "xelatex.exe") if MIKTEX is not None else None
    pan = (PANDOC_DIR / "pandoc.exe") if PANDOC_DIR is not None else None
    if xel is not None and not xel.is_file():
        print(f"[FATAL] 环境变量 MIKTEX_BIN 指向的目录里没有 xelatex.exe：{MIKTEX}")
        return 2
    if pan is not None and not pan.is_file():
        print(f"[FATAL] 环境变量 PANDOC_BIN_DIR 指向的目录里没有 pandoc.exe：{PANDOC_DIR}")
        return 2
    if xel is None and shutil.which("xelatex") is None:
        print("[FATAL] PATH 里找不到 xelatex：装 MiKTeX 或置 MIKTEX_BIN 指向其 bin 目录")
        return 2
    if pan is None and shutil.which("pandoc") is None:
        print("[FATAL] PATH 里找不到 pandoc：装 pandoc 或置 PANDOC_BIN_DIR 指向其目录")
        return 2

    recs = []
    if args.matrix:
        for name, z, ls, toc in MATRIX:
            rec = run_one(name, z, ls, toc, keep=args.keep)
            print(f"{name:10s} 汉字 {rec['汉字']:6d} 等效版面 {rec['等效版面']:6d} "
                  f"→ 正文 {rec['正文页数']:3d} 页  {'合规' if rec['合规(≤30)'] else '超页'}")
            recs.append(rec)
    else:
        rec = run_one("custom", args.zihao, args.linespread, not args.no_toc, keep=args.keep)
        print(f"zihao={args.zihao} linestretch={args.linespread} → 正文 {rec['正文页数']} 页")
        recs.append(rec)

    ap_rec = run_appendix() if args.matrix else None
    if ap_rec:
        print(f"附录     汉字 {ap_rec['汉字']:6d} 等效版面 {ap_rec['等效版面']:6d} → {ap_rec['附录页数']:3d} 页（不计入 30）")

    payload = {
        "口径": {
            "规范要求": "可读字体 + 中文 + 正文≤30 页 + 无页眉 + 页码页脚居中 + 首页题目摘要关键词 + 第二页目录",
            "规范第7条": "排版格式（字号、字体、行距、颜色等）不做统一要求，但要保持页面美观",
            "页数来源": "pandoc + xelatex 真实排版，pypdf 数页（不估算）",
            "正文范围": f"{len(BODY_ORDER)} 个 md（摘要 … 参考文献），附录单独排不计",
        },
        "章节文件数": len(BODY_ORDER),
        "实测": recs,
        "附录": ap_rec,
        "at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "generated_by": "证据/Q4/q5j_排版数页.py",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n[写盘] {OUT.relative_to(COMP)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
