# -*- coding: utf-8 -*-
"""T4.0b：A1 定性（23 件各能不能补测）+ 论文引用面预检

口径：`state/model_plan.md` §3.4.3（2026-10-24 14:25 冻结，跑数前落盘）。

两件事分开做，因为它们回答两个不同的问题：
  1. **A1 定性** —— 那 23 件为什么不能引小数位，其中哪几件其实救得回来。
     判据全部回源码核（会不会自己解码、有没有训练循环），不按阶段名拍脑袋：
     会解码 ⇒ 换个线程跑就能得到另一个线程版本（可补）；
     不解码、只读别人的样本 ⇒ 换线程跑出来是同一份数，等于白跑（只能随上游解决）。
  2. **引用面预检** —— 论文还没成文（`paper/` 为空），唯一声明过「这个数用在哪」
     的地方是护照的 `used_in`。故引用面 = `used_in` 含「论文」的全部条目，
     按里面的「论文 N」抽章节号。这比「只看第 5 章」更严：第 6 章的暴露也算进来。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）编写；定性分类与引用面判据由人工核验，
AI 未参与任何阈值或分类规则的事后调整。
"""

from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

import pandas as pd

# Windows 控制台默认 GBK，日志里的 ⇒/→ 会直接抛 UnicodeEncodeError 把断言后的落盘打断
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
Q3 = ROOT / "证据" / "Q3"
STATE = ROOT / "state"
REG = STATE / "线程归属登记.csv"
PASS = STATE / "numbers.json"
OUT_A1 = STATE / "A1定性.csv"
OUT_REF = STATE / "论文引用面.csv"
LOG: list[str] = []
CK: list[tuple[str, bool, str]] = []

# 源码特征：每一条都要在源码里核，用来判「能不能换个线程跑出另一个版本」
DECODE_CALL = re.compile(r"\bdef decode\(|\bmodel\.decode\(|(?<!def )\bdecode\(z")
LOAD_CKPT = re.compile(r"T\.load\(|torch\.load\(")
TRAIN_LOOP = re.compile(r"\.backward\(\)|opt\.step\(|optimizer\.step\(")
READ_GEN = "T3.2_生成样本.csv"


def lg(s: str = "") -> None:
    LOG.append(s)
    print(s)


def ck(cid: str, ok: bool, msg: str) -> None:
    CK.append((cid, bool(ok), msg))
    lg(f"[{'PASS' if ok else 'FAIL'}] {cid} {msg}")


def out_of_scope(path: str) -> tuple[str, str]:
    """不在 55 件登记表里的来源怎么处置（按路径规则判，不用名单）。"""
    if "T3.5b_复核" in path:
        return ("继承 A4", "T3.5 的单线程对照目录，现役口径就是它的 R1_单线程")
    if "/Q1/" in path or "/Q2/" in path:
        return ("等价 A3（未入册）",
                "不经 CVAE 的量，与线程数无关（`state/复现性声明.json` 声明正文末句：已逐位实测）；"
                "未入 55 件登记表，故不称 A3")
    if "底座链" in path:
        return ("等价 A3（未入册）", "T3.0 底座链校验，不碰 CVAE 解码")
    if path.endswith("state/复现性声明.json"):
        return ("方法学声明", "T4.0 的固定项本身，不是被测数值")
    # 2026-10-25 补：Q3 主判据 A/B 的阈值（p_mig ≥0.30、离散度比 ≥0.60）写在模型方案的判据表里，
    # 是**事先约定的判据参数**、不是本次计算的产物；图 6-1 图注直接引了这两个下限，故需一条映射。
    if path.endswith("state/model_plan.md"):
        return ("方法学声明",
                "判据阈值是方案事先约定的判据参数（判据 A：η≥0.60 且 p_mig≥0.30；判据 B：离散度比≥0.60），"
                "不是被测数值")
    # 赛题原文给出的判据划线（如 Q2 稳定性 ≥0.8）是**约定值**，不是本次计算的产物；
    # 2026-10-25 补：5.4 节引了赛题原文的 0.8 划线，此前这条路径没有映射规则。
    if path.startswith("data/raw/") and path.lower().endswith(".pdf"):
        return ("方法学声明", "赛题/规范原文给出的判据划线或口径，属于约定值而非计算结果")
    # T4.0c 必须在通用 T4.0 规则之前：它不是「台账统计」，而是 T3.4 的单线程重算产物
    if path.endswith("state/T4.0c_汇总.json"):
        return ("引单线程重算", "T4.0c 是 T3.4 的单线程重算（§3.4.6），R0/R1 两版并存，现役引 R1")
    if "/T4.0" in path or Path(path).name.startswith("T4.0"):
        return ("方法学声明", "T4.0b 的审计汇总，是「台账的统计」而不是「被测数值」")
    if "/T4.1" in path or Path(path).name.startswith("T4.1"):
        return ("方法学声明", "T4.1 的图件汇总（版式与计数），不是被测数值")
    if "T4.3_图注" in path:
        return ("逐值继承 A2/A3/A4",
                "T4.3 的图注数值汇总（数字/读数两份同口径）：Q1/Q2 维等价 A3、T3.4/T3.5 维读 R1 为 A4、T3.6 维为 A2")
    # 2026-10-25 补：第 6 章的只读取数汇总（q4i 生成）。它本身不产数，只是把散落在
    # T3.1/T3.4-R1/T3.5 的锚点汇总成一件可 json_path 寻址的文件，故按锚点性质继承。
    if path.endswith("证据/Q3/论文6取数.json") or Path(path).name == "论文6取数.json":
        return ("逐值继承 A2/A3/A4",
                "第 6 章只读取数汇总（q4i）：`r1_*` 锚点逐值取自 T4.0c 的 R1_单线程（A4）；"
                "底座诊断锚点由真实数据算、不碰 CVAE 解码（等价 A3）；文件本身不产生新数值")
    return ("未映射", "")


def constraint(permit: str) -> str:
    if permit.startswith("逐值继承"):
        return "按值继承：Q1/Q2 维可引；T3.4/T3.5 维引 R1 并注明另一线程；T3.6 维注明跨线程对照缺"
    if permit.startswith("不引小数位"):
        return "只引方向与判据结果，不带小数位"
    if permit.startswith("可引（与声明"):
        return "可引小数，须注明「跨线程对照缺」"
    if permit.startswith("引单线程重算"):
        return "引 R1_单线程 的值，注明另一线程下的值"
    if permit.startswith("可引，注明"):
        return "可引小数，注明「在本样本上实测不变」"
    if permit == "不作引用源":
        return "不引"
    return "可引"


def main() -> int:
    lg("=" * 78)
    lg("T4.0b A1 定性与论文引用面预检（口径 §3.4.3）")
    lg("=" * 78)

    d = pd.read_csv(REG, encoding="utf-8-sig")
    permit = {r["产物"]: r["引用许可"] for _, r in d.iterrows()}
    stage = {r["产物"]: r["阶段"] for _, r in d.iterrows()}
    script = {r["产物"]: r["生成脚本"] for _, r in d.iterrows()}
    src = {s: (Q3 / s).read_text(encoding="utf-8", errors="replace")
           for s in set(d["生成脚本"])}

    a1 = d[d["引用许可"].str.startswith("不引小数位")].copy()
    lg(f"A1 件数：{len(a1)}（登记表 {len(d)} 件）")

    # ---------------- 1. A1 定性 ----------------
    def classify(name: str) -> tuple[str, str, str]:
        scr = script[name]
        txt = src[scr]
        if name.endswith(".pt"):
            return ("P5 非数值源", "权重文件，靠 sha256 锁定；不是数值引用源", "不需补测")
        if name.endswith(".txt") and "运行日志" in name:
            # 日志是过程记录，从来不是数值引用源；即使它所在阶段已补测，也不该走 P4
            return ("P5 非数值源", "运行日志：过程记录，不作数值引用源", "不需补测")
        if name.endswith(".txt") and "耗时" in (Q3 / name).read_text(
                encoding="utf-8", errors="replace"):
            return ("P5 非数值源", "运行日志含耗时行，逐位不可复现", "不需补测")
        if TRAIN_LOOP.search(txt):
            if name == READ_GEN:
                return ("P2 重解码族",
                        f"{scr} 含训练循环；本文件是解码段输出 ⇒ 可用同权重单线程重解码",
                        "新任务（须先定采样口径）")
            return ("P1 重训族",
                    f"{scr} 含训练循环（backward/step），单线程复现 = 重训", "不可补测（重训禁止）")
        if DECODE_CALL.search(txt) and LOAD_CKPT.search(txt):
            return ("P4 独立可补",
                    f"{scr} 自身 T.load 权重并调 decode ⇒ 换线程重跑即得另一版本", "单线程重跑，可并存")
        if READ_GEN in txt:
            return ("P3 依附 P2",
                    f"{scr} 不解码，只读 {READ_GEN} ⇒ 换线程重跑结果恒等，等于白跑", "随 P2 解决")
        return ("PX 未归类", f"{scr} 既不解码也不读生成样本", "需人工判定")

    recs = []
    for _, r in a1.iterrows():
        cls, why, cost = classify(r["产物"])
        recs.append(dict(产物=r["产物"], 阶段=r["阶段"], 生成脚本=r["生成脚本"],
                         引用许可=r["引用许可"], 定性类=cls, 定性依据=why,
                         补测代价=cost,
                         处置=("补测后改写为 A4/A5" if cls.startswith(("P2", "P3", "P4"))
                             else ("保持 A1" if cls.startswith("P1") else "另立标签"))))
    dA1 = pd.DataFrame(recs)
    dist = dA1["定性类"].value_counts().to_dict()
    lg(f"定性分布：{dist}")

    ck("R01", len(dA1) == len(a1) and "PX 未归类" not in dist,
       f"A1 {len(a1)} 件全部归类，合计 = 件数：" + "、".join(f"{k} {v}" for k, v in sorted(dist.items())))

    p5 = dA1[dA1["定性类"].str.startswith("P5")]
    ok2 = all(n.endswith(".pt") or "运行日志" in n
              or "耗时" in (Q3 / n).read_text(encoding="utf-8", errors="replace")
              for n in p5["产物"])
    ck("R02", len(p5) > 0 and ok2,
       f"P5 的 {len(p5)} 件证据成立（权重后缀 / 日志含「耗时」）：" + "、".join(p5["产物"]))

    # ---------------- 2. 三条源码判据（P1–P4 的分界就在这里） ----------------
    q3d = src["q3d_T3.3_生成质量评估.py"]
    q3f = src["q3f_T3.4_跨风格迁移.py"]
    q3c = src["q3c_T3.2_生成模型.py"]
    ck("R03", not DECODE_CALL.search(q3d) and not LOAD_CKPT.search(q3d)
              and READ_GEN in q3d,
       f"q3d（T3.3）源码零解码调用、且读 {READ_GEN} ⇒ 换线程重跑恒等，故 T3.3 必须随上游解决")
    ck("R04", bool(DECODE_CALL.search(q3f)) and bool(LOAD_CKPT.search(q3f)),
       "q3f（T3.4）源码含 T.load 与 decode 调用 ⇒ 可独立并存补测")
    ck("R05", bool(TRAIN_LOOP.search(q3c)),
       "q3c（T3.2）源码含训练循环（backward/step）⇒ 其指标表属重训族，不可补测")

    # ---------------- 3. 引用面 ----------------
    pas = json.loads(PASS.read_text(encoding="utf-8"))
    used = [e for e in pas["entries"]
            if any("论文" in str(u) for u in (e.get("used_in") or []))]
    # 章节号取 used_in 里第一条「论文 N」；斜杠形式 `论文 4 / 5 / 6` 保留为 "4/5/6"
    # （一张图跨三章时归到任何单章都是假精确）。版式类量（行宽）不属于任何一章 ⇒ 全文。
    CHAPTER_OVERRIDE = {"t41_w_in": "全文"}
    rows, unmapped = [], []
    for e in used:
        p = str(e["source_artifact"])
        name = Path(p).name
        chapter = CHAPTER_OVERRIDE.get(str(e["id"]), "未编号")
        if chapter == "未编号":
            for u in e.get("used_in") or []:
                m = re.search(r"论文\s*([0-9]+(?:\s*/\s*[0-9]+)*)", str(u))
                if m:
                    chapter = re.sub(r"\s*/\s*", "/", m.group(1))
                    break
        if name in permit:
            pm, note = permit[name], "登记表内"
        else:
            pm, note = out_of_scope(p)
            if pm == "未映射":
                unmapped.append(p)
        rows.append(dict(护照id=e["id"], 章节=chapter, 产物=name, 来源=p,
                         引用许可=pm, 处置说明=note, 写法约束=constraint(pm)))
    dRef = pd.DataFrame(rows)

    ck("R06", len(dRef) == len(used) and (dRef["章节"] == "未编号").sum() == 0,
       f"引用面 {len(dRef)} 条 = 护照里 used_in 含「论文」的条目数；章节标签无空"
       f"（第 4 章 {int((dRef['章节'] == '4').sum())}、第 5 章 {int((dRef['章节'] == '5').sum())}、"
       f"第 6 章 {int((dRef['章节'] == '6').sum())}、跨章 {int((dRef['章节'] == '4/5/6').sum())}、"
       f"全文 {int((dRef['章节'] == '全文').sum())}）")

    a1ref = dRef[dRef["引用许可"].str.startswith("不引小数位")]
    srcs = set(a1ref["产物"])
    ck("R07", srcs <= {"T3.2_汇总.json", "T3.3_汇总.json", "T3.4_汇总.json"},
       f"落在 A1 的 {len(a1ref)} 条数值全部来自 T3.2/T3.3/T3.4 三个汇总："
       + "、".join(f"{k} {v} 条" for k, v in a1ref["产物"].value_counts().items()))

    ck("R08", not unmapped,
       "范围外来源全部有映射（T3.5b_复核 → 继承 A4；Q1/Q2/底座链 → 等价 A3；赛题 PDF → 方法学声明；"
       "T4.0c → 引单线程重算；T4.3_图注 → 逐值继承；复现性声明 → 方法学）"
       + ("" if not unmapped else "；未映射：" + "、".join(sorted(set(unmapped)))))

    ck("R09", "AI 使用声明" in Path(__file__).read_text(encoding="utf-8"),
       "脚本内含 AI 使用声明（§3.4.3(F) R09）")

    # ---------------- 落盘 ----------------
    STATE.mkdir(parents=True, exist_ok=True)
    dA1.to_csv(OUT_A1, index=False, encoding="utf-8-sig")
    dRef.to_csv(OUT_REF, index=False, encoding="utf-8-sig")

    # 汇总要真落一份进产物：护照的 json_path 只能取到产物里的值，
    # 「登记成 len」过不了 reconcile 的逐条重算（§3.4.2(e) 的教训）。
    n_ck = len(CK)
    n_fail = len([c for c, ok, _ in CK if not ok])
    summ = dict(
        口径="state/model_plan.md §3.4.3（2026-10-24 14:25 冻结）",
        A1件数=len(dA1),
        定性分布={k: int(v) for k, v in dA1["定性类"].value_counts().items()},
        # 键取类别前缀本身（P1..P5），**不能用 enumerate 编号** —— 某一类归零后
        # enumerate 会把 P5 的数偷偷贴到 P4 上（T4.0c 之后 P4 恰好归零，就是这么发现的）
        # P1..P5 一律给键（归零的也留 0），否则下游按 key 取会 KeyError
        定性计数={f"P{i}": int(dA1["定性类"].str.startswith(f"P{i} ").sum())
              for i in range(1, 6)},
        可补测件数=int(dA1["定性类"].str.startswith(("P2", "P3", "P4")).sum()),
        不可补测件数=int(dA1["定性类"].str.startswith("P1").sum()),
        引用面条数=len(dRef),
        # 章节同理恒留 4/5/6 —— T4.2 纠正 `used_in` 章节标注后，第 5 章的 A1 归零，
        # 用 value_counts 会让 "5" 这个键消失、q4d 取 `A1按章节.5` 直接 KeyError。
        章节分布={c: int((dRef["章节"] == c).sum()) for c in ("4", "5", "6")},
        许可分布={k: int(v) for k, v in dRef["引用许可"].value_counts().items()},
        许可计数={
            "A1": int(dRef["引用许可"].str.startswith("不引小数位").sum()),
            "A2": int(dRef["引用许可"].str.startswith("可引（与声明").sum()),
            "A3": int((dRef["引用许可"] == "可引").sum()),
            "A4": int(dRef["引用许可"].str.startswith("引单线程重算").sum()),
            "A4继承": int((dRef["引用许可"] == "继承 A4").sum()),
            "等价A3": int(dRef["引用许可"].str.startswith("等价 A3").sum()),
            "方法学": int((dRef["引用许可"] == "方法学声明").sum()),
        },
        A1按来源={k: int(v) for k, v in a1ref["产物"].value_counts().items()},
        # 上面那块的键里带点（`T3.3_汇总.json`），护照 json_path 取不到 ⇒ 另存一套
        # 点号安全的短键，供 q4d 逐条登记。
        来源计数={f"T{i}": int(a1ref["产物"].str.startswith(f"T3.{i}_").sum())
              for i in (2, 3, 4)},
        A1按章节={c: int((a1ref["章节"] == c).sum()) for c in ("4", "5", "6")},
        断言数=n_ck,
        断言失败=n_fail,
    )
    (STATE / "T4.0b_汇总.json").write_text(
        json.dumps(summ, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lg("")
    lg("引用面 × 许可：")
    for k, v in dRef["引用许可"].value_counts().items():
        lg(f"  {k:52s} {v:3d} 条")
    lg("")
    lg("按章节：" + "、".join(f"第 {c} 章 {int((dRef['章节'] == c).sum())} 条"
                          for c in ("4", "5", "6")))
    nck = len(CK)
    fails = [c for c, ok, _ in CK if not ok]
    lg("")
    lg("=" * 78)
    lg(f"断言 {nck - len(fails)}/{nck} 通过" + (f"，失败项 {fails}" if fails else ""))
    (Q3 / "T4.0b_运行日志.txt").write_text("\n".join(LOG), encoding="utf-8")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
