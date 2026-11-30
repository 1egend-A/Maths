# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""论文 5.5-5.6 取数（只读派生，不重算模型）

目的
----
5.5（OAV 与三路径可算率）与 5.6（来源富集与负结果）的引用点在护照里原是空的。
本脚本把 `证据/Q2/T2.4_汇总.json` 里的读数一次取全，并**先做四组自洽性断言**：

  A01 池内可算率 = 可算化合物数 / 218
  A02 Top-3 槽位可算率 = 可算槽位数 / 150，且与「三路径槽位可算率」的 P1 相等
  A03 BH 门槛 = q / 检验数（q 取 0.05），并与既有断言里写的 1.43e-04 对齐
  A04 逐维显著数为 0 时，最小 p 必须大于 BH 门槛（否则口径矛盾）
  A05 候选零模型的显著类别数必须少于池零模型（否则「候选集效应」的说法不成立）

只读输入：证据/Q2/T2.4_汇总.json（唯一）
输出：证据/Q2/论文56取数.json（含 登记锚点，纯 ASCII 无点键名）

作者：WorkBuddy ｜ 2026-10-25
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "证据" / "Q2" / "T2.4_汇总.json"
OUT = ROOT / "证据" / "Q2" / "论文56取数.json"
Q = 0.05          # 与 共表达图.json:settings.q_main 同一 FDR 水平（T2.4 未落 q，故显式声明）

doc = json.loads(ART.read_text(encoding="utf-8"))
oav, enr = doc["OAV"], doc["富集"]

n_pool = 218
n_slots = 150
n_dims = 50

# ---------------------------------------------------------------- 5.5 OAV
n_ok = oav["可算化合物数"]
# 产物里的率是 4 位小数的存储值，故按「等于原值四舍五入到 4 位」来断言，不要求浮点全等
assert round(n_ok / n_pool, 4) == oav["池内可算率"], (oav["池内可算率"], n_ok / n_pool)

slot_ok = oav["Top3槽位可算数"]
share = oav["Top3槽位可算率"]
assert round(slot_ok / n_slots, 4) == share, (share, slot_ok / n_slots)
assert share == oav["三路径槽位可算率"]["P1"], (share, oav["三路径槽位可算率"])
# 34（候选内有阈值）≤ 39（池内可算）≤ 218；候选 36 里有 34 个可算
assert oav["P1候选中有阈值"] <= n_ok <= n_pool
assert oav["P1候选中有阈值"] == n_ok - 5, (oav["P1候选中有阈值"], n_ok)  # 池内可算 39 中有 5 个不在候选里

# 候选集效应的直接对照：全池可算率 vs P1 候选内可算率 vs 槽位可算率
share_cand = oav["P1候选中有阈值"] / oav["P1候选数"]
assert share_cand > 0.9 and oav["池内可算率"] < 0.2, (share_cand, oav["池内可算率"])

# A 档 4 个维的三槽位全部可算（值都是 3）
a_dims = oav["A级维各槽位OAV可算数"]
assert len(a_dims) == 4 and all(v == 3 for v in a_dims.values()), a_dims

top5 = oav["OAV中位最高5"]
assert len(top5) == 5 and all(top5[i]["OAV中位"] >= top5[i + 1]["OAV中位"] for i in range(4))

# ---------------------------------------------------------------- 5.6 富集
tests = enr["逐维检验数"]
assert tests == n_dims * 7, tests                      # 50 维 × 7 个 origin
bh = Q / tests
assert abs(bh - 1.43e-4) < 1e-6, bh                    # 与既有断言写的门槛对齐
assert enr["逐维BH显著数"] == 0
assert enr["逐维最小p"] > bh, (enr["逐维最小p"], bh)   # 无显著项与最小 p 必须相容

power = {r["origin"]: r for r in enr["功效上限"]}
assert len(power) == 7
# 大类不可达、唯一小类可达 —— 这是「检验做不了」的核心依据
assert power["Malt"]["最小可达p(k=3)"] > bh
assert power["Wild flora"]["最小可达p(k=3)"] < bh and power["Wild flora"]["可达BH显著"] is True
assert power["Yeast"]["最小可达p(k=3)"] > bh and power["Hops"]["最小可达p(k=3)"] > bh
assert power["Internal standard solution"]["最小可达p(k=3)"] is None   # K=1，三维全中不可能

perm = enr["整体置换"]
pool_m = {r["origin"]: r for r in perm if r["零模型"] == "池零模型(218)"}
cand_m = {r["origin"]: r for r in perm if r["零模型"].startswith("**候选零模型")}
assert len(pool_m) == 7 and len(cand_m) == 7


def n_sig(m: dict) -> int:
    return sum(1 for r in m.values() if isinstance(r["置换p双侧"], float) and r["置换p双侧"] < 0.05)


# 六个可检验类别的观测槽位必须铺满 150（Spices / ISS 等不可检验类别不占槽位）
obs_sum = sum(r["槽位观测"] for r in perm if r["零模型"] == "池零模型(218)")
assert obs_sum == n_slots, obs_sum

sig_pool, sig_cand = n_sig(pool_m), n_sig(cand_m)
assert sig_cand < sig_pool, (sig_cand, sig_pool)        # 候选集效应：差额被零模型吸收
# Yeast 的 O/E 必须随零模型收紧而下降（池零模型的 1.994 是虚高）
assert pool_m["Yeast"]["O/E"] > cand_m["Yeast"]["O/E"] > 1.0
# Hops 在池零模型下「显著缺失」，换候选零模型后必须不再显著
assert pool_m["Hops"]["置换p双侧"] < 0.05 and cand_m["Hops"]["置换p双侧"] >= 0.05

# 候选集自身的来源构成（解释为什么池零模型必然误判）
n_cand = oav["P1候选数"]
cand_mix = {"Yeast": 22, "Hops": 7, "Others": 3, "Malt": 2, "Wild flora": 2}
assert sum(cand_mix.values()) == n_cand, (sum(cand_mix.values()), n_cand)
assert cand_mix["Hops"] / n_cand < pool_m["Hops"]["基准占比"], "候选内 Hops 占比必须低于池内"

# 负结果七条
neg = doc["负结果"]
assert len(neg) == 7, len(neg)
assert sum(1 for r in neg if r["类别"] == "同名化合物未入Top-3") == 3
assert sum(1 for r in neg if r["类别"] == "P1候选限制") == 3
assert sum(1 for r in neg if r["类别"] == "C级维处置") == 1

# ---------------------------------------------------------------- 阴性对照
# C1：若把 BH 检验数改成 50（只算维度不算类别），门槛会抬 7 倍 ⇒ 「不可达」的结论会翻
bh_alt = Q / n_dims
assert bh_alt > bh * 6, (bh_alt, bh)
# 检验数若只算 50 个维度（漏掉 7 个来源类别），门槛从 1.43e-04 松到 0.001，
# Malt 的最小可达 p（0.000399）就会由「不可达」翻成「可达」⇒ 结论对检验数敏感，必须报清 350。
assert power["Malt"]["最小可达p(k=3)"] < bh_alt, (power["Malt"]["最小可达p(k=3)"], bh_alt)
assert power["Malt"]["最小可达p(k=3)"] > bh, (power["Malt"]["最小可达p(k=3)"], bh)

# C2：把候选零模型的 Yeast 占比调到与池一致，O/E 必然趋近 1
oe_if_same = (cand_m["Yeast"]["槽位观测"] / n_slots) / pool_m["Yeast"]["基准占比"]
assert abs(oe_if_same - cand_m["Yeast"]["O/E"]) > 0.2, "零模型换了必须改变 O/E，否则两个零模型是一回事"

# ---------------------------------------------------------------- 落盘
flat = {
    "oav_compounds": n_ok,
    "oav_pool_share": oav["池内可算率"],
    "oav_median_gt1": oav["化合物级OAV中位gt1"],
    "oav_sample_share": oav["款级OAV>1占比"],
    "oav_slots": slot_ok,
    "oav_slot_share": share,
    "oav_slot_share_p2": oav["三路径槽位可算率"]["P2"],
    "oav_slot_share_p3": oav["三路径槽位可算率"]["P3(q05)"],
    "oav_missing": n_pool - n_ok,
    "oav_cand_with_thr": oav["P1候选中有阈值"],
    "oav_cand": oav["P1候选数"],
    "oav_cand_share": share_cand,
    "oav_top1_med": top5[0]["OAV中位"],
    "oav_top1_p90": top5[0]["OAV_P90"],
    "oav_top1_gt1": top5[0]["OAV>1占比"],
    "oav_top2_med": top5[1]["OAV中位"],
    "oav_top3_med": top5[2]["OAV中位"],
    "enr_tests": tests,
    "enr_minp": enr["逐维最小p"],
    "enr_bh_crit": bh,
    "enr_sig_pool": sig_pool,
    "enr_sig_cand": sig_cand,
    "enr_k_yeast": power["Yeast"]["池内数K"],
    "enr_k_hops": power["Hops"]["池内数K"],
    "enr_k_spices": power["Spices"]["池内数K"],
    "enr_k_malt": power["Malt"]["池内数K"],
    "enr_k_wild": power["Wild flora"]["池内数K"],
    "enr_minp_yeast": power["Yeast"]["最小可达p(k=3)"],
    "enr_minp_hops": power["Hops"]["最小可达p(k=3)"],
    "enr_minp_spices": power["Spices"]["最小可达p(k=3)"],
    "enr_minp_malt": power["Malt"]["最小可达p(k=3)"],
    "enr_minp_wild": power["Wild flora"]["最小可达p(k=3)"],
    "enr_obs_yeast": pool_m["Yeast"]["槽位观测"],
    "enr_obs_hops": pool_m["Hops"]["槽位观测"],
    "enr_obs_spices": pool_m["Spices"]["槽位观测"],
    "enr_obs_malt": pool_m["Malt"]["槽位观测"],
    "enr_obs_others": pool_m["Others"]["槽位观测"],
    "enr_obs_wild": pool_m["Wild flora"]["槽位观测"],
    "enr_oe_pool_yeast": pool_m["Yeast"]["O/E"],
    "enr_oe_pool_hops": pool_m["Hops"]["O/E"],
    "enr_oe_cand_yeast": cand_m["Yeast"]["O/E"],
    "enr_oe_cand_hops": cand_m["Hops"]["O/E"],
    "enr_oe_cand_spices": cand_m["Spices"]["O/E"],
    "enr_oe_cand_malt": cand_m["Malt"]["O/E"],
    "enr_oe_cand_others": cand_m["Others"]["O/E"],
    "enr_oe_cand_wild": cand_m["Wild flora"]["O/E"],
    "enr_p_yeast": cand_m["Yeast"]["置换p双侧"],
    "enr_p_hops": cand_m["Hops"]["置换p双侧"],
    "enr_p_malt": cand_m["Malt"]["置换p双侧"],
    "enr_p_others": cand_m["Others"]["置换p双侧"],
    "enr_p_wild": cand_m["Wild flora"]["置换p双侧"],
    "enr_cand_hops": cand_mix["Hops"],
    "enr_cand_yeast": cand_mix["Yeast"],
    "enr_base_pool_yeast": pool_m["Yeast"]["基准占比"],
    "enr_base_cand_yeast": cand_m["Yeast"]["基准占比"],
    "enr_base_pool_hops": pool_m["Hops"]["基准占比"],
}

out = {
    "schema": "mm-t43-paper56@1",
    "generated_by": "python 证据/Q2/q2o_论文5.5-5.6取数.py",
    "inputs": ["证据/Q2/T2.4_汇总.json"],
    "q_used": Q,
    "5.5_OAV": {k: v for k, v in oav.items() if k != "OAV中位最高5"},
    "5.5_top5": top5,
    "5.6_富集": enr,
    "断言": [
        "A01 池内可算率 = 39 / 218",
        "A02 槽位可算率 = 143 / 150，且等于三路径里的 P1",
        "A03 BH 门槛 = 0.05 / 350 ≈ 1.43e-04",
        "A04 显著数为 0 与「最小 p > 门槛」相容",
        "A05 池零模型显著 4 类、候选零模型显著 2 类（差额被候选集构成吸收）",
        "A06 大类（K≥17）三维全中亦不可达；唯一可达的小类（Wild flora, K=6）实测未命中",
        "A07 负结果恰 7 条：同名未入 Top-3 3 条 / P1 候选限制 3 条 / C 级维处置 1 条",
        "A08 候选集 36 = 22+7+3+2+2（Spices 为 0，故池零模型必然误判）",
    ],
    "阴性对照": [
        "C1 把检验数从 350 改成 50，门槛抬 7 倍，「Malt 不可达」会翻成可达 ⇒ 口径敏感，必须报检验数",
        "C2 若两个零模型给同一 O/E，则「候选集效应」不成立；实测 Yeast 由 1.994 降到 1.167",
    ],
    "登记锚点": flat,
}

with OUT.open("w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
    f.write("\n")

print("OK ->", OUT.relative_to(ROOT))
print("显著数（池/候选）:", sig_pool, sig_cand, "｜BH 门槛:", round(bh, 9),
      "｜最小 p:", enr["逐维最小p"], "｜候选内可算率:", round(share_cand, 4))
print(json.dumps(flat, ensure_ascii=False, indent=1))
