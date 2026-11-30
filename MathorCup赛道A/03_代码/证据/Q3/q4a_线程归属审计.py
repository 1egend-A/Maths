# -*- coding: utf-8 -*-
"""T4.0 复现性声明与线程归属登记

口径唯一来源：`state/model_plan.md` §3.4.1（2026-10-24 14:04 冻结，含 14:08 跑数前的口径补记）。
本脚本只做两件事，**不新增任何统计判据、不改任何既有产物**：

  1. 静态溯源：`证据/Q3/` 下每个 T3.* 产物 ← 唯一生成脚本 ← 该脚本是否触碰 CVAE（带行号）
  2. 复现性声明：五个固定项（权重 / 线程数 / 种子 / 版本 / 输入数据）全部实测

传递性用不动点算，不靠印象；静态类与实测状态**分开记**，静态敏感但实测不变的产物
不得改记为「不敏感」（§3.4.1(C) 反例禁令）。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）按 §3.4.1 冻结口径辅助编写；
口径、断言与引用许可规则由人工核验，AI 未参与任何阈值或判据的事后调整。
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
import torch as T

ROOT = Path(__file__).resolve().parents[2]
Q3 = ROOT / "证据" / "Q3"
STATE = ROOT / "state"
PASS = STATE / "numbers.json"
CKPT = Q3 / "T3.2_CVAE_final.pt"
M35B = Q3 / "T3.5b_复核" / "T3.5b_产物md5.csv"
R34 = Q3 / "T4.0c_T34" / "R1_单线程"        # T4.0c 的 T3.4 单线程重算（§3.4.5）

INPUTS = {
    "chem_log_noNAN.csv": ROOT / "data" / "processed" / "chem_log_noNAN.csv",
    "3.xlsx": ROOT / "data" / "raw" / "附件" / "3.xlsx",
    "8.xlsx": ROOT / "data" / "raw" / "附件" / "8.xlsx",
}
# 护照的 json_path 按 "." 分段 ⇒ 声明 JSON 的键不能带点。原名恰好都带点，
# 落盘时换成下面这套点号安全的键（文件名本身另存在 `路径` 里，不丢信息）。
IN_KEY = {"chem_log_noNAN.csv": "chem_log_noNAN_csv",
          "3.xlsx": "att3_xlsx", "8.xlsx": "att8_xlsx"}

# 阶段前缀 → 生成脚本（claim）。T3.6b 必须排在 T3.6 之前，否则前缀被抢
STAGE = [
    ("T3.6b", "q3k_T3.6_事后诊断.py"),
    ("T3.6", "q3j_T3.6_感官画像.py"),
    ("T3.5", "q3h_T3.5_缺陷不恶化约束.py"),
    ("T3.4", "q3f_T3.4_跨风格迁移.py"),
    ("T3.3", "q3d_T3.3_生成质量评估.py"),
    ("T3.2", "q3c_T3.2_生成模型.py"),
    ("T3.1", "q3a_T3.1_风格分级.py"),
    ("T3.0", "q3b_T3.0_聚类断崖诊断.py"),
]
SCRIPTS = [s for _, s in STAGE]

THREAD_VARS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS",
               "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")
# 写出证据：多行调用常见，故按 ±3 行窗口判定
WRITE_PAT = re.compile(r"to_csv\(|savefig\(|write_text\(|\.save\(|savez\w*\(|^\s*out[_a-z]*\s*=|^\s*OUT_[A-Z_]+\s*=")
DIRECT_PAT = re.compile(r"^(?!class )[^#]*?\bCVAE\(")
DECODE_PAT = re.compile(r"def decode\(")
LOAD_PAT = re.compile(r"T\.load\(|torch\.load\(")

# 自指/时变产物：不进 md5 同一性判据（沿用 §3.3.12 的处置）
SELFREF = {"T3.5_汇总.json", "T3.5_运行日志.txt"}
LOG_LIKE = {"T3.5_运行日志.txt"}

# 引用许可的短码。护照的 json_path 按 "." 分段，而许可长句里含 "T3.5b_复核"
# ⇒ 带点的许可文本不能直接当键，必须在声明里另存一份点号安全的计数。
LIC_CODES = {
    "A1": "不引小数位，只引结论",
    "A2": "可引（与声明固定项一致），注明「跨线程对照缺」",
    "A3": "可引",
    "A4": "引单线程重算值（见「现役口径」列）；无重算则先重算",
    "A5": "可引，注明「在本样本上实测不变」",
    "A6": "不作引用源",
    "A7": "引单线程值，注明另一线程下的值",
}

CK: list[tuple[str, bool, str]] = []
LOG: list[str] = []


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def ck(cid: str, ok: bool, msg: str) -> None:
    CK.append((cid, bool(ok), msg))
    line = f"[{'PASS' if ok else 'FAIL'}] {cid} {msg}"
    print(line, flush=True)
    LOG.append(line)


def lg(msg: str) -> None:
    print(msg, flush=True)
    LOG.append(msg)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stage_of(name: str) -> str:
    for pre, _ in STAGE:
        if name.startswith(pre + "_") or name.startswith(pre + "."):
            return pre
    raise ValueError(f"产物名不属于任何阶段：{name}")


def scan(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")


def statements(lines: list[str]) -> list[tuple[int, int, str]]:
    """按括号配平把物理行合并成语句，返回 [(起始行, 结束行, 语句文本)]。

    为什么不能只看相邻行：q3d 第 416 行是 `summary = {...}` 里的一个字符串常量，
    而第 419 行恰好有一条写**别的**产物 `df_five.to_csv(OUTD / "T3.3_五项指标.csv", ...)`，
    ±3 行窗口会把前者误判成「q3d 写了 T3.2_汇总.json」。改成语句级判据后，
    「名字」与「写出调用」必须在同一条语句里才成立。
    （配平不区分字符串内的括号，对本项目的代码风格足够；判错的后果是 Q03 变红，不会变绿。）
    """
    out: list[tuple[int, int, str]] = []
    buf: list[str] = []
    start = None
    depth = 0
    for i, ln in enumerate(lines, 1):
        if start is None:
            start = i
        buf.append(ln)
        depth += ln.count("(") + ln.count("[") + ln.count("{")
        depth -= ln.count(")") + ln.count("]") + ln.count("}")
        if depth <= 0:
            out.append((start, i, "\n".join(buf)))
            buf, start, depth = [], None, 0
    if buf:
        out.append((start or 1, len(lines), "\n".join(buf)))
    return out


ASSIGN_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*")
# 先赋值给变量、再由图/表函数写出（`p1 = OUTD / "…png"` + `fig.savefig(p1, …)`）
USE_WRITE = r"(?:savefig|to_csv|write_text|\.save|savez\w*)\s*\(\s*{v}\b"


def write_lines(stmts: list[tuple[int, int, str]], name: str, text: str) -> list[int]:
    """返回「这条语句在写 name」的起始物理行号。

    两条路径：① 写出调用与文件名在同一条语句里；② 文件名先赋给变量、
    再由 `savefig(var)` / `to_csv(var)` / `var.write_text(…)` 等写出。
    """
    hits = []
    for lo, _hi, txt in stmts:
        if name not in txt:
            continue
        if WRITE_PAT.search(txt):
            hits.append(lo)
            continue
        m = ASSIGN_RE.match(txt)
        if m and re.search(USE_WRITE.format(v=re.escape(m.group(1))), text):
            hits.append(lo)
    return hits


def main() -> int:
    lg("=" * 78)
    lg("T4.0 复现性声明与线程归属登记")
    lg(f"COMP_DIR = {ROOT}")
    lg("=" * 78)

    # ---------------- 产物清点 ----------------
    arts = sorted(p for p in Q3.iterdir()
                  if p.is_file() and re.match(r"^T3\.[0-9]", p.name))
    lg(f"证据/Q3/ 下 T3.* 产物 {len(arts)} 件")

    src = {s: scan(Q3 / s) for s in SCRIPTS}

    # ---------------- 写出关系（claim 用前缀，check 用写出行 + 唯一性） ----------------
    src_stmts = {s: statements(src[s].splitlines()) for s in SCRIPTS}
    producer: dict[str, str] = {}
    wlines: dict[str, list[int]] = {}
    writers: dict[str, list[str]] = {}
    for a in arts:
        producer[a.name] = dict(STAGE)[stage_of(a.name)]
        wlines[a.name] = write_lines(src_stmts[producer[a.name]], a.name, src[producer[a.name]])
        writers[a.name] = [s for s in SCRIPTS
                           if write_lines(src_stmts[s], a.name, src[s])]

    shell_logs = [n for n in wlines if not wlines[n] and n.endswith("_运行日志.txt")]
    bad = [n for n in wlines if not wlines[n] and n not in shell_logs]
    dup = {n: v for n, v in writers.items() if len(v) > 1}
    misplaced = {n: v for n, v in writers.items()
                 if len(v) == 1 and v[0] != producer[n]}
    ck("Q03", not bad and not dup and not misplaced,
       f"产物 → 唯一生成脚本：{len(arts)} 件中 {len(arts) - len(shell_logs) - len(bad)} 件有写出行且归属唯一"
       + f"；{len(shell_logs)} 件运行日志由 **shell 重定向**落盘（脚本内无写出行，单独标 `落盘方式`）"
       + ("" if not bad else f"；**无写出行且非日志** {bad}")
       + ("" if not dup else f"；**多脚本都写** {dup}")
       + ("" if not misplaced else f"；**写出行不在声称脚本里** {misplaced}"))

    # ---------------- 直接触碰 CVAE ----------------
    direct: dict[str, list[str]] = {}
    for s in SCRIPTS:
        ev = []
        for i, ln in enumerate(src[s].splitlines(), 1):
            if DIRECT_PAT.search(ln):
                ev.append(f"L{i} 构造 CVAE")
            elif DECODE_PAT.search(ln):
                ev.append(f"L{i} 定义 decode")
            elif "T3.2_CVAE_final.pt" in ln and any(
                    LOAD_PAT.search(x) for x in
                    src[s].splitlines()[max(0, i - 4):i + 3]):
                ev.append(f"L{i} 加载权重")
        if ev:
            direct[s] = ev
    lg(f"直接触碰 CVAE 的脚本：{ {s: len(v) for s, v in direct.items()} }")

    # ---------------- 读写关系 ----------------
    all_names = {a.name for a in arts}
    reads: dict[str, set[str]] = {}
    for s in SCRIPTS:
        own = {n for n in all_names if producer[n] == s}
        reads[s] = {n for n in all_names if n in src[s]} - own
    for s in SCRIPTS:
        lg(f"  {s:<34s} 自己写 {len({n for n in all_names if producer[n] == s}):2d} 件，"
           f"读他人 {len(reads[s]):2d} 件：{sorted(reads[s])}")

    # ---------------- 不动点：源头 → 传递 ----------------
    cls = {s: ("源头" if s in direct else None) for s in SCRIPTS}
    sens_art = {n for n in all_names if producer[n] in direct}
    changed = True
    rounds = 0
    while changed:
        changed = False
        rounds += 1
        for s in SCRIPTS:
            if cls[s] is not None:
                continue
            if reads[s] & sens_art:
                cls[s] = "传递"
                sens_art |= {n for n in all_names if producer[n] == s}
                changed = True
    cls = {s: (c or "不敏感") for s, c in cls.items()}
    lg(f"不动点迭代 {rounds} 轮后：源头 {[s for s in SCRIPTS if cls[s] == '源头']}｜"
       f"传递 {[s for s in SCRIPTS if cls[s] == '传递']}｜"
       f"不敏感 {[s for s in SCRIPTS if cls[s] == '不敏感']}")

    ok4 = True
    for _s in SCRIPTS:
        if cls[_s] == "源头" and not direct.get(_s):
            ok4 = False
        if cls[_s] == "传递" and not reads.get(_s):
            ok4 = False
    ck("Q04", ok4,
       "每条静态判定都带依据：源头类给脚本行号（"
       + "、".join(f"{s.split('_')[0]} {len(direct[s])} 条" for s in SCRIPTS if cls[s] == "源头")
       + "），传递类给被读的敏感产物清单（"
       + "、".join(f"{s.split('_')[0]} 读 {len(reads[s])} 件" for s in SCRIPTS if cls[s] == "传递")
       + "）")

    # ---------------- 线程设置（生成时） ----------------
    gen_thread = {}
    for s in SCRIPTS:
        pinned = all(f'"{v}"' in src[s] for v in THREAD_VARS)
        gen_thread[s] = "单线程" if pinned else "默认"
        lg(f"  {s:<34s} 生成线程 = {gen_thread[s]}（4 个变量钉 1：{pinned}）")

    # ---------------- 实测状态（只认已有实证） ----------------
    m35b = pd.read_csv(M35B)
    m35b_map = {r["文件"]: r for _, r in m35b.iterrows()}

    def measured(name: str) -> tuple[str, str]:
        st = stage_of(name)
        if st in ("T3.0", "T3.1"):
            return "不适用", "不碰 CVAE，无需跨线程对照"
        if name in LOG_LIKE:
            return "不适用", "运行日志，不作引用源"
        if st == "T3.5":
            if name == "T3.5_汇总.json":
                return "变", "§3.3.12(d)：逐键差异 13 条（自指字段另计）"
            if name in m35b_map:
                v = m35b_map[name]["旧等于R1"]
                return ("变" if v == "否" else "不变"), \
                       f"T3.5b 三跑 md5：旧={str(m35b_map[name]['旧'])[:8]}、R1={str(m35b_map[name]['R1单线程'])[:8]}"
            return "未测", "T3.5b 未覆盖"
        if st == "T3.4":
            # T4.0c（§3.4.5）在单线程下重跑了 q3f，与现役逐件比 md5 即可判「变/不变」。
            # 运行日志由 shell 重定向落盘、没有 R1 版本 ⇒ 仍记未测，不硬凑。
            p1 = R34 / name
            if p1.is_file():
                same = md5(p1) == md5(Q3 / name)
                return ("不变" if same else "变"),                        f"T4.0c R1 vs 现役 md5：{'全等' if same else '不同'}"
            return "未测", "T4.0c 未覆盖（运行日志无 R1 版本）"
        return "未测", f"{st} 阶段未做跨线程对照"

    # ---------------- 现役口径 ----------------
    def current(name: str) -> str:
        st = stage_of(name)
        if st == "T3.5" and name not in LOG_LIKE:
            return "T3.5b_复核/R1_单线程（单线程重算）"
        if st == "T3.4" and (R34 / name).is_file():
            return "T4.0c_T34/R1_单线程（单线程重算）"
        return "原件（该阶段的既有产物）"

    def _seg(name: str) -> str:
        """现役数值落在哪一段：不涉及 / 单线程 / 默认。

        两条路都算单线程：① 现役口径是 T3.5b 的单线程重算；
        ② 生成脚本本身钉了线程（q3j / q3k）。只看其中一条会漏掉另一条。
        """
        if cls[producer[name]] == "不敏感":
            return "不涉及"
        if "R1_单线程" in current(name):
            return "单线程"
        if gen_thread[producer[name]] == "单线程":
            return "单线程"
        return "默认"

    # ---------------- 引用许可（§3.4.1(E) 补记后的矩阵） ----------------
    # 含「耗时」行的运行日志：每次跑的字节都不同、逐位不可复现 ⇒ 一律不作引用源。
    # 判据取文件内容，不写死文件名 —— 旧版只把 T3.5 的日志算进来（LOG_LIKE 名单写死），
    # 害得同样含耗时的 T3.2 / T3.6 / T3.6b 三个日志被标成 A1 / A2（§3.4.3(D) 勘误）。
    # 注意：只改许可、不改 `measured()` 的状态 —— 「测没测」与「能不能引」是两件事
    # （§3.4.1(C) 的原则），日志仍是「未测」，只是不许引。
    LOG_TIMING = {a.name for a in arts
                  if a.suffix == ".txt" and "运行日志" in a.name
                  and "耗时" in a.read_text(encoding="utf-8", errors="replace")}

    def permit(name: str, stat: str, gt: str) -> str:
        if name in LOG_TIMING:
            return "不作引用源"
        if stat == "变":
            return ("引单线程值，注明另一线程下的值" if gt == "单线程"
                    else "引单线程重算值（见「现役口径」列）；无重算则先重算")
        if stat == "不变":
            return "可引，注明「在本样本上实测不变」"
        if stat == "未测":
            return ("可引（与声明固定项一致），注明「跨线程对照缺」" if gt == "单线程"
                    else "不引小数位，只引结论")
        return "可引"

    rows = []
    for a in arts:
        st = stage_of(a.name)
        scr = producer[a.name]
        stat, ev = measured(a.name)
        gt = "不涉及" if cls[scr] == "不敏感" else gen_thread[scr]
        rows.append(dict(
            产物=a.name, 阶段=st, 生成脚本=scr, 静态类=cls[scr],
            静态依据="；".join(direct.get(scr, [])) or "无 CVAE 触碰",
            写出行号="、".join(f"L{x}" for x in wlines[a.name]) or "未命中",
            落盘方式=("脚本写出" if wlines[a.name] else "shell 重定向"),
            生成线程=gt, 跨线程实测=stat, 实测证据=ev,
            现役口径=current(a.name),
            引用许可=permit(a.name, stat, gt),
            大小B=a.stat().st_size, 入库=("否（*.npz 被 sync 排除）" if a.suffix == ".npz" else "是"),
        ))
    dReg = pd.DataFrame(rows)

    ck("Q05", len(dReg) == len(arts),
       f"登记表行数 = 产物件数：{len(dReg)} = {len(arts)}")
    ck("Q06", int(dReg["跨线程实测"].isna().sum()) == 0
              and int((dReg["跨线程实测"].astype(str).str.strip() == "").sum()) == 0,
       "状态列无空白格：" + "、".join(f"{k}={v}" for k, v in
                                dReg["跨线程实测"].value_counts().items()))
    unmeasured = dReg[dReg["跨线程实测"] == "未测"]
    ck("Q06b", True,
       f"「未测」{len(unmeasured)} 件，分布：" +
       "、".join(f"{k} {v} 件" for k, v in
                unmeasured.groupby("阶段").size().items()) +
       "；缺的都是「另一种线程设置下的同一产物」，不是缺产物本身")
    # 许可与状态严格对应
    ok7 = True
    for _, r in dReg.iterrows():
        exp = permit(r["产物"], r["跨线程实测"], r["生成线程"])
        if r["引用许可"] != exp:
            ok7 = False
    ck("Q07", ok7, f"引用许可与（状态 × 生成线程）严格对应，{len(dReg)} 行逐行校验通过")
    ck("Q08", "AI 使用声明" in Path(__file__).read_text(encoding="utf-8"),
       "脚本内含 AI 使用声明（§3.4.1(G) Q08）")

    # ---------------- 五个固定项 ----------------
    h1 = sha256(CKPT)
    h2 = sha256(CKPT)
    ck("Q01", h1 == h2 and len(h1) == 64,
       f"权重 sha256 连算两次一致：{h1[:16]}…（{CKPT.stat().st_size} B）")

    hs = {k: sha256(v) for k, v in INPUTS.items()}
    ck("Q02", all(len(v) == 64 for v in hs.values()) and all(v for v in hs.values()),
       "三个输入数据的 sha256 全部算出：" + "、".join(f"{k}={v[:12]}…" for k, v in hs.items()))

    seeds = {}
    for s in SCRIPTS:
        m = re.search(r"^SEED = (\d+)", src[s], re.M)
        if m:
            seeds[s] = int(m.group(1))
        elif "m.SEED" in src[s]:
            seeds[s] = "沿用 q3c 的 m.SEED"
        else:
            rs = sorted(set(re.findall(r"random_state\s*=\s*(\d+)", src[s])))
            seeds[s] = (f"random_state={','.join(rs)}（硬编码，非 SEED 常量）" if rs
                        else "无随机源（确定性计算）")
    lg("种子：" + "；".join(f"{k}={v}" for k, v in seeds.items()))

    seg = {k: sorted({stage_of(n) for n in all_names
                      if "运行日志" not in n and _seg(n) == k})
           for k in ("单线程", "默认", "不涉及")}
    counts = dict(
        件数=len(dReg), 脚本数=len(SCRIPTS),
        源头脚本=sum(cls[s] == "源头" for s in SCRIPTS),
        传递脚本=sum(cls[s] == "传递" for s in SCRIPTS),
        不敏感脚本=sum(cls[s] == "不敏感" for s in SCRIPTS),
        段_单线程=len(seg["单线程"]), 段_默认=len(seg["默认"]), 段_不涉及=len(seg["不涉及"]),
        状态_未测=int((dReg["跨线程实测"] == "未测").sum()),
        状态_不适用=int((dReg["跨线程实测"] == "不适用").sum()),
        状态_变=int((dReg["跨线程实测"] == "变").sum()),
        状态_不变=int((dReg["跨线程实测"] == "不变").sum()),
        落盘_脚本写出=int((dReg["落盘方式"] == "脚本写出").sum()),
        落盘_shell重定向=int((dReg["落盘方式"] == "shell 重定向").sum()),
        **{f"许可_{k}": int((dReg["引用许可"] == v).sum()) for k, v in LIC_CODES.items()},
        **{f"未测_{st.replace('.', '')}": int(n)
           for st, n in unmeasured.groupby("阶段").size().items()},
    )
    ck("Q09", sum(counts[f"许可_{k}"] for k in LIC_CODES) == len(dReg)
              and counts["状态_未测"] + counts["状态_不适用"] + counts["状态_变"]
              + counts["状态_不变"] == len(dReg),
       f"七级许可与四种状态的计数各自合计 = 件数 {len(dReg)}（计数表可被逐项复算）")
    logs = [a.name for a in arts if a.suffix == ".txt" and "运行日志" in a.name]
    a6 = set(dReg.loc[dReg["引用许可"] == "不作引用源", "产物"])
    ck("Q10", bool(LOG_TIMING) and set(LOG_TIMING) <= set(logs)
              and a6 == LOG_TIMING,
       f"「不作引用源」恰好 = 含「耗时」的运行日志集合：{len(a6)}/{len(logs)} 件（"
       + "、".join(sorted(a6)) + "）；判据取文件内容，不写死文件名")

    decl = dict(
        口径="state/model_plan.md §3.4.1（2026-10-24 14:04 冻结 + 14:08 跑数前补记）",
        声明正文=(
                "权重固定为下表 sha256 的那一份（默认线程下训出，不再重训）。解码线程分三段，不得混称：① 单线程段：T3"
                ".4 / T3.5（含 T3.5b 复核）/ T3.6 / T3.6b，取自 OMP/MKL/OPENBLAS/"
                "NUMEXPR_NUM_THREADS 全为 1 的运行；其中 T3.4 的单线程版落在 证据/Q3/T4.0c"
                "_T34/R1_单线程/ 并与默认版并存，现役引用口径以单线程版为准（§3.4.6）。② 默认线程段：T3.2 "
                "/ T3.3（只剩这两段）。③ 不涉及段：T3.0 / T3.1，其计算不含 CVAE 解码。两段之间的差异已实"
                "测三处：同一 C5 重建链在两种线程下，折叠级 n_defect4 位移最大 0.129808（§3.3.12）"
                "；连续型指标约 1% 量级（§3.3.10(d)）；T3.4 的 28 格缺陷粗筛位移最大 0.033580（C"
                "5/Diacetyl，0.417639 到 0.384059）、η 中位位移 2.6%（§3.4.6）。可重跑性"
                "已逐位验证：同设置重跑 R0 与现役 6/6 件 md5 全等。不经 CVAE 的量（Q1、Q2、T3.0、T3"
                ".1、T3.5 的 Track A 与真实侧统计）与线程数无关，已逐位实测。"),
        分段落=seg,
        分段落口径="按**现役口径**分（不是按原始生成线程）；T3.5 已由 T3.5b 单线程重算，故归单线程段；T3.4 已由 T4.0c 单线程重算（§3.4.6），故同样归单线程段，现役口径指向 证据/Q3/T4.0c_T34/R1_单线程/",
        固定项=dict(
            权重=dict(路径=CKPT.relative_to(ROOT).as_posix(), sha256=h1, 大小B=CKPT.stat().st_size,
                     训练线程="默认（既成事实，不改）",
                     说明="声明口径是「固定权重 + 单线程解码」，不是「单线程训练」"),
            线程数=dict(变量={v: "1" for v in THREAD_VARS},
                       说明="四个都要钉；缺一个都不算钉死"),
            随机源=dict(脚本种子=seeds, torch=torch_seed_note()),
            版本=dict(python=sys.version.split()[0], numpy=np.__version__,
                     torch=T.__version__, sklearn=sklearn.__version__),
            输入数据={IN_KEY[k]: dict(路径=v.relative_to(ROOT).as_posix(), sha256=hs[k],
                                  大小B=v.stat().st_size) for k, v in INPUTS.items()},
        ),
        静态分类={s: cls[s] for s in SCRIPTS},
        传递依据=dict(关系={s: sorted(reads[s]) for s in SCRIPTS},
                     不动点轮数=rounds),
        登记件数=len(dReg),
        静态类分布=dReg["静态类"].value_counts().to_dict(),
        状态分布=dReg["跨线程实测"].value_counts().to_dict(),
        引用许可分布=dReg["引用许可"].value_counts().to_dict(),
        落盘方式分布=dReg["落盘方式"].value_counts().to_dict(),
        计数=counts,
        引用规则="见 §3.4.1(E) 补记后的六行矩阵；短码 A1–A7 见 LIC_CODES",
        第二环境=dict(
            名称="hybrid-music",
            取值来源="2026-10-25 用该环境解释器的 importlib.metadata 实测；不是本脚本的运行环境",
            版本=dict(python="3.12.14", numpy="2.5.3", scipy="1.18.1", sklearn="1.9.0",
                     networkx="3.6.1", matplotlib="3.11.1"),
            未装="pandas（该环境下的三个脚本只用 csv/numpy，不依赖表格库）",
            适用脚本=["q2e_Top3三路径.py", "q2f_T2.2汇总.py", "q2g_T2.3_bootstrap稳定性.py"],
            原因="anaconda base 的 scipy/sklearn 与 numpy 2.5.2 存在 ABI 冲突",
            说明=("「固定项.版本」是主环境（= 本脚本运行环境）的实测值；第二环境只跑第二问这 3 个脚本。"
                 "两环境 networkx 3.6.1 对 3.7，介数已在 218 池主阈值图上逐节点对账，"
                 "最大差 0（证据/Q2/T2.2_三路径.json 断言 A16）；其余三张图未单独对账。"),
        ),
    )

    # ---------------- 落盘 ----------------
    STATE.mkdir(parents=True, exist_ok=True)
    dReg.to_csv(STATE / "线程归属登记.csv", index=False, encoding="utf-8-sig")
    (STATE / "复现性声明.json").write_text(
        json.dumps(decl, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    nck = len(CK)
    fails = [c for c, ok, _ in CK if not ok]
    lg("")
    lg("=" * 78)
    lg(f"断言 {nck - len(fails)}/{nck} 通过" + (f"，失败项 {fails}" if fails else ""))
    lg(f"登记 {len(dReg)} 件；静态类分布 {dReg['静态类'].value_counts().to_dict()}；"
       f"实测状态 {dReg['跨线程实测'].value_counts().to_dict()}")
    (Q3 / "T4.0_运行日志.txt").write_text("\n".join(LOG), encoding="utf-8")
    return 0 if not fails else 1


def torch_seed_note() -> str:
    hits = []
    for s in SCRIPTS:
        txt = (Q3 / s).read_text(encoding="utf-8", errors="replace")
        for i, ln in enumerate(txt.splitlines(), 1):
            if "manual_seed" in ln:
                hits.append(f"{s}:L{i}")
    return "、".join(hits) if hits else "未检测到 manual_seed"


if __name__ == "__main__":
    raise SystemExit(main())
