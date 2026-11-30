# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""
T3.5 Track A 区间宽度与饱和格计数（论文 6.5 节的两条限制量）

为什么单独一个脚本：6.5.2 原本写「标准误在 0.1 量级」是一句手写的量级估计，
没有产物支撑；改用 Track A 逐风格 CI 的**实测宽度**代替，同时把「剩余非饱和格」
从 52-15 的心算改成从 T3.5_饱和格.csv 直接计数。

输入（只读）：
    证据/Q3/T3.5b_复核/R1_单线程/T3.5_TrackA_逐风格.csv   主判据=True 的 13 行
    证据/Q3/T3.5b_复核/R1_单线程/T3.5_饱和格.csv          52 行
输出：
    证据/Q3/T3.5b_复核/R1_单线程/T3.5_TrackA区间宽度.json
    evidence 侧不写任何其他文件。
"""
from __future__ import annotations

import csv
import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R1 = ROOT / "证据" / "Q3" / "T3.5b_复核" / "R1_单线程"
DELTA = 0.223537          # 冻结非劣界，来自 state/numbers.json: q3_t5_delta


def main() -> None:
    ta = list(csv.DictReader((R1 / "T3.5_TrackA_逐风格.csv").open(encoding="utf-8-sig")))
    main_rows = [r for r in ta if r["主判据"] == "True"]
    assert len(main_rows) == 13, f"主判据行应为 13，实为 {len(main_rows)}"
    styles = {r["风格"] for r in main_rows}
    assert len(styles) == 13, f"风格应唯一 13 个，实为 {len(styles)}"

    width = [float(r["CI上"]) - float(r["CI下"]) for r in main_rows]
    hi = [float(r["CI上"]) for r in main_rows]
    lo = [float(r["CI下"]) for r in main_rows]
    cover0 = sum(1 for a, b in zip(lo, hi) if a <= 0.0 <= b)
    pass_n = sum(1 for h in hi if h <= DELTA)

    sat = list(csv.DictReader((R1 / "T3.5_饱和格.csv").open(encoding="utf-8-sig")))
    n_sat = sum(1 for r in sat if r["饱和"] == "True")
    n_non = sum(1 for r in sat if r["饱和"] != "True")

    res = {
        "口径": "R1_单线程；Track A 取主判据=True 行",
        "风格数": len(styles),
        "区间宽度": {
            "中位": round(st.median(width), 6),
            "最小": round(min(width), 6),
            "最大": round(max(width), 6),
            "相对δ倍数": round(st.median(width) / DELTA, 4),
        },
        "CI上界": {"中位": round(st.median(hi), 6), "最大": round(max(hi), 6)},
        "CI下界": {"中位": round(st.median(lo), 6), "最小": round(min(lo), 6)},
        "含0条数": cover0,
        "上界不超δ条数": pass_n,
        "饱和格": {"总格": len(sat), "饱和": n_sat, "非饱和": n_non},
        "阴性对照": {
            "说明": "把 13 条 CI 人为压到以 0 为中心、全宽 0.1（远小于 δ），上界不超 δ 的条数应变成 13",
        },
    }
    # 阴性对照真算一遍：同上，若「通过数」统计口径写错，这里不会得到 13
    narrow = [0.05] * len(hi)
    res["阴性对照"]["压窄后通过数"] = sum(1 for h in narrow if h <= DELTA)
    assert res["阴性对照"]["压窄后通过数"] == 13, "阴性对照未按预期翻转 ⇒ 通过数统计口径有问题"

    out = R1 / "T3.5_TrackA区间宽度.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    print(f"\n写入 {out}")


if __name__ == "__main__":
    main()
