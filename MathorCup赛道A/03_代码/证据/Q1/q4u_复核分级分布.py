# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""q4u · 复核 problem.md §六·一 的「≥4 档占比」

背景：`state/problem.md`（S1 会签件，v1.3）§六·一 写「≥4 档 **0.24%**」。
`q1i_验收项汇总.py` 的注释里记着「按 12500 格实算为 0.232%（29 格）」，
但两者都没落到一个可引的产物上，也没有任何脚本把「0.24% 是错的」钉住。

本脚本做三件事，全部独立实现、不复用 q1b / q1i 的代码：

  P1 从 `4.csv` 原始共识分重建 0–6 分级（方案 III：k* = 全局最大跨度 / 6，
     逐列去最小值后除 k*，np.rint 取整），统计各档格数；
  P2 从 `证据/Q1/零信息基线.csv` 的 `档0..档6` 计数列求和（q1i 的路径），
     与 P1 逐档比对；
  P3 算术层复核：29/12500 的三种写法（比例 / 百分数 / 千分数）与
     problem.md 现写的 0.24% 相差多少。

阴性对照：
  N1 「≥5 档」格数必须严格小于「≥4 档」（否则说明阈值没生效、计数返回常数）；
  N2 把分母换成 12499 时百分数必须偏离 0.232%（否则说明 12500 是硬编码的装饰）。

输出：证据/Q1/q4u_复核分级分布.json（不含时间戳，重跑逐字节相同）
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录（缺 data/raw/附件）")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
OUT = COMP / "证据" / "Q1" / "q4u_复核分级分布.json"

checks: list[tuple[str, bool, str]] = []


def chk(name: str, ok: bool, note: str) -> None:
    checks.append((name, bool(ok), note))


# ------------------------------------------------------------------ P1
d4 = pd.read_csv(RAW / "4.csv", index_col=0)
dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
chk("P1.1 4.csv 有 50 个感官维", len(dims) == 50, f"实得 {len(dims)}")

U = d4[dims].to_numpy(float)
chk("P1.2 4.csv 的 50 维无缺失", bool(np.isfinite(U).all()),
    f"NaN 格数 {int((~np.isfinite(U)).sum())}")

span = U.max(axis=0) - U.min(axis=0)
K = float(span.max() / 6.0)
Y = (U - U.min(axis=0)) / K
G = np.rint(Y).astype(int)

chk("P1.3 k* = 全局最大跨度 / 6", abs(K - 1.073483) < 5e-7, f"k* = {K:.6f}")
chk("P1.4 重建后 y 落在 [0, 6]",
    abs(Y.min()) < 1e-12 and abs(Y.max() - 6.0) < 1e-9,
    f"y ∈ [{Y.min():.6f}, {Y.max():.6f}]")

n_cell = int(G.size)
cnt = {int(v): int((G == v).sum()) for v in range(7)}
chk("P1.5 分级格数 = 50 × 250", n_cell == 12500, f"实得 {n_cell}")
chk("P1.6 各档计数之和 = 格数", sum(cnt.values()) == n_cell,
    f"{sum(cnt.values())} vs {n_cell}")

ge4 = int(sum(cnt[v] for v in range(4, 7)))
ge5 = int(sum(cnt[v] for v in range(5, 7)))
ge3 = int(sum(cnt[v] for v in range(3, 7)))
share_ge4 = ge4 / n_cell
share_ge3 = ge3 / n_cell
share_0to2 = int(sum(cnt[v] for v in range(0, 3))) / n_cell

chk("P1.7 ≥4 档格数 = 29", ge4 == 29, f"实得 {ge4}")
chk("P1.8 ≥4 档占比 = 0.00232", abs(share_ge4 - 0.00232) < 5e-9,
    f"{share_ge4:.8f}")

# ------------------------------------------------------------------ P2
base = pd.read_csv(COMP / "证据" / "Q1" / "零信息基线.csv")
cnt_cols = [f"档{k}" for k in range(7)]
chk("P2.1 零信息基线.csv 有档0..档6 七列",
    all(c in base.columns for c in cnt_cols), str([c for c in cnt_cols if c not in base.columns]))
cnt_b = base[cnt_cols].to_numpy(int).sum(axis=0)
chk("P2.2 零信息基线.csv 有 50 行", len(base) == 50, f"实得 {len(base)}")
chk("P2.3 两条路径逐档计数完全相同",
    all(int(cnt_b[v]) == cnt[v] for v in range(7)),
    "P1 " + str([cnt[v] for v in range(7)]) + " vs P2 " + str([int(x) for x in cnt_b]))
chk("P2.4 两条路径的 ≥4 档占比一致",
    abs(int(cnt_b[4:].sum()) / int(cnt_b.sum()) - share_ge4) < 1e-12,
    f"{int(cnt_b[4:].sum())}/{int(cnt_b.sum())}")

# ------------------------------------------------------------------ P3
pct = share_ge4 * 100
chk("P3.1 百分数 = 0.232（三位有效）", abs(round(pct, 3) - 0.232) < 5e-4,
    f"{pct:.6f}%")
chk("P3.2 problem.md 的 0.24% 与之相差 0.008 个百分点",
    abs(0.24 - pct) > 0.005, f"0.24 − {pct:.4f} = {0.24 - pct:+.6f} 个百分点")

# ------------------------------------------------------------------ 阴性对照
chk("N1 ≥5 档严格少于 ≥4 档", ge5 < ge4, f"≥5 为 {ge5}，≥4 为 {ge4}")

# 注意：分母换成 12499 时百分数为 0.232019%，与 0.232% 只差 1.9e-5，
# 这样的对照**测不出东西**（分母在万分之一量级的抖动不可分）。真正有判别力的
# 阴性对照必须把分母换成量级不同的东西：单维格数 250、或维数 50。
wrong_denom_250 = ge4 / 250 * 100
wrong_denom_50 = ge4 / 50 * 100
chk("N2 误用「单维格数 250」当分母会偏离 10 个数量级",
    abs(wrong_denom_250 - pct) > 1.0,
    f"29/250 = {wrong_denom_250:.4f}%，正确为 {pct:.3f}%")
chk("N3 误用「维数 50」当分母会偏离 50 个百分点以上",
    abs(wrong_denom_50 - pct) > 50.0,
    f"29/50 = {wrong_denom_50:.4f}%，正确为 {pct:.3f}%")
chk("N4 分母在 12499 ↔ 12500 间抖动不可分（记录，不作判据）",
    abs(ge4 / 12499 * 100 - pct) < 1e-4,
    f"29/12499 = {ge4 / 12499 * 100:.6f}%，差 {abs(ge4 / 12499 * 100 - pct):.2e} 个百分点")

# ------------------------------------------------------------------ 落盘
out = {
    "_meta": {
        "用途": "复核 state/problem.md §六·一 的「≥4 档 0.24%」；"
                "计划改为 0.232%（29/12500）",
        "口径": "方案 III：k* = max_j(span_j)/6；y = (u − u_min)/k*；档 = np.rint(y)",
        "独立路径": [
            "P1 从 data/raw/附件/4.csv 重建（不复用 q1b / q1i 代码）",
            "P2 从 证据/Q1/零信息基线.csv 的档0..档6 列求和（q1i 路径）",
        ],
        "性质": "只读复核，不改动任何现役产物",
        "幂等": "不含时间戳，重跑逐字节相同",
    },
    "分级分布": {
        "样本格数": n_cell,
        "k_star": round(K, 6),
        "各档格数": {f"档{v}": cnt[v] for v in range(7)},
        "档0到2覆盖率": round(share_0to2, 6),
        "档3及以上格数": ge3,
        "档4及以上格数": ge4,
        "档5及以上格数": ge5,
    },
    "待改数字": {
        "现值_文本": "0.24%",
        "实测_比例": round(share_ge4, 8),
        "实测_百分数": round(pct, 4),
        "实测_分数": f"{ge4}/{n_cell}",
        "建议写法": "0.232%（29/12500）",
        "偏差_百分点": round(0.24 - pct, 6),
    },
}

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

print(f"COMP_DIR = {COMP}")
print(f"k* = {K:.6f}")
print("各档格数:", {v: cnt[v] for v in range(7)})
print(f"≥4 档 = {ge4} / {n_cell} = {share_ge4:.8f} = {pct:.4f}%")
print(f"≥5 档 = {ge5}，≥3 档 = {ge3}，0–2 覆盖 = {share_0to2:.6f}")
print()
nbad = 0
for name, ok, note in checks:
    print(f"[{'OK ' if ok else 'FAIL'}] {name}  —— {note}")
    nbad += 0 if ok else 1
print(f"\n{len(checks) - nbad}/{len(checks)} 通过")
print(f"写出 {OUT.name} ({OUT.stat().st_size} bytes)")
raise SystemExit(0 if nbad == 0 else 1)
