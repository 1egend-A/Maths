# -*- coding: utf-8 -*-
"""q4i_论文6取数.py  —  第 6 章 6.1–6.4 要引的数，一次取齐

为什么要有这一件：6.1 的底座诊断、6.2 的风格分级、6.4 的单线程重跑，三处分散在
`T3.0_断崖诊断.json` / `T3.1_风格分级.csv` / `T4.0c_T34/R1_单线程/T3.4_汇总.json` 里，
其中 R1 的逐路线值连 `state/T4.0c_汇总.json` 都只留了 C5 一条。护照里已有 C5 的
R1/R0 对，缺 C1–C4 与 4 项缺陷的 R1 值 —— 而 6.4 的写法约束是「引 R1 值」。

口径：
  * 6.1 —— 227 维 kmeans，全样本 n=250；主体 = 剔除 6 只非检出最多样本后 n=244。
  * 6.2 —— 风格档位 A: n≥10 / B: 5≤n<10 / C: n<5（model_plan §3.3）。
  * 6.4 —— T3.4 五折迁移，源 Pils/Lager → 目标 Tripel；R1 = 单线程重跑（现役口径）。

AI 使用声明
  本脚本由 AI 辅助生成（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-25）。
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

COMP = Path(__file__).resolve().parents[2]
Q3 = COMP / "证据" / "Q3"
T30 = Q3 / "T3.0_断崖诊断.json"
T31S = Q3 / "T3.1_汇总.json"
T31 = Q3 / "T3.1_风格分级.csv"
R1 = Q3 / "T4.0c_T34" / "R1_单线程" / "T3.4_汇总.json"
R0 = Q3 / "T4.0c_T34" / "R0_默认线程" / "T3.4_汇总.json"
T40C = COMP / "state" / "T4.0c_汇总.json"
# 判据 D 的唯一可引口径：T3.5b 的 R1 订正对照（作废口径见 model_plan §3.3.8(A)）
FIX = Q3 / "T3.5b_复核" / "R1_单线程" / "T3.5_订正对照.csv"
OUT = Q3 / "论文6取数.json"


def main() -> int:
    d30 = json.loads(T30.read_text(encoding="utf-8"))
    d31s = json.loads(T31S.read_text(encoding="utf-8"))
    d40c = json.loads(T40C.read_text(encoding="utf-8"))
    r1 = json.loads(R1.read_text(encoding="utf-8"))
    r0 = json.loads(R0.read_text(encoding="utf-8"))
    d32 = json.loads((Q3 / "T3.2_汇总.json").read_text(encoding="utf-8"))
    with T31.open(encoding="utf-8-sig", newline="") as f:
        grade = list(csv.DictReader(f))

    # ---------------- 6.1 断言：K=2 是假信号 ----------------
    k2 = d30["全样本"]["K2轮廓"]
    k3 = d30["全样本"]["K搜索"]["3"]
    body_k2 = d30["主体"]["K2到K10轮廓"]["2"]
    body_best = d30["主体"]["最优轮廓"]
    null = d30["阴性对照2_逐特征置换"]["K2轮廓"]
    assert k2 > body_best > null, (k2, body_best, null)
    assert k3 < 0.15, k3          # 断崖：K=3 起全部塌到 0.15 以下
    assert d30["全样本"]["簇规模"]["1"] == 6

    nd = d30["阴性对照1_随机剔6点"]
    # 真实剔除后的轮廓比随机剔 6 点零分布的**最小值**还低 ⇒ 那 6 只不是随机点（A05b 判据）
    assert body_k2 < nd["最小"], (body_k2, nd["最小"])
    # 量级对照：真实剔除只有零分布均值的两成，差的不是一个采样波动
    assert body_k2 < 0.25 * nd["均值"], (body_k2, nd["均值"])

    # 小簇 6 只：227 维里高于 +3z 的格子合计只有 2 个（分属 2 只、各 1 维），
    # 而低于 −3z 的格子每只 32–47 个，整行均值 z 全为负 ⇒ 全维偏低，不是某个特征异常
    hi = d30["小簇偏低侧证据"]["逐点z大于+3的特征数"]
    lo = d30["小簇偏低侧证据"]["逐点z小于-3的特征数"]
    rowz = d30["小簇偏低侧证据"]["逐点整行均值z"]
    assert sum(hi) == 2 and max(hi) == 1, hi
    assert min(lo) > 25 and max(rowz) < 0, (lo, rowz)

    # ---------------- 6.2 断言：分档与样本量自洽 ----------------
    # 注意：同一档位下有多行（每风格一行）⇒ 必须累加，不能直接 dict 推导（后者只留最后一行）
    cnt, n_by = {}, {}
    for r in grade:
        g = r["档位"]
        cnt[g] = cnt.get(g, 0) + int(r["样本量"])
        n_by[g] = n_by.get(g, 0) + 1
    assert sum(n_by.values()) == 22 and cnt["A"] + cnt["B"] + cnt["C"] == 250
    assert n_by == {"A": 13, "B": 7, "C": 2}, n_by
    assert d31s["汇总"]["档位计数"] == {"A": 13, "B": 7, "C": 2}
    nA = [int(r["样本量"]) for r in grade if r["档位"] == "A"]
    assert min(nA) >= 10 and max(nA) == 31
    assert min(int(r["样本量"]) for r in grade) == 3

    # ---------------- 6.4 断言：R1 与 R0 的位移可复算 ----------------
    div1 = {k: v["离散度比_中位"] for k, v in r1["各路线"].items()}
    div0 = {k: v["离散度比_中位"] for k, v in r0["各路线"].items()}
    shift = max(abs(div1[k] - div0[k]) for k in div1)
    assert abs(shift - d40c["位移"]["离散比最大绝对"]) < 1e-9, (shift, d40c["位移"]["离散比最大绝对"])

    # C5 是唯一「判据 B 全折过」的路线，其余四条都塌到真实 Tripel 的四成以下
    b_pass = [k for k, v in r1["各路线"].items() if v["判据B全折过"] and k != "C0"]
    assert b_pass == ["C5"], b_pass
    assert max(div1[k] for k in ("C1", "C2", "C3", "C4")) < 0.4
    assert div1["C5"] > 0.8 and r1["各路线"]["C5"]["p_mig_中位"] > 0.9

    # 判据 D：4 项里恰 2 项超过 max(源谱, 真实T)，且超幅都很小
    c5, c0, real = (r1["缺陷粗筛_5折均值"][k] for k in ("C5", "C0", "真实T"))
    over = {k: c5[k] - max(c0[k], real[k]) for k in c5}
    hit = sorted([k for k, v in over.items() if v > 0])
    # ⚠ 这是**作废口径**（Z 空间 z 值与物理阈值直接相比，见 model_plan §3.3.8(A)）。
    # 保留计算只为下面把它当阴性对照打印，正文一律引 T3.5_订正对照 的修正口径。
    assert hit == ["DMS", "t2n"], hit

    # ---------------- 判据 D 的修正口径（唯一可引） ----------------
    with FIX.open(encoding="utf-8-sig", newline="") as f:
        fix = {(r["路线"], r["项目"]): float(r["修正口径"]) for r in csv.DictReader(f)}
    fix_c5 = {k: fix[("C5", k)] for k in ("DMS", "X4VG", "Diacetyl", "t2n")}
    fix_c0 = {k: fix[("C0", k)] for k in ("DMS", "X4VG", "Diacetyl", "t2n")}
    fix_rt = {k: fix[("真实T", k)] for k in ("DMS", "X4VG", "Diacetyl", "t2n")}
    fix_over = {k: fix_c5[k] - max(fix_c0[k], fix_rt[k]) for k in fix_c5}
    fix_hit = sorted([k for k, v in fix_over.items() if v > 0])
    assert fix_hit == ["DMS", "X4VG"], fix_hit
    assert fix_over["DMS"] > 0.05 and abs(fix_over["X4VG"]) < 0.005, fix_over
    # 订正把 t2n 的方向翻了过来：作废口径下超，修正口径下低于真实 T
    assert over["t2n"] > 0 > fix_over["t2n"], (over["t2n"], fix_over["t2n"])
    # 真实 T 的 X4VG 在作废口径下是 1.0、修正后是 0
    assert real["X4VG"] == 1.0 and fix_rt["X4VG"] == 0.0

    # 断言自述必须与产物一致：12 条里 2 条不通过，恰是 A05（判据 A 失效）与 A09（判据 D 预警）
    bad = [a["id"] for a in r1["断言"] if not a["ok"]]
    assert bad == ["A05", "A09"], bad

    # ---------------- 阴性对照（不参与判据，只打印） ----------------
    print("[C1] 若用「随机剔 6 点后轮廓不低于 0.45」作判据：随机剔点均值只有 %.4f（最小 %.4f）⇒"
          " 该判据对 KMeans 的不稳定毫无免疫，必然误红；改用「真实剔除 < 零分布最小值」（%.4f < %.4f）才成立"
          % (nd["均值"], nd["最小"], body_k2, nd["最小"]))
    print("[C2] 若用默认线程值报 C5：离散度比 %.6f vs R1 %.6f，差 %.6f；裁决不翻，但与 T3.5 的锚不同源"
          % (div0["C5"], div1["C5"], abs(div0["C5"] - div1["C5"])))
    print("[C3] 若沿用 T3.4 的作废口径报判据 D：超界项是 %s（t2n 超 %+.6f）；"
          "修正口径下超界项是 %s，t2n 反而低于真实 T（%+.6f）⇒ 两项结论方向相反，"
          "正文一律引修正口径，作废口径只在本行留痕"
          % (hit, over["t2n"], fix_hit, fix_over["t2n"]))

    anchors = {
        # 6.1
        "base_k3": round(k3, 6),
        "base_rand_mean": nd["均值"],
        "base_rand_min": nd["最小"],
        "base_rand_max": nd["最大"],
        "base_rand_reps": nd["重复"],
        "base_minor_maxz_med": d30["小簇成员最大绝对z"]["中位"],
        "base_minor_high_sum": sum(hi),
        "base_minor_low_min": min(lo),
        "base_minor_low_max": max(lo),
        "base_minor_rowz_max": max(rowz),
        "base_body_n": d30["主体"]["n"],
        "base_minor_share": d30["全样本"]["最小簇占比"],
        # 6.2
        "style_n": sum(n_by.values()),
        "style_B_count": n_by["B"],
        "style_C_count": n_by["C"],
        "style_A_samples": cnt["A"],
        "style_B_samples": cnt["B"],
        "style_C_samples": cnt["C"],
        "style_max_n": max(int(r["样本量"]) for r in grade),
        "style_min_n": min(int(r["样本量"]) for r in grade),
        "style_A_min_n": min(nA),
        "style_pils_n": int(next(r["样本量"] for r in grade if r["风格"] == "Pils/Lager")),
        "style_tripel_n": int(next(r["样本量"] for r in grade if r["风格"] == "Tripel")),
        "cv_b_units": d32["主判据B"]["单元数"],
        "cvae_d": d32["配置"]["d"],
        "cvae_epochs_max": d32["配置"]["epochs_max"],
        "gen_per_style": d32["配置"]["n_gen_per_style"],
        # 6.4（R1 现役口径）
        "r1_div_c0": div1["C0"],
        "r1_div_c1": div1["C1"],
        "r1_div_c2": div1["C2"],
        "r1_div_c3": div1["C3"],
        "r1_div_c4": div1["C4"],
        "r1_k_c5": r1["C5尺度校准k"]["均值"],
        "r1_pmig_c5_real": r1["各路线"]["C5"]["p_mig_真实源_中位"],
        "r1_destyle_delta": r1["去风格化增量"]["中位"],
        # 判据 D 的修正口径（T3.5b R1）
        "fix_c5_dms": fix_c5["DMS"],
        "fix_true_dms": fix_rt["DMS"],
        "fix_c5_x4vg": fix_c5["X4VG"],
        "fix_c5_diac": fix_c5["Diacetyl"],
        "fix_true_diac": fix_rt["Diacetyl"],
        "fix_c5_t2n": fix_c5["t2n"],
        "fix_true_t2n": fix_rt["t2n"],
        "fix_over_dms": fix_over["DMS"],
        "fix_over_x4vg": fix_over["X4VG"],
        "tr_destyle_drop": abs(min(r1["去风格化增量"]["C3减C2逐折"])),
        "tr_diff_files": d40c["线程差异"]["R1异于R0件数"],
        "r1_mmd_c0": r1["事后诊断_与真实T的MMD2"]["C0"],
        "r1_mmd_c5": r1["事后诊断_与真实T的MMD2"]["C5"],
        "r1_mmd_ref": r1["事后诊断_与真实T的MMD2"]["真实留出T"],
        "r1_dis_shift": d40c["位移"]["离散比最大绝对"],
        "r1_assert_pass": sum(1 for a in r1["断言"] if a["ok"]),
        "r1_assert_total": len(r1["断言"]),
    }
    assert anchors["r1_assert_pass"] == 10 and anchors["r1_assert_total"] == 12
    assert anchors["style_A_samples"] == 195 and anchors["style_C_samples"] == 7

    doc = {
        "schema": "mm-t43-paper6@1",
        "generated_by": "python 证据/Q3/q4i_论文6取数.py",
        "inputs": [str(p.relative_to(COMP)).replace("\\", "/")
                   for p in (T30, T31S, T31, R1, R0, T40C, FIX, Q3 / "T3.2_汇总.json")],
        "口径": {
            "6.1": "227 维 kmeans；全样本 n=250；主体 = 剔除 6 只非检出最多样本后 n=244；阴性对照 = 逐特征独立置换 / 随机剔 6 点 200 次",
            "6.2": "A: n≥10 可生成；B: 5≤n<10 只报画像；C: n<5 不碰（model_plan §3.3）",
            "6.4": "T3.4 五折迁移，源 Pils/Lager → 目标 Tripel；R1 = 单线程重跑（现役口径），R0 = 默认线程",
            "6.4 判据D": "唯一可引口径 = T3.5b_复核/R1_单线程/T3.5_订正对照.csv 的「修正口径」列；T3.4 原式（Z 空间 z 值直比物理阈值）已作废，见 model_plan §3.3.8(A)",
        },
        "断言": [
            "B01 K=2（0.5061）> 主体最优（0.0692）> 置换零底（0.0201），且 K=3 起塌到 0.15 以下",
            "B02 真实剔除 6 点后的轮廓低于随机剔 6 点零分布的最小值 ⇒ 那 6 只不是随机点",
            "B03 小簇 6 只在 227 维里高于 +3z 的格子合计仅 2 个、低于 −3z 的每只 32–47 个、整行 z 均值全负 ⇒ 全维偏低",
            "B04 22 = 13+7+2，且 A/B/C 样本和 = 250（A 档 195 款）",
            "B05 R1 与 R0 六条路线离散度比的最大绝对位移 == T4.0c 汇总里的 0.005147",
            "B06 C5 是唯一「判据 B 全折过」的路线；C1–C4 全部低于 0.4",
            "B07 判据 D 按修正口径恰有 2 项（DMS、X4VG）超过 max(源谱, 真实T)：DMS 超 0.05 以上、X4VG 超不到 0.005；Diacetyl 与 t2n 低于上界",
            "B08 作废口径会把超界项算成 DMS+t2n，且 t2n 方向相反 ⇒ 两口径结论不可混用",
            "B09 R1 断言 10/12，两条不通过恰是 A05（判据 A 失效）与 A09（判据 D 预警，原式口径）",
        ],
        "阴性对照": [
            "C1 用「随机剔 6 点后轮廓基本不变」作判据必然误红（随机剔点均值只有 0.3009）",
            "C2 用默认线程值报 C5 会与 T3.5 的锚不同源（差 0.003475）",
            "C3 沿用 T3.4 作废口径报判据 D，会把 t2n 判成超标；修正口径下 t2n 低于真实 Tripel",
        ],
        "登记锚点": anchors,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n已写出 {OUT.relative_to(COMP)}（{len(anchors)} 个登记锚点）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
