# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（Claude 系列模型，Anthropic，2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""T4.3 复核：D01–D10 全量断言 + 阴性对照。

口径：state/model_plan.md §3.4.9（2026-10-24 19:08 冻结）

硬规矩：
1. **不 import q6a**，也不拿 `state/T4.3_图注数字.json` 当"重算结果"——
   本脚本自己从源产物（Q1/Q2/Q3 的 CSV 与 JSON）重新算一遍，再与落盘值比对。
2. **不读上一轮结论**：D10 实跑 `mmops reconcile`，解析退出码与本轮输出。
3. 阴性对照用 `--neg N`：在内存里扰动一处，期望指定判据转红。

用法：
    python 证据/Q4/q6b_复核T4.3.py            # 正向，全绿退出 0
    python 证据/Q4/q6b_复核T4.3.py --neg 1     # 扰动：映射表某字面量改掉 -> D04 红
    python 证据/Q4/q6b_复核T4.3.py --neg 2     # 扰动：护照某条值改掉 -> D10 红
    python 证据/Q4/q6b_复核T4.3.py --neg 3     # 扰动：图注加一个未登记数字 -> D01 红
    python 证据/Q4/q6b_复核T4.3.py --neg 4     # 扰动：秩相关字面量改掉 -> D04 红
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import statistics
import subprocess
import sys
from pathlib import Path

# Windows 控制台默认 GBK，日志里的 ↔/⇒ 会抛 UnicodeEncodeError 并打断复核
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
Q1 = ROOT / "证据" / "Q1"
Q2 = ROOT / "证据" / "Q2"
Q3 = ROOT / "证据" / "Q3"
R34 = Q3 / "T4.0c_T34" / "R1_单线程"
R35 = Q3 / "T3.5b_复核" / "R1_单线程"
STATE = ROOT / "state"
PLAN = STATE / "model_plan.md"
MMOPS = ROOT.parents[1] / ".workbuddy" / "skills" / "mm-contest-ops" / "scripts" / "mmops.py"
CID = "2026-MathorCup-A"

PAT = re.compile(r"(?<![\w.\u2013-])-?\d+(?:\.\d+)?%?")

CK: list[tuple[str, bool, str]] = []


def ck(code: str, ok: bool, msg: str) -> None:
    CK.append((code, bool(ok), msg))
    print(f"[{'PASS' if ok else 'FAIL'}] {code}  {msg}")


def rcsv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8-sig", newline="") as f:
        return [{k.strip(): v for k, v in r.items()} for r in csv.DictReader(f)]


def rjson(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def f(x) -> float:
    return float(str(x).strip())


# ---------------------------------------------------------------- 秩相关（自实现）
# q6a 调 scipy.stats.spearmanr；这里刻意不用它：秩用平均秩自算、相关系数用
# 秩上的 Pearson 自算、p 值用正则化不完全 Beta（Lentz 连分式）自算。
# 三条路径全不同，才能算「独立重算」而不是「换个变量名再调一次同一个库」。
def _betacf(a: float, b: float, x: float) -> float:
    """正则化不完全 Beta 的连分式（Lentz 法）。"""
    MAXIT, EPS, FPMIN = 400, 3e-16, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > FPMIN else FPMIN)
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        for aa in (m * (b - m) * x / ((qam + m2) * (a + m2)),
                   -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))):
            d = 1.0 + aa * d
            d = 1.0 / (d if abs(d) > FPMIN else FPMIN)
            c = 1.0 + aa / c
            c = c if abs(c) > FPMIN else FPMIN
            h *= d * c
        if abs(d * c - 1.0) < EPS:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:
    """正则化不完全 Beta 函数 I_x(a, b)。"""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lb + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def _rank(a: list[float]) -> list[float]:
    """平均秩（并列取均值），1 起。"""
    order = sorted(range(len(a)), key=lambda i: a[i])
    rk = [0.0] * len(a)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and a[order[j + 1]] == a[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            rk[order[k]] = avg
        i = j + 1
    return rk


def spearman_manual(a: list[float], b: list[float]) -> tuple[float, float]:
    """(Spearman ρ, 双侧 p)。p = I_{df/(df+t²)}(df/2, 1/2)，df = n − 2。"""
    rx, ry = _rank(a), _rank(b)
    n = len(rx)
    mx, my = sum(rx) / n, sum(ry) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(rx, ry))
    sxx = sum((x - mx) ** 2 for x in rx)
    syy = sum((y - my) ** 2 for y in ry)
    r = sxy / math.sqrt(sxx * syy)
    df = n - 2
    t = r * math.sqrt(df / ((1.0 - r) * (1.0 + r)))
    return r, _betainc(df / 2.0, 0.5, df / (df + t * t))


# ---------------------------------------------------------------- 独立重算
def recompute() -> tuple[dict, dict]:
    """返回 (数值, 旁证)。写法刻意与 q6a 不同：分组用 dict 累积、中位自算。"""
    v: dict[str, float] = {}

    # Q1
    d1 = rcsv(Q1 / "逐维结论.csv")
    v["s_q1_dims"] = len(d1)
    v["f41_rho_med"] = f(rjson(Q1 / "逐维结论_汇总.json")["ρ_50维"]["中位"])

    by: dict[str, list[dict]] = {}
    for r in rcsv(Q1 / "标尺敏感性.csv"):
        by.setdefault(r["标尺"], []).append(r)
    v["s_q1_scales"] = len(by)
    for scale, tag in (("III_full", "iii_full"), ("II_fold", "ii_fold")):
        rows = by[scale]
        v[f"f43_{tag}_acc"] = statistics.median(sorted(f(r["acc_中位"]) for r in rows))
        v[f"f43_{tag}_qwk"] = statistics.median(sorted(f(r["qwk_中位"]) for r in rows))

    # Q2
    g = rjson(Q2 / "共表达图.json")
    m, s = g["metrics"][0], g["settings"]
    v["s_q2_nodes"] = m["nodes"]
    v["s_q2_nsamples"] = s["n_samples"]
    v["f51_density"] = f(m["density"])
    v["f51_modularity"] = f(m["modularity_mean"])
    v["f51_absr"] = f(m["absr_threshold"])
    v["f51_sig_share"] = f(m["k_reject"]) / f(m["m_tests"])
    assert abs(v["f51_density"] - v["f51_sig_share"]) < 1e-12, "密度与显著占比应同量"

    fr = [r for r in rcsv(Q2 / "T2.3_入选频率.csv")
          if r["池"] == "218" and r["路径"] == "P1" and r["是否交付版成员"] == "是"]
    vals = [f(r["频率"]) for r in fr]
    v["f52_freq_lo"] = min(vals)
    v["f52_freq_hi"] = max(vals)
    v["s_q2_boot"] = max(int(f(r["有定义次数"])) for r in fr)

    jj = [r for r in rcsv(Q2 / "T2.2_路径Jaccard.csv") if r["池"] == "218"]

    def sel(a, b):
        return [r for r in jj if r["路径A"] == a and r["路径B"] == b and r["定义"] == "是"]

    A, B, C = sel("P1", "P2"), sel("P1", "P3q001"), sel("P2", "P3q001")
    v["s_q2_def_p1p2"] = len(A)
    v["s_q2_def_p2p3"] = len(C)
    v["f53_nonzero_p1p2"] = len([r for r in A if int(r["交集"]) >= 1])
    v["f53_jac_med_p1p2"] = statistics.median(sorted(f(r["Jaccard"]) for r in A))
    v["f53_zero_p1p3"] = len([r for r in B if int(r["交集"]) == 0])
    v["f53_zero_p2p3"] = len([r for r in C if int(r["交集"]) == 0])

    # Q3
    t = rcsv(R34 / "T3.4_逐折逐路线.csv")
    v["s_q3_folds"] = len({r["折"] for r in t})
    grp: dict[str, list[float]] = {}
    for r in t:
        grp.setdefault(r["路线"], []).append(f(r["p_mig"]))
    v["f61_c14_min"] = min(x for k in ("C1", "C2", "C3", "C4") for x in grp[k])
    v["f61_pmig_top"] = max(x for xs in grp.values() for x in xs)
    v["f61_c0_pmig"] = max(grp["C0"])
    v["f61_pmig_r1"] = statistics.median(sorted(grp["C5"]))
    v["f61_disp_r1"] = statistics.median(
        sorted(f(r["离散度比"]) for r in t if r["路线"] == "C5"))

    t40 = rjson(STATE / "T4.0c_汇总.json")
    v["f61_pmig_r0"] = f(t40["判据"]["pmig_R0"])
    v["f61_disp_r0"] = f(t40["判据"]["离散比_R0"])
    v["f62_dia_r1"] = f(t40["缺陷趋势"]["C5_Diacetyl_R1"])
    v["f62_dia_r0"] = f(t40["缺陷趋势"]["C5_Diacetyl_R0"])
    v["f62_disp"] = f(t40["位移"]["锚最大绝对"])

    v["s_q3_styles"] = len([r for r in rcsv(R35 / "T3.5_TrackA_逐风格.csv") if r["罗列"] == "4项"])
    v["f63_dt"] = statistics.mean([f(r["delta"]) for r in rcsv(R35 / "T3.5_TrackB_逐折.csv")])

    p36 = rcsv(Q3 / "T3.6_画像_逐维.csv")
    dy = [abs(f(r["C5_u"]) - f(r["真实T_u"])) / f(r["sigma_j"]) for r in p36]
    v["f65_dmax"] = max(abs(float(r["d档_C5"])) for r in p36)
    v["f65_ymax"] = max(dy)
    v["f65_ymed"] = statistics.median(sorted(dy))
    v["f65_rho"], v["f65_p"] = spearman_manual([f(r["rho"]) for r in p36], dy)

    # 旁证：CSV 算出的 R1 中位应与既有汇总一致（同源锚定，不进判据只看数）
    side = {
        "pmig_r1_csv": v["f61_pmig_r1"], "pmig_r1_json": t40["判据"]["pmig_R1"],
        "disp_r1_csv": v["f61_disp_r1"], "disp_r1_json": t40["判据"]["离散比_R1"],
        "f65": {"rho": v["f65_rho"], "p": v["f65_p"], "n": len(p36)},
    }
    return v, side


def render(val: float, lit: str) -> str:
    """独立于 q6a 的渲染实现：先 round 再按位数格式化。"""
    if lit.endswith("%"):
        body = lit[:-1]
        dec = len(body.split(".")[1]) if "." in body else 0
        return f"{round(val * 100, dec):.{dec}f}%"
    dec = len(lit.split(".")[1]) if "." in lit else 0
    return f"{round(val, dec):.{dec}f}"


def dig(doc, path: str):
    cur = doc
    for part in path.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def section_body(text: str, no: str) -> str | None:
    lines = text.split("\n")
    idx = [i for i, l in enumerate(lines) if l.startswith("#### ")]
    for k, i in enumerate(idx):
        if lines[i].startswith(f"#### {no} "):
            end = idx[k + 1] if k + 1 < len(idx) else len(lines)
            return "\n".join(lines[i:end])
    return None


# ---------------------------------------------------------------- 判据
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--neg", type=int, default=0, choices=[0, 1, 2, 3, 4])
    args = ap.parse_args()

    reg = rcsv(STATE / "图件登记表.csv")
    mp = rcsv(STATE / "T4.3_数字映射.csv")
    pasd = rjson(STATE / "numbers.json")
    entries = {str(e.get("id")): e for e in pasd.get("entries", [])}
    cst = {e["名"]: e for e in rjson(STATE / "T4.3_常数.json")["条目"]}
    nums = rjson(STATE / "T4.3_图注数字.json")
    plan = PLAN.read_text(encoding="utf-8")
    val, side = recompute()

    # ---- 阴性对照注入
    if args.neg == 1:                      # 改一条实测字面量 -> D04 应红
        for r in mp:
            if r["图号"] == "F4_1" and r["字面量"] == "0.3825":
                r["字面量"] = "0.3826"
    elif args.neg == 2:                    # 改一条护照值（内存）-> D05 应红
        entries["q1_rho_median"]["value"] = 0.9999
    elif args.neg == 3:                    # 图注多一个未登记数字 -> D01 应红
        for r in reg:
            if r["图号"] == "F4_2":
                r["图注"] = r["图注"] + "（n=777）"
    elif args.neg == 4:                    # 秩相关字面量改掉 -> D04 应红（自实现路径被驱动）
        for r in mp:
            if r["图号"] == "F6_5" and r["字面量"] == "-0.0024":
                r["字面量"] = "-0.0025"

    # ---- D01 / D02 覆盖（双向）
    toks: list[tuple[str, str]] = []
    for r in reg:
        seen: list[str] = []
        for m in PAT.finditer(r["图注"]):
            if m.group(0) not in seen:
                seen.append(m.group(0))
        toks += [(r["图号"], t) for t in seen]
    kt, km = set(toks), {(r["图号"], r["字面量"]) for r in mp}
    ck("D01", not (kt - km), f"抽取 {len(kt)} 条全部有映射；未登记 {sorted(kt - km)}")
    ck("D02", not (km - kt), f"映射表无多余条目；多余 {sorted(km - kt)}")
    ck("D03", {r["类别"] for r in mp} <= {"实测", "口径", "结构", "代号"},
       f"类别集合 {sorted({r['类别'] for r in mp})}")

    # ---- D04 实测渲染逐字符
    bad4 = []
    for r in mp:
        if r["类别"] != "实测":
            continue
        got = render(val[r["量名"]], r["字面量"])
        if got != r["字面量"]:
            bad4.append(f"{r['图号']}:{r['字面量']}≠{got}")
    ck("D04", not bad4, f"实测 {sum(1 for r in mp if r['类别']=='实测')} 条渲染逐字符一致"
                        + (f"；不符 {bad4}" if bad4 else ""))

    # ---- D05 护照值三重核对
    # (1) 与护照自己声明的产物取值一致（复刻 reconcile 语义，独立实现）；
    #     产物按 10 位小数落盘，round 误差最坏 5e-11，故此处用 1e-9 相对容差
    # (2) 若该条目的产物就是 T4.3_图注数字.json，则还须与本脚本的独立重算一致；
    #     这是「两条不同实现比同一个数」，浮点末位不可控，容差取 1e-10，
    #     且实际最大偏差必须打出来 —— 容差不许成为暗箱
    # (3) 既有条目（q1_*/t40c_*/q35b_*）登记的位数低于本脚本重算精度，
    #     故对它们只做 (1)；(2) 的豁免条数要打出来，不能默默放过
    bad5, exempt = [], []
    n_checked, max_dev = 0, 0.0
    for r in mp:
        if r["类别"] != "实测":
            continue
        e = entries.get(r["护照id"])
        if e is None:
            bad5.append(f"{r['护照id']} 不存在")
            continue
        n_checked += 1
        art = ROOT / str(e["source_artifact"])
        try:
            got = dig(rjson(art), str(e["json_path"]))
        except Exception as exc:                            # noqa: BLE001
            bad5.append(f"{r['护照id']} 取不到 {e['json_path']}: {type(exc).__name__}")
            continue
        if abs(float(got) - float(e["value"])) > 1e-9 * max(1.0, abs(float(got))):
            bad5.append(f"{r['护照id']} 护照值≠产物值 {got}")
        if str(e["source_artifact"]) == "state/T4.3_图注数字.json":
            dev = abs(float(e["value"]) - val[r["量名"]])
            max_dev = max(max_dev, dev)
            if dev > 1e-10:
                bad5.append(f"{r['护照id']} 护照值≠独立重算 "
                            f"{val[r['量名']]}（差 {dev:.2e}）")
        else:
            exempt.append(r["护照id"])
    ck("D05", not bad5,
       f"护照值 ↔ 产物值（{n_checked} 条）全部一致；与独立重算最大偏差 {max_dev:.2e}"
       f"（容差 1e-10）；豁免严格重算 {len(set(exempt))} 条"
       f"（既有条目登记位数更低）" + (f"；不符 {bad5}" if bad5 else ""))

    # ---- D06 used_in 含章
    chap = {r["图号"]: r["章节"] for r in reg}
    bad6 = []
    for r in mp:
        if r["类别"] != "实测":
            continue
        e = entries.get(r["护照id"], {})
        u = " ".join(str(x) for x in (e.get("used_in") or []))
        if f"论文 {chap[r['图号']]}" not in u:
            bad6.append(f"{r['护照id']}@{r['图号']}")
    # 第 4 章 Q1 核心数必须补到节级；节号以 `state/T4.2_章节骨架.md` 为准
    # （4.3 逐维可预测性 / 4.4 分级层判据；q9a 于 2026-10-24 按骨架统一改写）
    q1_req = {"q1_rho_median": "论文 4.3 节", "q1_acc_median": "论文 4.4 节",
              "q1_qwk_median": "论文 4.4 节", "q1_acc_baseline_median": "论文 4.4 节"}
    bad6b = [f"{k} 缺 {v}" for k, v in q1_req.items()
             if v not in " ".join(str(x) for x in (entries[k].get("used_in") or []))]
    ck("D06", not (bad6 or bad6b), f"used_in 含章（{len([r for r in mp if r['类别']=='实测'])} 条）"
                                   + (f"；缺 {bad6 + bad6b}" if (bad6 or bad6b) else ""))

    # ---- D07 口径依据 + 结构值可回取
    bad7 = []
    for r in mp:
        if r["类别"] == "口径":
            e = cst.get(r["量名"])
            if e is None:
                bad7.append(f"{r['量名']} 常数表无")
                continue
            if e["字面量"] != r["字面量"]:
                bad7.append(f"{r['量名']} 字面量不符")
            body = section_body(plan, e["依据"])
            if body is None:
                bad7.append(f"{r['量名']} 依据 §{e['依据']} 不存在")
            elif e["核对字面"] not in body:
                bad7.append(f"{r['量名']} §{e['依据']} 正文缺「{e['核对字面']}」")
        elif r["类别"] == "结构":
            if r["量名"] not in nums["结构"]:
                bad7.append(f"{r['量名']} 未落盘")
            elif abs(float(nums["结构"][r["量名"]]) - val[r["量名"]]) > 1e-9:
                bad7.append(f"{r['量名']} 落盘值≠重算值")
    ck("D07", not bad7, f"口径依据与结构回取（{sum(1 for r in mp if r['类别'] in ('口径','结构'))} 条）"
                        + (f"；问题 {bad7}" if bad7 else ""))

    # ---- D08 代号
    bad8 = [r["字面量"] for r in mp
            if r["类别"] == "代号" and not (re.fullmatch(r"\d+", r["字面量"])
                                            and int(r["字面量"]) <= 100)]
    ck("D08", not bad8, f"代号均为 ≤100 纯整数；违规 {bad8}")

    # ---- D09 同量多表述
    groups: dict[tuple[str, str], list[str]] = {}
    for r in mp:
        if r["类别"] == "实测":
            groups.setdefault((r["图号"], r["量名"]), []).append(r["字面量"])
    multi = {k: v for k, v in groups.items() if len(v) > 1}
    bad9 = []
    for (fig, name), lits in multi.items():
        for lit in lits:
            if render(val[name], lit) != lit:
                bad9.append(f"{fig}:{lit}")
    ck("D09", not bad9, f"同量多表述 {len(multi)} 组（共同精度下相等）；不符 {bad9}")

    # ---- D10 实跑 reconcile
    rc, out = 1, ""
    if MMOPS.exists():
        p = subprocess.run([sys.executable, str(MMOPS), "reconcile", CID],
                           cwd=str(ROOT.parents[1]), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        rc, out = p.returncode, (p.stdout or "") + (p.stderr or "")
    tail = [l for l in out.splitlines() if "结论：" in l]
    ck("D10", rc == 0 and "FAIL 0" in out,
       f"mmops reconcile rc={rc}；{tail[-1].strip() if tail else out[-160:]}")

    # ---- 收尾
    nf = sum(1 for _, ok, _ in CK if not ok)
    print(f"\n断言 {len(CK)} 条，通过 {len(CK) - nf}，失败 {nf}")
    if side:
        print("同源锚定（不进判据）：CSV 算 R1 p_mig={:.6f} vs 汇总 {:.6f}；"
              "离散比 {:.6f} vs {:.6f}".format(
                  side["pmig_r1_csv"], float(side["pmig_r1_json"]),
                  side["disp_r1_csv"], float(side["disp_r1_json"])))
        print("独立秩相关（平均秩 + Pearson + 不完全 Beta，未用 scipy）："
              "ρ={:.10f} p={:.10f} n={}".format(
                  side["f65"]["rho"], side["f65"]["p"], side["f65"]["n"]))
    return 0 if nf == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
