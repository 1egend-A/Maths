# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""
q4n · 第 4 章（Q1）只读取数：把成文要引、但护照里还没有的量一次算齐

覆盖骨架的三条缺口：
  D2  231 维的四组量纲计数 + 含负值列数（读 s2a 产物 + 从 1.csv 现算复核）
  D1b k* 的折内范围下界（读 标尺敏感性_汇总.json::_meta）
  D6  III vs I 的完全一致率 / 相差≤1 档率（读 全样本真值分级一致性）
以及 4.1 要用的两个标签侧事实（4.csv 的非整数比例与负值比例）。

原则：
  * 只读，不重跑任何模型；不写 paper/，不改 numbers.json。
  * 每个数都从产物现算或现读，不手抄。
  * 断言 + 阴性对照：判据本身要能 failure。

用法：
    python 证据/Q1/q4n_论文4取数.py            # 写 论文4取数.json
    python 证据/Q1/q4n_论文4取数.py --check    # 只跑断言不写盘
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "论文4取数.json"
DIM = ROOT / "证据" / "S2-预处理" / "量纲判定.json"
SCALE = ROOT / "证据" / "Q1" / "标尺敏感性_汇总.json"
THEORY = ROOT / "证据" / "theory-verify" / "核验结果.json"
CSV1 = ROOT / "data" / "raw" / "附件" / "1.csv"
CSV4 = ROOT / "data" / "raw" / "附件" / "4.csv"

META = {"beer", "beer_id", "tasting_category_fine"}


def numeric_matrix(df: pd.DataFrame) -> np.ndarray:
    cols = [c for c in df.columns if c not in META]
    return df[cols].to_numpy(dtype=float)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    print(f"[COMP_DIR] {ROOT}")

    # ---------------- D2：量纲四组 + 含负值列
    dj = json.loads(DIM.read_text(encoding="utf-8"))
    kj = dj["判定口径"]
    A, B, C, D, TOT = kj["A_log10_有校准记录"], kj["B_linear_GCMS定量"], kj["C_log10_峰面积"], kj["D_log10_派生聚合"], kj["合计"]
    dl = dj["检出限代填"]
    dl_cols, dl_cells = dl["触底列数"], dl["触底格数"]
    dl_log, dl_lin = dl["代填值"], dl["对应线性值"]

    df1 = pd.read_csv(CSV1)
    X1 = numeric_matrix(df1)
    n_cols = X1.shape[1]
    neg_cols = int((X1 < 0).any(axis=0).sum())
    neg_cell_share = float(np.nanmean(X1 < 0))
    miss_cells = int(np.isnan(X1).sum())
    miss_cols = int(np.isnan(X1).any(axis=0).sum())

    # ---------------- 4.1：标签侧的两个签名（从 4.csv 现算）
    df4 = pd.read_csv(CSV4)
    X4 = numeric_matrix(df4)
    v = X4[~np.isnan(X4)]
    nonint_share = float(np.mean(v != np.round(v)))
    neg_share_4 = float(np.mean(v < 0))
    integer_share = float(np.mean(v == np.round(v)))

    # ---------------- 4.1：档宽的来源（全表最大单维跨度）与列标准差区间
    base = pd.read_csv(ROOT / "证据" / "Q1" / "零信息基线.csv")
    span_max = float(base["u_span"].max())
    span_arg = base.loc[base["u_span"].idxmax(), "col_4csv"]
    sd_min, sd_max = float(base["u_sd"].min()), float(base["u_sd"].max())
    f1_base = float(base["B1_f1_macro"].median())

    # ---------------- 4.4：分级分布的后三档 + 方案 I 的相邻一档（用于验证饱和机制）
    q1i = json.loads((ROOT / "证据" / "Q1" / "q1i_验收项汇总.json").read_text(encoding="utf-8"))["D5_分级分布"]
    adj_i = json.loads(SCALE.read_text(encoding="utf-8"))["各标尺指标"]["I_fold"]["邻档"]["中位"]

    # ---------------- 4.6：赛题点名的 dms↔DMS 通路在本批数据上的实际位次
    q1j = json.loads((ROOT / "证据" / "Q1" / "q1j_化学可解释.json").read_text(encoding="utf-8"))
    dms = next(x for x in q1j["通路核验"] if x["感官维"] == "dms")
    dms_rho = dms["筛选位次"]["abs_rho"]
    dms_rank = dms["筛选位次"]["位次"]
    dms_folds = dms["入选折数"]

    # ---------------- 4.6：六条 25 折全入选通路的系数与入选列内排名
    PATHS = [("X4vg", "X4VG"), ("acetic", "acetic_acid.g.L."), ("lactic", "lactic_acid.mg.L."),
             ("A_esters_ethac", "ethyl_acetate"), ("A_esters_isoaa", "isopentyl_acetate"),
             ("A_hops_citrus", "citronellol")]
    pidx = {(x["感官维"], x["化学特征"]): x for x in q1j["通路核验"]}
    pos = [pidx[k] for k in PATHS]
    pos_w = {f"{d}": float(x["平均系数"]) for (d, _), x in zip(PATHS, pos)}
    pos_rank = {f"{d}": int(x["排名"]) for (d, _), x in zip(PATHS, pos)}
    pos_ncand = {f"{d}": int(x["候选列数"]) for (d, _), x in zip(PATHS, pos)}
    pos_folds = {f"{d}": int(x["入选折数"]) for (d, _), x in zip(PATHS, pos)}
    pos_sign = {f"{d}": float(x["符号一致率"]) for (d, _), x in zip(PATHS, pos)}
    diac = pidx[("diacetyl", "X2.3.butanedione")]
    diac_w = float(diac["平均系数"])

    # ---------------- 4.6：Top-5 构成（非化合物占比 / 通用预测子 / 总位置）
    tc = q1j["Top5分类计数"]
    noncompound = float(q1j["非化合物占比"])
    compound_share = tc["化合物"] / tc["总位置"]
    slots = int(tc["总位置"])
    top5_compound, top5_unit, top5_overall = int(tc["化合物"]), int(tc["带单位指标"]), int(tc["整体指标"])
    gp = q1j["通用预测子"]
    kcal_dims = int(gp["清单"]["kcalperc"])
    ph_dims = int(gp["清单"]["pH"])
    gp_slots = int(gp["占据位置数"])
    gp_share = float(gp["占总位置比"])

    # ---------------- 4.6：阴性对照（逐维打乱 y 后重跑）
    negj = json.loads((ROOT / "证据" / "Q1" / "_阴性对照" / "q1j_化学可解释_neg1.json").read_text(encoding="utf-8"))
    neg_path_ok = int(negj["小结"]["方向符合预期数"])
    neg_full = sum(1 for x in negj["通路核验"] if x["入选折数"] == 25)
    pos_full = sum(1 for x in q1j["通路核验"] if x["入选折数"] == 25)
    folds_total = 25  # RepeatedKFold 5 折 × 5 重复（与 q1c 同一份折计划）

    # ---------------- D1b / D6
    sc = json.loads(SCALE.read_text(encoding="utf-8"))
    kmin, kmax = sc["_meta"]["k_star_折内范围"]
    kfull = sc["_meta"]["k_star_全样本"]
    cons = sc["全样本真值分级一致性（与 theory.md 37.8% 对账口径）"]["III_vs_I"]
    fold = sc["与III的一致性_真值与预测"]["III_fold"]["真值判档"]

    # ---------------- 理论核验的端点堆积
    th = json.loads(THEORY.read_text(encoding="utf-8"))
    ep = th["endpoint_pile"]

    # ---------------- 断言（判据必须能 failure）
    checks = []
    checks.append(("A01 四组量纲相加等于合计", A + B + C + D == TOT == 231, f"{A}+{B}+{C}+{D}={A+B+C+D}, 合计={TOT}"))
    checks.append(("A02 数值列数与产物合计一致", n_cols == TOT, f"1.csv 数值列 {n_cols}"))
    checks.append(("A03 含负值列数与问题定义的事实锁一致", neg_cols == 175, f"实测 {neg_cols}/231"))
    checks.append(("A04 缺失格与含缺失列一致", (miss_cells, miss_cols) == (73, 9), f"实测 {miss_cells} 格 / {miss_cols} 列"))
    checks.append(("A05 4.csv 无非整数以外的取值（非整数占比为 1）", abs(nonint_share - 1.0) < 1e-12, f"实测 {nonint_share}"))
    checks.append(("A06 4.csv 整数占比为 0", integer_share == 0.0, f"实测 {integer_share}"))
    checks.append(("A07 4.csv 负值占比落在 0.60–0.62（事实锁 61.0%）", 0.60 < neg_share_4 < 0.62, f"实测 {neg_share_4:.4f}"))
    checks.append(("A08 k* 折内范围上界等于全样本 k*", abs(kmax - kfull) < 1e-9, f"{kmax} vs {kfull}"))
    checks.append(("A09 k* 折内下界小于全样本值", kmin < kfull, f"{kmin} < {kfull}"))
    checks.append(("A10 III vs I 的完全一致率低于相差≤1 档率", cons["完全一致率"] < cons["相差≤1档率"], f"{cons['完全一致率']} < {cons['相差≤1档率']}"))
    checks.append(("A11 端点堆积：0 与 6 的精确占比均为 0", ep["share_exact_0"] == 0.0 and ep["share_exact_6"] == 0.0, f"{ep['share_exact_0']}/{ep['share_exact_6']}"))
    checks.append(("A12 最大单维跨度除以 6 等于全样本 k*", abs(span_max / 6 - kfull) < 5e-6, f"{span_max:.4f}/6={span_max/6:.6f} vs {kfull}"))
    checks.append(("A13 最大跨度维是 clove", span_arg == "clove", f"实测 {span_arg}"))
    checks.append(("A14 六条全折入选通路的系数全为正", all(w > 0 for w in pos_w.values()),
                   "、".join(f"{k}={v:+.4f}" for k, v in pos_w.items())))
    checks.append(("A15 六条通路的 25 折全部入选且符号一致率为 1",
                   all(f == folds_total for f in pos_folds.values()) and all(abs(s - 1) < 1e-12 for s in pos_sign.values()),
                   f"折数 {sorted(set(pos_folds.values()))}、一致率 {sorted(set(pos_sign.values()))}"))
    checks.append(("A16 X4VG 的系数排名与筛选位次都不出前 2",
                   pos_rank["X4vg"] <= 2 and pidx[("X4vg", "X4VG")]["筛选位次"]["位次"] <= 2,
                   f"系数排名 {pos_rank['X4vg']}、筛选位次 {pidx[('X4vg', 'X4VG')]['筛选位次']['位次']}"))
    checks.append(("A17 dms 的入选折数远低于折总数", dms_folds < folds_total / 5, f"{dms_folds} vs {folds_total}"))
    checks.append(("A18 阴性对照的方向符合数严格低于真实（判据有判别力）", neg_path_ok < int(q1j["小结"]["方向符合预期数"]),
                   f"负对照 {neg_path_ok} < 真实 {q1j['小结']['方向符合预期数']}"))
    checks.append(("A19 阴性对照中 25 折全入选的通路数为 0（真实为 6）", neg_full == 0 and pos_full == 6,
                   f"负对照 {neg_full} / 真实 {pos_full}"))
    checks.append(("A20 化合物与非化合物占比相加为 1", abs(compound_share + noncompound - 1) < 1e-9,
                   f"{compound_share:.4f} + {noncompound:.4f}"))
    checks.append(("A21 两个通用预测子的维数之和等于其占据位置数", kcal_dims + ph_dims == gp_slots,
                   f"{kcal_dims}+{ph_dims}={gp_slots}"))
    checks.append(("A22 四类构成相加等于 Top-5 位置总数",
                   top5_compound + top5_unit + top5_overall + tc["加总派生"] == slots,
                   f"{top5_compound}+{top5_unit}+{top5_overall}+{tc['加总派生']}={slots}"))

    # 阴性对照：把「含负值」改成「含正值」，列数必须不同（否则判据无判别力）
    pos_cols = int((X1 > 0).any(axis=0).sum())
    neg_ok = pos_cols != neg_cols
    checks.append(("N01 阴性对照：含正值列数 ≠ 含负值列数", neg_ok, f"{pos_cols} vs {neg_cols}"))

    bad = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}（{detail}）")
    print(f"[断言] {len(checks)-len(bad)}/{len(checks)} 通过")
    if bad:
        print("[FAIL] 断言未过，不写盘")
        return 1

    anchors = {
        "dim_A_log10_cal": A,
        "dim_B_linear_gcms": B,
        "dim_C_log10_area": C,
        "dim_D_log10_derived": D,
        "dim_total": TOT,
        "chem_neg_cols": neg_cols,
        "chem_neg_cell_share": round(neg_cell_share, 6),
        "chem_missing_cells": miss_cells,
        "chem_missing_cols": miss_cols,
        "dl_fill_cols": dl_cols,
        "dl_fill_cells": dl_cells,
        "dl_fill_log": dl_log,
        "dl_fill_linear": dl_lin,
        "label_nonint_share": nonint_share,
        "label_int_share": integer_share,
        "label_neg_share": round(neg_share_4, 6),
        "kstar_fold_min": kmin,
        "kstar_fold_max": kmax,
        "span_max": round(span_max, 4),
        "sd_min": round(sd_min, 4),
        "sd_max": round(sd_max, 4),
        "iii_vs_i_exact": cons["完全一致率"],
        "iii_vs_i_within1": cons["相差≤1档率"],
        "iii_vs_i_mae": cons["平均绝对差"],
        "iii_fold_exact": fold["完全一致率"],
        "iii_fold_within1": fold["相差≤1档率"],
        "f1_baseline_median": round(f1_base, 6),
        "grade2_share": q1i["档2占比"],
        "grade3_share": q1i["档3占比"],
        "grade4p_share": q1i["档4及以上占比"],
        "adj_i_median": adj_i,
        "dms_absrho": dms_rho,
        "dms_rank": dms_rank,
        "dms_folds": dms_folds,
        "chem_pos_w": {k: round(v, 6) for k, v in pos_w.items()},
        "chem_pos_rank": pos_rank,
        "chem_pos_ncand": pos_ncand,
        "chem_pos_folds": pos_folds,
        "chem_diac_w": round(diac_w, 6),
        "chem_noncompound_share": noncompound,
        "chem_compound_share": round(compound_share, 6),
        "chem_top5_slots": slots,
        "chem_top5_compound": top5_compound,
        "chem_top5_unit": top5_unit,
        "chem_top5_overall": top5_overall,
        "chem_kcal_dims": kcal_dims,
        "chem_ph_dims": ph_dims,
        "chem_generic_slots": gp_slots,
        "chem_generic_share": gp_share,
        "chem_neg_path_ok": neg_path_ok,
        "chem_neg_full_folds": neg_full,
        "chem_pos_full_folds": pos_full,
        "chem_folds_total": folds_total,
    }

    if a.check:
        print("[CHECK] 断言通过，未写盘")
        return 0

    doc = {
        "schema": "mmcontest/paper4-numbers@1",
        "generated_by": "python 证据/Q1/q4n_论文4取数.py",
        "inputs": [str(DIM.relative_to(ROOT)), str(SCALE.relative_to(ROOT)),
                   str(THEORY.relative_to(ROOT)), "data/raw/附件/1.csv", "data/raw/附件/4.csv"],
        "口径": "只读不重算；量纲计数读 s2a 产物，含负值列/缺失/标签侧比例从附件现算复核",
        "断言": [f"{n}：{d}" for n, ok, d in checks if ok],
        "登记锚点": anchors,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[WRITE] {OUT.relative_to(ROOT)}（{len(anchors)} 个锚点）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
