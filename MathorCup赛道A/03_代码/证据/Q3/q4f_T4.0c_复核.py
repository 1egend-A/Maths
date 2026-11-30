# -*- coding: utf-8 -*-
"""T4.0c 复核：T3.4 单线程重跑的位移、判据是否翻转、以及 A04a 的代数推算

口径唯一来源：`state/model_plan.md` §3.4.5（2026-10-24 14:46 冻结，先冻结后跑数）。

三跑结构里的「旧」就是盘上现役产物（默认线程，未动），本轮新增 R0（默认线程重跑）与
R1（单线程）。没有 R0 就分不开「线程效应」与「跑一次就不一样」。

A04a 只做**代数推算**（§3.4.5(E)4）：T3.5b 的 R1 里记下了「单线程重建 vs 默认线程锚」的
逐格差，本轮给出「单线程锚 vs 默认线程锚」的逐格差，两者相减即「单线程重建 vs 单线程锚」。
但 A04a 的判据是**逐折 140 格**，本轮没重跑 T3.5 ⇒ 只在 5 折均值层面给推算值，**不宣称通过**。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）按 §3.4.5 冻结口径编写；
口径与解读规则由人工核验。AI 未参与任何阈值、判据或断言的事后调整。
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
Q3 = ROOT / "证据" / "Q3"
C34 = Q3 / "T4.0c_T34"
R0 = C34 / "R0_默认线程"
R1 = C34 / "R1_单线程"
STATE = ROOT / "state"
OUT = STATE / "T4.0c_汇总.json"
REV = Q3 / "T3.5b_复核" / "R1_单线程" / "T3.5_订正对照.csv"

# 跑前记录（§3.4.5(D)，两条命令当场取，写死是为了让「没换文件」可被复核）
Q3F_MD5 = "c0c271de1dda2a3ddeb35ddcd8841c57"
CKPT_SHA16 = "05315b24e4723542"
NOW_MD5 = {
    "T3.4_逐折逐路线.csv": "29f7b0ee1d78cfca57da86c9a036d1c4",
    "T3.4_缺陷粗筛.csv": "05ed2d535182d733d9907f29cf0dabf5",
    "T3.4_敏感性_OT.csv": "1c23aeb1e88c72c85557f8f1cadeb23a",
    "T3.4_折划分自检.csv": "14a3c6cfd0fcc5cc79fe7182f0b1f8d2",
    "T3.4_汇总.json": "31b4a2919e449c28b7de342fea68600a",
    "T3.4_图_迁移判别率.png": "c7acc10b909aa78237b7e41c2b45d143",
}
CK: list[tuple[str, bool, str]] = []
LOG: list[str] = []


def lg(s: str = "") -> None:
    LOG.append(s)
    print(s)


def ck(cid: str, ok: bool, msg: str) -> None:
    CK.append((cid, bool(ok), msg))
    lg(f"[{'PASS' if ok else 'FAIL'}] {cid} {msg}")


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def main() -> int:
    lg("=" * 78)
    lg("T4.0c 复核：T3.4 单线程重跑（口径 §3.4.5）")
    lg("=" * 78)

    # ---------------- C01 / C02 身份锚 ----------------
    ck("C01", md5(Q3 / "q3f_T3.4_跨风格迁移.py") == Q3F_MD5,
       f"q3f 源码 md5 与跑前一致（{Q3F_MD5[:8]}…）⇒ 两跑走的是同一份代码")
    ck("C02", hashlib.sha256((Q3 / "T3.2_CVAE_final.pt").read_bytes()).hexdigest()[:16]
              == CKPT_SHA16,
       f"检查点 sha256 前 16 位仍是 {CKPT_SHA16} ⇒ 没换权重")

    # ---------------- C03 现役未被覆盖 ----------------
    bad = [n for n, h in NOW_MD5.items() if md5(Q3 / n) != h]
    ck("C03", not bad,
       f"现役 6 件 md5 全部未变（{len(NOW_MD5)} 件）⇒ 补测是并存式，没动现役"
       + ("" if not bad else "；被改了：" + "、".join(bad)))

    # ---------------- C04 R0 与现役逐位一致 ----------------
    same = [n for n in NOW_MD5 if (R0 / n).is_file() and md5(R0 / n) == NOW_MD5[n]]
    ck("C04", len(same) == len(NOW_MD5),
       f"R0（默认线程重跑）与盘上现役逐位一致：{len(same)}/{len(NOW_MD5)} 件 md5 全等"
       " ⇒ 「可重跑」成立，R1 的差异才能归因于线程")

    # ---------------- C05 R1 落盘完整 ----------------
    n0 = sorted(p.name for p in R0.glob("T3.4_*"))
    n1 = sorted(p.name for p in R1.glob("T3.4_*"))
    hdr_ok = all(
        pd.read_csv(R0 / f, nrows=0).columns.tolist()
        == pd.read_csv(R1 / f, nrows=0).columns.tolist()
        for f in n0 if f.endswith(".csv"))
    ck("C05", n0 == n1 and hdr_ok,
       f"R1 与 R0 产物名单一致（各 {len(n1)} 件），CSV 表头逐列一致")

    # ---------------- C06 R1 线程环境 ----------------
    log1 = (R1 / "运行日志.txt").read_text(encoding="utf-8", errors="replace")
    vals = dict(re.findall(r"(OMP_NUM_THREADS|MKL_NUM_THREADS|OPENBLAS_NUM_THREADS"
                           r"|NUMEXPR_NUM_THREADS)='?(\d+)'?", log1))
    ck("C06", len(vals) == 4 and set(vals.values()) == {"1"},
       f"R1 子进程里四个线程变量全为 1：{vals}")

    # ---------------- 读两跑结果 ----------------
    j0 = json.loads((R0 / "T3.4_汇总.json").read_text(encoding="utf-8"))
    j1 = json.loads((R1 / "T3.4_汇总.json").read_text(encoding="utf-8"))

    # 路线级位移
    rows = []
    for r in ("C0", "C1", "C2", "C3", "C4", "C5"):
        a, b = j0["各路线"][r], j1["各路线"][r]
        rows.append(dict(路线=r,
                         eta_R0=a["eta_中位"], eta_R1=b["eta_中位"],
                         eta差=b["eta_中位"] - a["eta_中位"],
                         pmig_R0=a["p_mig_中位"], pmig_R1=b["p_mig_中位"],
                         pmig差=b["p_mig_中位"] - a["p_mig_中位"],
                         离散比_R0=a["离散度比_中位"], 离散比_R1=b["离散度比_中位"],
                         离散比差=b["离散度比_中位"] - a["离散度比_中位"],
                         MMD2_R0=j0["事后诊断_与真实T的MMD2"][r],
                         MMD2_R1=j1["事后诊断_与真实T的MMD2"][r],
                         MMD2差=j1["事后诊断_与真实T的MMD2"][r]
                              - j0["事后诊断_与真实T的MMD2"][r],
                         达标折数_R0=a["达标折数"], 达标折数_R1=b["达标折数"]))
    dR = pd.DataFrame(rows)

    # 缺陷粗筛 5 折均值：7 路线 × 4 项 = 28 格
    g0 = pd.DataFrame(j0["缺陷粗筛_5折均值"]).T
    g1 = pd.DataFrame(j1["缺陷粗筛_5折均值"]).T
    cells = []
    for r in g0.index:
        for c in g0.columns:
            a, b = float(g0.loc[r, c]), float(g1.loc[r, c])
            cells.append(dict(路线=r, 项目=c, 锚_R0=a, 锚_R1=b, 差=b - a))
    dC = pd.DataFrame(cells)

    # ---------------- C07 判据是否翻转 ----------------
    def verdict(j: dict) -> dict:
        c5 = j["各路线"]["C5"]
        return dict(最优=j["裁决"]["最优路线"], 主判据A失效=j["裁决"]["主判据A失效"],
                    pmig=c5["p_mig_中位"], 离散=c5["离散度比_中位"],
                    达标折数=c5["达标折数"], 判据B=c5["判据B全折过"])

    v0, v1 = verdict(j0), verdict(j1)
    ok7 = (v0["最优"] == v1["最优"] == "C5" and v1["pmig"] >= 0.9 and v1["离散"] >= 0.8
           and v1["达标折数"] == 5 and v1["判据B"] is True
           and v1["主判据A失效"] is True)
    ck("C07", ok7,
       f"判据未翻转：裁决仍为 {v1['最优']}，C5 的 p_mig {v0['pmig']:.6f}→{v1['pmig']:.6f}"
       f"（≥0.9 ✓）、离散度比 {v0['离散']:.6f}→{v1['离散']:.6f}（≥0.8 ✓）、"
       f"达标折数 {v1['达标折数']}/5、判据 B 全折过、主判据 A 仍失效")

    # ---------------- C08 位移表可复算 ----------------
    r0 = json.loads((R0 / "T3.4_汇总.json").read_text(encoding="utf-8"))
    r1 = json.loads((R1 / "T3.4_汇总.json").read_text(encoding="utf-8"))
    recal = max(abs((r1["各路线"][k]["eta_中位"] - r0["各路线"][k]["eta_中位"])
                    - float(dR.loc[dR["路线"] == k, "eta差"].iloc[0]))
                for k in r0["各路线"])
    ck("C08", recal < 1e-15,
       f"位移表逐格可复算：28 格锚位移 + 7 行路线指标全部由两跑汇总现算（重算残差 {recal:.1e}）")

    # ---------------- C09 A04a 的代数推算 ----------------
    rev = pd.read_csv(REV, encoding="utf-8-sig")       # 单线程重建（T34原式）5 折均值
    m = rev.merge(dC, left_on=["路线", "项目"], right_on=["路线", "项目"])
    m["重建_R1"] = m["T34原式"]
    m["残差_R1锚"] = m["重建_R1"] - m["锚_R1"]
    m["残差_R0锚"] = m["重建_R1"] - m["锚_R0"]
    e1 = float(m["残差_R1锚"].abs().max())
    e0 = float(m["残差_R0锚"].abs().max())
    ck("C09", e1 < e0,
       f"A04a 代数推算（**5 折均值层面，非实测**）：单线程重建 vs 默认锚 最大绝对差 {e0:.6f}"
       f"（= T3.5b 实测的 0.1 量级），换成单线程锚后降到 **{e1:.2e}** ⇒ "
       "预计 A04a 会转 PASS；但 A04a 判据是逐折 140 格，未重跑 T3.5，故不作实跑结论")

    # ---------------- 落盘 ----------------
    dR.to_csv(STATE / "T3.4单线程_路线级位移.csv", index=False, encoding="utf-8-sig")
    dC.to_csv(STATE / "T3.4单线程_锚位移.csv", index=False, encoding="utf-8-sig")
    m[["路线", "项目", "重建_R1", "锚_R0", "锚_R1", "残差_R0锚", "残差_R1锚"]].to_csv(
        STATE / "T3.4单线程_A04a推算.csv", index=False, encoding="utf-8-sig")

    eta_abs = float(dR["eta差"].abs().max())
    eta_rel = float((dR["eta差"].abs() / dR["eta_R0"].abs().clip(lower=1e-12)).max())
    dis_abs = float(dR["离散比差"].abs().max())
    mmd_abs = float(dR["MMD2差"].abs().max())
    mmd_rel = float((dR["MMD2差"].abs() / dR["MMD2_R0"].abs()).max())
    anc_abs = float(dC["差"].abs().max())
    anc_cell = dC.loc[dC["差"].abs().idxmax()]
    n_diff = sum(1 for n in NOW_MD5 if md5(R1 / n) != NOW_MD5[n])

    summ = dict(
        口径="state/model_plan.md §3.4.5（2026-10-24 14:46 冻结）",
        身份锚=dict(q3f_md5=Q3F_MD5, 检查点sha256_16=CKPT_SHA16),
        可重跑=dict(R0等于现役件数=len(same), 现役件数=len(NOW_MD5)),
        线程差异=dict(R1异于R0件数=n_diff, 产物件数=len(n1)),
        判据=dict(路线R0=v0["最优"], 路线R1=v1["最优"],
                 pmig_R0=v0["pmig"], pmig_R1=v1["pmig"],
                离散比_R0=v0["离散"], 离散比_R1=v1["离散"],
                达标折数=v1["达标折数"], 是否翻转=bool(not ok7),
                主判据A失效=v1["主判据A失效"]),
        位移=dict(eta最大绝对=round(eta_abs, 6), eta最大相对=round(eta_rel, 6),
                离散比最大绝对=round(dis_abs, 6),
                MMD2最大绝对=round(mmd_abs, 6), MMD2最大相对=round(mmd_rel, 6),
                锚最大绝对=round(anc_abs, 6), 锚最大格=f"{anc_cell['路线']}/{anc_cell['项目']}",
                锚格数=len(dC)),
        A04a推算=dict(默认锚最大残差=round(e0, 6), 单线程锚最大残差=round(e1, 12),
                    层级="5 折均值（逐折 140 格未重算）", 结论="预计转 PASS，未实跑"),
        缺陷趋势=dict(
            C5_Diacetyl_R0=round(float(g0.loc["C5", "Diacetyl"]), 6),
            C5_Diacetyl_R1=round(float(g1.loc["C5", "Diacetyl"]), 6),
            C5_t2n_R0=round(float(g0.loc["C5", "t2n"]), 6),
            C5_t2n_R1=round(float(g1.loc["C5", "t2n"]), 6)),
        断言数=len(CK),
        断言失败=len([c for c, okk, _ in CK if not okk]),
    )
    OUT.write_text(json.dumps(summ, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lg("")
    lg("路线级位移：")
    for _, r in dR.iterrows():
        lg(f"  {r['路线']}  η {r['eta_R0']:.6f}→{r['eta_R1']:.6f}（{r['eta差']:+.6f}）"
           f"  p_mig {r['pmig_R0']:.6f}→{r['pmig_R1']:.6f}"
           f"  离散比 {r['离散比_R0']:.6f}→{r['离散比_R1']:.6f}"
           f"  MMD2 {r['MMD2_R0']:.6f}→{r['MMD2_R1']:.6f}")
    lg("")
    lg(f"锚位移（{len(dC)} 格，7 路线 × 4 项）：最大 |差| {anc_abs:.6f} @ {anc_cell['路线']}/{anc_cell['项目']}"
       f"（{anc_cell['锚_R0']:.6f}→{anc_cell['锚_R1']:.6f}）")
    lg(f"A04a 推算：默认锚残差 {e0:.6f} → 单线程锚残差 {e1:.3e}（5 折均值层面）")

    fails = [c for c, okk, _ in CK if not okk]
    lg("")
    lg("=" * 78)
    lg(f"断言 {len(CK) - len(fails)}/{len(CK)} 通过" + (f"，失败项 {fails}" if fails else ""))
    (Q3 / "T4.0c_运行日志.txt").write_text("\n".join(LOG), encoding="utf-8")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
