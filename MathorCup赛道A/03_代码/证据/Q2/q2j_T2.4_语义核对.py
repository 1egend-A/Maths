#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
T2.4 补充 · 语义核对（同名维度对位 + A 级维逐成员核对）

为什么要单独一个脚本：
  `q2i` 算得出 OAV 与富集，但「词汇是否讲得通」这一步必须逐条判。把判定写成**数据**
  （下面的 NAMESAKE / A_DIM_JUDGE 两张常量表）而不是散落在报告正文里，理由有三：
    1) 判定可被复核者逐行推翻，而不是只能整体接受或整体不信；
    2) 哪一维允许写化学解释（A 级）、哪一维只报候选（C 级）由 GRADE 表驱动，不靠记忆；
    3) 同名对位是**客观可查**的（化合物名 vs 维度名），不该混在主观解释里。

硬约束（model_plan §3.2.7 第 1 条）：
  成员级化学解释只以 P1 A 级维为主干；B 级只能写「部分成员可复现」；C 级只报候选。

AI 辅助声明：本脚本与其中判定由 WorkBuddy（AI 助手，Anthropic Claude 系列模型，2026-10-24）生成，
**判定列为 AI 初判、待人工复核**；对位关系由化学常识指定，附件未提供「维度↔化合物」对照表。

运行：python q2j_T2.4_语义核对.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
COMP = HERE.parent.parent
GRADE = HERE / "T2.3_维级分级.csv"
OAV = HERE / "T2.4_OAV.csv"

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


# ---------- 常量 1：同名/近名维度对位（AI 指定，附件未提供该对照） ----------
# (维序, 维度名, 期望化合物名(池内 name_2csv 口径), 对位类型, 对位理由)
NAMESAKE = [
    (35, "diacetyl", "Diacetyl", "同名", "维度名即二乙酰；4.csv 该维为 0-6 分黄油/奶油味评分"),
    (36, "dms", "Dimethyl sulfide", "同名", "维度名即二甲基硫；煮玉米/蔬菜味缺陷维"),
    (39, "t2n", "E-2-nonenal", "同名", "维度名即反-2-壬烯醛；纸板味缺陷维"),
    (34, "X4vg", "4-vinylguaiacol", "同名", "维度名即 4-乙烯基愈创木酚；丁香/烟熏酚味"),
    (43, "lactic", "Lactic acid", "近名", "维度名即乳酸；酸味/乳味"),
    (31, "acidity", "Acetic acid", "近名", "酸度维；附件8 中乙酸阈值单位即 g/L 且属酸味通路"),
    (46, "alcohol", "Ethanol", "近名", "酒精感维；乙醇是唯一直接对应的醇"),
    (49, "co2", "Carbon dioxide", "同名", "维度名即二氧化碳；碳酸化/杀口感"),
]

# ---------- 常量 2：A 级 4 维的逐成员判定（唯一允许写化学解释的维） ----------
# 维序 -> (总判定, 逐成员说明, 依据)
A_DIM_JUDGE = {
    18: (
        "部分合理",
        "Acetaldehyde 合理（麦芽香中的生青/青苹果调，OAV 中位 0.30 级）；Ethanol 合理（酒精底味，OAV 中位 4.09）；Glycerol 合理但非香气（无挥发性，贡献口感与甜感，OAV 中位 0.57）",
        "三个成员都能在「麦芽面包香」的通路上找到位置，但 Glycerol 不是气味物质 ⇒ 该维更像「麦芽基底 + 口感」的混合信号，不宜整体解释为气味",
    ),
    27: (
        "合理",
        "Ethyl acetate 教科书级正确（乙酸乙酯即该维名，OAV 中位 1.15、65.6% 的款 OAV>1）；Ethanol 合理（酯化反应底物，且乙醇本身在低浓度下增甜）；Glycerol 合理度低（无气味，仅口感）",
        "维名直接点明乙酸乙酯，Top-1 命中；2/3 成员有直接化学通路",
    ),
    33: (
        "部分合理",
        "Ethyl decanoate（OAV 中位 0.06）、Octyl acetate（0.005）、Ethyl octanoate（0.71）三者均为果香酯类；酯类的果香与「甜感」存在跨模态关联，但没有一个成员是甜味物质本身",
        "「甜」在啤酒里主要由残糖（GFS）与甘油贡献，而 GFS 属工艺指标被排除在图外 ⇒ 该维的化学代理必然偏向酯类，是口径造成的部分错配",
    ),
    43: (
        "合理",
        "Lactic acid 教科书级正确（OAV 中位 0.0012，但乳酸的味道阈值本就高，低 OAV 不等于无味）；Acetic acid 合理（同属酸味通路，OAV 中位 1.21）；Isoamyl acetate 合理度低（香蕉酯，与乳酸味无直接通路）",
        "Top-1 命中且 Top-2 同通路；第 3 位是 B/C 边界成员，不应据此扩写",
    ),
}

# ---------- 常量 3：B 级维统一口径 ----------
B_VERDICT = "部分成员可复现（B 级：参考 Top-3 组合频率 <0.6，成员身份在抽样噪声内不稳定）"
C_VERDICT = "只报候选，不写化学解释（C 级：三位频率全 <0.6）"


def main() -> int:
    print("=" * 78)
    print("T2.4 补充 · 语义核对")
    print("=" * 78)
    for f in (GRADE, OAV):
        if not f.exists():
            print(f"[FATAL] 缺输入 {f}")
            return 2

    g = pd.read_csv(GRADE, encoding="utf-8-sig")
    p1 = g[(g["池"] == 218) & (g["路径"] == "P1")].sort_values("维序").reset_index(drop=True)
    oav = pd.read_csv(OAV, encoding="utf-8-sig")
    oav_names = set(oav["化学名"])

    dim2row = {int(r["维序"]): r for _, r in p1.iterrows()}
    ck("A01 P1 维数", len(dim2row) == 50, f"{len(dim2row)} 维")
    ck("A02 等级构成", p1["等级"].value_counts().to_dict() == {"B": 36, "A": 4, "C": 10},
       f"A/B/C = {p1['等级'].value_counts().to_dict()}")

    # ---------- 一、同名维度对位（客观核验，与等级无关） ----------
    ns_rows = []
    for dim, dname, chem, kind, why in NAMESAKE:
        r = dim2row.get(dim)
        if r is None:
            continue
        top3 = [str(r["top1"]), str(r["top2"]), str(r["top3"])]
        pos = (top3.index(chem) + 1) if chem in top3 else 0
        # 该维度实际把「同名化合物」排到了第几（若在 P1 全表中出现，另查候选表分数）
        ns_rows.append({
            "维序": dim, "维度": dname, "等级": r["等级"], "期望化合物": chem, "对位类型": kind,
            "是否在P1Top3": "是" if pos else "否", "排位": pos if pos else "—",
            "实际Top3": " | ".join(top3), "对位理由": why,
        })
    ns = pd.DataFrame(ns_rows)
    ns.to_csv(HERE / "T2.4_同名维度核对.csv", index=False, encoding="utf-8-sig")
    hit = int((ns["是否在P1Top3"] == "是").sum())
    ck("A03 同名/近名维度命中率", len(ns) == 8 and hit == 4,
       f"{hit}/{len(ns)} 命中：{ns.loc[ns['是否在P1Top3']=='是','维度'].tolist()}；"
       f"未命中：{ns.loc[ns['是否在P1Top3']=='否','维度'].tolist()}")

    # 命中的是不是都属「化学类别直接对应」、未命中的是不是都属「缺陷/工艺」？
    miss = ns[ns["是否在P1Top3"] == "否"]["维度"].tolist()
    ck("A04 未命中的 4 维性质一致（缺陷类或工艺标量）", set(miss) == {"diacetyl", "dms", "t2n", "co2"},
       f"未命中 = {miss} ⇒ 全部是缺陷/工艺类，不是常规香气维")

    # ---------- 二、A 级 4 维逐成员核对 ----------
    a_rows = []
    for dim in sorted(A_DIM_JUDGE):
        r = dim2row[dim]
        top3 = [str(r["top1"]), str(r["top2"]), str(r["top3"])]
        verdict, detail, basis = A_DIM_JUDGE[dim]
        a_rows.append({
            "维序": dim, "维度": r["维度"], "等级": "A", "Top3": " | ".join(top3),
            "OAV可算数": sum(1 for m in top3 if m in oav_names),
            "语义判定": verdict, "逐成员说明": detail, "依据": basis,
            "允许写化学解释": "是",
        })
    ck("A05 A 级维全部已逐成员核对", len(a_rows) == 4, f"{[x['维度'] for x in a_rows]}")
    ck("A06 A 级判定不含「不合理」（若出现必须回写计划）",
       all(x["语义判定"] in ("合理", "部分合理") for x in a_rows),
       "；".join(f"{x['维度']}={x['语义判定']}" for x in a_rows))

    # ---------- 三、50 维统一表 ----------
    rows = []
    for _, r in p1.iterrows():
        dim = int(r["维序"])
        top3 = [str(r["top1"]), str(r["top2"]), str(r["top3"])]
        lv = str(r["等级"])
        if lv == "A":
            j = A_DIM_JUDGE[dim]
            rows.append({"维序": dim, "维度": r["维度"], "等级": lv, "Top3": " | ".join(top3),
                         "OAV可算数": sum(1 for m in top3 if m in oav_names),
                         "语义判定": j[0], "说明": j[1], "允许写化学解释": "是"})
        elif lv == "B":
            rows.append({"维序": dim, "维度": r["维度"], "等级": lv, "Top3": " | ".join(top3),
                         "OAV可算数": sum(1 for m in top3 if m in oav_names),
                         "语义判定": "不判（B 级）", "说明": B_VERDICT, "允许写化学解释": "部分"})
        else:
            rows.append({"维序": dim, "维度": r["维度"], "等级": lv, "Top3": " | ".join(top3),
                         "OAV可算数": sum(1 for m in top3 if m in oav_names),
                         "语义判定": "不判（C 级）", "说明": C_VERDICT, "允许写化学解释": "否"})
    sem = pd.DataFrame(rows)
    sem.to_csv(HERE / "T2.4_语义核对.csv", index=False, encoding="utf-8-sig")
    ck("A07 50 维语义表覆盖", len(sem) == 50 and sem["允许写化学解释"].value_counts().to_dict() == {"部分": 36, "是": 4, "否": 10},
       f"允许写解释：是 4 / 部分 36 / 否 10 = {len(sem)} 维")

    # ---------- 四、缺陷维的特殊记录（不写解释，只报事实） ----------
    defect = []
    for dim, name in [(35, "diacetyl"), (36, "dms"), (39, "t2n"), (49, "co2")]:
        r = dim2row[dim]
        top3 = [str(r["top1"]), str(r["top2"]), str(r["top3"])]
        defect.append({"维序": dim, "维度": name, "等级": r["等级"],
                       "Top3": " | ".join(top3),
                       "同名化合物是否在Top3": "否",
                       "同名化合物在其他维的出现": ""})
    # 同名化合物实际落在哪些维
    for d in defect:
        chem = {"diacetyl": "Diacetyl", "dms": "Dimethyl sulfide", "t2n": "E-2-nonenal", "co2": "Carbon dioxide"}[d["维度"]]
        hits = []
        for _, r in p1.iterrows():
            for i, c in enumerate([str(r["top1"]), str(r["top2"]), str(r["top3"])], 1):
                if c == chem:
                    hits.append(f"dim{int(r['维序'])}({r['维度']})#{i}")
        d["同名化合物在其他维的出现"] = "；".join(hits) if hits else "全场未入 P1 Top-3"
    df = pd.DataFrame(defect)
    df.to_csv(HERE / "T2.4_缺陷维记录.csv", index=False, encoding="utf-8-sig")
    ck("A08 缺陷维记录：同名化合物错位已查清",
       bool((df["同名化合物在其他维的出现"] != "全场未入 P1 Top-3").sum() == 3),
       "；".join(f"{r['维度']}→{r['同名化合物在其他维的出现']}" for _, r in df.iterrows()))

    summary = {
        "_meta": {
            "任务": "T2.4 补充：语义核对",
            "判定性质": "AI 初判，待人工复核；对位关系由化学常识指定，附件未提供维度↔化合物对照表",
            "输入哈希": {f.name: sha16(f) for f in (GRADE, OAV)},
        },
        "断言": ASSERTIONS,
        "同名对位": json.loads(ns.to_json(orient="records", force_ascii=False)),
        "A级核对": json.loads(pd.DataFrame(a_rows).to_json(orient="records", force_ascii=False)),
        "缺陷维": json.loads(df.to_json(orient="records", force_ascii=False)),
        "统计": {"同名命中": hit, "同名总数": len(ns)},
    }
    out = HERE / "T2.4_语义核对.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    ck("A09 汇总落盘", out.exists(), out.name)

    n_fail = sum(1 for a in ASSERTIONS if not a["ok"])
    print("-" * 78)
    print(f"断言 {len(ASSERTIONS)-n_fail}/{len(ASSERTIONS)} 通过，FAIL {n_fail}")
    print("产物：T2.4_语义核对.csv / T2.4_同名维度核对.csv / T2.4_缺陷维记录.csv / T2.4_语义核对.json")
    print("-" * 78)
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
