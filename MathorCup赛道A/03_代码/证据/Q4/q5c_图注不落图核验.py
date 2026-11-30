# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（Claude 系列模型，Anthropic，2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""T4.3 附带核验：**图注文字不进图**（改图注必须是零像素变化）。

为什么需要这条：T4.3 期间图注被改了 6 处，其中 3 处只改文字（F5_1 / F6_1 / F6_5）。
若图注实际被画进了图里，那「改措辞不动图」的说法就是错的，md5 不变的结论也会
变成「恰好没重跑」。所以要有一份**能红的证据**，而不是一句「图注存在 CSV 里」。

做法（阴性对照思路，但不扰动真产物）：
  1. import q5a，把它的 OUT / STATE 重定向到临时目录；
  2. 包一层 save()，把每条图注尾部追加「【扰动：图注不落图检验】」；
  3. 跑完整的 13 张图；
  4. 逐文件比对临时目录与 outputs/figures 的 PNG / PDF md5。

判据：**26 个文件全部逐位相同** ⇒ 图注不参与绘制（追加一段文字连一个像素都没动）。
若任何一个不同 ⇒ 图注被画进了图，T4.3「只改措辞」的处置无效，必须重做。

用法：
    python 证据/Q4/q5c_图注不落图核验.py            # 正向：26 个文件须逐位相同
    python 证据/Q4/q5c_图注不落图核验.py --neg 1    # 阴性对照：字号 8→9，
                                                     26 个文件须全部不同
                                                        （证明比对对像素变化敏感）
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "证据" / "Q4" / "q5a_论文图件.py"
REAL_OUT = ROOT / "outputs" / "figures"
TMP = ROOT / ".tmp_q5c"

MARK = "【扰动：图注不落图检验】"


def md5(p: Path) -> str:
    h = hashlib.md5()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load():
    spec = importlib.util.spec_from_file_location("q5a_under_test", SRC)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--neg", type=int, default=0, choices=[0, 1])
    args = ap.parse_args()

    if not REAL_OUT.is_dir():
        print(f"FAIL 真产物目录不存在：{REAL_OUT}")
        return 1
    shutil.rmtree(TMP, ignore_errors=True)
    (TMP / "figures").mkdir(parents=True)
    (TMP / "state").mkdir(parents=True)
    # q5a 只从 STATE 读一个文件（T4.0c_汇总.json 的判据），其余都是写；
    # 把它复制过去，读能成功、写落在临时目录，真件一个字节都不碰。
    for need in ("T4.0c_汇总.json",):
        shutil.copy2(ROOT / "state" / need, TMP / "state" / need)

    m = load()
    m.OUT = TMP / "figures"                 # 图写临时目录
    m.STATE = TMP / "state"                 # 登记表/汇总也写临时目录，别覆盖真件
    if args.neg == 1:
        # 阴性对照：全局字号 8 → 9。必须**两处一起改**：q5a 在 import 时把 FS
        # 拷进了 rcParams（font.size / axes.labelsize / …），只改 m.FS 的话
        # 走 rcParams 默认的图（F5_4、F6_5）不会变 —— 实测只有 22/26 变。
        # 这不是图错了，是「同一参数两处默认值」这个坑本身（见工作区 MEMORY §2）。
        m.FS = 9
        for k in ("font.size", "axes.labelsize", "axes.titlesize", "xtick.labelsize",
                  "ytick.labelsize", "legend.fontsize", "figure.titlesize"):
            m.rcParams[k] = 9
        print(f"[阴性对照] 全局字号 8 → {m.FS}（含 rcParams 七项），期望 26 个文件全部不同")

    orig = m.save
    n_patched = 0

    def patched(fig, stem, h, fig_id, chap, src, lic, how, caption):
        nonlocal n_patched
        n_patched += 1
        return orig(fig, stem, h, fig_id, chap, src, lic, how, caption + MARK)

    m.save = patched
    rc = m.main()
    print(f"\n扰动图注 {n_patched} 条后重画：rc={rc}")

    rows, same, diff, missing = [], 0, [], []
    for real in sorted(list(REAL_OUT.glob("*.png")) + list(REAL_OUT.glob("*.pdf"))):
        tmp = TMP / "figures" / real.name
        if not tmp.exists():
            missing.append(real.name)
            continue
        a, b = md5(real), md5(tmp)
        ok = a == b
        same += ok
        if not ok:
            diff.append(real.name)
        rows.append({"文件": real.name, "真产物": a, "扰动重画": b, "一致": ok})

    print(f"真产物 {len(rows) + len(missing)} 个文件；逐位相同 {same}、不同 {len(diff)}、缺失 {len(missing)}")
    for r in rows:
        if not r["一致"]:
            print("  [不同] ", r["文件"], r["真产物"][:12], "≠", r["扰动重画"][:12])
    for n in missing:
        print("  [缺失] ", n)

    # 登记表也应只有「图注」列不同，其余列全等 —— 顺带证明扰动只碰了文字。
    # 例外：`源产物` 列记的是绝对路径，重定向后前缀变成临时目录；
    # 比对前把前缀归一化回真 STATE，否则测的是「我把 OUT 改了」这件事本身。
    real_reg = ROOT / "state" / "图件登记表.csv"
    tmp_reg = TMP / "state" / "图件登记表.csv"
    reg_same = reg_diff = 0
    if real_reg.exists() and tmp_reg.exists():
        import csv

        def rd(p):
            with p.open(encoding="utf-8-sig", newline="") as fh:
                return list(csv.DictReader(fh))

        def norm(s: str) -> str:
            # 登记表的 `源产物` 存的是相对 ROOT 的路径 ⇒ 重定向后前缀成了
            # `.tmp_q5c/state/`；把绝对与相对两种前缀都归一化回 `state/`
            T = TMP.name
            for a in (f"{TMP / 'state'}", f"{TMP / 'state'}".replace("\\", "/"),
                      f"{T}/state", f"{T}\\state"):
                s = s.replace(a, "state")
            return s

        A, B = rd(real_reg), rd(tmp_reg)
        assert len(A) == len(B), (len(A), len(B))
        for a, b in zip(A, B):
            b2 = {k: norm(v) for k, v in b.items()}
            others = [k for k in a if k != "图注"]
            if all(a[k] == b2[k] for k in others):
                reg_same += 1
            else:
                reg_diff += 1
                bad = [k for k in others if a[k] != b2[k]]
                print("  [登记表非图注列不同]", a["图号"], bad)
        print(f"登记表 {len(A)} 行：非图注列全等 {reg_same}、不同 {reg_diff}")

    nfile = len(rows) + len(missing)
    if args.neg == 1:
        ok = (len(diff) == nfile and not missing)
        out = {
            "模式": "阴性对照（字号 8→9）",
            "判据": f"扰动可见元素后 {nfile} 个文件须全部不同",
            "文件数": nfile, "相同": same, "不同数": len(diff), "缺失": missing,
            "结论": "通过（比对对像素变化敏感）" if ok else "不通过（比对可能空跑）",
        }
        (ROOT / "state" / "T4.3_图注不落图核验_阴性对照.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("\n" + json.dumps(out, ensure_ascii=False, indent=2))
        shutil.rmtree(TMP, ignore_errors=True)
        return 0 if ok else 1

    out = {
        "判据": "扰动全部 13 条图注后重画，26 个文件须逐位相同",
        "扰动条数": n_patched,
        "文件数": nfile,
        "相同": same, "不同": diff, "缺失": missing,
        "登记表非图注列不同行": reg_diff,
        "结论": "通过（图注不落图）" if (not diff and not missing and reg_diff == 0) else "不通过",
    }
    (ROOT / "state" / "T4.3_图注不落图核验.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n" + json.dumps(out, ensure_ascii=False, indent=2))
    shutil.rmtree(TMP, ignore_errors=True)
    return 0 if out["结论"].startswith("通过") else 1


if __name__ == "__main__":
    raise SystemExit(main())
