# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（Claude 系列模型，Anthropic，2026-10-24）生成初版，Qoder（0.4.11，Qoder，2026-10-24）修订；口径、判据与数值结论由参赛队复核。
"""T4.3 数字冻结：图注里的每个数都要有落点、能重算、可按章追。

口径：state/model_plan.md §3.4.9（2026-10-24 19:08 冻结）
- 三分法：实测 -> 护照；口径 -> T4.3_常数.json；结构/代号 -> 同一常数表
- 抽取正则写死；映射表必须覆盖抽取结果，且不得有多余条目
- 「实测」的值一律从源产物重算，不从图注抄；渲染到图注位数后逐字符比对

本脚本只做「重算 + 落数 + 登护照 + 结构性核对」；
全量断言 D01-D10 由 q6b_复核T4.3.py 独立实现（不 import 本文件）。
"""
from __future__ import annotations

import csv
import json
import re
import statistics
from datetime import datetime
from pathlib import Path

from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[2]
Q1 = ROOT / "证据" / "Q1"
Q2 = ROOT / "证据" / "Q2"
Q3 = ROOT / "证据" / "Q3"
R34 = Q3 / "T4.0c_T34" / "R1_单线程"
R35 = Q3 / "T3.5b_复核" / "R1_单线程"
STATE = ROOT / "state"

REG = STATE / "图件登记表.csv"
MAP = STATE / "T4.3_数字映射.csv"
CONST = STATE / "T4.3_常数.json"
NUMS = STATE / "T4.3_图注数字.json"
SUMM = STATE / "T4.3_汇总.json"
PASS = STATE / "numbers.json"

GEN = "证据/Q4/q6a_数字冻结.py"
NUMSRC = "state/T4.3_图注数字.json"
PAT = re.compile(r"(?<![\w.\u2013-])-?\d+(?:\.\d+)?%?")   # §3.4.9(D)，冻结

MEANING = {
    "f41_rho_med": "Q1：50 维 OOF Spearman ρ 的中位",
    "f43_iii_full_acc": "标尺 III_full 下 acc 的 50 维中位（全表最高）",
    "f43_iii_full_qwk": "标尺 III_full 下 QWK 的 50 维中位",
    "f43_ii_fold_qwk": "标尺 II_fold 下 QWK 的 50 维中位（全表最高）",
    "f43_ii_fold_acc": "标尺 II_fold 下 acc 的 50 维中位（QWK 最高处的最低 acc）",
    "f51_density": "共表达图（218 节点）的边密度",
    "f51_sig_share": "被判显著的节点对占比＝k_reject/m_tests（与密度同量）",
    "f51_modularity": "共表达图的模块度（Louvain 20 seeds 均值）",
    "f51_absr": "FDR q=0.05 在 m_tests 次检验下的临界 |ρ|",
    "f52_freq_lo": "交付版 Top-3 的 bootstrap 入选频率下界",
    "f52_freq_hi": "交付版 Top-3 的 bootstrap 入选频率上界",
    "f53_nonzero_p1p2": "P1 与 P2 逐维 Top-3 交集非零的维数",
    "f53_jac_med_p1p2": "P1 与 P2 的逐维 Jaccard 中位",
    "f53_zero_p1p3": "P1 与 P3 逐维 Top-3 零重合的维数",
    "f53_zero_p2p3": "P2 与 P3 逐维 Top-3 零重合的维数",
    "f61_c14_min": "C1–C4 五折 p_mig 的最小值（不是「恒为 1.0」）",
    "f61_pmig_top": "p_mig 的上界（C2/C4 五折恒取此值）",
    "f61_c0_pmig": "C0 不迁移基线的 p_mig 恒值",
    "f61_pmig_r1": "C5 的 p_mig 中位（单线程 R1，现役引用口径）",
    "f61_disp_r1": "C5 的离散度比中位（单线程 R1）",
    "f61_pmig_r0": "C5 的 p_mig 中位（默认线程 R0）",
    "f61_disp_r0": "C5 的离散度比中位（默认线程 R0）",
    "f62_dia_r1": "C5 的 Diacetyl 超阈比例（单线程 R1）",
    "f62_dia_r0": "C5 的 Diacetyl 超阈比例（默认线程 R0）",
    "f62_disp": "C5/Diacetyl 格的跨线程位移（=R0−R1）",
    "f63_dt": "T3.5 Track B 五折 Δ 的均值（单线程）",
    "f65_dmax": "T3.6 画像：档位差的最大绝对值（全 0 ⇒ 50/50 全中）",
    "f65_ymax": "T3.6 画像：标准化连续偏差 |Δ|/σ_j 的最大值",
    "f65_ymed": "T3.6 画像：标准化连续偏差 |Δ|/σ_j 的中位",
    "f65_rho": "T3.6 画像：可预测性 ρ 与标准化偏差 |Δ|/σ_j 的 Spearman 秩相关",
    "f65_p": "上述秩相关的双侧 p 值（渐近 t 近似，df=n−2=48）",
}

STRUCT_MEANING = {
    "s_q1_dims": "Q1 交付面维度数（逐维结论行数）",
    "s_q1_scales": "离散化标尺数（标尺敏感性去重标尺）",
    "s_q2_nodes": "共表达图节点数",
    "s_q2_nsamples": "共表达分析的样本数（每对化合物的观测数）",
    "s_q2_boot": "bootstrap 重采样次数 B",
    "s_q2_def_p1p2": "P1 与 X 配对的可定义维数（P1–P2 与 P1–P3 均为 49）",
    "s_q2_def_p2p3": "P2 与 P3 的可定义维数",
    "s_q3_folds": "交叉验证折数",
    "s_q3_styles": "Track A / T3.5 的可用风格数",
}


# ---------------------------------------------------------------- 基础工具
def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [{k.strip(): v for k, v in r.items()} for r in csv.DictReader(f)]


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def num(x) -> float:
    return float(str(x).strip())


def median(rows: list[dict], col: str) -> float:
    return statistics.median([num(r[col]) for r in rows])


# ---------------------------------------------------------------- 重算
def compute() -> dict:
    out: dict[str, float] = {}
    cross: dict[str, object] = {}

    # ---- Q1
    r1 = read_csv(Q1 / "逐维结论.csv")
    out["s_q1_dims"] = len(r1)
    rho = read_json(Q1 / "逐维结论_汇总.json")["ρ_50维"]
    out["f41_rho_med"] = num(rho["中位"])

    scal = read_csv(Q1 / "标尺敏感性.csv")
    out["s_q1_scales"] = len({r["标尺"] for r in scal})
    for scale, key in (("III_full", "iii_full"), ("II_fold", "ii_fold")):
        sub = [r for r in scal if r["标尺"] == scale]
        assert len(sub) == 50, f"{scale} 应有 50 维，实得 {len(sub)}"
        out[f"f43_{key}_acc"] = median(sub, "acc_中位")
        out[f"f43_{key}_qwk"] = median(sub, "qwk_中位")

    # 同一量的两条计算路径：F4_3 的曲线取自「标尺敏感性」，主口径取自「分级层汇总」
    lv = read_json(Q1 / "分级层汇总.json")["L_线性反解"]
    cross["F4_3 与主口径的路径差"] = {
        "acc": {"标尺敏感性_III_full": out["f43_iii_full_acc"],
                "分级层汇总_L_线性反解": num(lv["acc"]["中位"]),
                "差": abs(out["f43_iii_full_acc"] - num(lv["acc"]["中位"]))},
        "qwk": {"标尺敏感性_III_full": out["f43_iii_full_qwk"],
                "分级层汇总_L_线性反解": num(lv["qwk"]["中位"]),
                "差": abs(out["f43_iii_full_qwk"] - num(lv["qwk"]["中位"]))},
        "注": "显示位数下一致（0.6260 / 0.2280）；图注按图的实际来源（标尺敏感性）独立登记，"
              "不复用主口径条目 —— 否则「一个数两个源」会被藏起来",
    }

    # ---- Q2 共表达图
    g = read_json(Q2 / "共表达图.json")
    met, st = g["metrics"][0], g["settings"]
    assert met["pool"] == "香气池" and met["nodes"] == 218, met.get("variant")
    out["s_q2_nodes"] = int(met["nodes"])
    out["s_q2_nsamples"] = int(st["n_samples"])
    out["f51_density"] = num(met["density"])
    out["f51_modularity"] = num(met["modularity_mean"])
    out["f51_absr"] = num(met["absr_threshold"])
    out["f51_sig_share"] = num(met["k_reject"]) / num(met["m_tests"])
    cross["密度与显著占比同量"] = {
        "density": met["density"], "k_reject/m_tests": met["k_reject"] / met["m_tests"],
        "差": abs(met["density"] - met["k_reject"] / met["m_tests"]),
    }

    # ---- Q2 入选频率
    freq = [r for r in read_csv(Q2 / "T2.3_入选频率.csv")
            if r["池"] == "218" and r["路径"] == "P1" and r["是否交付版成员"] == "是"]
    assert len(freq) == 150, f"频率表应 150 行（50 维 × Top-3），实得 {len(freq)}"
    out["f52_freq_lo"] = min(num(r["频率"]) for r in freq)
    out["f52_freq_hi"] = max(num(r["频率"]) for r in freq)
    out["s_q2_boot"] = int(max(num(r["有定义次数"]) for r in freq))

    # ---- Q2 三路径 Jaccard
    jac = [r for r in read_csv(Q2 / "T2.2_路径Jaccard.csv") if r["池"] == "218"]
    def pair(a: str, b: str) -> list[dict]:
        return [r for r in jac if r["路径A"] == a and r["路径B"] == b and r["定义"] == "是"]
    p12, p13, p23 = pair("P1", "P2"), pair("P1", "P3q001"), pair("P2", "P3q001")
    out["s_q2_def_p1p2"] = len(p12)
    out["s_q2_def_p2p3"] = len(p23)
    out["f53_nonzero_p1p2"] = sum(1 for r in p12 if num(r["交集"]) > 0)
    out["f53_jac_med_p1p2"] = statistics.median([num(r["Jaccard"]) for r in p12])
    out["f53_zero_p1p3"] = sum(1 for r in p13 if num(r["交集"]) == 0)
    out["f53_zero_p2p3"] = sum(1 for r in p23 if num(r["交集"]) == 0)

    # ---- Q3 T3.4（单线程 R1 现役口径）
    t34 = read_csv(R34 / "T3.4_逐折逐路线.csv")
    out["s_q3_folds"] = len({r["折"] for r in t34})
    pm = {}
    for rt in (f"C{i}" for i in range(6)):
        pm[rt] = [num(r["p_mig"]) for r in t34 if r["路线"] == rt]
    out["f61_c14_min"] = min(min(pm[f"C{i}"]) for i in range(1, 5))
    out["f61_pmig_top"] = max(max(v) for v in pm.values())
    out["f61_c0_pmig"] = max(pm["C0"])          # C0 恒 0，取其最大值即恒值
    out["f61_pmig_r1"] = statistics.median(pm["C5"])
    out["f61_disp_r1"] = statistics.median([num(r["离散度比"]) for r in t34 if r["路线"] == "C5"])

    # R0 只能从既有汇总取（逐折 CSV 只有 R1）
    t40c = read_json(STATE / "T4.0c_汇总.json")["判据"]
    out["f61_pmig_r0"] = num(t40c["pmig_R0"])
    out["f61_disp_r0"] = num(t40c["离散比_R0"])
    disp = read_json(STATE / "T4.0c_汇总.json")
    out["f62_dia_r1"] = num(disp["缺陷趋势"]["C5_Diacetyl_R1"])
    out["f62_dia_r0"] = num(disp["缺陷趋势"]["C5_Diacetyl_R0"])
    out["f62_disp"] = num(disp["位移"]["锚最大绝对"])
    cross["CSV 算出的 R1 中位 vs 汇总 JSON"] = {
        "pmig": {"csv": out["f61_pmig_r1"], "json": t40c["pmig_R1"],
                 "差": abs(out["f61_pmig_r1"] - num(t40c["pmig_R1"]))},
        "离散比": {"csv": out["f61_disp_r1"], "json": t40c["离散比_R1"],
                   "差": abs(out["f61_disp_r1"] - num(t40c["离散比_R1"]))},
        "Diacetyl": {"csv": out["f62_dia_r1"], "json": disp["缺陷趋势"]["C5_Diacetyl_R1"]},
    }

    # ---- Q3 T3.5 Track A / Track B
    ta = [r for r in read_csv(R35 / "T3.5_TrackA_逐风格.csv") if r["罗列"] == "4项"]
    out["s_q3_styles"] = len(ta)
    tb = read_csv(R35 / "T3.5_TrackB_逐折.csv")
    out["f63_dt"] = statistics.mean([num(r["delta"]) for r in tb])

    # ---- Q3 T3.6 画像
    p36 = read_csv(Q3 / "T3.6_画像_逐维.csv")
    ys = [abs(num(r["C5_u"]) - num(r["真实T_u"])) / num(r["sigma_j"]) for r in p36]
    out["f65_dmax"] = max(abs(num(r["d档_C5"])) for r in p36)
    out["f65_ymax"] = max(ys)
    out["f65_ymed"] = statistics.median(ys)
    # 「偏差随可预测性下降而放大」是先验直觉，须实测：秩相关 ≈ 0 ⇒ 该说法证伪
    rho_xy, p_xy = spearmanr([num(r["rho"]) for r in p36], ys)
    out["f65_rho"] = float(rho_xy)
    out["f65_p"] = float(p_xy)
    cross["T3.6 档宽与偏差量级"] = {
        "档位差最大绝对值": out["f65_dmax"],
        "|Δ|/σ 最大": out["f65_ymax"],
        "|Δ|/σ 中位": out["f65_ymed"],
        "|Δ|/σ 与可预测性的秩相关": {"rho": out["f65_rho"], "p": out["f65_p"],
                                    "n": len(p36)},
        "注": "旧图注称「0.5σ 档界」无依据：档宽 k*=1.0735（u 尺度），k*/σ_j 逐维 1.75–3.00；"
              "旧图注称「偏差随可预测性下降而放大」亦无依据：秩相关 ≈ 0（p≈0.99）",
    }
    return {"实测": out, "交叉核对": cross}


# ---------------------------------------------------------------- 渲染比对
def render(val: float, lit: str) -> str:
    """把重算值渲染成图注字面量的形态（位数取字面量本身的位数）。"""
    if lit.endswith("%"):
        body = lit[:-1]
        dec = len(body.split(".")[1]) if "." in body else 0
        return f"{val * 100:.{dec}f}%"
    dec = len(lit.split(".")[1]) if "." in lit else 0
    return f"{val:.{dec}f}"


def main() -> int:
    at = datetime.now().astimezone().isoformat(timespec="seconds")
    reg = read_csv(REG)
    mp = read_csv(MAP)
    cst = {e["名"]: e for e in read_json(CONST)["条目"]}
    got = compute()
    allv = got["实测"]
    struct = {k: v for k, v in allv.items() if k.startswith("s_")}
    meas = {k: v for k, v in allv.items() if not k.startswith("s_")}

    # ---- 1 抽取并核对覆盖（D01 / D02 / D03）
    toks: list[tuple[str, str]] = []
    for r in reg:
        seen: list[str] = []
        for m in PAT.finditer(r["图注"]):
            if m.group(0) not in seen:
                seen.append(m.group(0))
        toks += [(r["图号"], t) for t in seen]
    keys_tok = set(toks)
    keys_map = {(r["图号"], r["字面量"]) for r in mp}
    miss = sorted(keys_tok - keys_map)
    extra = sorted(keys_map - keys_tok)
    dup = len(mp) - len(keys_map)
    bad_cat = sorted({r["类别"] for r in mp} - {"实测", "口径", "结构", "代号"})
    print(f"token {len(keys_tok)} 条，映射表 {len(mp)} 行（重复 {dup}），未登记 {len(miss)}，多余 {len(extra)}")
    for k in miss:
        print("  [缺] ", k)
    for k in extra:
        print("  [多] ", k)

    # ---- 2 逐条判定（D04 / D05 / D07 / D08）
    rows_out: list[dict] = []
    fails: list[str] = []
    for r in mp:
        fig, lit, cat, name, pid = r["图号"], r["字面量"], r["类别"], r["量名"], r["护照id"]
        rec = {"图号": fig, "字面量": lit, "类别": cat, "量名": name, "护照id": pid, "判定": ""}
        if cat == "实测":
            val = meas.get(name)
            if val is None:
                rec["判定"] = "FAIL:量名未重算"
            else:
                ren = render(val, lit)
                rec["重算值"] = val
                rec["渲染"] = ren
                rec["判定"] = "PASS" if ren == lit else f"FAIL:渲染 {ren} ≠ {lit}"
        elif cat == "结构":
            val = struct.get(name)
            if val is None:
                rec["判定"] = "FAIL:结构量未重算"
            else:
                rec["重算值"] = val
                ren = render(float(val), lit)
                rec["渲染"] = ren
                rec["判定"] = "PASS" if ren == lit else f"FAIL:渲染 {ren} ≠ {lit}"
        elif cat == "口径":
            e = cst.get(name)
            if e is None:
                rec["判定"] = "FAIL:常数表无此名"
            elif e["字面量"] != lit:
                rec["判定"] = f"FAIL:常数表字面量 {e['字面量']} ≠ {lit}"
            else:
                rec["判定"] = "PASS"
        else:                                            # 代号
            ok = re.fullmatch(r"\d+", lit) and int(lit) <= 100
            rec["判定"] = "PASS" if ok else f"FAIL:代号须为 ≤100 的纯整数，得 {lit}"
        if rec["判定"] != "PASS":
            fails.append(f"{fig}:{lit}:{rec['判定']}")
        rows_out.append(rec)

    # ---- 3 D09：同一图注内同一量名多字面量须在共同精度下相等
    by = {}
    for r in mp:
        if r["类别"] == "实测":
            by.setdefault((r["图号"], r["量名"]), []).append(r["字面量"])
    eq_fail = []
    for (fig, name), lits in by.items():
        if len(lits) < 2:
            continue
        val = meas[name]
        bad = [l for l in lits if render(val, l) != l]
        if bad:
            eq_fail.append(f"{fig}:{name}:{bad}")
    print(f"D09 同量多表述：{len([1 for k, v in by.items() if len(v) > 1])} 组，失败 {len(eq_fail)}")

    # ---- 4 落数值产物（护照的 json_path 指向它）
    NUMS.write_text(json.dumps({
        "schema": "mmcontest/t43-fignums@1",
        "口径": "state/model_plan.md §3.4.9",
        "生成": GEN,
        "生成时刻": at,
        "实测": {k: round(v, 10) if isinstance(v, float) else v for k, v in meas.items()},
        "结构": struct,
        "交叉核对": got["交叉核对"],
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---- 5 登护照：pid 一律由映射表决定
    # display 是论文会原样照抄的串，必须取映射表的冻结字面量（不能写 str(val)：
    # 浮点全精度会写成 0.34199999999999997）。t43_* 的 value 取产物里的 10 位小数值，
    # 与 source_artifact 逐字符相等；其余 id（q1_rho_* / t40c_* / q35b_*）的 value
    # 来自各自产物，本轮只改 display、不动 value。
    pas = read_json(PASS)
    entries = pas.setdefault("entries", [])
    by_id = {str(e.get("id")): e for e in entries}
    n0 = len(entries)
    added = upd = reused = 0
    chap = {r["图号"]: r["章节"] for r in reg}

    def flat_used(old) -> list[str]:
        """把「list 里放一个 JSON 字符串」的旧形态摊平成 list[str]。"""
        flat: list[str] = []
        for it in (old or []):
            if isinstance(it, str) and it.startswith("["):
                try:
                    flat += [str(x) for x in json.loads(it)]
                    continue
                except Exception:                          # noqa: BLE001
                    pass
            flat.append(str(it))
        return flat

    for r in mp:
        if r["类别"] != "实测":
            continue
        pid, name = r["护照id"], r["量名"]
        assert pid, f"{r['图号']}:{r['字面量']} 未给护照 id"
        # 取值键：优先用 id 去掉 t43_ 前缀后能对上的量名（允许同一图注里
        # 「同一量的两种表述」各自登一条，值仍从对应产物量重算）
        tail = pid[4:] if pid.startswith("t43_") else None
        key = tail if (tail and tail in meas) else name
        val = meas[key]
        lit = r["字面量"]
        assert render(val, lit) == lit, f"{pid}: 重算值渲染 {render(val, lit)} ≠ 冻结字面量 {lit}"
        used = ["报告 40 §2"]
        if pid not in by_id:
            # 新条目先给粗章号，节号由 q9a 统一裁定；已有条目不得回退已裁定的节号
            used.insert(0, f"论文 {chap[r['图号']]} 章图注")
        if pid in by_id:
            e = by_id[pid]
            old = list(e.get("used_in") or [])
            merged = flat_used(old)
            for u in used:
                if u not in merged:
                    merged.append(u)
            if merged != old:
                e["used_in"] = merged
                upd += 1
            if e.get("display") != lit:
                e["display"] = lit
                upd += 1
            if pid.startswith("t43_") and e.get("value") != val:
                e["value"] = val
                upd += 1
            reused += 1
            continue
        jp = f"结构.{key}" if key.startswith("s_") else f"实测.{key}"
        rec = {"id": pid, "value": val, "display": lit,
               "meaning": MEANING.get(key, STRUCT_MEANING.get(key, key)),
               "source_artifact": NUMSRC, "json_path": jp, "generated_by": GEN,
               "at": at, "used_in": used}
        entries.append(rec)
        by_id[pid] = rec
        added += 1

    # ---- 6 第 4 章 Q1 核心数：补 used_in（不改 value）
    q1_fix = {"q1_rho_median": "论文 4.3 节",
              "q1_acc_median": "论文 4.4 节",
              "q1_qwk_median": "论文 4.4 节",
              "q1_acc_baseline_median": "论文 4.4 节"}
    for pid, u in q1_fix.items():
        e = by_id[pid]
        flat = flat_used(e.get("used_in"))
        paper_idx = [i for i, x in enumerate(flat) if str(x).startswith("论文")]
        if paper_idx:
            flat[paper_idx[0]] = u
        else:
            flat.append(u)
        e["used_in"] = flat

    PASS.write_text(json.dumps(pas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---- 7 汇总
    n_meas = sum(1 for r in mp if r["类别"] == "实测")
    n_cal = sum(1 for r in mp if r["类别"] == "口径")
    n_str = sum(1 for r in mp if r["类别"] == "结构")
    n_cod = sum(1 for r in mp if r["类别"] == "代号")
    summ = {
        "口径": "state/model_plan.md §3.4.9",
        "生成": GEN, "生成时刻": at,
        "token数": len(keys_tok), "映射行数": len(mp),
        "类别分布": {"实测": n_meas, "口径": n_cal, "结构": n_str, "代号": n_cod},
        "未登记数": len(miss), "多余数": len(extra), "重复键": dup,
        "非法类别": bad_cat,
        "逐条不符数": len(fails), "逐条不符": fails[:20],
        "D09组数": sum(1 for v in by.values() if len(v) > 1), "D09失败数": len(eq_fail),
        "护照": {"前": n0, "后": len(entries), "新增": added, "更新": upd, "复用": reused},
        "图件md5": {r["图号"]: {"PNG": r["PNG_md5"], "PDF": r["PDF_md5"]} for r in reg},
    }
    SUMM.write_text(json.dumps(summ, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"\n类别：实测 {n_meas} / 口径 {n_cal} / 结构 {n_str} / 代号 {n_cod}")
    print(f"逐条不符 {len(fails)} 条" + ("：" + "; ".join(fails[:5]) if fails else ""))
    print(f"护照 {n0} → {len(entries)}（新增 {added}、更新 {upd}、复用补 used_in {reused}）")
    print(f"落盘：{NUMS.relative_to(ROOT)} / {SUMM.relative_to(ROOT)}")
    return 0 if not (miss or extra or dup or bad_cat or fails or eq_fail) else 1


if __name__ == "__main__":
    raise SystemExit(main())
