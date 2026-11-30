#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
T2.5 · 跨路径一致性（Jaccard 矩阵 + 路径多样性 + 图）

口径来源：model_plan.md §3.2（T2.5 验收判据）+ §3.2.7「对下游的硬约束」第 2 条
  「T2.5 必须同时报【全样本逐维中位】、【每 bootstrap 中位】、【零重合占比】三个量；
    P3 只作结构描述、不作独立证据；227 只作附表；不得写'三路一致/不一致'。」

本脚本**不重新拟合任何模型**，只做两件事：
  1) 从 T2.3 产物聚合出三口径 Jaccard 矩阵；
  2) 用 T2.3_维级分级.csv 的参考 Top-3 **独立重算**逐维 Jaccard，与 T2.3_Jaccard_逐维.csv
     的全样本列逐维比对（这是唯一能证明「汇总表没有走样」的校验，不是转抄）。

AI 辅助声明：本脚本由 WorkBuddy（AI 助手，Anthropic Claude 系列模型，2026-10-24）辅助生成，
口径、断言与判据由参赛队（建模手）确定与复核。

运行：python q2h_T2.5_跨路径一致性.py
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
POOLS = ["218", "217", "227"]
PATHS = ["P1", "P2", "P3q05", "P3q001"]
PAIRS = [
    ("P1", "P2"),
    ("P1", "P3q05"),
    ("P2", "P3q05"),
    ("P1", "P3q001"),
    ("P2", "P3q001"),
    ("P3q05", "P3q001"),
]
PAIR_LABEL = {p: f"{a}\u2194{b}" for p, (a, b) in zip(["P1-P2", "P1-P3q05", "P2-P3q05", "P1-P3q001", "P2-P3q001", "P3q05-P3q001"], PAIRS)}

ASSERTIONS: list[dict] = []


def ck(tag: str, ok: bool, detail: str) -> None:
    ASSERTIONS.append({"id": tag, "ok": bool(ok), "detail": detail})
    print(("  PASS " if ok else "  FAIL ") + tag + " | " + detail)


def sha16(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def jac(a: set, b: set) -> float:
    u = a | b
    return len(a & b) / len(u) if u else float("nan")


def load_reference_sets() -> dict:
    """从 T2.3_维级分级.csv 读参考 Top-3，构造 {pool: {path: {dim: set}}}。"""
    df = pd.read_csv(HERE / "T2.3_维级分级.csv", encoding="utf-8-sig")
    out: dict[str, dict[str, dict[int, set]]] = {}
    for pool in POOLS:
        d = df[df["池"].astype(str) == pool]
        out[pool] = {}
        for path in PATHS:
            if path == "P3q05":
                sub = d[(d["路径"] == "P3") & (d["阈值"].astype(str) == "q05")]
            elif path == "P3q001":
                sub = d[(d["路径"] == "P3") & (d["阈值"].astype(str) == "q001")]
            else:
                sub = d[d["路径"] == path]
            if sub.empty:
                continue
            sets = {}
            for _, r in sub.iterrows():
                members = {str(r["top1"]), str(r["top2"]), str(r["top3"])} - {"nan", "None", ""}
                if members:
                    sets[int(r["维序"])] = members
            out[pool][path] = sets
    return out


def main() -> int:
    print("=" * 74)
    print("T2.5 跨路径一致性（只聚合，不重拟合）")
    print("=" * 74)

    f_dim = HERE / "T2.3_Jaccard_逐维.csv"
    f_boot = HERE / "T2.3_Jaccard_每bootstrap.csv"
    f_grade = HERE / "T2.3_维级分级.csv"
    for f in (f_dim, f_boot, f_grade):
        if not f.exists():
            print(f"[FATAL] 缺输入 {f}")
            return 2

    d_dim = pd.read_csv(f_dim, encoding="utf-8-sig")
    d_boot = pd.read_csv(f_boot, encoding="utf-8-sig")
    d_grade = pd.read_csv(f_grade, encoding="utf-8-sig")

    # ---------- A01 输入完整性 ----------
    n_pairs_by_pool = {str(k): int(v) for k, v in d_dim.groupby("池")["配对"].nunique().items()}
    ck("A01 输入配对完整", n_pairs_by_pool.get("218") == 6 and n_pairs_by_pool.get("217") == 6 and n_pairs_by_pool.get("227") == 1,
       f"池→配对数 {n_pairs_by_pool}（227 仅 P1-P2，P3 不适用）")

    # ---------- 1) 三口径 Jaccard 矩阵 ----------
    rows = []
    for pool in POOLS:
        for pname, (a, b) in zip(["P1-P2", "P1-P3q05", "P2-P3q05", "P1-P3q001", "P2-P3q001", "P3q05-P3q001"], PAIRS):
            lab = f"{a}\u2194{b}"
            sub = d_dim[(d_dim["池"].astype(str) == pool) & (d_dim["配对"] == lab)]
            if sub.empty:
                continue
            bs = d_boot[(d_boot["池"].astype(str) == pool) & (d_boot["配对"] == lab)]["中位Jaccard"].astype(float)
            full = sub["全样本Jaccard"].astype(float).dropna()
            per_dim_med = sub["bootstrap中位"].astype(float).dropna()
            rows.append({
                "池": int(pool),
                "配对": lab,
                "路径A": a,
                "路径B": b,
                "逐维可定义数": int(full.shape[0]),
                "全样本中位": round(float(full.median()), 6),
                "全样本均值": round(float(full.mean()), 6),
                "全样本Q25": round(float(full.quantile(0.25)), 6),
                "全样本Q75": round(float(full.quantile(0.75)), 6),
                "全样本零重合维数": int((full <= 1e-12).sum()),
                "全样本零重合占比": round(float((full <= 1e-12).mean()), 6),
                "bootstrap内零重合占比": round(float((sub["零重合占比"].astype(float).fillna(0.0).mean())), 6),
                "每bootstrap中位的中位": round(float(bs.median()), 6),
                "每bootstrap中位的Q25": round(float(bs.quantile(0.25)), 6),
                "每bootstrap中位的Q75": round(float(bs.quantile(0.75)), 6),
                "逐维bootstrap中位的中位": round(float(per_dim_med.median()), 6),
                "bootstrap次数": int(bs.shape[0]),
            })
    m = pd.DataFrame(rows)
    m.to_csv(HERE / "T2.5_Jaccard矩阵.csv", index=False, encoding="utf-8-sig")
    ck("A02 矩阵行数", len(m) == 6 + 6 + 1, f"6+6+1 = {len(m)} 行（227 只 1 对）")
    ck("A03 数值域", bool(((m["全样本中位"].between(0, 1)) & (m["每bootstrap中位的中位"].between(0, 1))).all()),
       f"全样本中位 [{m['全样本中位'].min():.3f}, {m['全样本中位'].max():.3f}]")

    # ---------- 2) 独立重算校验：参考 Top-3 重算 vs T2.3 产物 ----------
    ref = load_reference_sets()
    mism, checked = [], 0
    for pool in ["218", "217", "227"]:
        for pname, (a, b) in zip(["P1-P2", "P1-P3q05", "P2-P3q05", "P1-P3q001", "P2-P3q001", "P3q05-P3q001"], PAIRS):
            lab = f"{a}\u2194{b}"
            sub = d_dim[(d_dim["池"].astype(str) == pool) & (d_dim["配对"] == lab)]
            if sub.empty:
                continue
            for _, r in sub.iterrows():
                dim = int(r["维序"])
                sa = ref.get(pool, {}).get(a, {}).get(dim)
                sb = ref.get(pool, {}).get(b, {}).get(dim)
                got = r["全样本Jaccard"]
                if sa is None or sb is None or pd.isna(got):
                    continue
                checked += 1
                mine = jac(sa, sb)
                if abs(mine - float(got)) > 1e-9:
                    mism.append((pool, lab, dim, mine, float(got)))
    ck("A04 参考Top-3独立重算与T2.3产物一致", len(mism) == 0, f"比对 {checked} 个 (池,配对,维) 单元，失配 {len(mism)}")

    # 阴性对照：只在**交集非空**的单元上做——把 B 侧一个成员换成哨兵，Jaccard 必变。
    # 交集为空的单元无论怎么扰动都是 0，用它做对照等于没对照（自身假绿）。
    neg_rows, neg_hit = 0, 0
    for dim in range(1, 51):
        for a, b in (("P1", "P2"), ("P1", "P3q05")):
            sa = ref.get("218", {}).get(a, {}).get(dim)
            sb = ref.get("218", {}).get(b, {}).get(dim)
            if not sa or not sb or not (sa & sb):
                continue
            neg_rows += 1
            base = jac(sa, sb)
            pert = set(sb)
            pert.discard(sorted(sa & sb)[0])
            pert.add("__SENTINEL__")
            if jac(sa, pert) < base - 1e-12:
                neg_hit += 1
            if neg_rows >= 12:
                break
        if neg_rows >= 12:
            break
    ck("A04b 阴性对照（交集非空单元扰动后必须下降）", neg_rows >= 4 and neg_hit == neg_rows,
       f"{neg_hit}/{neg_rows} 个交集非空单元检出差值")

    # ---------- 3) 路径多样性 ----------
    div_rows = []
    for pool in POOLS:
        for path in PATHS:
            sets = ref.get(pool, {}).get(path)
            if not sets:
                continue
            combos = {tuple(sorted(v)) for v in sets.values()}
            tops = [next(iter(sorted(v))) for v in sets.values()]
            counts: dict[str, int] = {}
            for t in tops:
                counts[t] = counts.get(t, 0) + 1
            mode = max(counts.items(), key=lambda kv: (kv[1], kv[0]))
            members = [x for v in sets.values() for x in v]
            div_rows.append({
                "池": int(pool),
                "路径": path,
                "可定义维数": len(sets),
                "不同Top3组合数": len(combos),
                "不同首位集合数": len(set(tops)),
                "首位众数": mode[0],
                "众数次数": mode[1],
                "众数占比": round(mode[1] / len(tops), 4),
                "槽位总数": len(members),
                "不同成员数": len(set(members)),
                "成员重复率": round(1 - len(set(members)) / max(len(members), 1), 4),
            })
    dv = pd.DataFrame(div_rows)
    dv.to_csv(HERE / "T2.5_路径多样性.csv", index=False, encoding="utf-8-sig")
    ck("A05 多样性表覆盖", len(dv) == 4 + 4 + 2, f"218/217 各 4 路 + 227 2 路 = {len(dv)} 行")

    # ---------- 3b) P3 双阈值：交付版 vs 参考集，逐维对照（不混算） ----------
    f_p3 = HERE / "T2.2_P3_双阈值.csv"
    if f_p3.exists():
        d_p3 = pd.read_csv(f_p3, encoding="utf-8-sig")
        d_p3 = d_p3[d_p3["池"].astype(str) == "218"]
        rows = []
        for _, r in d_p3.iterrows():
            dim = int(r["维序"])
            sa = ref.get("218", {}).get("P3q05", {}).get(dim)
            sb = ref.get("218", {}).get("P3q001", {}).get(dim)
            ref_ov = len(sa & sb) if (sa and sb) else np.nan
            dlv_ov = r["双阈值重合数"]
            rows.append({"维序": dim, "维度": r["维度"], "交付版重合数": dlv_ov,
                         "参考集重合数": ref_ov,
                         "一致": (not pd.isna(ref_ov)) and int(dlv_ov) == int(ref_ov)})
        dc = pd.DataFrame(rows)
        dc.to_csv(HERE / "T2.5_P3交付版vs参考集.csv", index=False, encoding="utf-8-sig")
        dlv_zero = int((dc["交付版重合数"] == 0).sum())
        ref_zero = int((dc["参考集重合数"] == 0).sum())
        agree = int(dc["一致"].sum())
        ck("A11 P3 交付版与参考集差异已逐维报出（不混算）",
           dlv_zero == 26 and agree < 50,
           f"218 双阈值零重合：交付版 {dlv_zero}/50（T2.2 报 26/21/3/0）vs 参考集 {ref_zero}/{len(dc)}；逐维一致 {agree}/50 ⇒ 引用时必须注明口径")
    else:
        ck("A11 P3 交付版与参考集差异已逐维报出（不混算）", False, "缺 T2.2_P3_双阈值.csv")
    p3_05 = dv[(dv["池"] == 218) & (dv["路径"] == "P3q05")].iloc[0]
    p1_218 = dv[(dv["池"] == 218) & (dv["路径"] == "P1")].iloc[0]
    ck("A06 P3 组合集中（结构描述）", p3_05["不同Top3组合数"] <= 20 and p1_218["不同Top3组合数"] > 30,
       f"218：P3q05 仅 {p3_05['不同Top3组合数']} 套组合 vs P1 {p1_218['不同Top3组合数']} 套")

    # ---------- 4) 关键数字与 T2.3 汇总对账 ----------
    r = m[(m["池"] == 218) & (m["配对"] == "P1\u2194P2")].iloc[0]
    ck("A07 与 T2.3 已报数字一致（218 P1↔P2）",
       abs(r["全样本中位"] - 0.200) < 1e-9 and abs(r["每bootstrap中位的中位"] - 0.100) < 1e-9,
       f"全样本中位 {r['全样本中位']:.4f}（应 0.200）/ 每bootstrap {r['每bootstrap中位的中位']:.4f}（应 0.100）")

    row_p13 = m[(m["池"] == 218) & (m["配对"] == "P1\u2194P3q05")].iloc[0]
    zero_full = row_p13["全样本零重合占比"]
    zero_p3 = row_p13["bootstrap内零重合占比"]
    ck("A08 零重合两口径分开报（全样本 vs bootstrap内）",
       abs(zero_full - 1.0) < 1e-9 and abs(zero_p3 - 0.991) < 0.003,
       f"218 P1-P3q05：全样本 {zero_full:.4f}（T2.2 报 50 维全零）/ bootstrap内 {zero_p3:.4f}（T2.3 报 99.1%）")

    # ---------- 5) 图 ----------
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
        plt.rcParams["axes.unicode_minus"] = False
        plt.rcParams["font.size"] = 9

        fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.1), gridspec_kw={"width_ratios": [1.05, 1.35]})

        # 左：218 池 4x4 路径两两 Jaccard（逐维中位）
        mat = np.full((len(PATHS), len(PATHS)), np.nan)
        for i, a in enumerate(PATHS):
            for j, b in enumerate(PATHS):
                if i == j:
                    mat[i, j] = 1.0
                    continue
                lab = f"{a}\u2194{b}" if f"{a}\u2194{b}" in set(m["配对"]) else f"{b}\u2194{a}"
                row = m[(m["池"] == 218) & (m["配对"] == lab)]
                if not row.empty:
                    mat[i, j] = row.iloc[0]["全样本均值"]
        ax = axes[0]
        im = ax.imshow(mat, cmap="YlGnBu", vmin=0, vmax=1)
        ax.set_xticks(range(len(PATHS)))
        ax.set_yticks(range(len(PATHS)))
        ax.set_xticklabels(PATHS, rotation=30, ha="right")
        ax.set_yticklabels(PATHS)
        for i in range(len(PATHS)):
            for j in range(len(PATHS)):
                if not math.isnan(mat[i, j]):
                    ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=7.5,
                            color="white" if mat[i, j] > 0.55 else "#1a1a1a")
        ax.set_title("(a) 218 池 路径两两 Jaccard（逐维均值）", fontsize=9, pad=6)
        ax.set_xlabel("")
        cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
        cb.ax.tick_params(labelsize=7.5)

        # 右：三池 × 四对，零重合占比（全样本 vs bootstrap 内）——中位为 0 的配对只有这个量有分辨力
        ax = axes[1]
        show = [("P1-P2", "P1\u2194P2"), ("P1-P3q05", "P1\u2194P3q05"),
                ("P2-P3q05", "P2\u2194P3q05"), ("P3q05-P3q001", "P3q05\u2194P3q001")]
        width = 0.13
        xs = np.arange(len(show))
        colors = {"218": "#2b6ca3", "217": "#e08a1e", "227": "#8c8c8c"}
        for k, pool in enumerate(["218", "217", "227"]):
            full_v, boot_v = [], []
            for disp, lab in show:
                row = m[(m["池"] == int(pool)) & (m["配对"] == lab)]
                full_v.append(np.nan if row.empty else row.iloc[0]["全样本零重合占比"])
                boot_v.append(np.nan if row.empty else row.iloc[0]["bootstrap内零重合占比"])
            ax.bar(xs + (k - 1) * 2 * width, full_v, width, color=colors[pool], label=f"{pool} 池")
            ax.bar(xs + (k - 1) * 2 * width + width, boot_v, width, color=colors[pool], alpha=0.45,
                   hatch="//", edgecolor="white", linewidth=0.4)
        ax.set_xticks(xs)
        ax.set_xticklabels([s[0] for s in show], rotation=18, ha="right")
        ax.set_ylabel("零重合维占比")
        ax.set_ylim(0, 1.10)
        ax.grid(axis="y", ls=":", lw=0.6, alpha=0.6)
        ax.set_axisbelow(True)
        ax.set_title("(b) 零重合维占比（实心=全样本，斜线=bootstrap）", fontsize=9, pad=6)
        ax.legend(fontsize=7, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.24),
                  frameon=False, handlelength=1.0, columnspacing=1.2)

        fig.tight_layout(pad=0.5)
        out_png = HERE / "T2.5_图_一致性.png"
        fig.savefig(out_png, dpi=300)
        plt.close(fig)
        ck("A09 图件落盘", out_png.exists() and out_png.stat().st_size > 20000,
           f"{out_png.name} {out_png.stat().st_size/1024:.1f} KB")
    except Exception as e:  # noqa: BLE001
        ck("A09 图件落盘", False, f"绘图失败：{type(e).__name__}: {e}")

    # ---------- 6) 汇总 ----------
    def num(x):
        return None if pd.isna(x) else float(x)

    summary = {
        "_meta": {
            "任务": "T2.5 跨路径一致性（Jaccard 矩阵 + 路径多样性）",
            "口径": "只聚合 T2.3 产物，不重拟合；227 仅 P1/P2（P3 不适用）",
            "硬约束": "同时报全样本逐维中位 / 每 bootstrap 中位 / 零重合占比；P3 只作结构描述；不得写三路一致或不一致",
            "输入哈希": {f.name: sha16(f) for f in (f_dim, f_boot, f_grade)},
            "环境": {"pandas": pd.__version__, "numpy": np.__version__},
        },
        "断言": ASSERTIONS,
        "矩阵": json.loads(m.to_json(orient="records", force_ascii=False)),
        "多样性": json.loads(dv.to_json(orient="records", force_ascii=False)),
        "关键读数": {
            "218_P1P2_全样本中位": num(r["全样本中位"]),
            "218_P1P2_每bootstrap中位": num(r["每bootstrap中位的中位"]),
            "218_P1P2_零重合占比": num(r["全样本零重合占比"]),
            "218_P1P3q05_零重合占比": num(zero_p3),
            "218_P3q05_不同组合数": int(p3_05["不同Top3组合数"]),
            "218_P1_不同组合数": int(p1_218["不同Top3组合数"]),
        },
    }
    out_json = HERE / "T2.5_汇总.json"
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    ck("A10 汇总落盘", out_json.exists(), out_json.name)

    n_fail = sum(1 for a in ASSERTIONS if not a["ok"])
    print("-" * 74)
    print(f"断言 {len(ASSERTIONS)-n_fail}/{len(ASSERTIONS)} 通过，FAIL {n_fail}")
    print("产物：T2.5_Jaccard矩阵.csv / T2.5_路径多样性.csv / T2.5_图_一致性.png / T2.5_汇总.json")
    print("-" * 74)
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
