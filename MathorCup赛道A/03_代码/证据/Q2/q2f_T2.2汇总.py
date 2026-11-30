# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""T2.2 汇总：只读候选表，计算路径间 Jaccard、P3 锚点分布、218 vs 217 差异。

用法（必须用 hybrid-music 解释器，anaconda base 的 numpy ABI 不兼容）：
  python 证据/Q2/q2f_T2.2汇总.py
"""
import csv
import hashlib
import json
import os
import statistics
import sys
from collections import Counter

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
Q2 = os.path.join(BASE, "证据", "Q2")

CAND = {p: os.path.join(Q2, f"T2.2_候选表_{p}.csv") for p in ("218", "217", "227")}
P3D = os.path.join(Q2, "T2.2_P3_双阈值.csv")
P2D = os.path.join(Q2, "T2.2_P2诊断.csv")
OUT_J = os.path.join(Q2, "T2.2_路径Jaccard.csv")
OUT_S = os.path.join(Q2, "T2.2_汇总.json")

assertions = []


def check(name, ok, detail):
    assertions.append({"id": name, "ok": bool(ok), "detail": detail})
    print(f"  [{'OK' if ok else 'FAIL'}] {name}: {detail}")
    if not ok:
        raise AssertionError(name)


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def jac(a, b):
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return None
    return len(sa & sb) / len(sa | sb)


print("[1/3] 读候选表")
tbl = {}
for pool, path in CAND.items():
    rows = read_csv(path)
    tbl[pool] = rows
    check(f"T{pool} 候选表行数", len(rows) == 150, f"{len(rows)} 行（期望 150）")

# 按 (维序, 路径) 建索引
idx = {}
for pool, rows in tbl.items():
    d = {}
    for r in rows:
        d[(int(r["维序"]), r["路径"])] = r
    idx[pool] = d

dims = sorted({int(r["维序"]) for r in tbl["218"]})
check("维度数", len(dims) == 50, f"{len(dims)} 维")

print("[2/3] 读 P3 双阈值表")
p3rows = read_csv(P3D)
check("P3 双阈值行数", len(p3rows) == 100, f"{len(p3rows)} 行（50×2 池）")
p3idx = {(r["池"], int(r["维序"])): r for r in p3rows}


def top3(pool, v, path):
    """逻辑路径 -> Top-3 列表；未定义返回 None。P3q05 取自候选表 P3 行，P3q001 取自双阈值表。"""
    if path in ("P1", "P2"):
        r = idx[pool].get((v, path))
        if r is None or r["定义"] != "是":
            return None
        return [r["top1"], r["top2"], r["top3"]]
    if path == "P3q05":
        r = idx[pool].get((v, "P3"))
        if r is None or r["定义"] != "是":
            return None
        return [r["top1"], r["top2"], r["top3"]]
    if path == "P3q001":
        r = p3idx.get((pool, v))
        if r is None or r["q001可定义"] != "是":
            return None
        return [r["q001_top1"], r["q001_top2"], r["q001_top3"]]
    raise ValueError(path)


print("[2/3] 路径间 Jaccard")
jac_rows = []
PAIRS = [("P1", "P2"), ("P1", "P3q05"), ("P2", "P3q05"),
         ("P1", "P3q001"), ("P2", "P3q001"), ("P3q05", "P3q001")]
for pool in ("218", "217", "227"):
    for v in dims:
        for pa, pb in PAIRS:
            if pool == "227" and "P3" in (pa + pb):
                continue
            A = top3(pool, v, pa)
            B = top3(pool, v, pb)
            defined = A is not None and B is not None
            rec = {"池": pool, "维序": v, "维度": idx[pool][(v, "P1")]["维度"],
                   "路径A": pa, "路径B": pb, "定义": "是" if defined else "否",
                   "交集": "", "并集": "", "Jaccard": ""}
            if defined:
                inter = len(set(A) & set(B))
                union = len(set(A) | set(B))
                rec.update({"交集": inter, "并集": union, "Jaccard": round(inter / union, 6)})
            jac_rows.append(rec)

with open(OUT_J, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(jac_rows[0].keys()))
    w.writeheader()
    w.writerows(jac_rows)

summary = {}
for pool in ("218", "217", "227"):
    s = {}
    for pa, pb in PAIRS:
        if pool == "227" and "P3" in (pa + pb):
            continue
        vals = [r["Jaccard"] for r in jac_rows
                if r["池"] == pool and r["路径A"] == pa and r["路径B"] == pb
                and r["定义"] == "是"]
        ints = Counter(r["交集"] for r in jac_rows
                       if r["池"] == pool and r["路径A"] == pa and r["路径B"] == pb
                       and r["定义"] == "是")
        s[f"{pa}_vs_{pb}"] = {
            "n_defined": len(vals),
            "median": round(statistics.median(vals), 4) if vals else None,
            "mean": round(statistics.fmean(vals), 4) if vals else None,
            "intersection_dist": {str(k): int(v) for k, v in sorted(ints.items())},
        }
    summary[pool] = s

# 与全表重算一致性（Jaccard 定义式）
reok = True
for r in jac_rows:
    if r["定义"] != "是":
        continue
    A = set(top3(r["池"], r["维序"], r["路径A"]))
    B = set(top3(r["池"], r["维序"], r["路径B"]))
    reok &= abs(len(A & B) / len(A | B) - r["Jaccard"]) < 1e-9
check("A25 Jaccard 逐行可复算", reok, f"{sum(1 for r in jac_rows if r['定义']=='是')} 行一致")

print("[3/3] P3 锚点 / CO2 / 218-217 差异")
anchor = {}
for pool in ("218", "217"):
    pr = [r for r in p3rows if r["池"] == pool]
    anchor[pool] = {
        "q05_top1": dict(Counter(r["q05_top1"] for r in pr)),
        "q001_top1": dict(Counter(r["q001_top1"] for r in pr)),
        "q001_defined": sum(r["q001可定义"] == "是" for r in pr),
    }
check("A26 P3 锚点计数", all(sum(v["q05_top1"].values()) == 50 for v in anchor.values()),
      f"218 q05 首位分布 {anchor['218']['q05_top1']}")
check("A26 P3 锚点计数", all(sum(v["q001_top1"].values()) == 50 for v in anchor.values()),
      f"218 q001 首位分布 {anchor['218']['q001_top1']}")

# CO2 在 218 候选表中的槽位
co2 = {}
for path in ("P1", "P2", "P3q05", "P3q001"):
    n = 0
    tot = 0
    for v in dims:
        A = top3("218", v, path)
        if A is None:
            continue
        tot += 3
        n += sum(x == "Carbon dioxide" for x in A)
    co2[path] = {"slots": n, "total": tot}

# 218 vs 217 逐路径差异
diff = {}
for path in ("P1", "P2", "P3q05"):
    nd = []
    for v in dims:
        A = top3("218", v, path)
        B = top3("217", v, path)
        if A is None or B is None:
            continue
        if set(A) != set(B):
            nd.append(v)
    diff[path] = {"n_diff": len(nd), "dims": nd}

# ENet 非零中位（诊断表）
p2d = read_csv(P2D)
nz = {}
for pool in ("218", "217", "227"):
    vals = [int(r["非零个数"]) for r in p2d if r["池"] == pool and r["选择器"] == "ENet"]
    nz[pool] = {"median": statistics.median(vals), "min": min(vals), "max": max(vals),
                "n_lt3": sum(v < 3 for v in vals)}

out = {
    "schema": "mm-t22-summary@1",
    "method": "只读 T2.2 候选表与诊断表；Jaccard 基于每维 Top-3 集合（未定义维不计）",
    "jaccard": summary,
    "p3_anchor": anchor,
    "co2_slots_218": co2,
    "pool_218_vs_217_diff": diff,
    "enet_nonzero": nz,
    "assertions": assertions,
    "sources": {os.path.relpath(p, BASE): sha256(p) for p in
                list(CAND.values()) + [P3D, P2D]},
}
with open(OUT_S, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print("\n=== 汇总 ===")
print("Jaccard(218):", json.dumps(summary["218"], ensure_ascii=False))
print("Jaccard(227):", json.dumps(summary["227"], ensure_ascii=False))
print("P3 锚点 218:", json.dumps(anchor["218"], ensure_ascii=False))
print("CO2 槽位:", json.dumps(co2, ensure_ascii=False))
print("218 vs 217:", json.dumps(diff, ensure_ascii=False))
print("ENet 非零:", json.dumps(nz, ensure_ascii=False))
print(f"\n断言 {sum(a['ok'] for a in assertions)}/{len(assertions)} 通过")
print("产物:", OUT_J, OUT_S, sep="\n  ")
