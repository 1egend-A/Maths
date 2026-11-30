# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；依赖清单与实际版本的对应关系由参赛队复核。
"""q5l · 依赖清单核验（config/requirements.txt 与入包脚本的实际 import 是否一致）

为什么需要：附录 A.1 列出「实际使用的软件」，config/requirements.txt 是它的可执行版。
两者都可能随脚本增删而过期——曾经出现过「列了 statsmodels 但没有任何脚本 import 它，
而 matplotlib / joblib / networkx / xgboost / pypdf 在用却不在表里」。本脚本把这件事机检：

  ① 扫描入包范围内所有 `.py` 的 import，取第三方模块集合；
  ② 模块名 → 分发名（import 名与 pip 名不同的就那一个：sklearn → scikit-learn）；
  ③ 与 config/requirements.txt 比对：缺项（用了没列）、多项（列了没用）、版本不符；
  ④ 任一不满足 → 退出码 1。

只读，不写任何文件。用法：python 证据/Q4/q5l_依赖清单核验.py
"""
from __future__ import annotations

import ast
import json
import re
import sys
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCOPE = json.loads((ROOT / "state/T4.4_入包范围.json").read_text(encoding="utf-8"))
REQ = ROOT / "config" / "requirements.txt"
SKIP = {".git", "__pycache__", ".ipynb_checkpoints", "node_modules", "_备份"}

# import 名 → PyPI 分发名（只有不同名才需要登记）
DIST = {"sklearn": "scikit-learn", "cv2": "opencv-python", "PIL": "pillow", "yaml": "pyyaml"}
# 间接依赖：脚本里不出现 import，但缺了就跑不动（由库在内部调用）。列了不算「多项」。
INDIRECT = {"openpyxl": "pandas.read_excel 读 .xlsx 的引擎（脚本不直接 import）"}
# 明确不参与比对的：标准库由 sys.stdlib_module_names 判，项目内模块见下
LOCAL = {"mfig_cfg", "mfig_col", "mfig_readcsv", "mfig_txt", "mfig_quantile", "mfig_box",
         "mfig_style", "mfig_ticks", "mfig_colorbar", "mfig_cmaps", "mfig_save"}


def in_scope(rel: str) -> bool:
    return any(fnmatch(rel, pat) for pat in SCOPE["include"])


def third_party_imports() -> dict:
    """{模块名: [命中的文件...]}"""
    found: dict[str, list] = {}
    std = set(sys.stdlib_module_names)
    for p in sorted(ROOT.rglob("*.py")):
        if any(s in p.parts for s in SKIP):
            continue
        rel = p.relative_to(ROOT).as_posix()
        if not in_scope(rel):
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError as e:
            print(f"[WARN] 语法无法解析，未纳入扫描：{rel}（{e.msg}）")
            continue
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            for n in names:
                top = n.split(".")[0]
                if top in std or top in LOCAL or top.startswith("_"):
                    continue
                found.setdefault(top, []).append(rel)
    return found


def read_req() -> dict:
    pins = {}
    for ln in REQ.read_text(encoding="utf-8").splitlines():
        s = ln.split("#", 1)[0].strip()
        if not s:
            continue
        m = re.match(r"^([A-Za-z0-9_.\-]+)\s*==\s*([^\s;]+)$", s)
        if not m:
            print(f"[FAIL] requirements 行无法解析：{ln!r}")
            sys.exit(1)
        pins[m.group(1).lower()] = m.group(2)
    return pins


def main() -> int:
    import importlib.metadata as md

    used = third_party_imports()
    wants = {DIST.get(k, k).lower(): k for k in used}
    pins = read_req()

    missing = sorted(set(wants) - set(pins))
    extra = sorted(set(pins) - set(wants) - set(INDIRECT))
    indirect = sorted(set(pins) & set(INDIRECT))
    badver = []
    for dist, mod in sorted(wants.items()):
        if dist not in pins:
            continue
        try:
            have = md.version(dist)
        except Exception:
            badver.append((dist, pins[dist], "（未安装）"))
            continue
        if have != pins[dist]:
            badver.append((dist, pins[dist], have))

    print(f"入包脚本 {len({f for v in used.values() for f in v})} 个，第三方模块 {len(used)} 个")
    print("  " + "、".join(f"{m}({len(v)})" for m, v in sorted(used.items(), key=lambda x: -len(x[1]))))
    print(f"\nrequirements 登记 {len(pins)} 项：{'、'.join(sorted(pins))}")
    if indirect:
        print("  其中间接依赖：" + "；".join(f"{k}（{INDIRECT[k]}）" for k in indirect))

    if missing:
        print(f"\n[FAIL] 用了但没列（{len(missing)}）：{'、'.join(missing)}")
    if extra:
        print(f"\n[FAIL] 列了但没用（{len(extra)}）：{'、'.join(extra)}")
    if badver:
        print(f"\n[FAIL] 版本不符（{len(badver)}）：")
        for d, want, have in badver:
            print(f"  {d}: 清单 {want} ｜ 实测 {have}")
    if missing or extra or badver:
        return 1
    print("\n[OK] 清单与实际 import、实际安装版本三方一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
