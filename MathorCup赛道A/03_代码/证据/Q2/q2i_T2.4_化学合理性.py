#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
T2.4 · 化学合理性论证（OAV / 来源富集 / 负结果）

口径来源：model_plan.md §3.2（T2.4 行）+ §3.2.7「对下游的硬约束」第 1 条
  「T2.4 的成员级化学解释只以 P1 A 级维为主干；B 级维只能写『部分成员可复现』；
    C 级维只报候选、不写化学解释。」
+ §3.2.5 第 2 条「必须保留三类负结果：同名化合物未入 Top-3（diacetyl/dms/t2n）、
  P1 候选限制（eugenol/limonene/trans-2-nonenal 不在 6.csv）、C 级维只报候选」。

三条硬边界（本脚本先算再报，不回避）：
  1) **OAV 只能算 39/218**：218 香气池里 157 列是 log10 峰面积（A.U.，无浓度单位），
     只有 26 列 log10 浓度 + 13 列线性浓度共 39 列既有真实浓度又有阈值。
  2) **逐维超几何在 n=3 时结构性不可显著**：先算功效上限（k=3 且 K 取池内最大类时
     的最小单侧 p），再报实测 p 与 BH —— 否则"全部不显著"会被误读成数据缺陷。
  3) **语义核对只对 A 级维写化学解释**；B 级只判"部分可复现"；C 级只列候选。

AI 辅助声明：本脚本由 WorkBuddy（AI 助手，Anthropic Claude 系列模型，2026-10-24）辅助生成；
口径与判据由参赛队（建模手）确定。`语义初判` 列为 AI 初判、标记待人工复核。

运行：python q2i_T2.4_化学合理性.py
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
COMP = HERE.parent.parent  # competitions/2026-MathorCup-A
POOL_CSV = COMP / "state" / "T2.1_香气池218.csv"
C1 = COMP / "data" / "raw" / "附件" / "1.csv"
X8 = COMP / "data" / "raw" / "附件" / "8.xlsx"
GRADE = HERE / "T2.3_维级分级.csv"
CAND = HERE / "T2.2_候选表_218.csv"
C44 = COMP / "证据" / "S2-预处理" / "附件6的44化合物.csv"

ASSERTIONS: list[dict] = []
N_POOL = 218


def ck(tag: str, ok: bool, detail: str) -> None:
    ASSERTIONS.append({"id": tag, "ok": bool(ok), "detail": detail})
    print(("  PASS " if ok else "  FAIL ") + tag + " | " + detail)


def sha16(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def bh(pvals: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg 校正，返回 q 值。"""
    n = len(pvals)
    order = np.argsort(pvals)
    q = np.empty(n, dtype=float)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        prev = min(prev, pvals[i] * n / (rank + 1))
        q[i] = prev
    return q


def load_pool() -> pd.DataFrame:
    p = pd.read_csv(POOL_CSV, encoding="utf-8-sig")
    p["key"] = p["化学名"].astype(str).str.strip().str.lower()
    p["key2"] = p["name_2csv"].astype(str).str.strip().str.lower()
    return p


def main() -> int:
    print("=" * 78)
    print("T2.4 化学合理性论证（OAV / 来源富集 / 负结果）")
    print("=" * 78)
    for f in (POOL_CSV, C1, X8, GRADE, CAND):
        if not f.exists():
            print(f"[FATAL] 缺输入 {f}")
            return 2

    pool = load_pool()
    c1 = pd.read_csv(C1, encoding="utf-8-sig")
    th_all = pd.read_excel(X8, sheet_name="Sensory thresholds")
    grade = pd.read_csv(GRADE, encoding="utf-8-sig")
    cand = pd.read_csv(CAND, encoding="utf-8-sig")

    # ================= 一、OAV =================
    # 只保留「有真实浓度（A: log10 浓度 / B: 线性浓度）」且「有阈值」的池成员
    th = th_all.copy()
    th["key"] = th["chemical_name"].astype(str).str.strip().str.lower()
    thh = th[th["threshold_mean"].notna() | th["threshold_median"].notna()].copy()
    thh["阈值"] = thh["threshold_mean"].where(thh["threshold_mean"].notna(), thh["threshold_median"])
    thh["阈值来源"] = np.where(thh["threshold_mean"].notna(), "threshold_mean", "threshold_median")

    sel = pool[pool["key"].isin(set(thh["key"]))].copy()
    j = sel.merge(thh[["key", "阈值", "阈值来源", "unit", "origin_paper"]], on="key", how="left", suffixes=("_pool", "_th"))
    j = j.drop_duplicates("列名")

    ck("A01 有阈值化合物总数对账", len(thh) == 43, f"threshold_mean/median 任一非空 = {len(thh)}（全表 261）")
    ck("A02 池内可算 OAV 的化合物数", len(j) == 39,
       f"{len(j)}/218；其中 log10 浓度 {(j['量纲组']=='A').sum()} + 线性浓度 {(j['量纲组']=='B').sum()}")
    ck("A03 单位逐一一致（不做隐式换算）", bool((j["单位"].astype(str) == j["unit"].astype(str)).all()),
       f"一致 {(j['单位'].astype(str)==j['unit'].astype(str)).sum()}/{len(j)}")

    # 浓度还原：A 组 10^x（log10 浓度），B 组原值
    oav_rows = []
    n_no_conc = 0
    for _, r in j.iterrows():
        col = r["列名"]
        v = pd.to_numeric(c1[col], errors="coerce")
        if r["量纲组"] == "A":
            conc = np.power(10.0, v)
        else:
            conc = v
        valid = conc.notna()
        n_no_conc += int((~valid).sum())
        oav = (conc / float(r["阈值"]))[valid]
        if oav.empty:
            continue
        oav_rows.append({
            "列名": col,
            "化学名": r["化学名"],
            "单位": r["单位"],
            "量纲组": r["量纲组"],
            "origin_paper": r["origin_paper_pool"] if "origin_paper_pool" in r else r.get("origin_paper", ""),
            "阈值": float(r["阈值"]),
            "阈值来源": r["阈值来源"],
            "有效款数": int(valid.sum()),
            "OAV中位": round(float(oav.median()), 6),
            "OAV_P25": round(float(oav.quantile(0.25)), 6),
            "OAV_P90": round(float(oav.quantile(0.90)), 6),
            "OAV最大": round(float(oav.max()), 6),
            "OAV>1款数": int((oav > 1).sum()),
            "OAV>1占比": round(float((oav > 1).mean()), 6),
        })
    oav_df = pd.DataFrame(oav_rows).sort_values("OAV中位", ascending=False).reset_index(drop=True)
    ck("A04 OAV 表规模", len(oav_df) == 39, f"{len(oav_df)} 行；缺测值合计 {n_no_conc} 个（未插补）")

    # 三层 OAV>1 占比（口径不同，必须分开报）
    comp_level = int((oav_df["OAV中位"] > 1).sum())
    obs_level = float((oav_df["OAV>1款数"].sum()) / oav_df["有效款数"].sum())
    oav_df.to_csv(HERE / "T2.4_OAV.csv", index=False, encoding="utf-8-sig")

    # ================= 二、来源富集（超几何） =================
    # P1 参考 Top-3（T2.3_维级分级，路径=P1，池=218）
    p1 = grade[(grade["池"] == 218) & (grade["路径"] == "P1")].copy()
    p1 = p1.sort_values("维序")
    top3 = {}
    for _, r in p1.iterrows():
        s = [str(r["top1"]), str(r["top2"]), str(r["top3"])]
        top3[int(r["维序"])] = [x for x in s if x not in ("nan", "None", "")]

    # 池内 origin 计数（以池表 origin_paper 为准）
    ori = pool["origin_paper"].fillna("缺失").astype(str)
    K = ori.value_counts().to_dict()
    ck("A05 池内 origin 分组计数", sum(K.values()) == N_POOL,
       "；".join(f"{k}={v}" for k, v in sorted(K.items(), key=lambda kv: -kv[1])))

    # 2.1 功效上限：n=3 时的最小单侧 p（k=3 全中）。**依赖类别大小**，必须分列
    power_rows = []
    for o, kk in sorted(K.items(), key=lambda kv: -kv[1]):
        if kk < 3:
            power_rows.append({"origin": o, "池内数K": kk, "最小可达p(k=3)": np.nan, "可达BH显著": False})
            continue
        p_min = math.comb(kk, 3) / math.comb(N_POOL, 3)
        power_rows.append({"origin": o, "池内数K": kk, "最小可达p(k=3)": round(p_min, 10), "可达BH显著": False})
    pw = pd.DataFrame(power_rows)
    n_tests_planned = 50 * len(K)
    alpha_bh = 0.05 / n_tests_planned
    pw["可达BH显著"] = pw["最小可达p(k=3)"] < alpha_bh
    pw.to_csv(HERE / "T2.4_来源富集_功效.csv", index=False, encoding="utf-8-sig")
    small_ok = pw[(pw["池内数K"] >= 3) & (pw["池内数K"] <= 6)]
    big = pw[pw["池内数K"] >= 17]
    ck("A06 逐维超几何的功效上限按类别大小分列（先算再报）",
       bool(small_ok["可达BH显著"].all()) and bool((~big["可达BH显著"]).all()),
       f"BH 门槛 {alpha_bh:.2e}；小类（K 3–6：{'/'.join(small_ok['origin']) if len(small_ok) else '无'}）三维全中可达显著"
       f"（最小 p={small_ok['最小可达p(k=3)'].min():.1e}）；大类（K≥17：{'/'.join(big['origin'])}）即使三维全中也不可达"
       f"（最小 p={big['最小可达p(k=3)'].min():.4f}）；K<3 的类别三维全中在结构上不可能")

    # 2.2 逐维 × 逐 origin 超几何（照 model_plan 要求做，结果如实报）
    enr = []
    for dim, members in sorted(top3.items()):
        n = len(members)
        mem_ori = [pool.loc[pool["name_2csv"].astype(str) == m, "origin_paper"] for m in members]
        mem_ori = [str(x.iloc[0]) if len(x) else "缺失" for x in mem_ori]
        for o, kk in K.items():
            k = sum(1 for x in mem_ori if x == o)
            p = float(stats.hypergeom.sf(k - 1, N_POOL, kk, n)) if k > 0 else 1.0
            enr.append({"维序": dim, "维度": p1.loc[p1["维序"] == dim, "维度"].iloc[0],
                        "等级": p1.loc[p1["维序"] == dim, "等级"].iloc[0],
                        "origin": o, "池内数K": kk, "抽样数n": n, "命中k": k, "p单侧": p})
    enr_df = pd.DataFrame(enr)
    enr_df["q_BH"] = bh(enr_df["p单侧"].values)
    enr_df = enr_df.sort_values(["p单侧", "维序"]).reset_index(drop=True)
    enr_df.to_csv(HERE / "T2.4_来源富集_逐维.csv", index=False, encoding="utf-8-sig")
    ck("A07 逐维富集实测无显著项（可显著的部分实测也未命中）", int((enr_df["q_BH"] < 0.05).sum()) == 0,
       f"{len(enr_df)} 个检验，q<0.05 的 {int((enr_df['q_BH']<0.05).sum())} 个，最小 p={enr_df['p单侧'].min():.4f}"
       f"（小类可达显著但实测未达）")

    # 2.3 整体层面：150 槽位的 origin 计数。**两个零模型都必须算**——
    #     从 218 池抽是错的（P1 只能从 36 个候选里选，候选内 Spices=0、Hops 仅 7），
    #     那个零模型必然判"Spices 显著缺失"，是候选集效应而非化学结论。
    slots = [m for ms in top3.values() for m in ms]
    slot_ori = []
    for m in slots:
        hit = pool.loc[pool["name_2csv"].astype(str) == m, "origin_paper"]
        slot_ori.append(str(hit.iloc[0]) if len(hit) else "缺失")
    obs = pd.Series(slot_ori).value_counts().to_dict()
    n_slots = len(slots)

    c44_for_cand = pd.read_csv(C44, encoding="utf-8-sig")
    cand_names = set(c44_for_cand["name_6csv"].astype(str).str.strip()) & set(pool["name_2csv"].astype(str))
    cand_pool = pool[pool["name_2csv"].astype(str).isin(cand_names)]
    n_cand = len(cand_pool)
    K_cand = cand_pool["origin_paper"].fillna("缺失").astype(str).value_counts().to_dict()
    ck("A08a P1 候选集构成（决定零模型选择）", n_cand == 36 and K_cand.get("Spices", 0) == 0,
       f"36 个受池候选：{'；'.join(f'{k}={v}' for k, v in sorted(K_cand.items(), key=lambda kv: -kv[1]))}"
       f" ⇒ 候选内 Spices=0、Hops 仅 {K_cand.get('Hops',0)}，从 218 池抽的零模型必然误判")

    rng = np.random.default_rng(20261024)
    n_perm = 10000
    res = []
    for model_name, base_ori, base_n in (
        ("池零模型(218)", pool["origin_paper"].fillna("缺失").astype(str).to_numpy(), N_POOL),
        ("**候选零模型(36)**", cand_pool["origin_paper"].fillna("缺失").astype(str).to_numpy(), n_cand),
    ):
        base_cnt = pd.Series(base_ori).value_counts().to_dict()
        perm = {}
        for o in K:
            perm[o] = np.empty(n_perm)
        for b in range(n_perm):
            idx = rng.integers(0, base_n, size=n_slots)
            cnt = pd.Series(base_ori[idx]).value_counts().to_dict()
            for o in K:
                perm[o][b] = cnt.get(o, 0)
        for o in sorted(K, key=lambda x: -K[x]):
            exp_o = n_slots * base_cnt.get(o, 0) / base_n
            obs_v = obs.get(o, 0)
            p_emp = float((np.abs(perm[o] - exp_o) >= abs(obs_v - exp_o)).mean()) if base_cnt.get(o, 0) > 0 else np.nan
            res.append({"零模型": model_name, "origin": o, "基准内数": base_cnt.get(o, 0),
                        "基准占比": round(base_cnt.get(o, 0) / base_n, 4),
                        "槽位观测": obs_v, "槽位期望": round(exp_o, 2),
                        "O/E": round(obs_v / exp_o, 3) if exp_o > 0 else np.nan,
                        "置换p双侧": (round(p_emp, 4) if not np.isnan(p_emp) else "不可检验(基准内为0)")})
    ov = pd.DataFrame(res)
    ov.to_csv(HERE / "T2.4_来源富集_整体.csv", index=False, encoding="utf-8-sig")
    sig_pool = ov[(ov["零模型"] == "池零模型(218)") & (ov["置换p双侧"].apply(lambda x: isinstance(x, float) and x < 0.05))]["origin"].tolist()
    sig_cand = ov[(ov["零模型"] == "**候选零模型(36)**") & (ov["置换p双侧"].apply(lambda x: isinstance(x, float) and x < 0.05))]["origin"].tolist()
    ck("A08 整体富集：两零模型对照（候选零模型为主检验）",
       len(sig_pool) >= 2 and len(sig_cand) < len(sig_pool),
       f"池零模型显著 {sig_pool}；候选零模型显著 {sig_cand or '无'} ⇒ 差额部分由候选集构成解释，不是化学结论")

    # ================= 三、负结果（三类，必须保留） =================
    neg = []

    def find_in_pool(pat: str) -> list[str]:
        m = pool[pool["化学名"].astype(str).str.lower().str.contains(pat, regex=False)]
        return m["化学名"].tolist()

    # 3.1 三条同名化合物是否进过任何维的 P1 Top-3
    for label, pat in [("diacetyl（二乙酰）", "diacetyl"), ("dms（二甲基硫）", "dimethyl sulfide"),
                       ("t2n（反-2-壬烯醛）", "2-nonenal")]:
        names = find_in_pool(pat)
        appeared = []
        for nm in names:
            for dim, ms in top3.items():
                if nm in ms:
                    appeared.append((dim, nm))
        neg.append({"类别": "同名化合物未入Top-3", "对象": label, "池内匹配": "；".join(names) or "无",
                    "是否入过P1Top3": "是" if appeared else "否",
                    "出现位置": "；".join(f"dim{d}:{n}" for d, n in appeared) or "—"})

    # 3.2 P1 候选限制：官方 6.csv 只覆盖 44 个化合物
    c44 = pd.read_csv(C44, encoding="utf-8-sig")
    names44 = set(c44["name_6csv"].astype(str).str.strip())
    for label, pat in [("eugenol（丁香酚）", "eugenol"), ("limonene（柠檬烯）", "limonene"),
                       ("trans-2-nonenal（反-2-壬烯醛）", "2-nonenal")]:
        names = find_in_pool(pat)
        in44 = [n for n in names if n in names44]
        neg.append({"类别": "P1候选限制", "对象": label, "池内匹配": "；".join(names) or "无",
                    "是否在官方6csv": "是" if in44 else "否",
                    "出现位置": "—" if not in44 else "；".join(in44)})

    # 3.3 C 级维只报候选
    c_dims = p1[p1["等级"] == "C"]
    neg.append({"类别": "C级维处置", "对象": f"{len(c_dims)} 个 C 级维", "池内匹配": "—",
                "是否入过P1Top3": "—",
                "出现位置": "；".join(f"dim{int(r['维序'])}:{r['维度']}" for _, r in c_dims.iterrows())})
    neg_df = pd.DataFrame(neg)
    neg_df.to_csv(HERE / "T2.4_负结果.csv", index=False, encoding="utf-8-sig")
    ck("A09 三类负结果齐备", set(neg_df["类别"]) == {"同名化合物未入Top-3", "P1候选限制", "C级维处置"},
       f"{len(neg_df)} 条：{neg_df['类别'].value_counts().to_dict()}")

    # ================= 四、Top-3 成员的可算率（OAV 覆盖率的直接后果） =================
    oav_names = set(oav_df["化学名"])
    slot_oav = [m in oav_names for m in slots]
    a_dims = p1[p1["等级"] == "A"].sort_values("维序")
    ck("A10 A 级维清单", len(a_dims) == 4,
       "；".join(f"dim{int(r['维序'])} {r['维度']}" for _, r in a_dims.iterrows()))

    # 对照：三路径各自的槽位 OAV 可算率。若 P1 远高于 P2/P3，则"高可算率"来自 P1 候选集
    # 只有 36 个（官方 6.csv ∩ 香气池）这一结构事实，不能当成化学合理性证据。
    rate_by_path = {}
    for path, thr in (("P1", None), ("P2", None), ("P3", "q05")):
        sub = grade[(grade["池"] == 218) & (grade["路径"] == path)]
        if thr is not None:
            sub = sub[sub["阈值"].astype(str) == thr]
        ms = []
        for _, r in sub.iterrows():
            ms += [str(r["top1"]), str(r["top2"]), str(r["top3"])]
        ms = [m for m in ms if m not in ("nan", "None", "")]
        rate_by_path[f"{path}{'' if thr is None else '('+thr+')'}"] = round(sum(m in oav_names for m in ms) / len(ms), 4)
    c44_tmp = pd.read_csv(C44, encoding="utf-8-sig")
    cand36 = set(c44_tmp["name_6csv"].astype(str).str.strip()) & set(pool["name_2csv"].astype(str))
    n_cand_oav = len({x for x in cand36
                      if x in set(pool.loc[pool["化学名"].isin(oav_names), "name_2csv"])})
    ck("A11 P1 高可算率是候选集效应（与 P2/P3 对照证明）",
       rate_by_path["P1"] > 0.9 and rate_by_path["P2"] < 0.5 and rate_by_path["P3(q05)"] < 0.5,
       f"槽位可算率 P1={rate_by_path['P1']:.3f} / P2={rate_by_path['P2']:.3f} / P3(q05)={rate_by_path['P3(q05)']:.3f}；"
       f"P1 候选仅 {len(cand36)} 个、其中 {n_cand_oav} 个有阈值 ⇒ 95% 来自候选集，不是全池代表性")

    summary = {
        "_meta": {
            "任务": "T2.4 化学合理性论证",
            "OAV口径": "浓度取 1.csv 原始列（A 组 10^x、B 组原值），阈值取 8.xlsx threshold_mean（缺失用 median），单位不换算（39/39 一致）；缺测不插补",
            "富集口径": "逐维超几何（n=3，BH 校正 350 检验）+ 整体 150 槽位置换检验（10000 次）；origin_paper = 参考文献研究线的原料来源标签，不是化合物同源分类",
            "输入哈希": {f.name: sha16(f) for f in (POOL_CSV, C1, X8, GRADE, CAND)},
            "环境": {"pandas": pd.__version__, "numpy": np.__version__, "scipy": stats.__name__ and __import__("scipy").__version__},
        },
        "断言": ASSERTIONS,
        "OAV": {
            "可算化合物数": len(oav_df),
            "池内可算率": round(len(oav_df) / N_POOL, 4),
            "化合物级OAV中位gt1": comp_level,
            "款级OAV>1占比": round(obs_level, 6),
            "Top3槽位可算数": int(sum(slot_oav)),
            "Top3槽位可算率": round(sum(slot_oav) / len(slot_oav), 4),
            "三路径槽位可算率": rate_by_path,
            "P1候选中有阈值": int(n_cand_oav),
            "P1候选数": int(len(cand36)),
            "A级维各槽位OAV可算数": {int(r["维序"]): int(sum(1 for x in [r["top1"], r["top2"], r["top3"]] if x in oav_names)) for _, r in a_dims.iterrows()},
            "OAV中位最高5": json.loads(oav_df.head(5)[["化学名", "OAV中位", "OAV_P90", "OAV>1占比"]].to_json(orient="records", force_ascii=False)),
        },
        "富集": {
            "逐维检验数": len(enr_df),
            "逐维最小p": round(float(enr_df["p单侧"].min()), 8),
            "逐维BH显著数": int((enr_df["q_BH"] < 0.05).sum()),
            "功效上限": json.loads(pw.to_json(orient="records", force_ascii=False)),
            "整体置换": json.loads(ov.to_json(orient="records", force_ascii=False)),
        },
        "负结果": json.loads(neg_df.to_json(orient="records", force_ascii=False)),
    }
    out = HERE / "T2.4_汇总.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    ck("A12 汇总落盘", out.exists(), out.name)

    n_fail = sum(1 for a in ASSERTIONS if not a["ok"])
    print("-" * 78)
    print(f"断言 {len(ASSERTIONS)-n_fail}/{len(ASSERTIONS)} 通过，FAIL {n_fail}")
    print("产物：T2.4_OAV.csv / T2.4_来源富集_逐维.csv / T2.4_来源富集_整体.csv / "
          "T2.4_来源富集_功效.csv / T2.4_负结果.csv / T2.4_汇总.json")
    print("-" * 78)
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
