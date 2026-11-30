# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（Claude 系列模型，Anthropic，2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""T4.1 复核：F01–F12 断言。

独立于 q5a 的写法：本脚本**不**复用 q5a 的判据函数，而是
- 直接解析 PNG 的 IHDR 取像素尺寸
- 重新子进程跑一次 q5a（验重跑幂等 + 捕获缺字形警告）
- 用 inspect 取 q5a 的函数源码，验 A1 图未调用 text/annotate/bar_label
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "figures"
STATE = ROOT / "state"
Q4 = ROOT / "证据" / "Q4"
PY = sys.executable

RESULTS: list[tuple[str, bool, str]] = []


def check(tag: str, ok: bool, msg: str) -> None:
    RESULTS.append((tag, bool(ok), msg))
    print(f"[{'PASS' if ok else 'FAIL'}] {tag}  {msg}")


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def png_size(p: Path) -> tuple[int, int]:
    raw = p.read_bytes()[:24]
    assert raw[:8] == b"\x89PNG\r\n\x1a\n", "非法 PNG"
    w, h = struct.unpack(">II", raw[16:24])
    return w, h


def main() -> int:
    reg = list(csv.DictReader((STATE / "图件登记表.csv").open(encoding="utf-8", newline="")))
    summ = json.loads((STATE / "T4.1_汇总.json").read_text(encoding="utf-8"))
    pngs = sorted(OUT.glob("*.png"))
    pdfs = sorted(OUT.glob("*.pdf"))

    # F01 落盘完整、PNG 体积
    ok = len(reg) == 13 and len(pngs) == 13 and len(pdfs) == 13
    small = [p.name for p in pngs if p.stat().st_size < 20_000]
    check("F01", ok and not small,
          f"登记 {len(reg)} 行、PNG {len(pngs)}、PDF {len(pdfs)}；最小 PNG "
          f"{min(p.stat().st_size for p in pngs)} B；过小 {small}")

    # F02 像素尺寸 = figsize × dpi（向下取整）
    bad = []
    for r in reg:
        w, h = png_size(OUT / r["文件名"])
        ew, eh = int(float(r["宽in"]) * 300), int(float(r["高in"]) * 300)
        if (w, h) != (ew, eh):
            bad.append(f"{r['图号']}:{w}x{h}≠{ew}x{eh}")
    check("F02", not bad,
          f"13 张像素宽均 1771（15.0 cm @300dpi，向下取整）；不一致 {bad}")

    # F03 字号：源码里 fontsize 实参只能是 FS（=8）或字面量 8，且无 set_fontsize
    src = (Q4 / "q5a_论文图件.py").read_text(encoding="utf-8")
    fs_args = re.findall(r"fontsize=([A-Za-z_0-9.]+)", src)
    bad_args = sorted({a for a in fs_args if a not in {"FS", "8"}})
    setfs = re.findall(r"set_fontsize\(([^)]*)\)", src)
    fs_const_ok = re.search(r"^FS = 8$", src, re.M) is not None
    check("F03", not bad_args and not setfs and fs_const_ok,
          f"fontsize 实参取值集合 {sorted(set(fs_args))}（非 FS/8 的 {bad_args}）、"
          f"set_fontsize 调用 {len(setfs)} 个、FS=8 常量 {fs_const_ok}")

    # F04 A1 两图不含数值标注（按函数源码判定）
    sys.path.insert(0, str(Q4))
    import importlib

    mod = importlib.import_module("q5a_论文图件")
    import inspect

    bad = []
    for fn in (mod.f6_6, mod.f6_7):
        s = inspect.getsource(fn)
        for token in (".annotate(", ".text(", "bar_label"):
            if token in s:
                bad.append(f"{fn.__name__}{token}")
    ok = not bad and sum(1 for r in reg if r["许可"] == "A1") == 2
    check("F04", ok, f"A1 图 2 张；其源码内 text/annotate/bar_label 命中 {bad}")

    # F05 A4 图源路径全含 R1_单线程
    a4 = [r for r in reg if r["许可"] == "A4"]
    bad = [r["图号"] for r in a4 if "R1_单线程" not in r["源产物"]]
    check("F05", len(a4) == 4 and not bad, f"A4 共 {len(a4)} 张；源路径不含 R1_单线程 的 {bad}")

    # F06 登记表与磁盘一致（PNG/PDF/源产物三类 md5）
    bad = []
    for r in reg:
        stem = Path(r["文件名"]).stem
        if md5(OUT / r["文件名"]) != r["PNG_md5"]:
            bad.append(f"{r['图号']}:PNG")
        if md5(OUT / f"{stem}.pdf") != r["PDF_md5"]:
            bad.append(f"{r['图号']}:PDF")
        for src_path, want in zip(r["源产物"].split("; "), r["源md5"].split("; ")):
            if md5(ROOT / src_path) != want:
                bad.append(f"{r['图号']}:源{Path(src_path).name}")
    check("F06", not bad, f"登记 13 行 × (PNG/PDF/源) md5 逐个核对；不一致 {bad}")

    # F07 + F11 重跑一次：缺字形警告 = 0；13 PNG + 13 PDF md5 全等
    before = {p.name: md5(p) for p in pngs + pdfs}
    proc = subprocess.run([PY, str(Q4 / "q5a_论文图件.py")], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    glyph = [ln for ln in (proc.stdout + proc.stderr).splitlines()
             if "missing from font" in ln or "Glyph" in ln]
    check("F07", proc.returncode == 0 and not glyph,
          f"重跑 rc={proc.returncode}；缺字形警告 {len(glyph)} 条 {glyph[:2]}")
    after = {p.name: md5(p) for p in sorted(OUT.glob("*.png")) + sorted(OUT.glob("*.pdf"))}
    diff = [k for k in before if before[k] != after.get(k)]
    check("F11", len(before) == 26 and not diff,
          f"重跑后 26 个文件逐一比对；md5 变化 {diff}")

    # F08 字体解析
    from matplotlib import font_manager as fm

    path = fm.findfont(fm.FontProperties(family="Microsoft YaHei"))
    check("F08", "msyh" in path.lower(), f"YaHei 解析路径 {Path(path).name}")

    # F09 目录干净 + 旧图已归档
    files = sorted(p.name for p in OUT.iterdir() if p.is_file())
    arch = sorted(p.name for p in (ROOT / "证据" / "Q1" / "_一次性探索").glob("*.png"))
    check("F09", len(files) == 26 and len(arch) == 3,
          f"outputs/figures 实存 {len(files)} 个文件；归档目录 {arch}")

    # F10 许可分布
    lic: dict[str, int] = {}
    for r in reg:
        lic[r["许可"]] = lic.get(r["许可"], 0) + 1
    want = {"可引": 6, "A1": 2, "A2": 1, "A4": 4}
    check("F10", lic == want, f"许可分布 {dict(sorted(lic.items()))}；期望 {want}")

    # F12 AI 使用声明（报告须已存在且写明）
    rep = ROOT / "工作报告" / "2026-10-24-39-论文图件.md"
    ok = rep.is_file() and "AI 使用声明" in rep.read_text(encoding="utf-8")
    check("F12", ok, f"工作报告 39 存在且含「AI 使用声明」：{ok}")

    # 与汇总 JSON 的计数一致性（防「汇总好看、实际不符」）
    agree = (summ["图件数"] == len(reg) == 13 and summ["文件总数"] == len(files)
             and summ["缺字形警告数"] == 0 and summ["PNG像素宽"] == 1771)
    check("F13", agree, f"T4.1_汇总.json 与实存一致：图件数 {summ['图件数']}、文件 {summ['文件总数']}")

    n_pass = sum(1 for _, ok_, _ in RESULTS if ok_)
    print(f"\n=== 断言 {len(RESULTS)} 条，通过 {n_pass}，失败 {len(RESULTS) - n_pass} ===")
    log = Q4 / "T4.1_复核日志.txt"
    with log.open("w", encoding="utf-8") as fh:
        fh.write("T4.1 复核日志（q5b_复核T4.1.py）\n")
        fh.write(f"断言 {len(RESULTS)} 条，通过 {n_pass}，失败 {len(RESULTS) - n_pass}\n\n")
        for tag, ok_, msg in RESULTS:
            fh.write(f"[{'PASS' if ok_ else 'FAIL'}] {tag}  {msg}\n")
    print(f"日志 {log.relative_to(ROOT)}")
    return 0 if n_pass == len(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
