# -*- coding: utf-8 -*-
"""q2q_论文56富集补取数.py  —  5.6 节还缺的那批数，单独取一次

为什么另起一件产物：`论文56取数.json`（q2o）只读了 `T2.4_汇总.json`，而 5.6 要写的
表格还需要两样它里面没有的东西：
  1. 逐维检验的 BH q 值、三维全中（k=3）发生在哪些类、Wild flora 的 k 分布
     —— 只在 `T2.4_来源富集_逐维.csv` 里；
  2. 池零模型的 p 与完整 O/E（汇总 json 只留了 Yeast/Hops 两条 O/E 的说明性条目）。

口径：N=218 池、n=3（每个维的 Top-3 成员数）、K=类别在池内的个数、k=命中数；
单侧超几何上尾 p；50 维 × 7 类 = 350 个检验，BH(FDR) 校正；整体层面 150 个槽位、
两套零模型各 10000 次置换、双侧经验 p。

AI 使用声明
  本脚本由 AI 辅助生成（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-25）。
"""
from __future__ import annotations

import csv
import json
import math
from collections import Counter
from pathlib import Path

COMP = Path(__file__).resolve().parents[2]
Q2 = COMP / "证据" / "Q2"
SUM = Q2 / "T2.4_汇总.json"
DIM = Q2 / "T2.4_来源富集_逐维.csv"
POW = Q2 / "T2.4_来源富集_功效.csv"
OUT = Q2 / "论文56富集补.json"

N_POOL = 218
N_TESTS = 350
BH_Q = 0.05
N_PERM = 10000


def read_csv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main() -> int:
    art = json.loads(SUM.read_text(encoding="utf-8"))
    dim = read_csv(DIM)
    pow_ = read_csv(POW)
    ov = art["富集"]["整体置换"]
    pw = art["富集"]["功效上限"]

    # ---------------- 断言：结构约束 ----------------
    K = {r["origin"]: int(r["池内数K"]) for r in pw}
    assert len(pw) == 7, len(pw)
    assert sum(K.values()) == N_POOL, (sum(K.values()), N_POOL)

    assert len(dim) == N_TESTS, len(dim)
    assert {int(r["抽样数n"]) for r in dim} == {3}, "存在 n≠3 的维（Top-3 有空位）"

    pvals = [float(r["p单侧"]) for r in dim]
    qvals = [float(r["q_BH"]) for r in dim]
    p_min = min(pvals)
    n_ties_min = sum(1 for x in pvals if abs(x - p_min) < 1e-15)
    q_minp = min(qvals)
    # BH 的并列机制：两个检验并列最小 p 时，最小 q 按秩 2 计（p·350/2），不是 p·350/1
    assert abs(q_minp - p_min * N_TESTS / n_ties_min) < 5e-7, (q_minp, p_min, n_ties_min)
    assert n_ties_min == 2, n_ties_min
    assert sum(1 for q in qvals if q < BH_Q) == 0, "出现 q<0.05 的检验"

    bh_crit = BH_Q / N_TESTS

    # ---------------- 断言：功效分层 ----------------
    PMIN = {}
    for r in pw:
        kk = int(r["池内数K"])
        pm = r["最小可达p(k=3)"]
        if kk < 3:
            assert pm is None, r
            PMIN[r["origin"]] = None
            continue
        # 汇总 json 里的 p 已按 9 位小数存过，故容差放到 1e-9（不是 1e-12）
        assert abs(float(pm) - math.comb(kk, 3) / math.comb(N_POOL, 3)) < 5e-10, r
        PMIN[r["origin"]] = float(pm)
    big = [r["origin"] for r in pw if int(r["池内数K"]) >= 17]
    assert len(big) == 5, big
    assert all(PMIN[o] > bh_crit for o in big)
    reach = [r["origin"] for r in pw if r["可达BH显著"] is True]
    assert reach == ["Wild flora"], reach

    # ---------------- 断言：k=3 只发生在大类 ----------------
    k3 = [r for r in dim if int(r["命中k"]) == 3]
    assert len(k3) == 27, len(k3)
    assert {r["origin"] for r in k3} == {"Yeast"}, {r["origin"] for r in k3}
    # 三维全中的 p 必须等于功效表里该类 K 的最小可达 p（把「上限」这一步落到实处）
    # 两件产物对 p 存的位数不同（逐维 CSV 全精度、汇总 json 9 位），故容差 1e-9
    assert abs(min(float(r["p单侧"]) for r in k3) - PMIN["Yeast"]) < 1e-9

    # ---------------- 断言：Wild flora 可达却未命中 ----------------
    wf = Counter(int(r["命中k"]) for r in dim if r["origin"] == "Wild flora")
    assert sum(wf.values()) == 50 and max(wf) == 2, wf
    assert wf[0] == 45 and wf[2] == 2, wf

    # ---------------- 断言：两套零模型 ----------------
    def pick(model: str) -> list[dict]:
        return [r for r in ov if r["零模型"] == model]

    pool = pick("池零模型(218)")
    cand = pick("**候选零模型(36)**")
    assert len(pool) == 7 and len(cand) == 7
    assert sum(int(r["槽位观测"]) for r in pool) == 150

    sig_pool = sorted(r["origin"] for r in pool
                      if isinstance(r["置换p双侧"], float) and r["置换p双侧"] < 0.05)
    sig_cand = sorted(r["origin"] for r in cand
                      if isinstance(r["置换p双侧"], float) and r["置换p双侧"] < 0.05)
    assert sig_pool == sorted(["Yeast", "Hops", "Spices", "Malt"]), sig_pool
    assert sig_cand == sorted(["Yeast", "Malt"]), sig_cand
    assert sorted(set(sig_pool) - set(sig_cand)) == sorted(["Hops", "Spices"])
    # 差集的两类恰好是候选内被抽空（Spices 0 个）或锐减（Hops 76→7）的两类
    assert {r["origin"]: r["基准内数"] for r in cand}["Hops"] == 7
    assert {r["origin"]: r["基准内数"] for r in cand}["Spices"] == 0

    b = {r["origin"]: r for r in pool}
    c = {r["origin"]: r for r in cand}
    assert b["Yeast"]["O/E"] > c["Yeast"]["O/E"], "Yeast 的 O/E 未随零模型切换下降"
    assert b["Hops"]["O/E"] < c["Hops"]["O/E"], "Hops 的 O/E 未随零模型切换上升"

    # ---------------- 阴性对照（不参与判据，只打印） ----------------
    print("[C1] 若把类别数漏算成 1 类（50 个检验）：门槛 = 0.05/50 = %.6f，"
          "Malt 的 p_min %.7f 会由「不可达」翻成「可达」 ⇒ 口径对检验数敏感"
          % (0.05 / 50, PMIN["Malt"]))
    print("[C2] 若不做多重校正（α=0.05 直接判）：Yeast 的 %d 个 k=3 检验 p=%.6f < 0.05，"
          "会翻成「显著」 ⇒ 校正不是装饰" % (len(k3), min(float(r["p单侧"]) for r in k3)))

    anchors = {
        "enr_k_iss": K["Internal standard solution"],
        "enr_obs_spices": b["Spices"]["槽位观测"],
        "enr_obs_iss": b["Internal standard solution"]["槽位观测"],
        "enr_oe_pool_spices": b["Spices"]["O/E"],
        "enr_oe_pool_malt": b["Malt"]["O/E"],
        "enr_oe_pool_others": b["Others"]["O/E"],
        "enr_oe_pool_wild": b["Wild flora"]["O/E"],
        "enr_oe_pool_iss": b["Internal standard solution"]["O/E"],
        "enr_perm": N_PERM,
        "enr_perm_floor": round(1.0 / N_PERM, 4),
        "enr_p_pool_malt": b["Malt"]["置换p双侧"],
        "enr_p_pool_others": b["Others"]["置换p双侧"],
        "enr_p_pool_wild": b["Wild flora"]["置换p双侧"],
        "enr_p_pool_iss": b["Internal standard solution"]["置换p双侧"],
        "enr_q_minp": round(q_minp, 6),
        "enr_k3_tests": len(k3),
        "enr_wild_k0": wf[0],
        "enr_wild_k2": wf[2],
        "enr_q_yeast_k3": round(min(float(r["q_BH"]) for r in k3), 6),
        # 整体层面同样要面对多重性：每套零模型内 7 个类别是同时看的
        "enr_bonf_cat": round(BH_Q / 7, 6),
    }
    assert anchors["enr_perm_floor"] == 0.0001
    assert anchors["enr_p_pool_malt"] == 0.0034
    assert anchors["enr_bonf_cat"] == 0.007143

    doc = {
        "schema": "mm-t43-paper56-enr@1",
        "generated_by": "python 证据/Q2/q2q_论文56富集补取数.py",
        "inputs": [str(p.relative_to(COMP)).replace("\\", "/") for p in (SUM, DIM, POW)],
        "口径": {
            "逐维": "单侧超几何上尾 p；N=218、n=3、K=类别池内数、k=命中数；50 维 × 7 类 = 350 检验；BH(FDR)=0.05",
            "整体": "150 个槽位的来源计数；两套零模型（218 池 / 36 候选）各 10000 次置换；双侧经验 p",
            "perm_floor": "10000 次置换的分辨率下限 0.0001；实测打到下限的类别记 0.0 次达到",
        },
        "5.6_富集补": {
            "BH门槛": round(bh_crit, 10),
            "最小p的并列数": n_ties_min,
            "最小q": round(q_minp, 6),
            "k3检验数": len(k3),
            "k3只出现在": sorted({r["origin"] for r in k3}),
            "k3的q": round(min(float(r["q_BH"]) for r in k3), 6),
            "Wild_flora_k分布": {str(k): v for k, v in sorted(wf.items())},
            "池零模型显著": sig_pool,
            "候选零模型显著": sig_cand,
            "池零模型": {r["origin"]: {k: r[k] for k in ("基准内数", "槽位观测", "O/E", "置换p双侧")}
                     for r in pool},
            "候选零模型": {r["origin"]: {k: r[k] for k in ("基准内数", "槽位观测", "O/E", "置换p双侧")}
                      for r in cand},
        },
        "断言": [
            "B01 功效表 7 类的 K 之和 = 218（= 池大小）",
            "B02 逐维表恰 350 行，且每维抽样数 n 都是 3",
            "B03 最小 q = 最小 p × 350 / 并列数（BH 并列机制），并列数为 2",
            "B04 池零模型显著 {Yeast,Hops,Spices,Malt}，候选零模型显著 {Yeast,Malt}，差集恰是被抽空/锐减的两类",
            "B05 K≥17 的五类即使三维全中也不可达；唯一可达的是 K=6 的 Wild flora；K<3 结构上不可能",
            "B06 Wild flora 的 k 分布 45/3/2，最大值 2 ⇒ 可达却从未命中",
            "B07 27 个 k=3 检验全部落在 Yeast，p 恰等于功效表里 Yeast 的 p_min",
            "B08 150 个槽位的观测计数之和 = 150",
            "B09 Yeast 的 O/E 随零模型切换下降、Hops 上升（双向，非单向偏差）",
        ],
        "阴性对照": [
            "C1 漏算类别数会把门槛放松并翻转 Malt 的可达性判定",
            "C2 不做多重校正会让 27 个 Yeast 的 k=3 检测翻成显著",
        ],
        "登记锚点": anchors,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n已写出 {OUT.relative_to(COMP)}（{len(anchors)} 个登记锚点）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
