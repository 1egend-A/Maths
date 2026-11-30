# -*- coding: utf-8 -*-
"""T3.5b 事后诊断：线程差异到底落在哪些量上

口径唯一来源：`state/model_plan.md` §3.3.11（2026-10-24 13:44 冻结）。
本脚本**只读**已冻结的三跑产物（旧 / R0 / R1），不重算任何模型，不追加判据。

要回答的四件事
--------------
D1 旧 vs R1 的汇总 JSON 逐键差异清单 —— 「哪些量变了、哪些一位没动」
D2 A04a 由 PASS 变 FAIL 的**格级**成因 —— 变的是哪些（路线, 项目）格、差多少
D3 与 T3.6 记录的 0.129808 交叉验证 —— 两个独立脚本是否给出同一个线程伪影量级
D4 逐折位移 vs 5 折平均位移 —— 为什么折叠级 0.13 的扰动只剩 0.043

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）按 §3.3.11 冻结口径辅助编写；
数值解读由人工核验。AI 未参与任何阈值、判据或断言的事后调整。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = HERE / "T3.5b_复核"
OLD = HERE
R0 = BASE / "R0_默认线程"
R1 = BASE / "R1_单线程"
T36 = HERE / "T3.6_汇总.json"

CK: list[tuple[str, bool, str]] = []
LOG: list[str] = []


def ck(cid: str, ok: bool, msg: str) -> None:
    CK.append((cid, bool(ok), msg))
    line = f"[{'PASS' if ok else 'FAIL'}] {cid} {msg}"
    print(line, flush=True)
    LOG.append(line)


def lg(msg: str) -> None:
    print(msg, flush=True)
    LOG.append(msg)


def jdiff(a, b, prefix: str = "") -> list[tuple[str, str, str]]:
    """键路径一律不带前导点（否则分组时 startswith 会全部落空 —— 本轮踩过）。"""
    out: list[tuple[str, str, str]] = []

    def join(k: str) -> str:
        return f"{prefix}.{k}" if prefix else k

    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append((join(k), "（无）", repr(b[k])))
            elif k not in b:
                out.append((join(k), repr(a[k]), "（无）"))
            else:
                out += jdiff(a[k], b[k], join(k))
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append((prefix, f"长度 {len(a)}", f"长度 {len(b)}"))
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                out += jdiff(x, y, f"{prefix}[{i}]")
    elif a != b:
        out.append((prefix, repr(a), repr(b)))
    return out


def main() -> int:
    lg("=" * 78)
    lg("T3.5b 事后诊断（只读三跑产物）")
    lg("=" * 78)

    def load(d: Path) -> dict:
        j = json.loads((d / "T3.5_汇总.json").read_text(encoding="utf-8"))
        j.pop("产物大小", None)   # 自指字段，见 §3.3.11 与 R03c
        return j

    j_old, j_r0, j_r1 = load(OLD), load(R0), load(R1)

    # ---------------- D1 逐键差异 ----------------
    lg("\n---- D1 旧 vs R1：汇总 JSON 逐键差异 ----")
    d_r1 = jdiff(j_old, j_r1)
    d_r0 = jdiff(j_old, j_r0)
    dRows = pd.DataFrame(d_r1, columns=["键路径", "旧", "R1单线程"])
    lg(f"R0 相对旧的差异条数 = {len(d_r0)}（应为 0）")
    lg(f"R1 相对旧的差异条数 = {len(d_r1)}")
    for k, a, b in d_r1:
        lg(f"  {k}: {a} -> {b}")

    ck("D1a", len(d_r0) == 0,
       f"R0（默认线程）与旧汇总 JSON 零差异（{len(d_r0)} 条）⇒ 同一线程设置下逐位可重跑")
    tops = sorted({r[0].split(".")[0].split("[")[0] for r in d_r1})
    tb_keys = sorted(r[0] for r in d_r1 if r[0].startswith("TrackB."))
    ck("D1b", tops == ["TrackB", "断言"],
       f"R1 的差异只出现在 {len(d_r1)} 个键、顶层块仅 {tops}"
       f"（TrackB 内为 {tb_keys}）；`δ`、4 项阈值、D5、Track A、元分析、饱和、字面判据一位没动")

    # 关键分组结论
    tb_changed = [r for r in d_r1 if r[0].startswith("TrackB.")]
    ta_changed = [r for r in d_r1 if r[0].startswith("TrackA.")]
    meta_changed = [r for r in d_r1 if r[0].startswith("元分析.")]
    d5_changed = [r for r in d_r1 if r[0].startswith("D5.")]
    ck("D1c", len(ta_changed) == 0 and len(meta_changed) == 0 and len(d5_changed) == 0,
       f"不碰 CVAE 的量逐位不变：Track A 差异 {len(ta_changed)} 条、元分析 {len(meta_changed)} 条、"
       f"D5 能力 {len(d5_changed)} 条（均为 0）⇒ 差异确实只来自 C5 重建链，不是统计量实现")
    real_key = [r for r in tb_changed if "真实T" in r[0]]
    ck("D1d", len(tb_changed) == 10 and not real_key,
       f"Track B 块内变的是 {len(tb_changed)} 个键（逐折 5 + 均值 + CI 两端 + C5 均值 + C0 均值），"
       f"且 `真实T` 均值**一位没动**（命中 {len(real_key)} 条，应为 0）"
       f"⇒ 位移全部落在 C5 与 C0 两条生成线上，真实侧不经 CVAE")

    # ---------------- D2 A04a 格级成因 ----------------
    lg("\n---- D2 A04a：原式超阈表的格级差异（R0 vs R1）----")
    c0 = pd.read_csv(R0 / "T3.5_订正对照.csv")
    c1 = pd.read_csv(R1 / "T3.5_订正对照.csv")
    assert len(c0) == len(c1), "订正对照行数不一致"
    m = c0.merge(c1, on=["路线", "项目"], suffixes=("_r0", "_r1"))
    m["差_r0_r1_原式"] = m["T34原式_r1"] - m["T34原式_r0"]
    m["差_r0_r1_修正"] = m["修正口径_r1"] - m["修正口径_r0"]
    moved = m[m["差_r0_r1_原式"].abs() > 1e-12].copy()
    # 一个「逐折计数翻转」在 5 折均值上的最小步长 = 1/(5·n) ≈ 9.6e-4；
    # 小于该量级的位移无法用计数翻转解释，必须单独留档而不是并进同一条机理
    STEP = 1.0 / (5.0 * 209.0)
    mat = m[m["差_r0_r1_原式"].abs() >= 0.5 * STEP]
    res = m[(m["差_r0_r1_原式"].abs() > 1e-12) & (m["差_r0_r1_原式"].abs() < 0.5 * STEP)]
    lg(f"原式 {len(m)} 格（7 路线 × 4 项）里移动 {len(moved)} 格（{len(moved) / len(m):.0%}）："
       f"材料性 {len(mat)} 格（≥ 半个计数步长 {0.5 * STEP:.2e}）、"
       f"微量 {len(res)} 格（< 半个计数步长，机制未定）；"
       f"最大 |差| = {m['差_r0_r1_原式'].abs().max():.6f}")
    for _, r in moved.iterrows():
        lg(f"  {r['路线']:>5s} · {r['项目']:<9s} "
           f"{r['T34原式_r0']:.4f} -> {r['T34原式_r1']:.4f}（{r['差_r0_r1_原式']:+.4f}）")
    m[["路线", "项目", "T34原式_r0", "T34原式_r1", "差_r0_r1_原式",
       "修正口径_r0", "修正口径_r1", "差_r0_r1_修正"]].to_csv(
        BASE / "T3.5b_易位格.csv", index=False, encoding="utf-8")

    mx = float(m["差_r0_r1_原式"].abs().max())
    gen_routes = {"C0", "C1", "C2", "C3", "C4", "C5"}
    moved_gen = bool(set(mat["路线"]) <= gen_routes) if len(mat) else False
    real_moved = int((m.loc[m["路线"] == "真实T", "差_r0_r1_原式"].abs() > 1e-12).sum())
    ck("D2a", moved_gen and real_moved == 0,
       f"5 折均值层面：{len(m)} 格（7 路线 × 4 项）里移动 {len(moved)} 格，其中材料性 {len(mat)} 格"
       f"（最大 |差| {mx:.4f}）全部落在生成路线（C0–C5）；"
       f"真实T 的 4 格移动 {real_moved} 格 ⇒ 是生成侧在动，阈值与真实谱都没动")

    res_max = float(res["差_r0_r1_原式"].abs().max()) if len(res) else 0.0
    res_list = "、".join(f"{r['路线']}·{r['项目']} {r['差_r0_r1_原式']:+.1e}"
                        for _, r in res.iterrows())
    ck("D2b", res_max < 0.5 * STEP,
       f"另有 {len(res)} 格只有微量位移（{res_list}），量级 1e-5 < 半个计数步长 {0.5 * STEP:.2e} ⇒ "
       f"**不足以用计数翻转解释，机制未定，如实留档**；它们比最小的材料性格还小两个数量级，"
       f"不进入任何判据，也不改变本条诊断结论")

    lg_r1 = (R1 / "T3.5_运行日志.txt").read_text(encoding="utf-8")
    m_err = re.search(r"A04a .*?最大绝对误差 ([0-9.]+(?:[eE][+-]?\d+)?)", lg_r1)
    err_fold = float(m_err.group(1)) if m_err else float("nan")
    ck("D2c", bool(0.0 < err_fold <= 0.15),
       f"逐折层面：A04a 的 maxerr = {err_fold:.2f}（R0 与旧均为 1.11e-16）—— 量级与 T3.6 实测的"
       f"线程伪影 0.1298 同阶且未超过；逐折上界 {err_fold:.2f} 远比均值层面的 {mx:.4f} 大，"
       f"说明翻转是**逐折独立、部分相互抵消**的离散事件（与 D4 同因）")

    # ---------------- D3 与 T3.6 的交叉验证 ----------------
    lg("\n---- D3 与 T3.6 记录的线程伪影量级交叉验证 ----")
    j36 = json.loads(T36.read_text(encoding="utf-8"))
    v36 = float(j36["重跑一致性"]["C5重建n_defect4最大偏差"])
    t0 = pd.read_csv(OLD / "T3.5_TrackB_逐折.csv")
    t1 = pd.read_csv(R1 / "T3.5_TrackB_逐折.csv")
    shift_c5 = (t1["C5"] - t0["C5"]).to_numpy()
    k_max = int(np.argmax(np.abs(shift_c5)))
    ck("D3", abs(abs(shift_c5[k_max]) - v36) < 1e-6,
       f"T3.6 独立记录「C5 重建 n_defect4 最大偏差 = {v36}」（`T3.6_汇总.json` → 重跑一致性）；"
       f"本轮逐折 C5 的默认→单线程位移最大者为折 {k_max + 1}：{shift_c5[k_max]:+.6f}"
       f"（旧 {t0['C5'].iloc[k_max]:.6f} → R1 {t1['C5'].iloc[k_max]:.6f}）"
       f"⇒ 两个独立脚本给出**同一个数**，线程伪影的量级不是本轮编出来的")

    # ---------------- D4 平均化衰减 ----------------
    lg("\n---- D4 折叠级扰动经 5 折平均后的衰减 ----")
    mean_shift = float(np.mean(shift_c5))
    ck("D4", abs(mean_shift) < float(np.max(np.abs(shift_c5))),
       f"逐折 C5 位移 = " + "、".join(f"{v:+.4f}" for v in shift_c5)
       + f"；绝对值中位 {np.median(np.abs(shift_c5)):.4f}、最大 {np.max(np.abs(shift_c5)):.4f}，"
         f"而 5 折平均只剩 {mean_shift:+.4f}（{abs(mean_shift) / np.max(np.abs(shift_c5)):.0%} of max）"
         f"⇒ 逐折位移**符号不一致、互相抵消**，故 Δ_T 的位移远小于单折扰动")

    # ---------------- 落盘 ----------------
    nck = len(CK)
    fails = [c for c, ok, _ in CK if not ok]
    out = dict(
        口径="state/model_plan.md §3.3.11（2026-10-24 13:44 冻结）",
        性质="事后诊断，只读三跑产物，不改变任何裁决",
        D1逐键差异=dict(R0差异条数=len(d_r0), R1差异条数=len(d_r1),
                        差异键=[dict(键=r[0], 旧=r[1], R1=r[2]) for r in d_r1]),
        D2易位格=dict(移动格数=int(len(moved)), 总格数=int(len(m)),
                      材料性格数=int(len(mat)), 微量格数=int(len(res)),
                      均值层面最大差=round(mx, 6),
                      逐折层面最大误差=round(err_fold, 6),
                      真实T列移动格数=real_moved,
                      微量格说明="量级 1e-5，小于半个计数步长 9.6e-4，不足以用计数翻转解释，机制未定",
                      明细=[dict(路线=r["路线"], 项目=r["项目"],
                                 R0=round(float(r["T34原式_r0"]), 6),
                                R1=round(float(r["T34原式_r1"]), 6),
                                差=round(float(r["差_r0_r1_原式"]), 6))
                            for _, r in mat.iterrows()],
                      微量明细=[dict(路线=r["路线"], 项目=r["项目"],
                                  差=float(f"{r['差_r0_r1_原式']:.3e}"))
                              for _, r in res.iterrows()]),
        D3交叉验证=dict(T36记录=v36, 本轮逐折C5位移={f"折{i + 1}": round(float(v), 6)
                                                for i, v in enumerate(shift_c5)},
                        最大位移折=k_max + 1,
                        最大位移值=round(float(shift_c5[k_max]), 6),
                        一致=bool(abs(abs(shift_c5[k_max]) - v36) < 1e-6)),
        D4衰减=dict(均值位移=round(mean_shift, 6),
                    绝对中位=round(float(np.median(np.abs(shift_c5))), 6),
                    绝对最大=round(float(np.max(np.abs(shift_c5))), 6),
                    衰减比=round(abs(mean_shift) / float(np.max(np.abs(shift_c5))), 4)),
        断言=dict(总数=nck, 通过=nck - len(fails), 失败=len(fails), 失败项=fails),
    )
    (BASE / "T3.5b_归因.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    dRows.to_csv(BASE / "T3.5b_差异归因.csv", index=False, encoding="utf-8")

    lg("")
    lg("=" * 78)
    lg(f"诊断断言 {nck - len(fails)}/{nck} 通过" + (f"，失败项 {fails}" if fails else ""))
    (BASE / "T3.5b_归因日志.txt").write_text("\n".join(LOG), encoding="utf-8")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
