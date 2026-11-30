# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-23）辅助生成；口径、判据与数值结论由参赛队复核。
"""S2-D 维度清单与缺陷项核查（可重跑）

用途
----
把 `state/model_plan.md` §一 与 §3.3 里四个**改了设计**的结论钉成断言，
使它们不依赖报告里的"自述"：

  ① Q1 的真实目标是 50 维（不是赛题口语的"约 40 个"）——`3.xlsx` 的 `summary`
     表头 = `Beer` + 50 + `comments`，其中 `A_` 15 / `F_` 15 / 单体 20。
  ② 50 维的来历可算术闭合：纸质品评表 `beer_1` 可打分槽 52 = Aroma 父项 15
     + Flavour 父项 13（`Comments:` 不计分）+ 子项 12×2；
     `Acetaldehyde` 左右各占一槽却未被数字化 ⇒ 52 − 2 = 50。
  ③ `4.csv` 与 `summary` 的 50 维是**同名 47 + 命名变体 3**，不是两套不同维度。
  ④ 题目点名的 5 个缺陷项里，只有 3 个能按"化合物超阈值"处理：
     DMS / Diacetyl / 4VG 有 `threshold_mean`，trans-2-nonenal 的
     `threshold_mean` 与 `threshold_median` **两列都空**，
     Stale hops 在 `Sensory thresholds` 全表零命中（它不是化合物）。

用法
----
    python 证据/S2-预处理/s2d_维度与缺陷项核查.py

输出
----
    证据/S2-预处理/维度与缺陷项核查.json

依赖
----
仅 `data/raw/附件/` 的 1/3/4/8，不读任何 processed 产物。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------------- 路径
def _find_comp_dir() -> Path:
    """从脚本位置回溯到比赛目录（含 data/raw/附件 的那一层）。"""
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录（缺 data/raw/附件）")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
OUT = COMP / "证据" / "S2-预处理" / "维度与缺陷项核查.json"

# ---------------------------------------------------------------- 常量
# beer_1 品评表的刻度行（0..6 七个刻度落在同一行），由脚本自行探测，此处记录实测值
EXPECT_SCALE_ROWS = [7, 20, 33, 45, 50, 54, 58, 62, 68, 72, 76, 82, 86, 90, 94]


# ---------------------------------------------------------------- 工具
def _s(df: pd.DataFrame, i: int, j: int) -> str | None:
    v = df.iat[i, j]
    if pd.isna(v):
        return None
    t = str(v).strip()
    return t or None


def _is_scale_row(df: pd.DataFrame, i: int) -> bool:
    """该行是否含 0..6 七个刻度（允许重复，如左右两块各一套）。"""
    nums = set()
    for j in range(df.shape[1]):
        v = df.iat[i, j]
        if pd.notna(v) and re.fullmatch(r"\d+(\.\d+)?", str(v).strip()):
            nums.add(float(str(v).strip()))
    return {0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0} <= nums


# ---------------------------------------------------------------- ① 维度清单
def check_dimension_list() -> dict:
    sm = pd.read_excel(RAW / "3.xlsx", sheet_name="summary", header=0)
    cols = list(sm.columns)
    assert cols[0] == "Beer", f"summary 首列应为 Beer，实得 {cols[0]!r}"
    assert cols[-1] == "comments", f"summary 末列应为 comments，实得 {cols[-1]!r}"

    dims = cols[1:-1]
    assert len(cols) == 52, f"summary 应为 52 列，实得 {len(cols)}"
    assert len(dims) == 50, f"维度应为 50，实得 {len(dims)}"

    n_a = sum(c.startswith("A_") for c in dims)
    n_f = sum(c.startswith("F_") for c in dims)
    n_single = len(dims) - n_a - n_f
    assert (n_a, n_f, n_single) == (15, 15, 20), f"A/F/单体 应为 15/15/20，实得 {n_a}/{n_f}/{n_single}"

    return {
        "summary_列数": len(cols),
        "维度数": len(dims),
        "A_前缀": n_a,
        "F_前缀": n_f,
        "单体项": n_single,
        "维度列表": dims,
    }


# ---------------------------------------------------------------- ② 品评表槽数
def check_form_slots() -> dict:
    b1 = pd.read_excel(RAW / "3.xlsx", sheet_name="beer_1", header=None)

    scale_rows = [i for i in range(b1.shape[0]) if _is_scale_row(b1, i)]
    assert scale_rows == EXPECT_SCALE_ROWS, (
        f"刻度行应为 {EXPECT_SCALE_ROWS}，实得 {scale_rows}（附件被改动？）"
    )

    # 父项标签在刻度行上方第 2 行（中间隔一行勾选行），Aroma 在 col 1、Flavour 在 col 17
    parent_l = [_s(b1, sr - 2, 1) for sr in scale_rows]
    parent_r = [_s(b1, sr - 2, 17) for sr in scale_rows]

    n_pl = sum(x is not None for x in parent_l)
    # `Comments:` 是自由文本框，不是打分项
    n_pr = sum(1 for x in parent_r if x is not None and x != "Comments:")
    assert n_pl == 15, f"Aroma 侧父项应为 15，实得 {n_pl}"
    assert n_pr == 13, f"Flavour 侧父项应为 13（不含 Comments），实得 {n_pr}"

    # 子项标签在 col 4 / col 20，跳过刻度行与两端锚点文字
    anchors = {"Not present", "Predominant/overwhelming"}
    children = [
        i
        for i in range(b1.shape[0])
        if i not in scale_rows
        and ((_s(b1, i, 4) or _s(b1, i, 20)))
        and _s(b1, i, 4) not in anchors
    ]
    assert len(children) == 12, f"子项行应为 12，实得 {len(children)}（行号 {children}）"

    total_slots = n_pl + n_pr + len(children) * 2
    assert total_slots == 52, f"可打分槽应为 52，实得 {total_slots}"

    # Acetaldehyde 左右各一槽，且 summary / 4.csv 均未收录
    both = [x for x in parent_l + parent_r if x and "Acetaldehyde" in x]
    assert len(both) == 2, f"Acetaldehyde 应占 2 槽，实得 {len(both)}"

    return {
        "刻度行": scale_rows,
        "父项_aroma": n_pl,
        "父项_flavour": n_pr,
        "子项行数": len(children),
        "子项槽数": len(children) * 2,
        "可打分槽合计": total_slots,
        "acetaldehyde_占槽": len(both),
        "去重后条目": total_slots - len(both),
        "父项_aroma_清单": parent_l,
        "父项_flavour_清单": parent_r,
    }


# ---------------------------------------------------------------- ③ 两文件对齐
def check_alignment() -> dict:
    sm = pd.read_excel(RAW / "3.xlsx", sheet_name="summary", header=0)
    dims = list(sm.columns[1:-1])
    d4 = pd.read_csv(RAW / "4.csv", index_col=0)

    assert "beer_id" in d4.columns, "4.csv 缺 beer_id 列"
    assert "tasting_category_fine" in d4.columns, "4.csv 缺 tasting_category_fine 列"
    assert d4.shape[1] == 52, f"4.csv 去掉无名索引后应为 52 列，实得 {d4.shape[1]}"

    d4_dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    assert len(d4_dims) == 50, f"4.csv 维度应为 50，实得 {len(d4_dims)}"

    S, T = set(dims), set(d4_dims)
    only_s = sorted(S - T)
    only_4 = sorted(T - S)
    assert only_s == ["4vg", "A_ester_fruity", "F_ester_fruity"], f"仅 summary 有：{only_s}"
    assert only_4 == ["A_esters_fruity", "F_esters_fruity", "X4vg"], f"仅 4csv 有：{only_4}"
    assert len(S & T) == 47, f"同名维度应为 47，实得 {len(S & T)}"

    variants = {
        "A_ester_fruity": "A_esters_fruity",
        "F_ester_fruity": "F_esters_fruity",
        "4vg": "X4vg",
    }
    return {
        "4csv_列数_含索引": d4.shape[1] + 1,
        "4csv_维度数": len(d4_dims),
        "同名": len(S & T),
        "命名变体": variants,
        "仅summary有": only_s,
        "仅4csv有": only_4,
    }


# ---------------------------------------------------------------- ④ 缺陷项
def check_defects() -> dict:
    th = pd.read_excel(RAW / "8.xlsx", sheet_name="Sensory thresholds")
    assert len(th) == 261, f"Sensory thresholds 应为 261 行，实得 {len(th)}"
    n_thr = int(th["threshold_mean"].notna().sum())
    assert n_thr == 43, f"有 threshold_mean 的化合物应为 43，实得 {n_thr}"

    d1 = pd.read_csv(RAW / "1.csv", index_col=0)

    def one(field: str) -> dict:
        hit = th[th["field_name_R"].astype(str).str.strip() == field]
        assert len(hit) == 1, f"{field} 在阈值表中应恰 1 行，实得 {len(hit)}"
        r = hit.iloc[0]
        return {
            "field": field,
            "chemical_name": r["chemical_name"],
            "unit": r["unit"],
            "threshold_mean": None if pd.isna(r["threshold_mean"]) else float(r["threshold_mean"]),
            "threshold_median": None if pd.isna(r["threshold_median"]) else float(r["threshold_median"]),
            "在1csv中": field in d1.columns,
        }

    items = {k: one(k) for k in ["DMS", "X2.3.butanedione", "X4VG", "X.E..2.nonenal"]}

    # 三项有阈值
    for k in ["DMS", "X2.3.butanedione", "X4VG"]:
        assert items[k]["threshold_mean"] is not None, f"{k} 应当有 threshold_mean"
    # T2N 两列都空
    t2n = items["X.E..2.nonenal"]
    assert t2n["threshold_mean"] is None and t2n["threshold_median"] is None, \
        f"trans-2-nonenal 的阈值两列应均为空，实得 {t2n}"
    # 四项都在 1.csv 里
    for k, v in items.items():
        assert v["在1csv中"], f"{k} 不在 1.csv 列中"

    # Stale hops 不是化合物
    any_stale = int(th.apply(
        lambda r: r.astype(str).str.contains("stale", case=False, na=False).any(), axis=1
    ).sum())
    assert any_stale == 0, f"Sensory thresholds 中不应有 stale，实得 {any_stale} 行"
    d4 = pd.read_csv(RAW / "4.csv", index_col=0)
    assert "stale_hops" in d4.columns, "stale_hops 应是 4.csv 的感官维"

    return {
        "阈值表行数": len(th),
        "有threshold_mean": n_thr,
        "有阈值化合物占比": round(n_thr / len(th), 4),
        "四项": items,
        "stale在阈值表命中": any_stale,
        "stale在4csv维度": "stale_hops" in d4.columns,
        "可化合物化": 3,
        "不可化合物化": ["X.E..2.nonenal（无阈值）", "Stale hops（非化合物）"],
    }


# ---------------------------------------------------------------- ⑤ 风格分档
def check_styles() -> dict:
    d4 = pd.read_csv(RAW / "4.csv", index_col=0)
    vc = d4["tasting_category_fine"].value_counts()
    assert len(vc) == 22, f"风格数应为 22，实得 {len(vc)}"
    assert int(vc.sum()) == 250, f"样本合计应为 250，实得 {int(vc.sum())}"

    tier_a = {k: int(v) for k, v in vc.items() if v >= 10}
    tier_b = {k: int(v) for k, v in vc.items() if 5 <= v < 10}
    tier_c = {k: int(v) for k, v in vc.items() if v < 5}
    assert (len(tier_a), len(tier_b), len(tier_c)) == (13, 7, 2), \
        f"分档应为 13/7/2，实得 {len(tier_a)}/{len(tier_b)}/{len(tier_c)}"
    assert sum(tier_a.values()) + sum(tier_b.values()) + sum(tier_c.values()) == 250
    assert tier_c == {"Brut": 4, "Faro": 3}, f"C 档应为 Brut 4 / Faro 3，实得 {tier_c}"
    assert "Pils/Lager" in tier_a and "Tripel" in tier_a, "迁移主对两端都应在 A 档"

    return {
        "风格数": len(vc),
        "A档_n>=10": tier_a,
        "B档_5<=n<10": tier_b,
        "C档_n<5": tier_c,
        "A档_风格数": len(tier_a),
        "A档_样本": sum(tier_a.values()),
        "BC档_风格数": len(tier_b) + len(tier_c),
        "BC档_样本": sum(tier_b.values()) + sum(tier_c.values()),
        "迁移主对": "Pils/Lager(11) -> Tripel(28)",
    }


# ---------------------------------------------------------------- 主流程
def main() -> int:
    print(f"COMP_DIR = {COMP}")
    print(f"RAW      = {RAW}\n")

    res: dict = {"_meta": {"comp_dir": str(COMP), "raw_dir": str(RAW)}}

    for name, fn in [
        ("dimension_list", check_dimension_list),
        ("form_slots", check_form_slots),
        ("alignment", check_alignment),
        ("defects", check_defects),
        ("styles", check_styles),
    ]:
        print(f"[{name}] ", end="", flush=True)
        out = fn()
        res[name] = out
        print("OK")

    # 跨项一致性：槽数去重后必须等于维度数
    assert res["form_slots"]["去重后条目"] == res["dimension_list"]["维度数"] == 50, \
        "品评表去重条目数 与 summary 维度数 不一致"
    assert res["alignment"]["4csv_维度数"] == res["dimension_list"]["维度数"] == 50, \
        "4.csv 维度数 与 summary 维度数 不一致"
    print("\n[A] 52 槽 − 2（Acetaldehyde 左右）= 50 == summary 维度数 == 4.csv 维度数  ✓")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n写出 {OUT}  ({OUT.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
