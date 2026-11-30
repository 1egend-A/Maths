# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""q4v · 把 problem.md v1.3 → v1.4 的数字更正登记进 runbook.cross_stage_facts

`state/problem.md` 末尾的会签声明写着：「本文件自签署起即为 S1 的冻结产物，
后续变更须记入 `runbook.cross_stage_facts` 的 `changed` 字段」。
v1.4 只改了一个数字（≥4 档 0.24% → 0.232%），本脚本负责把它落进 runbook。

幂等：以 `key` 定位，用 `at` 判重 —— 重复跑不增条、不改内容。
安全：
  * 改写前断言 runbook.json 能被 `json.dumps(indent=2) + "\\n"` 逐字节复现
    （不能复现就说明文件被手工排过版，脚本拒绝改写、转为人工处置）；
  * 写前留备份 `.runbook.json.bak_<时间戳>`；
  * 写后 reload 校验：条数、key 唯一、value 与源产物一致。

证据链：`证据/Q1/q4u_复核分级分布.json`（两条独立路径逐档一致，≥4 档 = 29 格）。
"""
import json
import shutil
from datetime import datetime
from pathlib import Path


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "state" / "runbook.json").is_file():
            return up
    raise SystemExit("找不到比赛目录（缺 state/runbook.json）")


COMP = _find_comp_dir()
RUNBOOK = COMP / "state" / "runbook.json"
FACT_JSON = COMP / "证据" / "Q1" / "q4u_复核分级分布.json"

AT = "2026-10-25T09:44:00+08:00"
KEY = "grade4plus_share"

dump = lambda o: json.dumps(o, ensure_ascii=False, indent=2) + "\n"


# ---------------------------------------------------------------- 取真值
fact = json.loads(FACT_JSON.read_text(encoding="utf-8"))
share = float(fact["待改数字"]["实测_比例"])
cnt = fact["分级分布"]["各档格数"]
ge4 = int(fact["分级分布"]["档4及以上格数"])
n_cell = int(fact["分级分布"]["样本格数"])

assert abs(share - ge4 / n_cell) < 1e-12, f"占比与格数不符：{share} vs {ge4}/{n_cell}"
assert ge4 == 29 and n_cell == 12500, f"格数变了：{ge4}/{n_cell}"
print(f"[源] {FACT_JSON.name}: ≥4 档 {ge4}/{n_cell} = {share}")

# ---------------------------------------------------------------- 读 + 可行性断言
raw = RUNBOOK.read_text(encoding="utf-8")
d = json.loads(raw)
if dump(d) != raw:
    print("[FATAL] runbook.json 不能被 indent=2 + 换行逐字节复现，拒绝改写。")
    raise SystemExit(2)

facts = d["cross_stage_facts"]
keys = [f["key"] for f in facts]
print(f"[旧] cross_stage_facts {len(facts)} 条：{keys}")

NEW_CHANGE = {
    "from": "0.24%（problem.md v1.3 §六·一 原文）",
    "to": f"0.232%（{ge4}/{n_cell} 格；problem.md v1.4）",
    "at": AT,
    "why": (
        "原值误写，偏高 0.008 个百分点。从 4.csv 按方案 III（k* = 1.073483）重建，"
        "与从 证据/Q1/零信息基线.csv 的档0..档6 列求和，两条独立路径逐档完全一致："
        + " / ".join(f"档{k} {cnt[f'档{k}']}" for k in range(7))
        + f"，≥4 档合计 {ge4}。结论与判据均不变（0–2 覆盖 97.3%、须加报三分类准确率）。"
        "证据：证据/Q1/q4u_复核分级分布.json（16 条断言 + 3 条阴性对照）"
    ),
}

if KEY in keys:
    ent = facts[keys.index(KEY)]
    print(f"[查] 已存在 {KEY}，value={ent['value']!r}，changed {len(ent['changed'])} 条")
    if abs(float(ent["value"]) - share) > 1e-12:
        print(f"[FATAL] 既有 value={ent['value']} 与源产物 {share} 不符，拒绝覆盖（先查清谁改的）")
        raise SystemExit(3)
    if any(c.get("at") == AT for c in ent["changed"]):
        print(f"[幂等] changed 里已有 at={AT} 的条目，不重复追加")
        raise SystemExit(0)
    ent["changed"].append(NEW_CHANGE)
    act = "追加 changed"
else:
    facts.insert(0, {
        "key": KEY,
        "value": share,
        "locked_at": "SY-1",
        "source": "S1",
        "changed": [NEW_CHANGE],
    })
    act = "新建 fact"

# ---------------------------------------------------------------- 写
bak = RUNBOOK.with_name(f".runbook.json.bak_{datetime.now():%Y%m%d_%H%M%S}")
shutil.copy2(RUNBOOK, bak)
RUNBOOK.write_text(dump(d), encoding="utf-8")
print(f"[写] {act}；备份 {bak.name}")

# ---------------------------------------------------------------- 写后校验
d2 = json.loads(RUNBOOK.read_text(encoding="utf-8"))
f2 = d2["cross_stage_facts"]
k2 = [x["key"] for x in f2]
assert len(k2) == len(set(k2)), f"key 重复：{k2}"
assert len(f2) == len(facts), f"条数不符：{len(f2)} vs {len(facts)}"
ent2 = f2[k2.index(KEY)]
assert abs(float(ent2["value"]) - share) < 1e-12, "写后 value 与源不符"
assert any(c.get("at") == AT for c in ent2["changed"]), "写后找不到本次 changed 条目"
assert dump(d2) == RUNBOOK.read_text(encoding="utf-8"), "写后不能逐字节复现"
print(f"[验] {len(f2)} 条，key 唯一，{KEY} = {ent2['value']}，changed {len(ent2['changed'])} 条")
print(f"[验] cross_stage_facts 现有 key：{k2}")
