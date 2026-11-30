# -*- coding: utf-8 -*-
"""登记 T4.0（复现性声明 + 线程归属登记）的数字进 `state/numbers.json`（数字护照）

做法与 q3e / q3g / q3i / q3l / q3o 一致：值一律按 `json_path` 从产物读、幂等 upsert，
不写常量。本批的 `json_path` 全部指向 `state/复现性声明.json` 里的 `计数` 块与
`固定项` 块 —— `计数` 是 q4a 为「能被护照点到」专门补的可复算汇总（Q09 断言其
分项合计 = 件数），不是手抄的。

为什么许可分布要另存短码：护照的 `json_path` 由 mmops 按 "." 分段（见 mmops
`dig`），而许可长句里含 "T3.5b_复核"（带点）⇒ 长句键取不到。故 q4a 额外落
`计数.许可_A1…A7`，长句仍保留在 `引用许可分布` 供人读。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）编写；登记项由人工核验。
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DECL = ROOT / "state" / "复现性声明.json"
PASS = ROOT / "state" / "numbers.json"
GEN = "证据/Q3/q4b_登记T4.0数字.py"
SRC = "state/复现性声明.json"
AT = "2026-10-24T14:14:38"

# (id, json_path, display, meaning, used_in)
SPEC = [
    # ---- 登记规模：先说「这份声明覆盖了多少东西」
    ("t40_total", "计数.件数", "55",
     "线程归属登记的产物件数（= 8 个 Q3 阶段脚本在证据/Q3 下的全部落盘产物）", ["论文 6.2 节", "报告 36 §1"]),
    ("t40_scripts", "计数.脚本数", "8",
     "被审计的 Q3 脚本数（q3a–q3k 中真正产生产物的 8 个）", ["报告 36 §1"]),
    ("t40_scripts_src", "计数.源头脚本", "4",
     "**源头敏感**脚本数：直接调 `CVAE(...)` 或 `def decode(`，线程数会进编解码数值（q3c/q3f/q3h/q3j）", ["报告 36 §1"]),
    ("t40_scripts_trans", "计数.传递脚本", "2",
     "**传递敏感**脚本数：自身不碰 CVAE，但读入源头脚本的产物（q3d 读 q3c 的权重与重建、q3k 读 q3j 的画像）", ["报告 36 §1"]),
    ("t40_scripts_insens", "计数.不敏感脚本", "2",
     "**不敏感**脚本数：全链无 CVAE 触碰（q3a 风格分级、q3b 聚类断崖诊断）", ["报告 36 §1"]),
    ("t40_rounds", "传递依据.不动点轮数", "2",
     "「读谁的产物」关系的传递闭包迭代轮数（2 轮收敛，非一次性读取）", ["报告 36 §1"]),
    # ---- 件级分布
    ("t40_files_src", "静态类分布.源头", "37",
     "静态类=源头的产物件数", ["报告 36 §1"]),
    ("t40_files_trans", "静态类分布.传递", "12",
     "静态类=传递的产物件数", ["报告 36 §1"]),
    ("t40_files_insens", "静态类分布.不敏感", "6",
     "静态类=不敏感的产物件数（T3.0 与 T3.1 的全部产物）", ["报告 36 §1"]),
    # ---- 实测状态
    ("t40_meas_untested", "状态分布.未测", "30",
     "**未做跨线程对照**的件数；缺的是「另一种线程设置下的同一产物」，不是缺产物本身", ["报告 36 §2", "论文 6.2 节"]),
    ("t40_meas_inapp", "状态分布.不适用", "7",
     "不敏感脚本的产物，跨线程对照无意义（含 4 件 shell 重定向的运行日志）", ["报告 36 §1"]),
    ("t40_meas_change", "状态分布.变", "11",
     "跨线程实测**数值发生变化**的件数（T3.5 的 Track B 族 + T3.4 的 5 件，见 §3.3.12 与 §3.4.6）", ["报告 36 §2"]),
    ("t40_meas_same", "状态分布.不变", "7",
     "跨线程实测**逐位不变**的件数（T3.5 的 Track A 与阈值表，md5 全等）", ["报告 36 §3"]),
    ("t40_un_T32", "计数.未测_T32", "9", "T3.2 阶段未测件数", ["报告 36 §2"]),
    ("t40_un_T33", "计数.未测_T33", "8", "T3.3 阶段未测件数", ["报告 36 §2"]),
    ("t40_un_T34", "计数.未测_T34", "1", "T3.4 阶段未测件数", ["报告 36 §2"]),
    ("t40_un_T36", "计数.未测_T36", "8", "T3.6 阶段未测件数", ["报告 36 §2"]),
    ("t40_un_T36b", "计数.未测_T36b", "4", "T3.6b 阶段未测件数", ["报告 36 §2"]),
    # ---- 落盘方式
    ("t40_disk_write", "落盘方式分布.脚本写出", "51",
     "由脚本内写出行落盘的件数（语句级括号配平判定，不用 ±3 行窗口）", ["报告 36 §4"]),
    ("t40_disk_shell", "落盘方式分布.shell 重定向", "4",
     "脚本内无写出行、由 shell 重定向落盘的件数（4 个运行日志）；**这类文件不能拿来当同一性锚**", ["报告 36 §4"]),
    # ---- 分段落（这一节是论文复现性声明正文的直接依据）
    ("t40_seg_single", "计数.段_单线程", "4",
     "现役数值取自**单线程**运行的阶段数（T3.4 / T3.5 / T3.6 / T3.6b）", ["论文 6.2 节", "报告 36 §3"]),
    ("t40_seg_default", "计数.段_默认", "2",
     "现役数值取自**默认线程**运行的阶段数（T3.2 / T3.3）—— 声明必须写出来，不能笼统说「全部单线程」", ["论文 6.2 节", "报告 36 §3"]),
    ("t40_seg_insens", "计数.段_不涉及", "2",
     "与线程数无关的阶段数（T3.0 / T3.1）", ["论文 6.2 节"]),
    # ---- 引用许可七级
    ("t40_lic_a1", "计数.许可_A1", None,
     "A1 不引小数位、只引结论的件数。演进：24（T4.0）→ 23（含耗时日志改判 A6，§3.4.3(D)）→ 17（T3.4 补测完成，§3.4.6）；剩 T3.2 的 8 件、T3.3 的 8 件、T3.4 的 1 件日志", ["报告 36 §5", "报告 37 §2"]),
    ("t40_lic_a2", "计数.许可_A2", None,
     "A2 可引、但须注明「跨线程对照缺」的件数（单线程生成、未做反方向对照）；含耗时日志改判 A6 后比首版少 2", ["报告 36 §5", "报告 37 §2"]),
    ("t40_lic_a3", "计数.许可_A3", "6", "A3 可直接引用的件数（不敏感脚本的产物，另有 1 件日志不计）", ["报告 36 §5"]),
    ("t40_lic_a4", "计数.许可_A4", "11",
     "A4 必须引单线程重算值的件数：T3.5 的 Track B 族 + T3.4 的 5 件，现役口径均已指向各自的 R1_单线程", ["报告 36 §5"]),
    ("t40_lic_a5", "计数.许可_A5", "7",
     "A5 可引、须注明「在本样本上实测不变」的件数", ["报告 36 §3"]),
    ("t40_lic_a6", "计数.许可_A6", None,
     "A6 不作引用源的件数：含「耗时」行的运行日志，每次跑字节都不同（§3.4.3(D) 判据改取文件内容后由 1 件增至 4 件）", ["报告 36 §4", "报告 37 §2"]),
    ("t40_lic_a7", "计数.许可_A7", "0",
     "A7 引单线程值并注明另一线程值的件数；实测为 0（发生变化的 6 件全部由默认线程产出，故落 A4）", ["报告 36 §5"]),
    # ---- 五个固定项里的可核对锚
    ("t40_ckpt_sha", "固定项.权重.sha256", "05315b24",
     "声明钉死的 CVAE 权重 sha256（全 64 位见产物）；`T3.2_CVAE_final.pt` 只此一份，不重训", ["论文 6.2 节", "报告 36 §6"]),
    ("t40_ckpt_B", "固定项.权重.大小B", "565168",
     "上述权重文件字节数", ["报告 36 §6"]),
    ("t40_in_chem_sha", "固定项.输入数据.chem_log_noNAN_csv.sha256", "f98f55c9",
     "输入矩阵 `chem_log_noNAN.csv` 的 sha256 前 8 位（全 64 位见产物）", ["论文 6.2 节"]),
    ("t40_in_3_sha", "固定项.输入数据.att3_xlsx.sha256", "fe4dcabd",
     "附件 3（感官评分）sha256 前 8 位", ["论文 6.2 节"]),
    ("t40_in_8_sha", "固定项.输入数据.att8_xlsx.sha256", "f2316766",
     "附件 8（化合物名称对照）sha256 前 8 位", ["论文 6.2 节"]),
]


def dig(doc, path: str):
    cur = doc
    for part in path.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def main() -> int:
    art = json.loads(DECL.read_text(encoding="utf-8"))
    pas = json.loads(PASS.read_text(encoding="utf-8"))
    entries = pas.setdefault("entries", [])
    n0 = len(entries)
    by_id = {str(e.get("id")): e for e in entries}

    added = updated = 0
    for eid, jp, disp, meaning, used in SPEC:
        val = dig(art, jp)
        # display 允许三种形态：全等；数值的四舍五入；**长串（sha256 等）的短前缀**。
        # 第三种是护照显示惯例（display 写 8 位前缀、value 存全长），原先缺这一分支，
        # 导致 `t40_ckpt_sha` 这类条目一跑就红 —— 是判据漏写，不是产物脱钩。
        assert (disp is None
                or str(disp) == str(val)
                or (isinstance(val, str) and val.startswith(str(disp)))
                or (isinstance(val, (int, float)) and abs(float(disp) - float(val)) <= 0.5 * 10 ** (-len(str(disp).split(".")[1]) if "." in str(disp) else 0))
                ), f"{eid}: SPEC display {disp!r} 已与产物 {val!r} 脱钩"
        rec = {"id": eid, "value": val, "display": (disp if disp is not None else str(val)),
               "meaning": meaning,
               "source_artifact": SRC, "json_path": jp, "generated_by": GEN,
               "at": AT, "used_in": used}
        if eid in by_id:
            tgt = by_id[eid]
            if tgt.get("value") != val:
                updated += 1
            tgt.clear()
            tgt.update(rec)
        else:
            entries.append(rec)
            added += 1
        print(f"{'UPD' if eid in by_id else 'ADD'} {eid:20s} {jp:36s} = {val!r}")

    PASS.write_text(json.dumps(pas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n条目 {n0} → {len(entries)}（新增 {added}、更新 {updated}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
