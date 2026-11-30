#!/usr/bin/env python
# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-23）辅助生成；口径、判据与数值结论由参赛队复核。
"""
S2-B 感官侧数据契约核验
========================
项目：2026 MathorCup 大数据赛 · 赛道 A
阶段：S2 预处理（B 线：感官表与官方相关矩阵的锚定）

目的：在建模前把「感官侧」的口径也钉死——证明
  ① 附件4 的 50 个数值列就是附件5 的 50 个维度（名称需经附件8 映射）
  ② 附件5（50×50）、附件6（44×50）都能由附件4 / 附件1 精确复现
     ⇒ 后续所有 Spearman 一律按"成对删除"口径算，与官方一致
  ③ 附件6 的 44 个化合物是官方选定的化学→感官关联子集（用于 Q2）

输出：
  证据/S2-预处理/感官名称映射.csv
  证据/S2-预处理/感官侧核验.json

运行：
  python 证据/S2-预处理/s2b_感官侧核验.py
"""
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ATT = os.path.join(ROOT, "data", "raw", "附件")
OUT_EV = os.path.join(ROOT, "证据", "S2-预处理")
os.makedirs(OUT_EV, exist_ok=True)

d4 = pd.read_csv(os.path.join(ATT, "4.csv"), index_col=0)
d5 = pd.read_csv(os.path.join(ATT, "5.csv"), index_col=0)
d6 = pd.read_csv(os.path.join(ATT, "6.csv"), index_col=0)
X = pd.read_csv(os.path.join(ROOT, "data", "processed", "chem_log.csv"), index_col=0)
D = pd.read_csv(os.path.join(OUT_EV, "量纲判定表.csv"))
MP = dict(zip(D.col, D.name_2csv))

sn_all = pd.read_excel(os.path.join(ATT, "8.xlsx"), sheet_name="Sensory names")
sn = sn_all[sn_all["dataset"].astype(str).str.strip() == "Trained panel"].copy()
print("Sensory names：全部 %d 行，Trained panel %d 行" % (len(sn_all), len(sn)))


def norm(s):
    # 附件8 的单元格里 Excel 把回车转义成了字面量 _x000D_，需清掉再归一空白
    return re.sub(r"\s+", " ", str(s).replace("_x000D_", " ")).strip()


SE = d4.select_dtypes(include=[np.number]).copy()
SE = SE.drop(columns=[c for c in ("beer", "beer_id") if c in SE.columns])
print("4.csv 数值列 %d | 5.csv %s | 6.csv %s" % (SE.shape[1], d5.shape, d6.shape))

# R_name ↔ CleanName_PanelFeedback（先归一百空白，附件5 末项含 \r\n）
CLEAN = {norm(k): norm(v) for k, v in zip(sn["R_name"], sn["CleanName_PanelFeedback"])}
R_OF = {v: k for k, v in CLEAN.items()}
DTYPE = {norm(k): norm(v) for k, v in zip(sn["R_name"], sn["DataType"])}
CATEG = {norm(k): norm(v) for k, v in zip(sn["R_name"], sn["Category"])}
CATP = {norm(k): norm(v) for k, v in zip(sn["R_name"], sn["Category_Paper"])}

# ---------------------------------------------------------------- 5.csv
print("\n" + "=" * 96)
print("【1】复现 附件5（50×50 感官 Spearman）")
print("=" * 96)
sm = [norm(v) for v in d5.index]
rcols = [R_OF.get(v) for v in sm]
bad = [sm[i] for i, c in enumerate(rcols) if c not in SE.columns]
print("   名称解析：%d / %d 命中附件4 列名%s"
      % (len(sm) - len(bad), len(sm), ("；未命中 %s" % bad) if bad else ""))
assert not bad, "感官名称仍有未解析项"
C5 = SE[rcols].corr(method="spearman").to_numpy(float)
R5 = d5.to_numpy(float)
ok5 = np.isfinite(R5) & np.isfinite(C5)
tri5 = np.triu(np.ones_like(ok5, bool), 1) & ok5
d5d = np.abs(C5 - R5)[tri5]
print("   比对 %d 对：最大|Δρ| = %.2e | 平均 %.2e | 精确(<1e-12) %d/%d"
      % (d5d.size, d5d.max(), d5d.mean(), int((d5d < 1e-12).sum()), d5d.size))
assert d5d.max() < 1e-9, "附件5 复现失败"

# ---------------------------------------------------------------- 6.csv
print("\n" + "=" * 96)
print("【2】复现 附件6（44×50 化学×感官交叉 Spearman）")
print("=" * 96)
r6 = [norm(v) for v in d6.index]
c6 = [norm(v) for v in d6.columns]
BYNAME = {v: k for k, v in MP.items()}
chem = [BYNAME.get(v) for v in r6]
sen = [R_OF.get(v) for v in c6]
n_chem_bad = [r6[i] for i, c in enumerate(chem) if c is None]
n_sen_bad = [c6[i] for i, c in enumerate(sen) if c not in SE.columns]
print("   化学行名解析：%d / %d%s"
      % (len(r6) - len(n_chem_bad), len(r6), ("；未解析 %s" % n_chem_bad) if n_chem_bad else ""))
print("   感官列名解析：%d / %d%s"
      % (len(c6) - len(n_sen_bad), len(c6), ("；未解析 %s" % n_sen_bad) if n_sen_bad else ""))
assert not n_chem_bad and not n_sen_bad, "附件6 名称未能全部解析"

out = np.full((len(r6), len(c6)), np.nan)
for i, c in enumerate(chem):
    a = X[c].to_numpy(float)
    for j, s in enumerate(sen):
        b = SE[s].to_numpy(float)
        m = np.isfinite(a) & np.isfinite(b)
        if m.sum() > 5:
            out[i, j] = pd.Series(a[m]).corr(pd.Series(b[m]), method="spearman")
R6 = d6.to_numpy(float)
ok6 = np.isfinite(R6) & np.isfinite(out)
d6d = np.abs(out - R6)[ok6]
print("   比对 %d 格：最大|Δρ| = %.2e | 平均 %.2e | 精确(<1e-12) %d/%d"
      % (d6d.size, d6d.max(), d6d.mean(), int((d6d < 1e-12).sum()), d6d.size))
assert d6d.max() < 1e-9, "附件6 复现失败"

# ---------------------------------------------------------------- 50 维分型
print("\n" + "=" * 96)
print("【3】50 个感官维度的分型")
print("=" * 96)
from collections import Counter
print("   DataType：%s" % dict(Counter(DTYPE.get(c, "?") for c in rcols)))
print("   Category：%s" % dict(Counter(CATEG.get(c, "?") for c in rcols)))
print("   Category_Paper：%s" % dict(Counter(CATP.get(c, "?") for c in rcols)))

# ---------------------------------------------------------------- 44 化合物
print("\n" + "=" * 96)
print("【4】附件6 的 44 个化合物构成")
print("=" * 96)
grp = D.set_index("col")
g = [grp.grp.get(c, "?") for c in chem]
print("   分组：%s" % dict(Counter(g)))
print("   有缺失的：%s" % ([c for c in chem if X[c].isna().any()] or "无"))
orc = Counter(grp.origin.get(c, "?") for c in chem)
print("   来源类别：%s" % dict(orc))
print("   （附件1 全 231 列中 B 组 33 个定量香气物里有 %d 个入选）"
      % sum(1 for c in chem if grp.grp.get(c) == "B"))

# ---------------------------------------------------------------- 落盘
rows = []
for c in rcols:
    rows.append(dict(r_name=c, name_5csv=CLEAN.get(c, ""), datatype=DTYPE.get(c, ""),
                     category=CATEG.get(c, ""), category_paper=CATP.get(c, ""),
                     in_6csv="是" if c in chem else "否"))
pd.DataFrame(rows).to_csv(os.path.join(OUT_EV, "感官名称映射.csv"),
                          index=False, encoding="utf-8-sig")

chem_rows = [dict(name_6csv=r6[i], col_1csv=chem[i], grp=grp.grp.get(chem[i], ""),
                  origin=grp.origin.get(chem[i], ""), unit=grp.unit.get(chem[i], ""),
                  has_na="是" if X[chem[i]].isna().any() else "否")
             for i in range(len(r6))]
pd.DataFrame(chem_rows).to_csv(os.path.join(OUT_EV, "附件6的44化合物.csv"),
                               index=False, encoding="utf-8-sig")

summary = {
    "生成脚本": "证据/S2-预处理/s2b_感官侧核验.py",
    "感官名称映射": {
        "来源": "附件8 Sensory names（dataset=Trained panel 共 50 行）",
        "映射字段": "R_name → CleanName_PanelFeedback",
        "命中": "%d / 50" % len(rcols),
    },
    "附件5复现": {
        "维度": int(d5.shape[0]), "列对数": int(d5d.size),
        "最大绝对偏差": float(d5d.max()), "平均绝对偏差": float(d5d.mean()),
        "精确一致": int((d5d < 1e-12).sum()),
    },
    "附件6复现": {
        "形状": [int(d6.shape[0]), int(d6.shape[1])], "格数": int(d6d.size),
        "最大绝对偏差": float(d6d.max()), "平均绝对偏差": float(d6d.mean()),
        "精确一致": int((d6d < 1e-12).sum()),
    },
    "50维分型": {
        "DataType": dict(Counter(DTYPE.get(c, "?") for c in rcols)),
        "Category": dict(Counter(CATEG.get(c, "?") for c in rcols)),
        "Category_Paper": dict(Counter(CATP.get(c, "?") for c in rcols)),
    },
    "附件6的44化合物": {
        "分组": dict(Counter(g)),
        "来源": dict(orc),
        "含缺失": [c for c in chem if X[c].isna().any()],
    },
    "结论": [
        "附件5、附件6 均可由附件1/4 精确复现 ⇒ 官方相关矩阵口径统一为成对删除",
        "附件6 的 44 个化合物即官方化学→感官关联子集，Q2 沿用该子集可保证可比性",
    ],
}
with open(os.path.join(OUT_EV, "感官侧核验.json"), "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=1)

print("\n" + "=" * 96)
print("落盘完成：感官名称映射.csv / 附件6的44化合物.csv / 感官侧核验.json")
print("=" * 96)
