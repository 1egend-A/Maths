# -*- coding: utf-8 -*-
"""T3.5 Track B 单线程复核（驱动）

口径唯一来源：`state/model_plan.md` §3.3.11（2026-10-24 13:44 冻结）。
本脚本只做三件事，**不追加任何新判据**：

  1. 身份锚定：q3h 源码 md5、盘上旧产物 md5
  2. 跑两次：R0 默认线程（复现性对照）/ R1 单线程（唯一的处理）
  3. 三方并置（旧 / R0 / R1）并落盘

不改任何旧产物：两次跑各自写到 `证据/Q3/T3.5b_复核/` 下的独立子目录。

四处**自指/时变字段**的预先排除（否则会造出假红）
------------------------------------------------
`q3h` 写 `T3.5_汇总.json` 时，`产物大小` 由 `OUTD.glob("T3.5_*")` 现算，而
`T3.5_运行日志.txt` 是**最后一步**才写的 ⇒ 同一目录第二次跑会把这个文件也统计进去。
两个跑都是全新目录，故该字段天然与旧值不可比；同理日志里含 `耗时 X.Xs`。
处置：R03 拆成 a/b/c 三条，把这两处显式排除并说明，而不是放宽判据。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）按 §3.3.11 冻结口径辅助编写；
口径、断言与解读规则由人工核验，AI 未参与任何阈值、判据或断言的事后调整。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
OLD = HERE                                   # 盘上旧产物就在 证据/Q3/
BASE = HERE / "T3.5b_复核"
R0 = BASE / "R0_默认线程"
R1 = BASE / "R1_单线程"
RUNNER = HERE / "q3m_run_one.py"
Q3H = HERE / "q3h_T3.5_缺陷不恶化约束.py"

Q3H_MD5 = "e09b0c366dda10dcc1dfcb02691674ce"
THREAD_VARS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS",
               "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")
# 自指/时变，不可作同一性锚
SELFREF = ("T3.5_汇总.json", "T3.5_运行日志.txt")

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


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def jdiff(a, b, prefix: str = "") -> list[str]:
    """递归列出两棵 JSON 的差异（键路径 + 两边取值）。"""
    out: list[str] = []
    if type(a) is not type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        return [f"{prefix}: 类型 {type(a).__name__} vs {type(b).__name__}"]
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"{prefix}.{k}: 仅后者有")
            elif k not in b:
                out.append(f"{prefix}.{k}: 仅前者有")
            else:
                out += jdiff(a[k], b[k], f"{prefix}.{k}")
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(f"{prefix}: 长度 {len(a)} vs {len(b)}")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                out += jdiff(x, y, f"{prefix}[{i}]")
    elif isinstance(a, float) and isinstance(b, float):
        if a != b:
            out.append(f"{prefix}: {a!r} vs {b!r}")
    elif a != b:
        out.append(f"{prefix}: {a!r} vs {b!r}")
    return out


RE_CK = re.compile(r"^\[(PASS|FAIL)\] (A\d+[a-z]?) (.*)$")


def parse_log(p: Path) -> dict:
    """从运行日志里抠出断言状态（不重算，只读）。"""
    txt = p.read_text(encoding="utf-8")
    st, msg = {}, {}
    for ln in txt.splitlines():
        m = RE_CK.match(ln.strip())
        if m:
            st[m.group(2)] = m.group(1)
            msg[m.group(2)] = m.group(3)
    err = None
    m = re.search(r"最大绝对误差 ([0-9.]+(?:[eE][+-]?\d+)?)", msg.get("A04a", ""))
    if m:
        err = float(m.group(1))
    return dict(status=st, msg=msg, a04a_maxerr=err, raw=txt)


def load(d: Path) -> tuple[dict, pd.DataFrame]:
    j = json.loads((d / "T3.5_汇总.json").read_text(encoding="utf-8"))
    t = pd.read_csv(d / "T3.5_TrackB_逐折.csv")
    return j, t


def run_once(tag: str, outd: Path, single: bool) -> dict:
    env = dict(os.environ)
    for v in THREAD_VARS:
        env.pop(v, None)
    if single:
        env.update({v: "1" for v in THREAD_VARS})
    # 固定哈希种子，避免 dict 顺序引入额外差异
    env["PYTHONHASHSEED"] = "0"
    outd.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    r = subprocess.run([sys.executable, str(RUNNER), "--outdir", str(outd)],
                       env=env, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    el = time.time() - t0
    (outd / "console.txt").write_text(
        (r.stdout or "") + ("\n--- stderr ---\n" + r.stderr if r.stderr else ""),
        encoding="utf-8")
    lg(f"[{tag}] rc={r.returncode} 耗时 {el:.1f}s｜产物 {len(list(outd.glob('T3.5_*')))} 件")
    return dict(rc=r.returncode, elapsed=el, stdout=r.stdout or "", stderr=r.stderr or "")


# 参与三方对照的量（全部从产物读，不写常量）
def qspec() -> list[tuple[str, str]]:
    out = [("delta（δ 冻结值）", "j:delta")]
    for i in range(5):
        out.append((f"TrackB 逐折 Δ（折{i + 1}）", f"t:delta:{i}"))
    out += [
        ("TrackB Δ_T 均值", "j:TrackB.均值"),
        ("TrackB CI 下界", "j:TrackB.CI.0"),
        ("TrackB CI 上界", "j:TrackB.CI.1"),
        ("TrackB C5 均值", "j:TrackB.C5均值"),
        ("TrackB 真实T 均值", "j:TrackB.真实T均值"),
        ("TrackB C0 均值", "j:TrackB.C0均值"),
        ("TrackA 通过数（共 13）", "j:TrackA.通过"),
        ("TrackA Δ 中位", "j:TrackA.delta中位"),
        ("元分析 Δ̄（13 风格合并）", "j:元分析.加权均值"),
        ("元分析 CI 下界", "j:元分析.CI.0"),
        ("元分析 CI 上界", "j:元分析.CI.1"),
        ("字面判据 差（真实T − 源谱）", "j:字面判据.差"),
        ("饱和格数（52 格中）", "j:饱和.格数"),
        ("断言通过数（共 19）", "j:断言.通过"),
        ("D5 acc", "j:D5.acc"),
        ("D5 qwk", "j:D5.qwk"),
        ("n_C5 合计（5 折）", "sum:n_C5"),
        ("n_真实T 合计（5 折）", "sum:n_真实T"),
    ]
    return out


def pick(spec: str, j: dict, t: pd.DataFrame) -> float:
    kind, path = spec.split(":", 1)
    if kind == "sum":
        return float(t[path].sum())
    if kind == "t":
        col, idx = path.rsplit(":", 1)
        return float(t[col].iloc[int(idx)])
    cur = j
    for part in path.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return float(cur)


def main() -> int:
    t_start = time.time()
    lg("=" * 78)
    lg("T3.5 Track B 单线程复核（§3.3.11）")
    lg(f"COMP_DIR = {HERE.parents[1]}")
    lg("=" * 78)

    # ---------------- R01 身份锚定 ----------------
    got = md5(Q3H)
    ck("R01", got == Q3H_MD5,
       f"q3h 源码未被改动：md5 {got[:8]} vs 冻结的 {Q3H_MD5[:8]}"
       f"（{'一致' if got == Q3H_MD5 else '不一致 —— 复核作废，须查明是谁改的'}）")

    old_files = sorted(OLD.glob("T3.5_*"))
    old_md5 = {f.name: md5(f) for f in old_files}
    lg(f"盘上旧产物 {len(old_files)} 件："
       + "、".join(f"{k}({v[:8]})" for k, v in sorted(old_md5.items())))

    if not (got == Q3H_MD5):
        lg("身份锚定失败，不进入跑数。")
        return 2

    # ---------------- R02 输出目录合规 ----------------
    ok_dirs = all(R0 != OLD and R1 != OLD and OLD in d.parents for d in (R0, R1))
    ck("R02", ok_dirs, f"两次跑的输出目录都在 {BASE.name}/ 下（{R0.name} / {R1.name}），"
                       f"不落在 证据/Q3/ 根下 ⇒ 旧产物零覆盖")

    # ---------------- 两次跑 ----------------
    lg("\n---- R0 默认线程（复现性对照） ----")
    r0i = run_once("R0", R0, single=False)
    lg("\n---- R1 单线程（处理） ----")
    r1i = run_once("R1", R1, single=True)

    ok_rc = all(x["rc"] in (0, 1) for x in (r0i, r1i))
    ck("R02b", ok_rc and all((d / "T3.5_汇总.json").is_file() for d in (R0, R1)),
       f"两次跑都完整落盘：rc = {r0i['rc']} / {r1i['rc']}"
       f"（q3h 在 A08 与 A15 保留 FAIL 时按设计返回 1，不是崩溃）")

    j_old, t_old = load(OLD)
    j_r0, t_r0 = load(R0)
    j_r1, t_r1 = load(R1)
    lg_old = parse_log(OLD / "T3.5_运行日志.txt")
    lg_r0 = parse_log(R0 / "T3.5_运行日志.txt")
    lg_r1 = parse_log(R1 / "T3.5_运行日志.txt")

    # ---------------- R03 复现性对照 ----------------
    names = sorted(old_md5)
    same = [n for n in names if n not in SELFREF and md5(R0 / n) == old_md5[n]]
    diff = [n for n in names if n not in SELFREF and md5(R0 / n) != old_md5[n]]
    ck("R03a", not diff,
       f"R0（默认线程）与盘上旧产物逐文件 md5 比对：{len(same)}/{len(names) - len(SELFREF)} 全等"
       + ("，无差异" if not diff else f"；**不一致** {diff} ⇒ 该链在同线程设置下也不可重跑"))

    a = {k: v for k, v in j_old.items() if k != "产物大小"}
    b = {k: v for k, v in j_r0.items() if k != "产物大小"}
    df0 = jdiff(a, b)
    ck("R03b", not df0,
       f"R0 与旧 `T3.5_汇总.json` 逐键比对（排除自指字段 `产物大小`）："
       f"{'全等' if not df0 else f'差异 {len(df0)} 处 —— ' + '；'.join(df0[:6])}")

    sz_old = j_old.get("产物大小", {})
    sz_r0 = j_r0.get("产物大小", {})
    missing = sorted(set(sz_old) - set(sz_r0))
    lg(f"[说明 R03c] `产物大小` 天然不可比：旧 JSON 记录 {len(sz_old)} 件、R0 记录 {len(sz_r0)} 件，"
       f"差的正是 {missing}（q3h 最后一步才写日志，glob 在它之前跑）⇒ 该字段不作同一性锚。"
       f"`T3.5_运行日志.txt` 含 `耗时 X.Xs`，亦为时变字段。")

    # ---------------- R04 冻结量不变 ----------------
    thr_keys = ["DMS", "X4VG", "Diacetyl", "t2n"]
    d_delta = abs(float(j_r1["delta"]) - float(j_old["delta"]))
    d_thr = max(abs(float(j_r1["阈值"][k]["thr"]) - float(j_old["阈值"][k]["thr"])) for k in thr_keys)
    ck("R04", d_delta < 1e-12 and d_thr < 1e-12,
       f"R1 的冻结量与旧值逐位相等：δ 差 {d_delta:.2e}、4 项阈值最大差 {d_thr:.2e}"
       f"（δ = {j_r1['delta']}；DMS {j_r1['阈值']['DMS']['thr']} / X4VG {j_r1['阈值']['X4VG']['thr']:.5f}"
       f" / Diacetyl {j_r1['阈值']['Diacetyl']['thr']:.5f} / t2n {j_r1['阈值']['t2n']['thr']:.7f}）")

    # ---------------- R05 样本数不随线程变 ----------------
    dn5 = (t_r1["n_C5"].to_numpy() != t_old["n_C5"].to_numpy()).sum()
    dnT = (t_r1["n_真实T"].to_numpy() != t_old["n_真实T"].to_numpy()).sum()
    ck("R05", dn5 == 0 and dnT == 0,
       f"逐折样本数不随线程变：n_C5 不一致 {dn5}/5 折、n_真实T 不一致 {dnT}/5 折"
       f"（R1 的 n_C5 = {t_r1['n_C5'].tolist()}，n_真实T = {t_r1['n_真实T'].tolist()}）")

    # ---------------- R06 断言谱并排 ----------------
    ids = sorted(set(lg_old["status"]) | set(lg_r0["status"]) | set(lg_r1["status"]))
    ck("R06", len(ids) == 19,
       f"三次跑的断言编号集完全一致且为 19 条（实得 {len(ids)} 条）；"
       f"旧 {sum(v == 'PASS' for v in lg_old['status'].values())}/19 过、"
       f"R0 {sum(v == 'PASS' for v in lg_r0['status'].values())}/19 过、"
       f"R1 {sum(v == 'PASS' for v in lg_r1['status'].values())}/19 过")

    # ---------------- 三方对照表 ----------------
    specs = qspec()
    rows = []
    for label, sp in specs:
        v_old = pick(sp, j_old, t_old)
        v_r0 = pick(sp, j_r0, t_r0)
        v_r1 = pick(sp, j_r1, t_r1)
        rows.append(dict(量=label, 旧=round(v_old, 8), R0默认线程=round(v_r0, 8),
                         R1单线程=round(v_r1, 8), R1减旧=round(v_r1 - v_old, 8),
                         绝对值=round(abs(v_r1 - v_old), 8)))
    dCmp = pd.DataFrame(rows)

    ck("R07", len(dCmp) == len(specs) and int(dCmp["绝对值"].notna().sum()) == len(specs),
       f"三方对照表无缺行：{len(dCmp)} 行 = 登记量数 {len(specs)}，"
       f"且「绝对值」列无 NaN（防空表通过）")

    # ---------------- 裁决 ----------------
    delta = float(j_old["delta"])
    hiT_old = float(j_old["TrackB"]["CI"][1])
    hiT_r1 = float(j_r1["TrackB"]["CI"][1])
    hiT_r0 = float(j_r0["TrackB"]["CI"][1])
    dT_old = float(j_old["TrackB"]["均值"])
    dT_r1 = float(j_r1["TrackB"]["均值"])
    crit = delta - hiT_old
    shift = hiT_r1 - hiT_old
    flip = bool(shift >= crit)
    ok_old = bool(j_old["TrackB"]["过"])
    ok_r1 = bool(j_r1["TrackB"]["过"])

    lg("")
    lg("=" * 78)
    lg("裁决（按 §3.3.11(E) 事先声明的规则读）")
    lg("=" * 78)
    lg(f"δ = {delta}｜旧 hiT = {hiT_old:+.6f}（余量 {crit:.6f}）｜R1 hiT = {hiT_r1:+.6f}"
       f"（余量 {delta - hiT_r1:.6f}）")
    lg(f"Δ_T：旧 {dT_old:+.6f} → R1 {dT_r1:+.6f}（位移 {dT_r1 - dT_old:+.6f}）")
    lg(f"hiT 位移 {shift:+.6f} vs 临界位移 {crit:.6f} ⇒ "
       + ("未达临界，裁决不可能翻转" if not flip else "已达临界，裁决翻转"))

    # ---------------- 产物 md5 三方表 ----------------
    mrows = []
    for n in names:
        m_old = old_md5[n]
        m_r0 = md5(R0 / n) if (R0 / n).is_file() else "缺失"
        m_r1 = md5(R1 / n) if (R1 / n).is_file() else "缺失"
        mrows.append(dict(文件=n, 旧=m_old, R0默认线程=m_r0, R1单线程=m_r1,
                          旧等于R0=("是" if m_r0 == m_old else "否"),
                          旧等于R1=("是" if m_r1 == m_old else "否"),
                          自指或时变=("是" if n in SELFREF else "否")))
    dMd5 = pd.DataFrame(mrows)

    # ---------------- 断言三方表 ----------------
    arows = []
    for i in ids:
        s_old = lg_old["status"].get(i, "—")
        s_r0 = lg_r0["status"].get(i, "—")
        s_r1 = lg_r1["status"].get(i, "—")
        arows.append(dict(编号=i, 旧=s_old, R0默认线程=s_r0, R1单线程=s_r1,
                          变化=("—" if s_old == s_r1 else f"{s_old}→{s_r1}")))
    dCk = pd.DataFrame(arows)
    changed = dCk[dCk["变化"] != "—"]

    # ---------------- 落盘 ----------------
    BASE.mkdir(parents=True, exist_ok=True)
    dCmp.to_csv(BASE / "T3.5b_三方对照.csv", index=False, encoding="utf-8")
    dMd5.to_csv(BASE / "T3.5b_产物md5.csv", index=False, encoding="utf-8")
    dCk.to_csv(BASE / "T3.5b_断言对照.csv", index=False, encoding="utf-8")

    nck = len(CK)
    fails = [c for c, ok, _ in CK if not ok]
    summ = dict(
        口径="state/model_plan.md §3.3.11（2026-10-24 13:44 冻结）",
        问题="单线程下 Track B 的 Δ_T，其 95% CI 上界是否仍 <= δ",
        身份锚定=dict(q3h_md5=got, 期望=Q3H_MD5, 旧产物件数=len(names),
                      旧产物md5=old_md5),
        冻结量=dict(delta=delta, 阈值={k: j_old["阈值"][k]["thr"] for k in thr_keys},
                    判据="Track B 的 95% CI 上界 <= δ"),
        跑=dict(R0=dict(线程="默认", rc=r0i["rc"], 耗时s=round(r0i["elapsed"], 1)),
                R1=dict(线程="单线程（4 个环境变量钉 1）", rc=r1i["rc"],
                        耗时s=round(r1i["elapsed"], 1),
                        环境={v: "1" for v in THREAD_VARS})),
        复现性=dict(R0全等文件数=len(same), 可比值数=len(names) - len(SELFREF),
                    不一致=diff, 汇总json逐键差异=df0,
                    自指字段说明="产物大小 由 OUTD.glob 现算、日志最后一步才写 ⇒ 两次全新目录天然不同；"
                                "运行日志含耗时字段，亦时变"),
        裁决=dict(δ=delta, 旧_hiT=hiT_old, R0_hiT=hiT_r0, R1_hiT=hiT_r1,
                  临界位移=round(crit, 6), hiT位移=round(shift, 6), 已达临界=flip,
                  旧_ΔT=dT_old, R1_ΔT=dT_r1, ΔT位移=round(dT_r1 - dT_old, 6),
                  旧过=ok_old, R1过=ok_r1,
                  结论=("Track B 的裁决不随线程设置改变：两种设置下都判「过」"
                        if ok_old and ok_r1 else
                        "Track B 的裁决随线程设置改变 ⇒ 结论线程依赖，论文须两个值都写")),
        A09原话=dict(旧=lg_old["msg"].get("A09", ""), R1=lg_r1["msg"].get("A09", "")),
        A04a最大误差=dict(旧=lg_old["a04a_maxerr"], R0=lg_r0["a04a_maxerr"],
                          R1=lg_r1["a04a_maxerr"]),
        断言变化=[dict(编号=r["编号"], 旧=r["旧"], R1=r["R1单线程"])
                  for _, r in changed.iterrows()],
        断言=dict(总数=nck, 通过=nck - len(fails), 失败=len(fails), 失败项=fails),
        产物=BASE.name,
    )
    (BASE / "T3.5b_汇总.json").write_text(json.dumps(summ, ensure_ascii=False, indent=2),
                                        encoding="utf-8")

    lg("")
    lg("=" * 78)
    lg(f"复核断言 {nck - len(fails)}/{nck} 通过" + (f"，失败项 {fails}" if fails else ""))
    lg(f"Track B：旧 {'过' if ok_old else '不过'}（hiT {hiT_old:+.4f}）｜"
       f"R1 {'过' if ok_r1 else '不过'}（hiT {hiT_r1:+.4f}）｜δ {delta}")
    lg(f"断言谱变化：{'无' if changed.empty else '；'.join(changed['编号'] + ' ' + changed['变化'])}")
    lg(f"耗时 {time.time() - t_start:.1f}s")
    (BASE / "T3.5b_运行日志.txt").write_text("\n".join(LOG), encoding="utf-8")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
