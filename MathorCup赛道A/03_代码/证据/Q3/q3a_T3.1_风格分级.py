#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
T3.1 · 风格可行性分级（22 风格按样本量分 A/B/C 三档）

口径来源：model_plan.md §3.3（T3.1 行）+ "T3.1 的实测底表"
  判据：A 可生成 n≥10；B 只报画像 5≤n<10；C 不碰 n<5。

本脚本只做一件事：从 `4.csv` 的 `tasting_category_fine` 独立统计，验证计划底表
（13/7/2 档、195/55 款）是否成立。**不引用计划里的数字做输入**，只用来对账。

AI 辅助声明：本脚本由 WorkBuddy（AI 助手，Anthropic Claude 系列模型，2026-10-24）辅助生成；
判据由参赛队（建模手）确定。

运行：python q3a_T3.1_风格分级.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
COMP = HERE.parent.parent
C4 = COMP / "data" / "raw" / "附件" / "4.csv"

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


def tier(n: int) -> str:
    return "A" if n >= 10 else ("B" if n >= 5 else "C")


def main() -> int:
    print("=" * 72)
    print("T3.1 风格可行性分级")
    print("=" * 72)
    if not C4.exists():
        print(f"[FATAL] 缺输入 {C4}")
        return 2

    d = pd.read_csv(C4, encoding="utf-8-sig")
    col = "tasting_category_fine"
    ck("A01 列存在且无缺失", col in d.columns and int(d[col].isna().sum()) == 0,
       f"{len(d)} 行，{col} 缺失 {int(d[col].isna().sum())} 个")

    vc = d[col].value_counts()
    total = int(vc.sum())
    rows = []
    for name, n in vc.items():
        rows.append({"风格": name, "样本量": int(n), "档位": tier(int(n)),
                     "占比": round(int(n) / total, 4),
                     "可生成": "是" if tier(int(n)) == "A" else "否"})
    t = pd.DataFrame(rows)
    order = {"A": 0, "B": 1, "C": 2}
    t = t.sort_values(["档位", "样本量"], key=lambda s: s.map(order) if s.name == "档位" else -s).reset_index(drop=True)
    t.to_csv(HERE / "T3.1_风格分级.csv", index=False, encoding="utf-8-sig")

    n_style = len(t)
    cnt = t["档位"].value_counts().to_dict()
    n_by_tier = t.groupby("档位")["样本量"].sum().to_dict()

    ck("A02 风格数与总数", n_style == 22 and total == 250, f"{n_style} 个风格，合计 {total} 款")
    ck("A03 分档计数与计划底表对账", cnt == {"A": 13, "B": 7, "C": 2}, f"A/B/C = {cnt}（计划：13/7/2）")
    ck("A04 分档样本量与计划底表对账",
       n_by_tier.get("A") == 195 and n_by_tier.get("B") == 48 and n_by_tier.get("C") == 7,
       f"A={n_by_tier.get('A')} / B={n_by_tier.get('B')} / C={n_by_tier.get('C')}（计划：195 / B+C=55 / —）")
    ck("A05 B+C 合计与占比", n_by_tier["B"] + n_by_tier["C"] == 55
       and abs((n_by_tier["B"] + n_by_tier["C"]) / total - 0.220) < 1e-9,
       f"B+C = {n_by_tier['B']+n_by_tier['C']} 款 = {(n_by_tier['B']+n_by_tier['C'])/total:.1%}（计划 55 款 / 22.0%）")
    ck("A06 跨风格迁移主对可用性",
       int(t.loc[t["风格"] == "Pils/Lager", "样本量"].iloc[0]) == 11
       and int(t.loc[t["风格"] == "Tripel", "样本量"].iloc[0]) == 28
       and t.loc[t["风格"].isin(["Pils/Lager", "Tripel"]), "档位"].eq("A").all(),
       "Pils/Lager=11、Tripel=28，均在 A 档 ⇒ 主对成立")
    ck("A07 最小/最大风格", int(t["样本量"].min()) == 3 and int(t["样本量"].max()) == 31,
       f"最小 Faro=3，最大 Blond=31；比值 {t['样本量'].max()/t['样本量'].min():.1f}×")

    # 图：横向条形，按档位着色
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
        plt.rcParams["axes.unicode_minus"] = False
        plt.rcParams["font.size"] = 9

        tt = t.sort_values("样本量", ascending=True)
        colors = {"A": "#2b6ca3", "B": "#e08a1e", "C": "#b03a2e"}
        fig, ax = plt.subplots(figsize=(6.6, 4.2))
        y = np.arange(len(tt))
        ax.barh(y, tt["样本量"], color=[colors[x] for x in tt["档位"]], height=0.72)
        ax.set_yticks(y)
        ax.set_yticklabels(tt["风格"], fontsize=8)
        for i, (n, tier_) in enumerate(zip(tt["样本量"], tt["档位"])):
            ax.text(n + 0.4, i, str(int(n)), va="center", fontsize=7.5)
        for xv, c in ((10, "#2b6ca3"), (5, "#b03a2e")):
            ax.axvline(xv, color=c, ls="--", lw=0.9, alpha=0.75)
        ax.set_xlabel("样本量（款）")
        ax.set_xlim(0, 34)
        ax.grid(axis="x", ls=":", lw=0.6, alpha=0.6)
        ax.set_axisbelow(True)
        ax.set_title("22 个风格的样本量与可生成档位（A≥10 / 5≤B<10 / C<5）", fontsize=9.5, pad=8)
        handles = [plt.Rectangle((0, 0), 1, 1, color=colors[k]) for k in ("A", "B", "C")]
        ax.legend(handles, [f"A 可生成（13 个 / 195 款）", f"B 只报画像（7 个 / 48 款）", f"C 不碰（2 个 / 7 款）"],
                  fontsize=7.5, loc="lower right", frameon=False)
        fig.tight_layout(pad=0.5)
        out_png = HERE / "T3.1_图_风格分级.png"
        fig.savefig(out_png, dpi=300)
        plt.close(fig)
        ck("A08 图件落盘", out_png.exists() and out_png.stat().st_size > 20000,
           f"{out_png.name} {out_png.stat().st_size/1024:.1f} KB")
    except Exception as e:  # noqa: BLE001
        ck("A08 图件落盘", False, f"绘图失败：{type(e).__name__}: {e}")

    summary = {
        "_meta": {
            "任务": "T3.1 风格可行性分级",
            "判据": "A 可生成 n≥10；B 只报画像 5≤n<10；C 不碰 n<5（model_plan §3.3）",
            "输入": {"4.csv": sha16(C4)},
            "环境": {"pandas": pd.__version__, "numpy": np.__version__},
        },
        "断言": ASSERTIONS,
        "分级": json.loads(t.to_json(orient="records", force_ascii=False)),
        "汇总": {
            "风格数": n_style, "样本总数": total,
            "档位计数": cnt, "档位样本量": {k: int(v) for k, v in n_by_tier.items()},
            "A档占比": round(n_by_tier["A"] / total, 4),
            "主对": {"源": "Pils/Lager", "目标": "Tripel"},
        },
    }
    out = HERE / "T3.1_汇总.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    ck("A09 汇总落盘", out.exists(), out.name)

    n_fail = sum(1 for a in ASSERTIONS if not a["ok"])
    print("-" * 72)
    print(f"断言 {len(ASSERTIONS)-n_fail}/{len(ASSERTIONS)} 通过，FAIL {n_fail}")
    print("-" * 72)
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
