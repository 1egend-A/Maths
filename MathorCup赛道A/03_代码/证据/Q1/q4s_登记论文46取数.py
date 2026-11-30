# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""
q4s · 登记 4.6 节要引的 17 条新锚点（来自 q1j_化学可解释 + 阴性对照）

为什么新立条目：
  * 骨架 4.6 要求报「六条全折入选通路各自的系数与入选列内排名」，这些量此前
    只活在产物里（q1j 的 通路核验 列表），护照里没有；
  * 「Top-5 一半不是化合物」的分母（250 个位置）与两个通用预测子的维数也没有；
  * 阴性对照的两个读数（2/10、0 条）必须能被正文引用，否则「判据有判别力」
    这句话没有可核对的落点。

复用（不另立 id）：
  * `q1_chem_x4vg_w` / `q1_chem_path_ok` / `q1_chem_l1_ok` / `q1_chem_full_folds`
    / `q1_chem_noncompound` 既有；
  * X4VG 的排名复用 `q1_chem_x4vg_rank`，只把 display 从「第2」改成「2/89」
    ——同一量不许两个 id，改成「名次/入选列数」是为了让分母也进对账面。
  * `q1_chem_noncompound` 的 display 从「53.2%」改成「0.532」——正文按小数写，
    否则反向校核会把「53.2」判成未登记（与 q4o 改 q1_grade_share_* 同一处理）。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NUMBERS = ROOT / "state" / "numbers.json"
SRC = "证据/Q1/论文4取数.json"
GEN = "python 证据/Q1/q4n_论文4取数.py"
AT = "2026-10-25T09:35:54+08:00"

# (id, 锚点键, display, meaning)  —— display 由锚点现算的在 main 里拼
WSPEC = [
    ("q4_chem_w_acetic", "acetic", "乙酸对 acetic 维的平均系数（25 折全入选）"),
    ("q4_chem_w_lactic", "lactic", "乳酸对 lactic 维的平均系数"),
    ("q4_chem_w_ethac", "A_esters_ethac", "乙酸乙酯对 A_esters_ethac 维的平均系数"),
    ("q4_chem_w_isoaa", "A_esters_isoaa", "乙酸异戊酯对 A_esters_isoaa 维的平均系数"),
    ("q4_chem_w_citronellol", "A_hops_citrus", "香茅醇对 A_hops_citrus 维的平均系数"),
]
RSPEC = [
    ("q4_chem_rank_acetic", "acetic", "乙酸系数在 acetic 维入选列内的排名/入选列数"),
    ("q4_chem_rank_lactic", "lactic", "乳酸系数在 lactic 维入选列内的排名/入选列数"),
    ("q4_chem_rank_ethac", "A_esters_ethac", "乙酸乙酯系数在入选列内的排名/入选列数"),
    ("q4_chem_rank_isoaa", "A_esters_isoaa", "乙酸异戊酯系数在入选列内的排名/入选列数"),
    ("q4_chem_rank_citronellol", "A_hops_citrus", "香茅醇系数在入选列内的排名/入选列数"),
]
SPEC = [
    ("q4_chem_w_diacetyl", "chem_diac_w", "\u22120.0033", "2,3-丁二酮对 diacetyl 维的平均系数（方向与化学预期相反）"),
    ("q4_chem_dms_folds", "dms_folds", "2", "dms↔DMS 在 25 折中被选进模型的折数"),
    ("q4_chem_top5_slots", "chem_top5_slots", "250", "50 维 Top-5 的位置总数（构成分析的基数）"),
    ("q4_chem_top5_compound", "chem_top5_compound", "117", "Top-5 位置中可核验为具体化合物的个数"),
    ("q4_chem_top5_unit", "chem_top5_unit", "49", "Top-5 位置中带单位指标（.mg.L./.g.L./.EBC./.v.v.）的个数"),
    ("q4_chem_top5_overall", "chem_top5_overall", "84", "Top-5 位置中整体指标（pH/kcalperc/bitterness 等）的个数"),
    ("q4_chem_kcal_dims", "chem_kcal_dims", "38", "kcalperc 进入 Top-5 的感官维数（通用预测子）"),
    ("q4_chem_ph_dims", "chem_ph_dims", "35", "pH 进入 Top-5 的感官维数（通用预测子）"),
    ("q4_chem_generic_slots", "chem_generic_slots", "73", "两个通用预测子合计占据的 Top-5 位置数"),
    ("q4_chem_generic_share", "chem_generic_share", "0.292", "两个通用预测子占 250 个位置的比例"),
    ("q4_chem_neg_path_ok", "chem_neg_path_ok", "2/10", "阴性对照（逐维打乱 y）下方向符合的通路数"),
    ("q4_chem_neg_full_folds", "chem_neg_full_folds", "0", "阴性对照下 25 折全入选的通路数（真实为 6）"),
    ("q4_chem_folds_total", "chem_folds_total", "25", "折总数（5 折 × 5 重复）"),
]

DISP_FIX = [
    ("q1_chem_x4vg_rank", None),      # 由锚点现算为 f"{rank}/{ncand}"
    ("q1_chem_noncompound", "0.532"),
]


def dump(d) -> str:
    return json.dumps(d, ensure_ascii=False, indent=2) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    raw = NUMBERS.read_text(encoding="utf-8")
    d = json.loads(raw)
    if dump(d) != raw:
        print("[FATAL] numbers.json 不能被 indent=2 + 换行逐字节复现，拒绝改写")
        return 1

    an = json.loads((ROOT / SRC).read_text(encoding="utf-8"))["登记锚点"]
    E = d["entries"]
    idx = {e["id"]: e for e in E}

    # 六条通路的系数与排名由锚点拼出来，不手抄
    plan = []
    for pid, key, meaning in WSPEC:
        v = float(an["chem_pos_w"][key])
        assert v > 0, f"{pid} 系数应为正：{v}"
        plan.append((pid, round(v, 6), f"+{abs(v):.4f}", meaning, f"chem_pos_w.{key}", "论文 4.6 节"))
    for pid, key, meaning in RSPEC:
        r = int(an["chem_pos_rank"][key])
        n = int(an["chem_pos_ncand"][key])
        assert 1 <= r <= n, f"{pid} 排名越界：{r}/{n}"
        plan.append((pid, r, f"{r}/{n}", meaning, f"chem_pos_rank.{key}", "论文 4.6 节"))
    for pid, key, disp, meaning in SPEC:
        v = an[key]
        plan.append((pid, v, disp, meaning, key, "论文 4.6 节"))

    added = fixed = 0
    for pid, val, disp, meaning, key, used in plan:
        if pid in idx:
            old = idx[pid]
            if float(old["value"]) != float(val):
                print(f"[FAIL] {pid} 已存在且值不同：{old['value']} vs {val} —— 不改既有条目")
                return 1
            if old.get("used_in") != [used]:
                print(f"  [FIX] {pid}: used_in {old.get('used_in')} → {[used]}")
                old["used_in"] = [used]
                fixed += 1
            continue
        E.append({
            "id": pid,
            "value": val,
            "display": disp,
            "meaning": meaning,
            "source_artifact": SRC,
            "json_path": "登记锚点." + key,
            "generated_by": GEN,
            "at": AT,
            "used_in": [used],
        })
        idx[pid] = E[-1]
        added += 1

    # X4VG 的排名：复用既有 id，只把 display 改成「名次/入选列数」
    r0, n0 = int(an["chem_pos_rank"]["X4vg"]), int(an["chem_pos_ncand"]["X4vg"])
    new_disp = f"{r0}/{n0}"
    for pid, nd in [(DISP_FIX[0][0], new_disp), (DISP_FIX[1][0], DISP_FIX[1][1])]:
        if pid not in idx:
            print(f"[FAIL] [DISP] 目标 id 不存在：{pid}")
            return 1
        if idx[pid].get("display") != nd:
            print(f"  [DISP] {pid}: {idx[pid].get('display')} → {nd}")
            idx[pid]["display"] = nd
            fixed += 1
    # 改 display 后必须仍能被正文写法复现
    for pid, nd in [(DISP_FIX[0][0], new_disp), (DISP_FIX[1][0], DISP_FIX[1][1])]:
        num = nd.split("/")[0]
        k = len(num.split(".")[1]) if "." in num else 0
        want = round(float(idx[pid]["value"]), k) if k else float(round(float(idx[pid]["value"])))
        assert abs(want - float(num)) < 5e-13, f"{pid} 改 display 后与 value 不符：{nd} vs {idx[pid]['value']}"

    if added == 0 and fixed == 0:
        print(f"[SKIP] {len(plan)} 条均已登记，无需写入")
        return 0
    if a.check:
        print(f"[CHECK] 待新增 {added} 条、修 {fixed} 处，未写盘")
        return 0

    n_before = len(E) - added
    fp = {e["id"]: e.get("value") for e in E}

    bak = NUMBERS.with_name(f".numbers.json.bak_{datetime.now():%Y%m%d_%H%M%S}")
    shutil.copy2(NUMBERS, bak)
    NUMBERS.write_text(dump(d), encoding="utf-8")

    d2 = json.loads(NUMBERS.read_text(encoding="utf-8"))
    E2 = d2["entries"]
    ids = [x["id"] for x in E2]
    assert len(ids) == len(set(ids)), "写后出现重复 id"
    assert len(E2) == n_before + added, f"条数异常 {len(E2)}"
    for x in E2:
        if x["id"] in fp and fp[x["id"]] is not None:
            assert x.get("value") == fp[x["id"]], f"{x['id']} 的 value 被改动"
    print(f"[WRITE] 新增 {added} 条、修 {fixed} 处，{n_before} → {len(E2)}，value 指纹一致，备份 {bak.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
