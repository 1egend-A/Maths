# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""
正文数值引用校核（正反双向）

正向：paper/_引用对账.csv 每一行 → 护照里有这个 id？正文里真出现了这个写法？写法与 value 数值一致？
反向：正文里出现的每一个小数 → 是否在对账表里被登记过？未登记即 FAIL。
                                        整数 → 未登记列 WARN（结构数太多，不设硬门）。

用法：
    python paper/_校核引用.py               # 校核（退出码 0=通过 / 1=不通过）
    python paper/_校核引用.py --selftest    # 阴性对照：篡改数字，必须被抓到
    python paper/_校核引用.py --json out    # 另存 JSON 报告

设计约束（为什么这么写）：
  * 只读：不写 paper/*.md，不改 numbers.json。
  * 不 import 任何建模实现；只读 CSV + JSON 两件事实源。
  * 反向检查是主力：正向只能证明「登记的都没错」，反向才能证明「没漏登记」。
  * 阴性对照不可省：一个永远通过的检查器等于没有检查器。
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPER = ROOT / "paper"
NUMBERS = ROOT / "state" / "numbers.json"
RECON = PAPER / "_引用对账.csv"

MINUS = "\u2212"          # 正文用的真减号
FENCE = re.compile(r"```.*?```", re.S)
COMMENT = re.compile(r"<!--.*?-->", re.S)
HEADING = re.compile(r"^#+.*$", re.M)
# 章节号 / 图表号 / 附件号：均不是「被引用的量」
SECTION = re.compile(r"(?:第\s*\d+(?:\.\d+)*(?:\s*[、,]\s*\d+(?:\.\d+)*)*\s*[节章]|§\s*\d+(?:\.\d+)*|"
                     r"[图表]\s*\d+-\d+(?:-\d+)?|附件\s*\d+|式\s*\(?\d+\)?)")
# 前面紧跟字母的小数不算（T2.3 / Q1.5 / F5_2 这类是编号，不是量）
DECIMAL = re.compile(r"(?<![A-Za-z\d.])[-−+]?\d+\.\d+(?![\d])")
INTEGER = re.compile(r"(?<![A-Za-z\d.])[-−+]?\d{2,}(?![\d.])")
# URL / DOI 与三段式版本号里的点号不是小数点：它们不是「被引用的量」。
# 依据：参考文献要写 DOI（10.1038/s41467-024-46346-0）、附录要写依赖版本（3.13.14），
# 这些被 DECIMAL 抓成 10.1038 / 3.13 会判成「未登记小数」，而它们根本不指代任何统计量。
# 边界：只剥「http(s):// 开头」「doi.org/ 开头」「10.四位以上数字/ 开头」与「三段以上数字」，
# 剥完必须验证正文里的同样数字仍被抓（selftest 注入 4）。
# **已知盲区**：三段式节号若漏写「第」（如 `见 4.1.1 节`），会被 VERSION 当成版本号静默剥掉，
# 不再报未登记。两段式（`4.4 节`）不受影响、仍会报。实测现有正文在 body_text 之后
# 三段数字为 0 个，故暂不为此再拆规则；节号规范性由人工复核兜底。
URL = re.compile(r"(?:https?://|doi\.org/|10\.\d{4,}/)[^\s，。；、）】]+")
VERSION = re.compile(r"\d+\.\d+\.\d+(?:[+\-][A-Za-z0-9.]+)?")
# 两段式版本号（`networkx 3.7`、`scipy 1.18`）只有**紧跟包名**才是版本；裸写的两段数字
# （`4.4`、`0.05`、`3.7 倍`）仍是统计量。故只剥「白名单包名 + 空白 + 数字.数字」，
# 不把两段式整体放开 —— 否则 `§4.4` 与真值都会被静默吞掉。selftest 注入 5 守这条边界。
PKG_VERSION = re.compile(
    r"(?<![\w.])(?:Python|python|numpy|pandas|scipy|scikit-learn|sklearn|torch|"
    r"matplotlib|networkx|xgboost|joblib|pypdf|openpyxl|statsmodels)"
    r"\s{1,2}\d+\.\d+(?:\.\d+)?(?:[+\-][A-Za-z0-9.]+)?")


# ---------------------------------------------------------------- 基础工具
def norm_token(s: str) -> str:
    """统一减号、去掉正号。只做显示层的归一，不改数值。"""
    s = s.strip().replace(MINUS, "-")
    if s.startswith("+"):
        s = s[1:]
    return s


def decimals_of(s: str) -> int:
    """写法里写了几个小数位（没有小数点返回 0）。"""
    s = norm_token(s)
    return len(s.split(".")[1]) if "." in s else 0


def split_ratio(s: str):
    """把护照 display 里的「分子/分母」形式（如 30/50）拆开；不是该形式则返回 None。"""
    m = re.fullmatch(r"(\d+)/(\d+)", norm_token(s))
    return (m.group(1), m.group(2)) if m else None


def body_text(md: str) -> str:
    """去掉围栏代码、HTML 注释、标题行、URL/DOI、版本号 —— 剩下的才是「被引用的量」所在。"""
    t = FENCE.sub(" ", md)
    t = COMMENT.sub(" ", t)
    t = HEADING.sub(" ", t)
    t = SECTION.sub(" ", t)
    t = URL.sub(" ", t)
    t = PKG_VERSION.sub(" ", t)
    t = VERSION.sub(" ", t)
    return t


def load_passport(path: Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    ents = d["entries"] if isinstance(d, dict) and "entries" in d else d
    out: dict = {}
    dup = []
    for e in ents:
        if e["id"] in out:
            dup.append(e["id"])
        out[e["id"]] = e
    if dup:
        raise SystemExit(f"[FATAL] 护照内重复 id：{sorted(set(dup))}")
    return out


def load_recon(path: Path) -> list:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f) if (r.get("护照id") or "").strip()]


# ---------------------------------------------------------------- 正向
def forward(rows, passport, texts):
    bad, ok = [], 0
    for r in rows:
        f, pid, disp = r["文件"].strip(), r["护照id"].strip(), r["正文写法"].strip()
        if f not in texts:
            bad.append(dict(kind="文件不存在", 文件=f, id=pid))
            continue
        e = passport.get(pid)
        if e is None:
            bad.append(dict(kind="护照无此id", 文件=f, id=pid))
            continue
        t = body_text(texts[f])
        pat = r"(?<![\d.])" + re.escape(disp) + r"(?![\d])"
        if not re.search(pat, t):
            bad.append(dict(kind="正文未出现该写法", 文件=f, id=pid, 写法=disp))
            continue
        # 数值一致：写法 == value 按所写小数位四舍五入（整数则取整）
        # 「30/50」这类 display 只比对分子（分母是语境常数，由正文写法保证）
        val = float(e["value"])
        ratio = split_ratio(disp)
        num = ratio[0] if ratio else disp
        k = decimals_of(num)
        want = round(val, k) if k > 0 else float(round(val))
        got = float(norm_token(num))
        if abs(want - got) > 5e-13:
            bad.append(dict(kind="数值不符", 文件=f, id=pid, 写法=disp,
                            value=e["value"], 按写法位数应为=f"{want}"))
            continue
        ok += 1
    # 同一 id 在同一文件里只许一种写法（红线：一量一写法）
    seen: dict = {}
    for r in rows:
        key = (r["文件"].strip(), r["护照id"].strip())
        seen.setdefault(key, set()).add(norm_token(r["正文写法"]))
    multi = [dict(文件=k[0], id=k[1], 写法=sorted(v)) for k, v in seen.items() if len(v) > 1]
    return dict(n=len(rows), ok=ok, bad=bad + [dict(kind="同一量多写法", **m) for m in multi])


# ---------------------------------------------------------------- 反向
def reverse(rows, texts):
    want: dict = {}
    for r in rows:
        f, disp = r["文件"].strip(), norm_token(r["正文写法"])
        want.setdefault(f, set()).add(disp)
        # 「30/50」在正文里会被切成 30 与 50 两个 token，两者都算已登记
        ratio = split_ratio(disp)
        if ratio:
            want[f].update(ratio)
    miss_dec, miss_int = [], []
    for f, md in texts.items():
        t = body_text(md)
        for tok in sorted(set(norm_token(x) for x in DECIMAL.findall(t))):
            if tok not in want.get(f, set()):
                miss_dec.append(dict(文件=f, token=tok,
                                     次数=len(re.findall(r"(?<![\d.])" + re.escape(tok) + r"(?![\d])", t))))
        for tok in sorted(set(norm_token(x) for x in INTEGER.findall(t))):
            if tok in want.get(f, set()):
                continue
            # 百分数（95% 这类置信水平约定）不设硬门，也不报 WARN
            if re.search(re.escape(tok) + r"\s*%", t):
                continue
            miss_int.append(dict(文件=f, token=tok,
                                 次数=len(re.findall(r"(?<![\d.])" + re.escape(tok) + r"(?![\d])", t))))
    return dict(未登记小数=miss_dec, 未登记整数WARN=miss_int)


# ---------------------------------------------------------------- 主流程
def collect_texts(files=None):
    out = {}
    for p in sorted(PAPER.glob("*.md")):
        if files and p.name not in files:
            continue
        out[str(p.relative_to(ROOT)).replace("\\", "/")] = p.read_text(encoding="utf-8")
    return out


def run(texts=None, recon=None, passport=None, files=None):
    passport = passport if passport is not None else load_passport(NUMBERS)
    rows = recon if recon is not None else load_recon(RECON)
    texts = texts if texts is not None else collect_texts(files)
    fw = forward(rows, passport, texts)
    rv = reverse(rows, texts)
    verdict = "通过" if (not fw["bad"] and not rv["未登记小数"]) else "不通过"
    return dict(结论=verdict, 正向=fw, 反向=rv, 护照条数=len(passport),
                对账行数=len(rows), 检查文件=sorted(texts))


def show(rep, verbose=True):
    fw, rv = rep["正向"], rep["反向"]
    print(f"对账行 {rep['对账行数']} ｜ 正向通过 {fw['ok']}/{fw['n']} ｜ 护照 {rep['护照条数']} 条")
    if fw["bad"]:
        print(f"[FAIL] 正向 {len(fw['bad'])} 条：")
        for b in fw["bad"]:
            print("   ", b)
    if rv["未登记小数"]:
        print(f"[FAIL] 未登记小数 {len(rv['未登记小数'])} 个：")
        for b in rv["未登记小数"]:
            print(f"    {b['token']:>14} ×{b['次数']}  @ {b['文件']}")
    if verbose and rv["未登记整数WARN"]:
        print(f"[WARN] 未登记整数 {len(rv['未登记整数WARN'])} 个（结构数，仅供人工过目）：")
        print("   ", ", ".join(f"{b['token']}({b['次数']})" for b in rv["未登记整数WARN"]))
    print("结论：" + rep["结论"])


# ---------------------------------------------------------------- 阴性对照
def selftest():
    """五道注入，全部必须被检出。任一道漏检 ⇒ 检查器无效 ⇒ 退出码 1。

    注入点从对账表自身取（不写死某个数字），这样换一节正文也不用改测试。
    """
    passport = load_passport(NUMBERS)
    rows = load_recon(RECON)
    texts = collect_texts()
    base = run(texts, rows, passport)
    caught = []

    # 挑一条「写法是小数」的行当注入靶（整数 token 太泛，测不出敏感性）
    idx = next((i for i, r in enumerate(rows)
                if "." in r["正文写法"] and r["文件"].strip() in texts), None)
    if idx is None:
        print("[SELFTEST] 对账表里没有可用的小数行"); return 1
    tgt = rows[idx]
    target, good = tgt["文件"].strip(), tgt["正文写法"].strip()
    md = texts[target]

    # 注入 1：正文里把这个数改掉（对账表不动）→ 反向必须报未登记，正向必须报写法缺失
    evil = (good[:-1] + ("9" if good[-1] != "9" else "8"))
    tampered = md.replace(good, evil, 1)
    if tampered == md:
        print(f"[SELFTEST] 注入 1 失败：正文里找不到 {good}"); caught.append(False)
    else:
        r = run({target: tampered}, rows, passport)
        hit = any(b["token"] == evil for b in r["反向"]["未登记小数"])
        fwd = any(b.get("kind") == "正文未出现该写法" for b in r["正向"]["bad"])
        caught.append(hit and fwd)
        print(f"[SELFTEST] 注入 1 只改正文        → 反向命中={hit} 正向命中={fwd}  （{good} → {evil}）")

    # 注入 2：对账表与正文「一起抄错」→ 数值保真分支必须报
    # （只改 CSV 会被「正文未出现该写法」先拦下，测不到数值比对那一段，故两处同改）
    badrows = [dict(x) for x in rows]
    badrows[idx]["正文写法"] = evil
    r = run({target: tampered}, badrows, passport)
    hit2 = any(b.get("kind") == "数值不符" for b in r["正向"]["bad"])
    caught.append(hit2)
    print(f"[SELFTEST] 注入 2 表与正文同错    → 数值保真命中={hit2}")

    # 注入 3：对账表登记一个不存在的 id → 正向必须报
    badrows = [dict(x) for x in rows]
    badrows[0]["护照id"] = "id_that_does_not_exist"
    r = run(texts, badrows, passport)
    hit3 = any(b.get("kind") == "护照无此id" for b in r["正向"]["bad"])
    caught.append(hit3)
    print(f"[SELFTEST] 注入 3 伪造护照 id    → 正向命中={hit3}")

    # 注入 4：URL/DOI 里的数字不是量，同一串数字出现在正文里就必须是量。
    # 用不存在的探针值，不依赖对账表 —— 否则改一节正文就会让这条测试失效。
    probe = "见 https://doi.org/10.7777/abc 与 doi:10.7777/xyz 两处；另处测得 10.7777 为常数。"
    toks = [norm_token(x) for x in DECIMAL.findall(body_text(probe))]
    hit4 = toks.count("10.7777") == 1
    caught.append(hit4)
    print(f"[SELFTEST] 注入 4 URL 只剥地址段  → URL 内两处被剥、正文一处保留={hit4}"
          f"  （剥后 token={toks}）")

    # 注入 5：版本号规则的边界。包名后的两段号是版本、裸写的两段号是量。
    # 若把两段式整体剥掉（放宽），这条会只剩 0 个 9.8；若规则没生效，会剩 3 个。
    probe = "主环境 networkx 9.8、scipy 7.6；另处裸写 9.8 是统计量。"
    toks5 = [norm_token(x) for x in DECIMAL.findall(body_text(probe))]
    hit5 = toks5.count("9.8") == 1 and "7.6" not in toks5
    caught.append(hit5)
    print(f"[SELFTEST] 注入 5 版本号边界      → 包名后两段号被剥、裸两段号保留={hit5}"
          f"  （剥后 token={toks5}）")

    print(f"\n基线状态：{base['结论']}（反向未登记小数 {len(base['反向']['未登记小数'])} 个）")
    allc = all(caught)
    print(f"阴性对照：{'五道全部检出（检查器有效）' if allc else '存在漏检（检查器无效）'}")
    return 0 if allc else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", default=None, help="报告另存路径")
    ap.add_argument("--files", default=None, help="只校核这些文件名，逗号分隔")
    a = ap.parse_args()

    if a.selftest:
        sys.exit(selftest())

    files = [x.strip() for x in a.files.split(",")] if a.files else None
    rep = run(files=files)
    show(rep)
    if a.json:
        out = ROOT / a.json
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"报告已存：{out}")
    sys.exit(0 if rep["结论"] == "通过" else 1)


if __name__ == "__main__":
    main()
