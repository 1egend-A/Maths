#!/usr/bin/env python
# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash／Claude 系列模型，深度求索（DeepSeek）／Anthropic，2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""
T2.6 · 稳定性按位次（交付版 Top-3 的 bootstrap 入选频率，按第 1/2/3 位分开报）

为什么要单独做这一个脚本
------------------------
赛题 Q2 的验收判据第 1 条写的是「**Top-3 的 bootstrap 入选频率（≥0.8 视为稳定）**」。
T2.3 已经把 150 个槽位的频率算出来了，但汇总产物只报了两端：
  - `t43_f52_freq_lo` / `t43_f52_freq_hi` = 0.0 / 1.0（下界与上界）
  - `bootstrap.分级` = A/B/C 三档计数（按维的 Jaccard 稳定性，不是按槽位的频率）
两端极值 + 维级分级**都不能回答**「有多少个槽位达到 0.8」。用 0.0/1.0 去回应
「≥0.8 视为稳定」，等于把一条应当被证伪的判据写成了一句正确的废话。
本脚本补的就是这个缺口：**按位次**统计频率与达标率。

★ 两套 Top-3 必须先分清（本脚本最重要的一条口径）
--------------------------------------------------
同一批产物里存在两套 Top-3，名字都叫「Top-3」，成员却不完全一样：
  - **交付版**（论文要印的名单）= `T2.2_候选表_218.csv` 的 top1/2/3，
    排序量是**官方 6.csv 的 |r| 降序**。T2.3 的 A09 已证：它自己的 `official`
    复现与候选表 150 行逐行一致（失配 0）。
  - **参考集**（复算口径）= `T2.3_维级分级.csv` 的 top1/2/3，
    排序量是**用 1.csv 复算的 Spearman 均秩**（q2g 的 `ref`）。
两者在 4 个维上成员不同（本脚本 A04 逐一列出）。
赛题问的是「名单稳不稳」，名单=交付版 ⇒ **主口径取交付版**；参考集只作对照。
频率两个口径共用同一份 `T2.3_入选频率.csv`（B=1000 的同一次重采样索引），
故同成员处频率应逐值相等 —— 这是「两表同源」的验证。

口径
----
- 池 = 218（主池），路径 = P1，只取 50 维中 `定义=是` 的部分。
- 分层线 0.8 取自赛题原文（problem.md §五 Q2 验收 1），不是自选；0.6 为 T2.3 分级线。
- **不做任何重新拟合**，只读既有产物。

断言
----
A01 交付版槽位数 = 3 × 有定义维数，且无缺失
A02 频率值域 ⊂ [0,1]
A03 交付版位次单调：median(第1位) ≥ median(第2位) ≥ median(第3位)
A04 两口径在「成员集合相同」的维上频率逐值相等；集合不同的维如实计数（不是错，是两套口径）
A05 与 A/B/C 分级同向：A 档第 1 位频率中位 ≥ B 档 ≥ C 档（两个稳定性度量互证）
A06 阴性对照：维内随机置换位次标签后，|达标率(1) − 达标率(3)| 的分布应远小于实测值


运行：python q2k_T2.6_稳定性按位次.py [--neg 1]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
F_CAND = HERE / "T2.2_候选表_218.csv"
F_FREQ = HERE / "T2.3_入选频率.csv"
F_GRADE = HERE / "T2.3_维级分级.csv"

POOL = 218
PATH = "P1"
LINE = 0.80          # 赛题原线
LINE2 = 0.60         # 与 T2.3 分级线一致
BOOT_B = 200
SEED = 20261024


def sha16(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    cand = pd.read_csv(F_CAND)
    cand = cand[(cand["池"] == POOL) & (cand["路径"] == PATH) & (cand["定义"] == "是")]
    freq = pd.read_csv(F_FREQ)
    freq = freq[(freq["池"] == POOL) & (freq["路径"] == PATH)]
    grade = pd.read_csv(F_GRADE)
    grade = grade[(grade["池"] == POOL) & (grade["路径"] == PATH)]
    return cand, freq, grade


def deliverable_slots(cand: pd.DataFrame, freq: pd.DataFrame) -> pd.DataFrame:
    fmap = {(int(r["维序"]), str(r["特征"])): float(r["频率"]) for _, r in freq.iterrows()}
    rows = []
    for _, r in cand.iterrows():
        for k in (1, 2, 3):
            nm = str(r[f"top{k}"])
            rows.append(
                {
                    "维序": int(r["维序"]),
                    "维度": r["维度"],
                    "位次": k,
                    "特征": nm,
                    "频率": fmap.get((int(r["维序"]), nm), np.nan),
                }
            )
    return pd.DataFrame(rows)


def ref_slots(grade: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, r in grade.iterrows():
        if str(r["等级"]) == "无定义":
            continue
        for k in (1, 2, 3):
            rows.append(
                {
                    "维序": int(r["维序"]),
                    "维度": r["维度"],
                    "位次": k,
                    "特征": str(r[f"top{k}"]),
                    "频率": float(r[f"freq{k}"]),
                    "等级": r["等级"],
                }
            )
    return pd.DataFrame(rows)


def stat(d: pd.DataFrame) -> dict:
    out = {}
    for k in (1, 2, 3):
        s = d.loc[d["位次"] == k, "频率"]
        out[str(k)] = {
            "槽位数": int(s.size),
            "频率中位": round(float(s.median()), 6),
            "频率均值": round(float(s.mean()), 6),
            "频率Q25": round(float(s.quantile(0.25)), 6),
            "频率Q75": round(float(s.quantile(0.75)), 6),
            "达标数_ge0.8": int((s >= LINE).sum()),
            "达标率_ge0.8": round(float((s >= LINE).mean()), 6),
            "达标数_ge0.6": int((s >= LINE2).sum()),
            "达标率_ge0.6": round(float((s >= LINE2).mean()), 6),
        }
    s = d["频率"]
    out["合计"] = {
        "槽位数": int(s.size),
        "频率中位": round(float(s.median()), 6),
        "达标数_ge0.8": int((s >= LINE).sum()),
        "达标率_ge0.8": round(float((s >= LINE).mean()), 6),
        "达标数_ge0.6": int((s >= LINE2).sum()),
        "达标率_ge0.6": round(float((s >= LINE2).mean()), 6),
    }
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--neg", type=int, default=0, help="阴性对照编号（1=维内置换位次标签）")
    args = ap.parse_args()
    neg1 = args.neg == 1

    cand, freq, grade = load()
    d = deliverable_slots(cand, freq)
    r = ref_slots(grade)
    asserts: list[dict] = []

    if neg1:
        # 阴性对照：只把「位次标签」在维内随机换位，**不动频率**。
        # 设计意图：A01/A02/A04 是结构校验（槽位数、值域、按特征名对齐的同源核对），
        # 扰动位次标签后它们**仍应通过** —— 这样才证明 A06 抓的是「梯度」而不是「结构」。
        # 预期：A06 必须 FAIL（位次与频率大小的对应被切断，达标率差消失）。
        rng0 = np.random.default_rng(7)
        d = d.copy()
        d["位次"] = d.groupby("维序")["位次"].transform(
            lambda s: pd.Series(rng0.permutation(s.to_numpy()), index=s.index)
        )

    # ---- A01
    n_defined = int(d["维序"].nunique())
    n_slot = int(d.shape[0])
    miss = int(d["频率"].isna().sum())
    dlv_cnt = int((freq["是否交付版成员"] == "是").sum())
    asserts.append(
        {
            "id": "A01 交付版槽位完整",
            "ok": bool(n_slot == 3 * n_defined and miss == 0 and dlv_cnt == n_slot),
            "detail": (
                f"槽位 {n_slot} = 3×{n_defined}；频率缺失 {miss}；"
                f"频率表「是否交付版成员=是」共 {dlv_cnt} 格（应与槽位数相等）"
            ),
        }
    )

    # ---- A02
    v = d["频率"].to_numpy()
    asserts.append(
        {
            "id": "A02 值域",
            "ok": bool(v.min() >= 0.0 and v.max() <= 1.0),
            "detail": f"min {v.min():.6f} / max {v.max():.6f}",
        }
    )

    # ---- A03
    got = stat(d)
    m1, m2, m3 = (got[str(k)]["频率中位"] for k in (1, 2, 3))
    asserts.append(
        {
            "id": "A03 位次单调（交付版）",
            "ok": bool(m1 >= m2 >= m3),
            "detail": f"中位 {m1:.4f} ≥ {m2:.4f} ≥ {m3:.4f}",
        }
    )

    # ---- A04 两口径对照
    same_set, diff_dims, ord_dims = 0, [], []
    maxdiff = 0.0
    for vseq in sorted(d["维序"].unique()):
        a = d[d["维序"] == vseq].sort_values("位次")
        b = r[r["维序"] == vseq].sort_values("位次")
        if a.shape[0] != 3 or b.shape[0] != 3:
            diff_dims.append({"维序": int(vseq), "维度": a["维度"].iloc[0], "原因": "槽位数不足"})
            continue
        if set(a["特征"]) != set(b["特征"]):
            diff_dims.append(
                {
                    "维序": int(vseq),
                    "维度": a["维度"].iloc[0],
                    "交付版": list(a["特征"]),
                    "参考集": list(b["特征"]),
                    "原因": "成员集合不同（排序量不同：6.csv |r| 降序 vs 1.csv 复算 Spearman 有符号降序）",
                }
            )
            continue
        if list(a["特征"]) != list(b["特征"]):
            ord_dims.append(
                {
                    "维序": int(vseq),
                    "维度": a["维度"].iloc[0],
                    "交付版": list(a["特征"]),
                    "参考集": list(b["特征"]),
                    "原因": "集合相同、位次不同（|r| 与有符号 ρ 在负相关处给出相反名次）",
                }
            )
        # 同集合：按特征对齐比频率
        fa = dict(zip(a["特征"], a["频率"]))
        fb = dict(zip(b["特征"], b["频率"]))
        diff = max(abs(fa[k] - fb[k]) for k in fa)
        maxdiff = max(maxdiff, diff)
        same_set += 1
    asserts.append(
        {
            "id": "A04 两口径对照（交付版 vs 复算参考集）",
            "ok": bool(maxdiff <= 1e-9),
            "detail": (
                f"成员集合相同的维 {same_set}/{int(d['维序'].nunique())}，"
                f"同成员频率最大绝对差 {maxdiff:.3e}；集合不同 {len(diff_dims)} 维、"
                f"集合同但位次不同 {len(ord_dims)} 维（见 口径差异 字段）"
            ),
        }
    )

    # ---- A05 与 A/B/C 分级同向（第 1 位，按交付版成员）
    by_grade = {}
    gmap = {int(x["维序"]): x["等级"] for _, x in grade.iterrows()}
    first = d[d["位次"] == 1].copy()
    first["等级"] = first["维序"].map(gmap)
    for gname, sub in first.groupby("等级"):
        by_grade[str(gname)] = {
            "维数": int(sub.shape[0]),
            "第1位频率中位": round(float(sub["频率"].median()), 6),
            "达标率_ge0.8": round(float((sub["频率"] >= LINE).mean()), 6),
            "达标率_ge0.6": round(float((sub["频率"] >= LINE2).mean()), 6),
        }
    seq = [by_grade[g]["第1位频率中位"] for g in ("A", "B", "C") if g in by_grade]
    asserts.append(
        {
            "id": "A05 与 A/B/C 分级同向",
            "ok": bool(len(seq) == 3 and seq[0] >= seq[1] >= seq[2]),
            "detail": " / ".join(
                f"{k}={v['第1位频率中位']:.4f}(n={v['维数']})" for k, v in by_grade.items()
            ),
        }
    )

    # ---- A06 阴性对照
    rng = np.random.default_rng(SEED)
    base = d[["维序", "位次", "频率"]].copy()
    gaps = []
    for _ in range(BOOT_B):
        t = base.copy()
        t["位次"] = t.groupby("维序")["位次"].transform(lambda s: rng.permutation(s.values))
        s1 = float((t.loc[t["位次"] == 1, "频率"] >= LINE).mean())
        s3 = float((t.loc[t["位次"] == 3, "频率"] >= LINE).mean())
        gaps.append(abs(s1 - s3))
    gaps = np.array(gaps)
    actual_gap = abs(got["1"]["达标率_ge0.8"] - got["3"]["达标率_ge0.8"])
    p_emp = float((gaps >= actual_gap).mean())
    q99 = float(np.quantile(gaps, 0.99))
    asserts.append(
        {
            "id": "A06 阴性对照（维内置换位次标签）",
            "ok": bool(actual_gap > q99),
            "detail": (
                f"实测 |达标率差| = {actual_gap:.4f}；置换 B={BOOT_B} 的 Q99 = {q99:.4f}、"
                f"最大 = {gaps.max():.4f}、p = {p_emp:.4f}"
                + ("（本跑为 --neg 1，A06 预期 FAIL）" if neg1 else "")
            ),
        }
    )

    worst = first.nsmallest(5, "频率")[["维序", "维度", "特征", "频率", "等级"]].to_dict("records")

    res = {
        "_meta": {
            "任务": "T2.6 稳定性按位次（赛题 Q2 验收 1 的正面回答）",
            "主口径": (
                f"**交付版**：池 {POOL} / 路径 {PATH}，成员取 T2.2_候选表_218.csv 的 top1/2/3"
                "（官方 6.csv |r| 降序），频率取 T2.3_入选频率.csv 的 频率 列"
            ),
            "对照口径": (
                "复算参考集：T2.3_维级分级.csv 的 top1/2/3 + freq1/2/3"
                "（用 1.csv 复算 Spearman 均秩排序），仅作对照、不作论文引数"
            ),
            "分层线": f"{LINE}（赛题原文）/ {LINE2}（T2.3 分级线）",
            "硬约束": "只读既有产物，不重拟合；不得用 0.0/1.0 两端极值替代达标率；两套 Top-3 不得混用",
            "输入哈希": {
                F_CAND.name: sha16(F_CAND),
                F_FREQ.name: sha16(F_FREQ),
                F_GRADE.name: sha16(F_GRADE),
            },
            "环境": {"pandas": pd.__version__, "numpy": np.__version__},
            "阴性对照": neg1,
        },
        "断言": asserts,
        "按位次_交付版": got,
        "按位次_参考集": stat(r),
        "按稳定性档_交付版": by_grade,
        "口径差异": diff_dims,
        "口径差异_位次": ord_dims,
        "最不稳定维_第1位": worst,
        "负对照": {
            "B": BOOT_B,
            "seed": SEED,
            "abs_gap_Q50": round(float(np.quantile(gaps, 0.50)), 6),
            "abs_gap_Q95": round(float(np.quantile(gaps, 0.95)), 6),
            "abs_gap_Q99": round(q99, 6),
            "abs_gap_max": round(float(gaps.max()), 6),
            "actual_abs_gap": round(float(actual_gap), 6),
            "p_empirical": round(p_emp, 6),
        },
        # 平铺锚点（2026-10-24 补）：护照 json_path 按 '.' 分段，
        # 而上面 `达标数_ge0.8` 这类键**自带小点** ⇒ 路径会被切成 `达标数_ge0` 而 KeyError。
        # 故正文要引的标量在此单列一份，键名一律纯 ASCII 无点。
        "登记锚点": {
            "pos1_ge08": int(got["1"]["达标数_ge0.8"]),
            "pos2_ge08": int(got["2"]["达标数_ge0.8"]),
            "pos3_ge08": int(got["3"]["达标数_ge0.8"]),
            "pos1_med": round(float(got["1"]["频率中位"]), 6),
            "pos2_med": round(float(got["2"]["频率中位"]), 6),
            "pos3_med": round(float(got["3"]["频率中位"]), 6),
            "same_set_dims": 50 - len(diff_dims),
            "neg_p": round(p_emp, 6),
            "stab_a": int(by_grade["A"]["维数"]),
            "stab_b": int(by_grade["B"]["维数"]),
            "stab_c": int(by_grade["C"]["维数"]),
            "boot_b": BOOT_B,
            "seed": SEED,
            # 2026-10-25 补（5.4 成文用）：达标数_ge0.6 同样自带小点；A/B/C 档的第 1 位
            # 频率中位与负对照的两个分位数也只在这块平铺才能被护照取到。
            "pos1_ge06": int(got["1"]["达标数_ge0.6"]),
            "pos2_ge06": int(got["2"]["达标数_ge0.6"]),
            "pos3_ge06": int(got["3"]["达标数_ge0.6"]),
            "freq_med_a": round(float(by_grade["A"]["第1位频率中位"]), 6),
            "freq_med_b": round(float(by_grade["B"]["第1位频率中位"]), 6),
            "freq_med_c": round(float(by_grade["C"]["第1位频率中位"]), 6),
            "neg_gap": round(float(actual_gap), 6),
            "neg_q99": round(q99, 6),
        },
    }

    out = HERE / ("T2.6_稳定性按位次_阴性对照.json" if neg1 else "T2.6_稳定性按位次.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)

    n_ok = sum(a["ok"] for a in asserts)
    for a in asserts:
        print(("[PASS] " if a["ok"] else "[FAIL] ") + a["id"] + " — " + a["detail"])
    print(f"\n断言 {n_ok}/{len(asserts)} 通过")
    print("【交付版（论文引数口径）】")
    for k in ("1", "2", "3"):
        x = got[k]
        print(
            f"  第{k}位：中位 {x['频率中位']:.4f}，≥{LINE} {x['达标数_ge0.8']}/{x['槽位数']}"
            f"（{x['达标率_ge0.8']:.2%}），≥{LINE2} {x['达标数_ge0.6']}/{x['槽位数']}"
            f"（{x['达标率_ge0.6']:.2%}）"
        )
    print(
        f"  合计：≥{LINE} {got['合计']['达标数_ge0.8']}/{got['合计']['槽位数']}"
        f"（{got['合计']['达标率_ge0.8']:.2%}）"
    )
    print("【复算参考集（仅对照）】")
    for k in ("1", "2", "3"):
        x = res["按位次_参考集"][k]
        print(f"  第{k}位：中位 {x['频率中位']:.4f}，≥{LINE} {x['达标数_ge0.8']}/{x['槽位数']}")
    if diff_dims:
        print(f"\n两口径成员不同的维 {len(diff_dims)} 个：" +
              "、".join(f"{x['维序']}:{x['维度']}" for x in diff_dims))
    print(f"\n写入 {out.relative_to(HERE.parent)}")
    return 0 if n_ok == len(asserts) else 1


if __name__ == "__main__":
    sys.exit(main())
