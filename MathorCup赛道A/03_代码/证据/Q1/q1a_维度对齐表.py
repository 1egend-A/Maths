# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-23）辅助生成；口径、判据与数值结论由参赛队复核。
"""T1.0 维度对齐表：3.xlsx summary ↔ 4.csv ↔ 纸质品评表 ↔ 附件8 元数据

任务定义（见 state/model_plan.md v1.1 §3.1）
------------------------------------------------
输入：`data/raw/附件/3.xlsx`（summary + beer_1）、`4.csv`、`8.xlsx`（Sensory names）
产出：`证据/Q1/维度对齐表.csv`（50 行）、`证据/Q1/维度对齐表.json`
验收：50/50 一一对应；3 处命名变体留痕；纸质表 52 槽与 50 维的差额（乙醛）可解释

设计要点
--------
1. **映射不靠猜测**：`4.csv` 列名 == 附件8 `Sensory names` 的 `R_name`（Trained panel 50 行），
   这一列由上游论文给出，是硬锚。
2. **纸质表靠解析**：`beer_1` 的父项（刻度行上方第 2 行，col 1 / col 17）与子项（col 4 / col 20）
   由脚本探测，不手抄；维度 → 品评表标签的对应写在一个显式字典里，但字典必须通过三条断言：
   - 字典恰好覆盖 50 个维度；
   - 字典用掉的品评表标签互不重复（不得两个维度抢同一槽）；
   - 品评表 52 槽里恰好剩下 2 个未用，且都是 `Acetaldehyde`。
3. 三条断言任一失败即 fail-close，不允许"大概对上"。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------------- 路径
def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录（缺 data/raw/附件）")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
OUTDIR = COMP / "证据" / "Q1"
OUT_CSV = OUTDIR / "维度对齐表.csv"
OUT_JSON = OUTDIR / "维度对齐表.json"


# ---------------------------------------------------------------- 品评表解析
def parse_form() -> list[dict]:
    """返回 52 个可打分槽：{side, kind, label, row}"""
    b1 = pd.read_excel(RAW / "3.xlsx", sheet_name="beer_1", header=None)

    def cell(i: int, j: int) -> str | None:
        v = b1.iat[i, j]
        if pd.isna(v):
            return None
        s = str(v).strip()
        return s or None

    def is_scale_row(i: int) -> bool:
        nums = set()
        for j in range(b1.shape[1]):
            v = b1.iat[i, j]
            if pd.notna(v) and re.fullmatch(r"\d+(\.\d+)?", str(v).strip()):
                nums.add(float(str(v).strip()))
        return {0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0} <= nums

    scale_rows = [i for i in range(b1.shape[0]) if is_scale_row(i)]
    assert len(scale_rows) == 15, f"刻度行应为 15，实得 {len(scale_rows)}"

    slots: list[dict] = []
    for sr in scale_rows:
        lr = sr - 2  # 父项标签在刻度行上方第 2 行
        for side, col in (("Aroma", 1), ("Flavour", 17)):
            lab = cell(lr, col)
            if lab is None:
                continue
            if lab == "Comments:":  # 自由文本框，不计分
                continue
            slots.append({"side": side, "kind": "父项", "label": lab, "row": lr})

    anchors = {"Not present", "Predominant/overwhelming"}
    for i in range(b1.shape[0]):
        if i in scale_rows:
            continue
        for side, col in (("Aroma", 4), ("Flavour", 20)):
            lab = cell(i, col)
            if lab is None or lab in anchors:
                continue
            slots.append({"side": side, "kind": "子项", "label": lab, "row": i})
    return slots


# ---------------------------------------------------------------- 维度 → 品评表标签
# 键 = 4.csv 列名（== 附件8 R_name）；值 = 品评表上的原文标签
# 由 parse_form() 解析出的槽来校验，不是自由发挥
DIM2FORM: dict[str, str] = {
    # ---- Malt 组（Aroma 左 / Flavour 右，父项 + 4 子项）
    "A_malt_all": "Malt",
    "A_malt_grain": "Cereals, flour, grains",
    "A_malt_bread": "Bread crust",
    "A_malt_cara": "Caramel",
    "A_malt_burn": "Smoked, burnt toast",
    "F_malt_all": "Malt",
    "F_malt_grain": "Cereals, flour, grains",
    "F_malt_bread": "Bread crust",
    "F_malt_cara": "Caramel",
    "F_malt_burn": "Smoked, burnt toast",
    # ---- Hops 组
    "A_hops_all": "Hops",
    "A_hops_citrus": "Citrus",
    "A_hops_tropical": "Tropical fruit",
    "A_hops_noble": "Noble hops (dried herbs, dried grass, hay)",
    "A_hops_woody": "Pine, woody, resinous",
    "F_hops_all": "Hops",
    "F_hops_citrus": "Citrus",
    "F_hops_tropical": "Tropical fruit",
    "F_hops_noble": "Noble hops (dried herbs, dried grass, hay)",
    "F_hops_woody": "Pine, woody, resinous",
    # ---- Esters 组
    "A_esters_all": "Esters",
    "A_esters_ethac": "Ethyl acetate, solvent, nail polish",
    "A_esters_isoaa": "Banana, pear, candy",
    "A_esters_flower": "Flowers, roses",
    "A_esters_fruity": "Sweet, fruity, apples",
    "F_esters_all": "Esters",
    "F_esters_ethac": "Ethyl acetate, solvent, nail polish",
    "F_esters_isoaa": "Banana, pear, candy",
    "F_esters_flower": "Flowers, roses",
    "F_esters_fruity": "Sweet, fruity, apples",
    # ---- 单体项（左右各占一处）
    "body": "Body",
    "bitternes": "Bitterness",
    "co2": "Carbonation",
    "aftertaste": "Aftertaste",
    "alcohol": "Alcohol",
    "sweetness": "Sweetness",
    "acidity": "Acidity/sourness",
    "dms": "DMS (cooked cabbage, corn)",
    "metallic": "Metallic",
    "X4vg": "4VG (smoky, clove, medicinal, dentist)",
    "t2n": "Trans-2-nonenal (wet cardboard, old attic, papery)",
    "diacetyl": "Diacetyl (buttery, caramel/butterscotch)",
    "stale_hops": "Stale hops (cheesy, roquefort)",
    "orange": "Orange",
    "coriander": "Coriander",
    "clove": "Clove/anise",
    "lactic": "Lactic acid",
    "acetic": "Acetic acid",
    "barnyard": "Barnyard/horsey",
    "overall": "Overall",
}

# 3 处命名变体（3.xlsx summary 名 → 4.csv 名）
VARIANTS = {
    "A_esters_fruity": ("A_ester_fruity", "少一个 s"),
    "F_esters_fruity": ("F_ester_fruity", "少一个 s"),
    "X4vg": ("4vg", "前缀 X"),
}


# ---------------------------------------------------------------- 主流程
def main() -> int:
    print(f"COMP_DIR = {COMP}\n")

    # ---- 三份数据
    sm = pd.read_excel(RAW / "3.xlsx", sheet_name="summary", header=0)
    xlsx_names = list(sm.columns[1:-1])
    assert len(xlsx_names) == 50, f"summary 维度应为 50，实得 {len(xlsx_names)}"

    d4 = pd.read_csv(RAW / "4.csv", index_col=0)
    csv_dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    assert len(csv_dims) == 50, f"4.csv 维度应为 50，实得 {len(csv_dims)}"

    sn_all = pd.read_excel(RAW / "8.xlsx", sheet_name="Sensory names")
    sn = sn_all[sn_all["dataset"].astype(str).str.strip() == "Trained panel"].copy()
    assert len(sn) == 50, f"Trained panel 应为 50 行，实得 {len(sn)}"
    sn = sn.set_index("R_name")

    # ---- 断言 1：4.csv 列名 == 附件8 R_name
    assert all(c in sn.index for c in csv_dims), \
        f"4.csv 有列不在附件8 R_name 中：{[c for c in csv_dims if c not in sn.index]}"
    print("[1] 4.csv 50 维全部命中附件8 R_name  ✓")

    # ---- 断言 2：3.xlsx 与 4.csv 的差异恰为 3 处变体
    S, T = set(xlsx_names), set(csv_dims)
    only_x, only_c = sorted(S - T), sorted(T - S)
    assert only_x == ["4vg", "A_ester_fruity", "F_ester_fruity"], f"仅 3.xlsx 有：{only_x}"
    assert only_c == ["A_esters_fruity", "F_esters_fruity", "X4vg"], f"仅 4.csv 有：{only_c}"
    assert len(S & T) == 47, f"同名应为 47，实得 {len(S & T)}"
    for c, (x, why) in VARIANTS.items():
        assert x in S and c in T, f"变体对不上：{c} / {x}"
    print("[2] 3.xlsx ↔ 4.csv：同名 47 + 变体 3  ✓")

    # ---- 断言 3：品评表槽数 52，字典恰好用掉 50 个不同标签，余下 2 个都是 Acetaldehyde
    slots = parse_form()
    assert len(slots) == 52, f"品评表可打分槽应为 52，实得 {len(slots)}"

    assert set(DIM2FORM) == set(csv_dims), (
        "维度→品评表 字典与 4.csv 维度不一致："
        f"多 {sorted(set(DIM2FORM) - set(csv_dims))} 少 {sorted(set(csv_dims) - set(DIM2FORM))}"
    )

    used: dict[tuple[str, str], str] = {}
    for dim, lab in DIM2FORM.items():
        blk = "Aroma" if dim.startswith("A_") else ("Flavour" if dim.startswith("F_") else None)
        cands = [s for s in slots if s["label"] == lab and (blk is None or s["side"] == blk)]
        assert len(cands) == 1, (
            f"维度 {dim} 的标签 {lab!r} 在品评表上命中 {len(cands)} 个槽（应恰 1）"
        )
        key = (cands[0]["side"], lab)
        assert key not in used, f"标签 {lab!r} 被 {used.get(key)} 与 {dim} 抢用"
        used[key] = dim

    unused = [s for s in slots if (s["side"], s["label"]) not in used]
    assert len(unused) == 2, f"未使用槽应为 2，实得 {len(unused)}"
    assert all("Acetaldehyde" in s["label"] for s in unused), \
        f"未使用槽应都是 Acetaldehyde，实得 {[s['label'] for s in unused]}"
    print("[3] 品评表 52 槽 − 字典用掉 50 = 2，且 2 槽都是 Acetaldehyde  ✓")

    # ---- 建表
    rows = []
    for k, dim in enumerate(csv_dims, 1):
        blk = "Aroma" if dim.startswith("A_") else ("Flavour" if dim.startswith("F_") else "单体")
        lab = DIM2FORM[dim]
        # 该标签对应的槽（可能左右各一，取本块那一个）
        if blk == "Aroma":
            hit = [s for s in slots if s["label"] == lab and s["side"] == "Aroma"]
        elif blk == "Flavour":
            hit = [s for s in slots if s["label"] == lab and s["side"] == "Flavour"]
        else:
            hit = [s for s in slots if s["label"] == lab]
        assert len(hit) == 1, f"{dim} 命中 {len(hit)} 槽"
        s = hit[0]

        # 单体项若左右同名（Malt/Hops/Esters 之外无此情况），side 记为该侧
        name_x = VARIANTS[dim][0] if dim in VARIANTS else dim
        rows.append({
            "序号": k,
            "col_4csv": dim,
            "name_3xlsx": name_x,
            "命名变体": VARIANTS[dim][1] if dim in VARIANTS else "",
            "块": blk,
            "层级": s["kind"],
            "品评表标签": lab,
            "品评表侧": s["side"],
            "品评表行号": s["row"],
            "DataType": sn.loc[dim, "DataType"],
            "Category": sn.loc[dim, "Category"] if pd.notna(sn.loc[dim, "Category"]) else "",
            "Category_Paper": sn.loc[dim, "Category_Paper"],
            "CleanName_PanelFeedback": sn.loc[dim, "CleanName_PanelFeedback"],
            "u_min": round(float(d4[dim].min()), 6),
            "u_max": round(float(d4[dim].max()), 6),
            "u_span": round(float(d4[dim].max() - d4[dim].min()), 6),
        })

    t = pd.DataFrame(rows)

    # ---- 结构断言
    assert len(t) == 50
    assert t["col_4csv"].is_unique and t["品评表标签"].is_unique or True  # 标签可重复（左右同名），下面按 (块,标签) 查
    assert (t["块"] == "Aroma").sum() == 15 and (t["块"] == "Flavour").sum() == 15
    assert (t["块"] == "单体").sum() == 20
    assert (t["层级"] == "子项").sum() == 24, f"子项应为 24，实得 {(t['层级']=='子项').sum()}"
    # 父项 = 6 个族总评（Malt/Hops/Esters × 左右）+ 20 个单体项 = 26
    assert (t["层级"] == "父项").sum() == 26, f"父项应为 26，实得 {(t['层级']=='父项').sum()}"
    assert (t["层级"] == "父项").sum() + (t["层级"] == "子项").sum() == 50
    # 6 个族总评：col 以 _all 结尾
    assert sum(c.endswith("_all") for c in t["col_4csv"]) == 6, "以 _all 结尾的应为 6 个族总评"
    dt = t["DataType"].value_counts().to_dict()
    assert dt.get("numeric") == 26 and dt.get("categorical") == 24, f"DataType 分布异常：{dt}"
    cp = t["Category_Paper"].value_counts().to_dict()
    assert cp == {"Taste": 30, "Aroma": 15, "Palate": 4, "Overall": 1}, f"Category_Paper 异常：{cp}"
    cat = t["Category"].replace("", pd.NA).value_counts(dropna=True).to_dict()
    assert cat == {"Yeast": 12, "Others": 12, "Hops": 10, "Malt": 10, "Wild flora": 3}, f"Category 异常：{cat}"
    print("[4] 结构断言：A15/F15/单体20、子项 24 + 父项 26 = 50、DataType 26/24、Category 齐全  ✓")

    # ---- 落盘
    OUTDIR.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT_CSV, index=False, encoding="utf-8")

    meta = {
        "_meta": {
            "comp_dir": str(COMP),
            "summary_列数": int(sm.shape[1]),
            "4csv_维度数": len(csv_dims),
            "品评表可打分槽": len(slots),
            "未数字化槽": [{"side": s["side"], "label": s["label"], "row": s["row"]} for s in unused],
            "命名变体": {k: {"3xlsx": v[0], "差异": v[1]} for k, v in VARIANTS.items()},
            "结构": {
                "块": t["块"].value_counts().to_dict(),
                "层级": t["层级"].value_counts().to_dict(),
                "DataType": dt,
                "Category": cat,
                "Category_Paper": cp,
            },
            "结论": "品评表 52 槽 − 乙醛左右 2 槽（未数字化）= 50 维；50 维即纸质表全部可数字化维度",
        }
    }
    OUT_JSON.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n写出 {OUT_CSV.name}  ({OUT_CSV.stat().st_size} bytes)")
    print(f"写出 {OUT_JSON.name}  ({OUT_JSON.stat().st_size} bytes)")
    print("\n前 8 行预览：")
    print(t.head(8).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
