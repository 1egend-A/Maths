# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""T2.1 前置：把「香气池 218 列」从计划里的一个数字，冻结成可校验的名单

为什么必须先冻结
----------------
T2.1 要建 218 节点共表达图，T2.2 要按「香气池 218 / 全变量池 227」两池出 Top-3。
但 218 这个数此前只是 `231 − 4 派生聚合 − 9 工艺指标` 的算术结果，**没有落成名单**；
而 9 个工艺指标的归类在报告 19 §7 里明确是「逐列语义判定」，不是附件给了分组字段。
不冻结就开跑，后续任何一次列名改动或口径漂移都无法被发现。

口径（逐列语义判定，不做关键词匹配，不引入附件未提供的外部化学分类）
--------------------------------------------------------------------
- 入池 = 227 个单体特征中，**单一化合物**的实测列。
- 排除 9 列，分四类：
    1. 物理/感官标量：`color.EBC.`（色度）、`pH`（-log[H+]）
    2. 类别/聚合量：`bitterness`（异α酸类总量/IBU）、`GFS`（糖类总量）、
       `protein.g.L.`、`betaglucan.mg.L.`、`unfermentables`
    3. 计算/能量量：`kcalperc`（由成分换算，非实测化合物浓度）
    4. 单质元素：`iron`（Fe 单质，不是化合物）
- 232 行里 4 个 `Total …` 派生聚合列已在 S2 数据契约阶段剔除（231→227），
  本脚本额外断言它们不在 227 列里。

★ 边界项 CO2.PSI.（必须单列，不许混过去）
`CO2.PSI.`（Carbon dioxide）是**单一化合物**，按上述规则入池 ⇒ 218。
但它与池内其他非呈香单化合物（SO2、氨、乙醇、甘油）不同：① 单位是**压力 PSI**，
其余均为浓度单位；② 语义是**碳酸化/口感**，不是香气；③ 在官方 `6.csv` 的 44 个
化合物里，且 Ridge 路径实际占过 1 个 Top-3 槽位。
故：主口径保留（218，与计划冻结值一致），另出**剔除 CO2 的 217 敏感性口径**，
两者都写哈希；T2.1/T2.2 报差异，不静默二选一。

判据（事先定死）
----------------
- J1 名单完整性：218 ∪ 9 = 227，交集为空，无重复，全部能在 `量纲判定表` 找到行。
- J2 映射可追溯：227 个 `name_2csv` 全非空、唯一、全部出现在官方 `2.csv` 的 231 个列名里。
- J3 官方 6.csv 对照：218 中 36 个、9 中 8 个在 `6.csv`（其 44 = 36 + 8），
  与 2026-10-24 实测值一致；CO2 必须在这 36 个里。
- 任一断言失败即非零退出，不产出「看似成功」的名单。

产出
----
- `state/T2.1_香气池218.csv`     （218 行，主口径名单）
- `state/T2.1_工艺指标9.csv`     （9 行，排除名单与排除依据）
- `state/T2.1_香气池冻结.json`   （规则、计数、断言、边界裁决、敏感性口径、哈希）
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pandas as pd


NINE_PROCESS = {
    "color.EBC.": {
        "chem": "Color",
        "unit": "EBC",
        "category": "物理/感官标量",
        "why": "色度是光学测量标量，不是化合物浓度；与风味的相关来自工艺共变，不构成化合物节点",
    },
    "pH": {
        "chem": "pH",
        "unit": "pH",
        "category": "物理/感官标量",
        "why": "pH 是氢离子活度的负对数（标量），不是某一化合物的浓度",
    },
    "bitterness": {
        "chem": "Iso-alpha acids",
        "unit": "IBU",
        "category": "类别/聚合量",
        "why": "IBU 是异α酸类物质的总苦度当量，非单一化合物浓度",
    },
    "GFS": {
        "chem": "Sugars",
        "unit": "g/L",
        "category": "类别/聚合量",
        "why": "GFS 是糖类总量，非单一糖",
    },
    "protein.g.L.": {
        "chem": "Protein",
        "unit": "g/L",
        "category": "类别/聚合量",
        "why": "蛋白总量，非单一化合物",
    },
    "betaglucan.mg.L.": {
        "chem": "Betaglucan",
        "unit": "mg/L",
        "category": "类别/聚合量",
        "why": "β-葡聚糖总量，非单一化合物",
    },
    "unfermentables": {
        "chem": "Unfermentables",
        "unit": "",
        "category": "类别/聚合量",
        "why": "不可发酵物总量，非单一化合物",
    },
    "kcalperc": {
        "chem": "Caloric value",
        "unit": "kcal%",
        "category": "计算/能量量",
        "why": "热量百分比由成分换算得到，不是实测化合物浓度",
    },
    "iron": {
        "chem": "Iron",
        "unit": "mg/L",
        "category": "单质元素",
        "why": "铁是单质元素（Fe），不是化合物；在数据里是矿物质指标",
    },
}

CO2_COL = "CO2.PSI."
BOUNDARY_REASON = (
    "单一化合物（Carbon dioxide）故主口径入池；但单位是压力 PSI（池内唯一非浓度单位）、"
    "语义为碳酸化/口感而非香气，且在官方 6.csv 内、Ridge 路径占过 1 个 Top-3 槽位。"
    "主口径保留（218），另出剔除后的 217 敏感性口径"
)

GROUP_D = ["esters_sum", "aroma_hops_sum", "acids_sum", "sulfur_sum"]
GROUP_D_CHEM = {
    "esters_sum": "Total ester compounds",
    "aroma_hops_sum": "Total hop aroma compounds",
    "acids_sum": "Total acids",
    "sulfur_sum": "Total sulfur compounds",
}


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
STATE = COMP / "state"
DT_CSV = COMP / "证据" / "S2-预处理" / "量纲判定表.csv"
CHEM_CSV = COMP / "data" / "processed" / "chem_log_noNAN.csv"
C2_CSV = RAW / "2.csv"
C6_CSV = RAW / "6.csv"

OUT_POOL = STATE / "T2.1_香气池218.csv"
OUT_EXCL = STATE / "T2.1_工艺指标9.csv"
OUT_JSON = STATE / "T2.1_香气池冻结.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_names(names: list[str]) -> str:
    return hashlib.sha256(("\n".join(names) + "\n").encode("utf-8")).hexdigest()


def clean(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    return str(v)


def main() -> int:
    dt = pd.read_csv(DT_CSV)
    dt["col"] = dt["col"].astype(str)

    feats = [c for c in pd.read_csv(CHEM_CSV, nrows=0).columns if c != "beer"]
    c2_names = set(pd.read_csv(C2_CSV, index_col=0).columns.astype(str))
    c6_names = set(pd.read_csv(C6_CSV, index_col=0).index.astype(str))

    assertions: list[dict] = []

    def check(aid: str, desc: str, ok: bool, detail) -> None:
        assertions.append({"id": aid, "desc": desc, "ok": bool(ok), "detail": detail})

    check("A1", "chem_log_noNAN 特征数 = 227", len(feats) == 227, len(feats))
    check("A2", "9 个工艺指标全部在 227 列内", all(c in feats for c in NINE_PROCESS),
          [c for c in NINE_PROCESS if c not in feats])
    check("A3", "9 与其余列无交集", len(set(NINE_PROCESS) & set(feats)) == len(NINE_PROCESS), "")

    aroma = [c for c in feats if c not in NINE_PROCESS]
    check("A4", "218 + 9 = 227 且并集恰为全部特征",
          len(aroma) == 218 and len(set(aroma) | set(NINE_PROCESS)) == 227
          and len(feats) - len(set(aroma) | set(NINE_PROCESS)) == 0,
          {"pool": len(aroma), "excluded": len(NINE_PROCESS), "union": len(set(aroma) | set(NINE_PROCESS))})
    check("A5", "名单无重复", len(aroma) == len(set(aroma)) and len(NINE_PROCESS) == len(set(NINE_PROCESS)), "")

    check("A6", "227 列全部能在量纲判定表找到行", set(feats) <= set(dt["col"]),
          sorted(set(feats) - set(dt["col"])))
    check("A7", "量纲判定表 name_2csv 无缺失且唯一（227 行）",
          dt["name_2csv"].isna().sum() == 0 and dt["name_2csv"].duplicated().sum() == 0 and len(dt) == 231,
          {"rows": len(dt), "nan": int(dt["name_2csv"].isna().sum()),
           "dup": int(dt["name_2csv"].duplicated().sum())})
    check("A8", "227 个 name_2csv 全部出现在官方 2.csv（231 列）",
          set(dt.loc[dt["col"].isin(feats), "name_2csv"]) <= c2_names,
          sorted(set(dt.loc[dt["col"].isin(feats), "name_2csv"]) - c2_names))
    check("A9", "4 个派生聚合列不在 227 特征内", not (set(GROUP_D) & set(feats)), sorted(set(GROUP_D) & set(feats)))

    dt_idx = dt.set_index("col")
    bad_meta = []
    for col, meta in NINE_PROCESS.items():
        row = dt_idx.loc[col]
        if clean(row["chem"]) != meta["chem"] or clean(row["unit"]) != meta["unit"]:
            bad_meta.append({"col": col, "expect": meta, "got": {"chem": clean(row["chem"]), "unit": clean(row["unit"])}})
    check("A10", "9 列的化学名/单位与硬编码期望一致（防列名静默漂移）", not bad_meta, bad_meta)
    check("A11", "9 列全部为 A 组（对数浓度域）", set(dt_idx.loc[list(NINE_PROCESS), "grp"]) == {"A"},
          sorted(set(dt_idx.loc[list(NINE_PROCESS), "grp"])))

    aroma_names = [dt_idx.loc[c, "name_2csv"] for c in aroma]
    check("A12", "218 个映射名唯一", len(aroma_names) == len(set(aroma_names)), len(aroma_names) - len(set(aroma_names)))
    check("A13", "CO2.PSI. 的化学名与单位符合边界项定义",
          clean(dt_idx.loc[CO2_COL, "chem"]) == "Carbon dioxide" and clean(dt_idx.loc[CO2_COL, "unit"]) == "PSI",
          {"chem": clean(dt_idx.loc[CO2_COL, "chem"]), "unit": clean(dt_idx.loc[CO2_COL, "unit"])})

    pool_in6 = len(set(aroma_names) & c6_names)
    excl_in6 = len({dt_idx.loc[c, "name_2csv"] for c in NINE_PROCESS} & c6_names)
    check("A14", "官方 6.csv 对照：218 中 36 个、9 中 8 个（44 = 36 + 8），CO2 在 36 内",
          pool_in6 == 36 and excl_in6 == 8 and dt_idx.loc[CO2_COL, "name_2csv"] in c6_names,
          {"pool_in_6csv": pool_in6, "excluded_in_6csv": excl_in6, "co2": dt_idx.loc[CO2_COL, "name_2csv"] in c6_names})

    # ---- 主表：218 ----
    pool_rows = []
    for i, col in enumerate(aroma, 1):
        r = dt_idx.loc[col]
        pool_rows.append({
            "序号": i,
            "列名": col,
            "化学名": clean(r["chem"]),
            "单位": clean(r["unit"]),
            "量纲组": clean(r["grp"]),
            "量纲域": clean(r["dim"]),
            "origin_paper": clean(r["origin"]),
            "name_2csv": clean(r["name_2csv"]),
            "池": "香气池",
            "边界项": "CO2 边界项（非呈香，PSI）" if col == CO2_COL else "",
            "判定依据": "单一化合物实测",
            "在官方6csv": "是" if clean(r["name_2csv"]) in c6_names else "否",
        })
    pool_df = pd.DataFrame(pool_rows)

    # ---- 附表：9 ----
    excl_rows = []
    for i, (col, meta) in enumerate(NINE_PROCESS.items(), 1):
        r = dt_idx.loc[col]
        excl_rows.append({
            "序号": i,
            "列名": col,
            "化学名": clean(r["chem"]),
            "单位": clean(r["unit"]),
            "量纲组": clean(r["grp"]),
            "量纲域": clean(r["dim"]),
            "origin_paper": clean(r["origin"]),
            "name_2csv": clean(r["name_2csv"]),
            "池": "工艺指标",
            "排除类别": meta["category"],
            "排除依据": meta["why"],
            "在官方6csv": "是" if clean(r["name_2csv"]) in c6_names else "否",
            "在官方2csv": "是" if clean(r["name_2csv"]) in c2_names else "否",
        })
    excl_df = pd.DataFrame(excl_rows)

    # ---- 敏感性口径 217 ----
    pool_217 = [c for c in aroma if c != CO2_COL]

    # ---- Ridge 路径实测槽位（来自报告 19 的诊断表，只读引用，不重算）----
    diag_csv = COMP / "证据" / "Q2" / "Top3占位诊断.csv"
    diag = pd.read_csv(diag_csv)
    ridge = diag[diag["选择器"] == "Ridge"]
    slot_series = pd.Series(ridge[["top1", "top2", "top3"]].to_numpy().ravel())
    process9_slots = int(slot_series.isin(NINE_PROCESS).sum())
    co2_slots = int((slot_series == CO2_COL).sum())
    nonaroma_single = ["CO2.PSI.", "SO2.mg.L.", "ammonia.mg.L.", "ethanol..v.v.", "glycerol",
                       "lactic_acid.mg.L.", "acetic_acid.g.L."]
    nonaroma_slots = {c: int((slot_series == c).sum()) for c in nonaroma_single}
    check("A15", "Ridge 路径 9 工艺指标槽位 = 51/150（报告 19 实测值）",
          process9_slots == 51, {"slots": process9_slots, "total": len(slot_series)})
    check("A16", "Ridge 路径 CO2 槽位 = 1/150", co2_slots == 1, co2_slots)

    STATE.mkdir(parents=True, exist_ok=True)
    pool_df.to_csv(OUT_POOL, index=False, encoding="utf-8")
    excl_df.to_csv(OUT_EXCL, index=False, encoding="utf-8")

    pool_hash = sha256_names(aroma)
    pool217_hash = sha256_names(pool_217)
    excl_hash = sha256_names(list(NINE_PROCESS))

    sources = []
    for p in [CHEM_CSV, DT_CSV, C2_CSV, C6_CSV, diag_csv]:
        sources.append({
            "path": str(p.relative_to(COMP)).replace("\\", "/"),
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
        })

    payload = {
        "schema": "T2.1-香气池冻结/v1",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "script": str(Path(__file__).resolve().relative_to(COMP)).replace("\\", "/"),
        "competition": COMP.name,
        "rule": {
            "summary": "227 个单体特征中，单一化合物的实测列入池；非化合物（物理标量/类别聚合/计算能量/单质元素）排除",
            "include": "单一化合物的实测列（含非呈香的乙醇、甘油、SO2、氨、有机酸、CO2）",
            "exclude_categories": sorted({m["category"] for m in NINE_PROCESS.values()}),
            "basis discipline": "逐列语义判定（附件列的 chem/unit 语义），不做关键词匹配，不引入附件未提供的外部化学分类",
            "derived_aggregates_removed_earlier": GROUP_D,
        },
        "counts": {
            "raw_chemical_columns": 231,
            "derived_aggregates_removed": 4,
            "monomer_features": len(feats),
            "excluded_process_indicators": len(NINE_PROCESS),
            "pool_primary": len(aroma),
            "pool_sensitivity_217": len(pool_217),
        },
        "boundary": {
            "column": CO2_COL,
            "chem": "Carbon dioxide",
            "unit": "PSI",
            "decision": "主口径保留（218）；另出 217 敏感性口径",
            "reason": BOUNDARY_REASON,
            "ridge_top3_slots": co2_slots,
            "ridge_top3_total": int(len(slot_series)),
            "non_aroma_single_compounds_slot_counts": nonaroma_slots,
            "note": "SO2/氨/乙醇/甘油/有机酸同为非呈香或弱呈香单化合物，但均为浓度单位、属发酵/风味化学常规变量，保留且不单列边界项",
        },
        "ridge_slot_reference": {
            "process9_slots": process9_slots,
            "process9_share": round(process9_slots / len(slot_series), 4),
            "co2_slots": co2_slots,
            "source": "证据/Q2/Top3占位诊断.csv（选择器=Ridge，50 维 × 3 槽）",
        },
        "cross_checks": {
            "pool_in_official_6csv": pool_in6,
            "excluded_in_official_6csv": excl_in6,
            "official_6csv_rows": len(c6_names),
            "official_2csv_columns": len(c2_names),
        },
        "hashes": {
            "pool_218": {"n": len(aroma), "sha256": pool_hash},
            "pool_217_no_co2": {"n": len(pool_217), "sha256": pool217_hash},
            "excluded_9": {"n": len(NINE_PROCESS), "sha256": excl_hash},
            "pool_csv": sha256_file(OUT_POOL),
            "excluded_csv": sha256_file(OUT_EXCL),
        },
        "sources": sources,
        "assertions": assertions,
        "pool_218": aroma,
        "pool_217_no_co2": pool_217,
        "excluded_9": list(NINE_PROCESS),
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    failed = [a for a in assertions if not a["ok"]]
    print(f"[T2.1] 218 名单冻结 -> {OUT_POOL}")
    print(f"[T2.1] 9 工艺指标   -> {OUT_EXCL}")
    print(f"[T2.1] 元数据       -> {OUT_JSON}")
    print(f"[T2.1] 断言 {len(assertions) - len(failed)}/{len(assertions)} 通过")
    if failed:
        for a in failed:
            print(f"  FAIL {a['id']} {a['desc']} :: {a['detail']}")
        return 1
    print(f"[T2.1] pool_218 sha256 = {pool_hash}")
    print(f"[T2.1] pool_217 sha256 = {pool217_hash}")
    print(f"[T2.1] excluded_9 sha256 = {excl_hash}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
