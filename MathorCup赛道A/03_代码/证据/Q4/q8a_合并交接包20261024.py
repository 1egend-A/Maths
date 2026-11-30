# -*- coding: utf-8 -*-
"""合并 2026-10-24 三个交接包：Q2 护照、T4.3 收口、T4.2/T4.4 铺垫

合并策略（不是整包覆盖）
------------------------
本地分支已经做过 T4.3 的另一套实现（`q6a_数字冻结.py` 的 22 条 `t43_*` +
52 个字面量映射），并已由 `q7a` 纠正过 used_in 章号。交接分支则多了 Q2 的
54 条实测数、2 条 T3.6 图注数、9 条 display 修正、8 条 t40c/t41 许可修正。
所以：

  1. **以本地为基线**：290 条一条不删；本地 `t40_*` / `t40b_*` 的值比包内新
     （包内那套是 q7a 章号纠正之前的），一律保留本地值。
  2. **只吸收包内缺的**：54 条 Q2 + 2 条 T3.6 图注数（`q3_t6_*` 按包内最新
     脚本改名为 `q36_*`）。
  3. **9 组同值别名不入册**：包内 `q1_scale_*` / `q2_graph_*` / `q35b_B_delta_mean`
     与本地 `t43_*` / `q35b_dT_r1` 是同一批数的另一套 id；两条并存会让同一个数
     出现两种写法。别名映射写进交叉表，不丢信息。
  4. **只修 display，不改结果值**：9 条旧串按包内 DISPLAY_FIX 修正；31 个图注 id
     的 display 一律改成 `T4.3_数字映射.csv` 的冻结字面量；22 条 `t43_*` 的 value
     改成产物里的 10 位小数值（本地是浮点全精度，和产物不是逐字符相等）。
  5. 包内脚本/报告**只归档**到 `证据/交接_2026-10-24/`，不覆盖本地同名脚本；
     `q5e` / `q5f` 两个派生件生成器放进 `证据/Q4/`（它们不改 state）。

AI 辅助声明：WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-24）辅助生成；
合并规则由人工裁定，数值全部按 json_path 回取，无手抄。
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import shutil
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[2]
# 一次性脚本：三份交接包当时解在 <工作区>/tmp/handoff_2026-10-24（工作区根＝比赛目录的上两级）。
PKG = ROOT.parent.parent / "tmp" / "handoff_2026-10-24"
ARCH = ROOT / "证据" / "交接_2026-10-24"
PASS = ROOT / "state" / "numbers.json"
MAP = ROOT / "state" / "T4.3_数字映射.csv"
ART43 = ROOT / "state" / "T4.3_图注数字.json"
XWALK = ROOT / "state" / "交接合并_2026-10-24.json"
GEN = "证据/Q4/q8a_合并交接包20261024.py"

Q2 = PKG / "Q2" / "交接_Q2数字护照_2026-10-24"
T43 = PKG / "T4.3" / "交接_T4.3收口_2026-10-24"
T42 = PKG / "T4.2T4.4"

ALIASES = {
    "q1_scale_acc_iifold": ("t43_f43_ii_acc", "同一值（标尺 II_fold 的 acc 中位）"),
    "q1_scale_qwk_iifold": ("t43_f43_ii_qwk", "同一值（标尺 II_fold 的 QWK 中位）"),
    "q2_graph_density_218": ("t43_f51_density", "同一值（218 节点共表达图边密度）"),
    "q2_graph_modularity_218": ("t43_f51_modularity", "同一值（Louvain 20 seeds 模块度）"),
    "q2_graph_tau_fdr_218": ("t43_f51_absr", "同一值（FDR q=0.05 临界 |rho|）"),
    "q2_p1p2_intersect_nonzero": ("t43_f53_nonzero_p1p2", "同一值（P1/P2 交集非零维数）"),
    "q2_p1p3q001_zero": ("t43_f53_zero_p1p3", "同一值（P1/P3 q=0.001 零重合维数）"),
    "q2_p2p3q001_zero": ("t43_f53_zero_p2p3", "同一值（P2/P3 q=0.001 零重合维数）"),
    "q35b_B_delta_mean": ("q35b_dT_r1", "同一值（Track B 五折 Δ 均值）"),
}

RENAME = {"q3_t6_band_hit": "q36_band_hit", "q3_t6_dims": "q36_dims"}

DISPLAY_FIX = {
    "t40_meas_untested": "30",
    "t40_meas_change": "11",
    "t40_meas_same": "7",
    "t40_un_T34": "1",
    "t40_seg_single": "4",
    "t40_seg_default": "2",
    "t40_lic_a4": "11",
    "t40_lic_a5": "7",
    "q3_tr_defect_real_dms": "0.214625",
}

# 归档：包内相对路径 → 归档内相对路径
ARCHIVE_FILES = [
    (Q2 / "README-如何合入.md", "Q2/README-如何合入.md"),
    (Q2 / "competitions/2026-MathorCup-A/state/numbers.json", "Q2/包内_numbers.json"),
    (Q2 / "competitions/2026-MathorCup-A/state/论文引用面.csv", "Q2/包内_论文引用面.csv"),
    (Q2 / "competitions/2026-MathorCup-A/工作报告/2026-10-24-02-Q2数字护照登记.md",
     "Q2/2026-10-24-02-Q2数字护照登记.md"),
    (Q2 / "competitions/2026-MathorCup-A/证据/Q2/q2k_登记Q2数字.py", "Q2/q2k_登记Q2数字.py"),
    (Q2 / "核对记录.txt", "Q2/核对记录.txt"),
    (Q2 / "numbers_论文引用面.diff", "Q2/numbers_论文引用面.diff"),

    (T43 / "README-如何合入.md", "T4.3/README-如何合入.md"),
    (T43 / "competitions/2026-MathorCup-A/state/numbers.json", "T4.3/包内_numbers.json"),
    (T43 / "competitions/2026-MathorCup-A/state/论文引用面.csv", "T4.3/包内_论文引用面.csv"),
    (T43 / "competitions/2026-MathorCup-A/state/T4.3_图注读数.json", "T4.3/T4.3_图注读数.json"),
    (T43 / "competitions/2026-MathorCup-A/工作报告/2026-10-24-03-T4.3数字冻结收口.md",
     "T4.3/2026-10-24-03-T4.3数字冻结收口.md"),
    (T43 / "competitions/2026-MathorCup-A/证据/Q4/q5d_登记T4.3数字.py", "T4.3/q5d_登记T4.3数字.py"),
    (T43 / "核对用/核对A1-A7.py", "T4.3/核对A1-A7.py"),
    (T43 / "核对记录.txt", "T4.3/核对记录.txt"),
    (T43 / "diff_相对上一包.txt", "T4.3/diff_相对上一包.txt"),
    (T43 / "diff_相对HEAD累积.txt", "T4.3/diff_相对HEAD累积.txt"),
    (T43 / "本包变更统计.txt", "T4.3/本包变更统计.txt"),

    (T42 / "README-如何合入.md", "T4.2T4.4/README-如何合入.md"),
    (T42 / "competitions/2026-MathorCup-A/state/T4.2_成文施工图.md", "T4.2T4.4/T4.2_成文施工图.md"),
    (T42 / "competitions/2026-MathorCup-A/state/T4.2_章节归属体检.csv", "T4.2T4.4/T4.2_章节归属体检.csv"),
    (T42 / "competitions/2026-MathorCup-A/state/T4.4_打包自检.md", "T4.2T4.4/T4.4_打包自检.md"),
    (T42 / "competitions/2026-MathorCup-A/工作报告/2026-10-24-40-T4.2成文施工图与T4.4打包自检.md",
     "T4.2T4.4/2026-10-24-40-T4.2成文施工图与T4.4打包自检.md"),
    (T42 / "competitions/2026-MathorCup-A/工作报告/2026-10-24-03-T4.3数字冻结收口.md",
     "T4.2T4.4/2026-10-24-03-T4.3数字冻结收口（勘误版）.md"),
    (T42 / "competitions/2026-MathorCup-A/证据/Q4/q5e_成文施工图.py", "T4.2T4.4/q5e_成文施工图.py"),
    (T42 / "competitions/2026-MathorCup-A/证据/Q4/q5f_打包自检.py", "T4.2T4.4/q5f_打包自检.py"),
    (T42 / "核对用/核对A1-A7.py", "T4.2T4.4/核对A1-A7.py"),
    (T42 / "核对记录.txt", "T4.2T4.4/核对记录.txt"),
    (T42 / "diff_相对上一包.txt", "T4.2T4.4/diff_相对上一包.txt"),
    (T42 / "本包变更统计.txt", "T4.2T4.4/本包变更统计.txt"),
]

ACTIVE_COPY = [
    (T43 / "competitions/2026-MathorCup-A/state/T4.3_图注读数.json",
     ROOT / "state" / "T4.3_图注读数.json"),
    (T42 / "competitions/2026-MathorCup-A/证据/Q4/q5e_成文施工图.py",
     ROOT / "证据" / "Q4" / "q5e_成文施工图.py"),
    (T42 / "competitions/2026-MathorCup-A/证据/Q4/q5f_打包自检.py",
     ROOT / "证据" / "Q4" / "q5f_打包自检.py"),
]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def dig(doc, path: str):
    cur = doc
    for part in path.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def _num_ok(value, body: str, scale: float = 1.0) -> bool:
    try:
        x = float(body) * scale
    except ValueError:
        return False
    low = body.lower()
    if "e" in low:
        mant, exp = low.split("e")
        nd = len(mant.split(".")[1]) if "." in mant else 0
        tol = 0.5 * 10 ** (int(exp) - nd) * scale
    else:
        nd = len(body.split(".")[1]) if "." in body else 0
        tol = 0.5 * 10 ** (-nd) * scale
    return abs(float(value) - x) <= tol + 1e-15


def display_ok(value, display) -> bool:
    if isinstance(value, str):
        d = str(display)
        return d == value or (value.startswith(d) and len(d) >= 6)
    if not isinstance(display, str):
        return False
    d = display.strip()
    for suf in ("%", "pp"):
        if d.endswith(suf):
            return _num_ok(value, d[: -len(suf)], 0.01)
    for sep in ("/", "～", "~", "–", "—"):
        if sep in d:
            parts = [p for p in d.split(sep) if p.strip()]
            if sep == "/" and len(parts) == 2:
                return _num_ok(value, parts[0])
            try:
                lo, hi = float(parts[0]), float(parts[-1])
            except ValueError:
                return False
            return lo - 1e-12 <= float(value) <= hi + 1e-12
    return _num_ok(value, d)


def main() -> int:
    print("=" * 78)
    print("q8a 合并 2026-10-24 三个交接包")
    print("=" * 78)

    # ---- 0 前置
    for p in (PKG, Q2, T43, T42):
        assert p.exists(), f"交接包不在：{p}"
    assert PASS.exists() and MAP.exists() and ART43.exists()
    before = json.loads(PASS.read_text(encoding="utf-8"))
    n0 = len(before["entries"])
    ids0 = [e["id"] for e in before["entries"]]
    assert len(ids0) == len(set(ids0)), "本地护照已有重复 id"

    # ---- 1 归档（只读复制，不覆盖本地脚本）
    copied = []
    for src, rel in ARCHIVE_FILES:
        assert src.exists(), f"包内文件缺：{src}"
        dst = ARCH / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied.append((str(src.relative_to(PKG)).replace("\\", "/"), rel, sha(dst)))
    print(f"[归档] {len(copied)} 个文件 → {ARCH.relative_to(ROOT)}")

    # 生效副本：T4.3_图注读数 + q5e + q5f（q5d 只归档，避免与本地 q6a 重复登记）
    for src, dst in ACTIVE_COPY:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        print(f"[生效] {dst.relative_to(ROOT)}")

    # ---- 2 读包内护照与本地结构
    hpkg = json.loads((T43 / "competitions/2026-MathorCup-A/state/numbers.json")
                      .read_text(encoding="utf-8"))
    hmap = {e["id"]: e for e in hpkg["entries"]}
    local = {e["id"]: e for e in before["entries"]}
    art = json.loads(ART43.read_text(encoding="utf-8"))

    # ---- 3 吸收缺的条目（跳过别名、执行改名）
    added, skipped = [], []
    for e in hpkg["entries"]:
        eid = e["id"]
        if eid in local:
            continue
        if eid in ALIASES:
            skipped.append({"包内id": eid, "本地id": ALIASES[eid][0],
                            "原因": ALIASES[eid][1]})
            continue
        rec = json.loads(json.dumps(e, ensure_ascii=False))
        new_id = RENAME.get(eid, eid)
        if new_id in local:
            skipped.append({"包内id": eid, "本地id": new_id,
                            "原因": "已合并（改名后已在本地）"})
            continue
        rec["id"] = new_id
        # 值必须能回取；Q2 的 8 条派生数指向 state/T4.3_图注读数.json
        src = ROOT / str(rec["source_artifact"])
        assert src.exists(), f"{new_id} 产物缺失：{src}"
        got = dig(json.loads(src.read_text(encoding="utf-8")), str(rec["json_path"]))
        same = (got == rec["value"]) if not isinstance(rec["value"], (int, float)) \
            else math.isclose(float(got), float(rec["value"]), rel_tol=1e-12, abs_tol=1e-15)
        assert same, f"{new_id} 值不符：产物 {got!r} vs 包内 {rec['value']!r}"
        # 产物生成脚本沿用包内的真实 generated_by（Q2 的 q2d/q2h/... 本地都在）；
        # 只有 q5d 自己算出来的派生数才改指归档脚本
        gb = str(rec.get("generated_by") or "")
        if "q5d" in gb or not (ROOT / gb.replace("python ", "").strip()).exists():
            rec["generated_by"] = "证据/交接_2026-10-24/T4.3/q5d_登记T4.3数字.py"
            rec["交接来源"] = "交接_T4.3收口_2026-10-24"
        else:
            rec["generated_by"] = gb.replace("python ", "").strip()
            rec["交接来源"] = "交接_Q2数字护照_2026-10-24"
        if eid in RENAME:
            rec["交接来源"] += "（id 由 " + eid + " 改名）"
        before["entries"].append(rec)
        local[new_id] = rec
        added.append({"新id": new_id, "包内id": eid, "值": rec["value"],
                      "产物": rec["source_artifact"], "json_path": rec["json_path"]})
    print(f"[吸收] 新增 {len(added)} 条；跳过同值别名 {len(skipped)} 条")

    # ---- 4 display 修正 + 图注 id 归一
    fixed = []
    for eid, disp in DISPLAY_FIX.items():
        e = local.get(eid)
        if e is None:
            raise SystemExit(f"DISPLAY_FIX 目标不存在：{eid}")
        assert display_ok(e["value"], disp), f"{eid} 的新 display 不忠实：{disp!r}"
        if e["display"] != disp:
            fixed.append({"id": eid, "旧": e["display"], "新": disp})
            e["display"] = disp

    rows = list(csv.DictReader(MAP.open(encoding="utf-8-sig")))
    norm = []
    for r in rows:
        if r["类别"] != "实测":
            continue
        pid, qty, lit = r["护照id"], r["量名"], r["字面量"]
        assert pid and pid in local, f"映射里的护照 id 不存在：{pid}"
        e = local[pid]
        if pid.startswith("t43_"):
            val = art["实测"][qty]
            if e["value"] != val:
                norm.append({"id": pid, "旧值": e["value"], "新值": val,
                             "依据": "state/T4.3_图注数字.json:实测." + qty})
                e["value"] = val
        if not display_ok(e["value"], lit):
            raise SystemExit(f"{pid} 的冻结字面量不忠实：value={e['value']!r} display={lit!r}")
        if e["display"] != lit:
            norm.append({"id": pid, "旧": e["display"], "新": lit,
                         "依据": "state/T4.3_数字映射.csv:" + r["图号"]})
            e["display"] = lit

    # ---- 5 备份并写盘
    bak = PASS.with_name("numbers.json.bak-merge-20261024")
    if not bak.exists():
        bak.write_bytes(PASS.read_bytes())
    PASS.write_text(json.dumps(before, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    n1 = len(before["entries"])

    # ---- 6 全量体检（与交接包 A1–A2b 同口径，独立实现）
    ids = [e["id"] for e in before["entries"]]
    assert len(ids) == len(set(ids)), "合并后出现重复 id"
    bad_art, bad_path, bad_val, bad_disp = [], [], [], []
    cache = {}
    for e in before["entries"]:
        p = ROOT / str(e["source_artifact"])
        if not p.exists():
            bad_art.append(e["id"])
            continue
        if p not in cache:
            cache[p] = json.loads(p.read_text(encoding="utf-8"))
        try:
            got = dig(cache[p], str(e["json_path"]))
        except Exception as exc:                            # noqa: BLE001
            bad_path.append((e["id"], type(exc).__name__, str(exc)))
            continue
        if got != e["value"]:
            bad_val.append((e["id"], got, e["value"]))
        if not display_ok(e["value"], e["display"]):
            bad_disp.append((e["id"], e["display"], e["value"]))

    # ---- 7 交叉表（按最终状态重算，保证二次运行不把首跑记录洗掉）
    reverse_rename = {v: k for k, v in RENAME.items()}
    added_final = []
    for e in before["entries"]:
        if "交接来源" not in e:
            continue
        added_final.append({
            "新id": e["id"], "包内id": reverse_rename.get(e["id"], e["id"]),
            "值": e["value"], "display": e["display"],
            "产物": e["source_artifact"], "json_path": e["json_path"],
            "交接来源": e["交接来源"],
        })
    skipped_final = [{"包内id": k, "本地id": v[0], "原因": v[1]} for k, v in ALIASES.items()]
    old_display = {"t40_meas_untested": "36", "t40_meas_change": "6", "t40_meas_same": "6",
                   "t40_un_T34": "7", "t40_seg_single": "3", "t40_seg_default": "3",
                   "t40_lic_a4": "6", "t40_lic_a5": "6",
                   "q3_tr_defect_real_dms": "0.215000"}
    fixed_final = [{"id": k, "旧": old_display[k], "新": local[k]["display"]}
                   for k in DISPLAY_FIX]
    norm_final = []
    seen_map = set()
    for r in rows:
        if r["类别"] != "实测" or r["护照id"] in seen_map:
            continue
        seen_map.add(r["护照id"])
        e = local[r["护照id"]]
        norm_final.append({"id": r["护照id"], "量名": r["量名"], "display": e["display"],
                           "value": e["value"], "依据": "state/T4.3_数字映射.csv:" + r["图号"]})
    xw = {
        "生成": GEN,
        "生成时刻": "2026-10-24T23:30:00+08:00",
        "合并策略": "本地 290 条为基线；只吸收包内缺的；9 组同值别名不入册；"
                    "9 条旧 display 修正；31 个图注 id 的 display 归一为冻结字面量；"
                    "22 条 t43_* 的 value 改为产物 10 位小数值",
        "包": {
            "Q2": {"numbers.json_sha256": sha(Q2 / "competitions/2026-MathorCup-A/state/numbers.json"),
                   "条目": 321, "引用面": 178},
            "T4.3": {"numbers.json_sha256": sha(T43 / "competitions/2026-MathorCup-A/state/numbers.json"),
                     "条目": 333, "引用面": 198},
            "T4.2T4.4": {"numbers.json": "未随包提供（与 T4.3 一致）", "条目": 333, "引用面": 198},
        },
        "计数": {"前": n1 - len(added_final), "后": n1, "新增": len(added_final),
                 "跳过别名": len(skipped_final), "display修正": len(fixed_final),
                 "图注归一": len(norm_final)},
        "新增": added_final,
        "跳过别名": skipped_final,
        "display修正": fixed_final,
        "图注归一": norm_final,
        "体检": {"产物缺失": bad_art, "路径取不到": bad_path,
                 "value不符": bad_val, "display不忠实": bad_disp},
        "归档": [{"包内": a, "归档": b, "sha256": c} for a, b, c in copied],
    }
    XWALK.write_text(json.dumps(xw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---- 8 汇总
    print(f"[护照] {n0} → {n1}（本轮新增 {len(added)}；累计吸收 {len(added_final)}）")
    print(f"[display] 本轮修正 {len(fixed)} 条 / 归一 {len(norm)} 条；"
          f"累计修正 {len(fixed_final)} 条 / 归一 {len(norm_final)} 条")
    print(f"[体检] 产物缺失 {len(bad_art)}｜路径取不到 {len(bad_path)}｜"
          f"value 不符 {len(bad_val)}｜display 不忠实 {len(bad_disp)}")
    for tag, arr in (("产物缺失", bad_art), ("路径取不到", bad_path),
                     ("value 不符", bad_val), ("display 不忠实", bad_disp)):
        for x in arr[:10]:
            print(f"  {tag}: {x}")
    print(f"[落盘] {PASS.relative_to(ROOT)} / {XWALK.relative_to(ROOT)}")
    ok = not (bad_art or bad_path or bad_val or bad_disp)
    print("[结论] " + ("PASS：合并后 346 条全部 value↔产物逐值相等、display 忠实"
                       if ok else "FAIL：见上表"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
