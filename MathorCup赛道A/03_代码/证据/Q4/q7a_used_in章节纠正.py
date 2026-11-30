# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（Claude 系列模型，Anthropic，2026-10-24）辅助生成；口径、判据与数值结论由参赛队复核。
"""T4.2 前置：纠正 `numbers.json` 里 `used_in` 的章节混标（只改标注、不改值）。

口径：state/model_plan.md §3.4.11（2026-10-24 19:58 冻结）

三条硬规矩
----------
1. **章由证据路径决定**：`证据/Q1/` → 4、`证据/Q2/` → 5、`证据/Q3/` → 6、
   `state/T4.0c_` → 6（T3.4 单线程重跑）；元统计（复现性声明、引用面自身计数、
   图件排版口径、T4.3 派生数）**无归属，跳过并打印条数**。不用 id 前缀 ——
   id 是人起的名字，`source_artifact` 才是硬事实。
2. **只动章号**：`.x` 保留（节号未定），旧节号**不沿用**（`论文 5.3 节` → `论文 6.x`，
   因为 5.3 属于第 5 章的规划，搬到 §6.3 就是凭空造一节），`章图注` 与括号说明保留。
3. **每一处改动进迁移表**，旧值可回放；`value` 等字段一律不动（E04 用 md5 验）。

用法：
    python 证据/Q4/q7a_used_in章节纠正.py            # 幂等，首跑有改动、再跑 0 改动
    python 证据/Q4/q7a_used_in章节纠正.py --dry-run  # 只打印，不写盘
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PASS = ROOT / "state" / "numbers.json"
MIG = ROOT / "state" / "T4.2_used_in_章节纠正.csv"
SUMM = ROOT / "state" / "T4.2_章节纠正汇总.json"
GEN = "证据/Q4/q7a_used_in章节纠正.py"
COLS = ["id", "目标章", "依据", "原 used_in", "新 used_in", "改动 token 数", "原 token", "新 token"]

# 归属表：(前缀, 目标章, 依据说明)；顺序即优先级
RULES = [
    ("证据/Q1/", "4", "证据在 Q1 目录 ⇒ 第 1 问 ⇒ 第 4 章"),
    ("证据/Q2/", "5", "证据在 Q2 目录 ⇒ 第 2 问 ⇒ 第 5 章"),
    ("证据/Q3/", "6", "证据在 Q3 目录 ⇒ 第 3 问 ⇒ 第 6 章"),
    ("state/T4.0c_", "6", "T4.0c 是 T3.4 的单线程重跑，T3.4 属第 3 问 ⇒ 第 6 章"),
]

# 三条改写正则：章图注 / .x 后缀 / 节或裸章号
R_CH = re.compile(r"^论文\s*[456]\s*章图注(.*)$")
R_X = re.compile(r"^论文\s*[456]\.x(\s+\S+)?$")
R_SEC = re.compile(r"^论文\s*[456](?:\.\d+)?\s*(?:节)?\s*(（.*）)?$")


def target_of(src: str) -> tuple[str | None, str]:
    s = str(src or "").replace("\\", "/")
    for pre, ch, why in RULES:
        if s.startswith(pre):
            return ch, why
    return None, "元统计 / 无问归属，跳过"


def rewrite(tok: str, target: str) -> str:
    """把一个「论文 …」token 的章号换成 target；改不动就抛——不许静默放过。"""
    if not tok.startswith("论文"):
        return tok
    m = R_CH.match(tok)
    if m:
        return f"论文 {target} 章图注{m.group(1)}"
    m = R_X.match(tok)
    if m:
        return f"论文 {target}.x" + (m.group(1) or "")
    m = R_SEC.match(tok)
    if m:
        return f"论文 {target}.x" + (m.group(1) or "")
    raise ValueError(f"无法改写的 token：{tok!r}")


def chapter_of(tok: str) -> str | None:
    m = re.search(r"论文\s*([456])", tok)
    return m.group(1) if m else None


def flat(items) -> list:
    """把「字符串里装 JSON 列表」的旧形态摊平；其余原样。"""
    out: list = []
    for it in (items or []):
        if isinstance(it, str) and it.startswith("["):
            try:
                parsed = json.loads(it)
            except Exception:                              # noqa: BLE001
                out.append(it)
                continue
            out.extend(parsed if isinstance(parsed, list) else [it])
        else:
            out.append(it)
    return out


def val_md5(entries: list[dict]) -> str:
    """除 used_in 以外全部字段的指纹（E04：值不许动）。"""
    keep = sorted(
        json.dumps({k: v for k, v in e.items() if k != "used_in"},
                   ensure_ascii=False, sort_keys=True)
        for e in entries)
    return hashlib.md5("\n".join(keep).encode("utf-8")).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    at = datetime.now().astimezone().isoformat(timespec="seconds")
    pas = json.loads(PASS.read_text(encoding="utf-8"))
    E = pas["entries"]
    h_before = val_md5(E)

    mig: list[dict] = []
    skipped: Counter = Counter()
    n_tok = 0
    n_ent = 0
    for e in E:
        old_raw = json.loads(json.dumps(e.get("used_in") or []))       # 深拷贝留底
        target, why = target_of(e.get("source_artifact"))
        items = flat(old_raw)
        if target is None:
            # 无归属：只在「有旧形态」时摊平（消除坑），章号一律不动
            if items != list(old_raw):
                e["used_in"] = items
                skipped["摊平旧形态"] += 1
                mig.append({"id": e["id"], "目标章": "", "依据": why,
                            "原 used_in": json.dumps(old_raw, ensure_ascii=False),
                            "新 used_in": json.dumps(items, ensure_ascii=False),
                            "改动 token 数": 0, "原 token": "", "新 token": "（仅摊平旧形态）"})
                n_ent += 1
            else:
                skipped["无归属跳过"] += 1
            continue
        changed = False
        pairs = []
        for i, it in enumerate(items):
            if not isinstance(it, str) or "论文" not in it:
                continue
            cur = chapter_of(it)
            if cur is None:
                continue
            if cur == target:
                continue
            new = rewrite(it, target)
            assert chapter_of(new) == target, (it, new)
            items[i] = new
            pairs.append((it, new))
            changed = True
            n_tok += 1
        if changed or items != list(old_raw):
            e["used_in"] = items
            if changed:
                n_ent += 1
            mig.append({"id": e["id"], "目标章": target, "依据": why,
                        "原 used_in": json.dumps(old_raw, ensure_ascii=False),
                        "新 used_in": json.dumps(items, ensure_ascii=False),
                        "改动 token 数": len(pairs),
                        "原 token": " ; ".join(a for a, _ in pairs),
                        "新 token": " ; ".join(b for _, b in pairs)})
        else:
            skipped["已是目标章"] += 1

    h_after = val_md5(E)

    # E05：迁移表自洽 —— Σ改动 token == 实际改动数；且每行能「新值 + 原 token」回放旧值
    sum_tok = sum(r["改动 token 数"] for r in mig)
    replay_bad = []
    for r in mig:
        if not r["改动 token 数"]:
            continue
        old_raw, new_raw = json.loads(r["原 used_in"]), json.loads(r["新 used_in"])
        if not isinstance(old_raw, list) or any(isinstance(x, str) and x.startswith("[") for x in old_raw):
            continue                                   # 旧形态（字符串装列表）不参与回放
        back = list(new_raw)
        for a, b in zip(r["原 token"].split(" ; "), r["新 token"].split(" ; ")):
            if b in back:
                back[back.index(b)] = a
        if back != old_raw:
            replay_bad.append(r["id"])

    # E02：复检——凡有目标章的 entry，每个「论文」token 章号都等于目标章
    bad = []
    for e in E:
        target, _ = target_of(e.get("source_artifact"))
        if target is None:
            continue
        for it in flat(e.get("used_in")):
            if isinstance(it, str) and "论文" in it:
                c = chapter_of(it)
                if c is not None and c != target:
                    bad.append(f"{e['id']}: {it} (应 {target})")

    # 待定清单：来源判不出问、但标签里已经写了章号的条目 —— 不猜，列出来交 T4.2。
    # 例外：`state/T4.3_图注数字.json` 的 22 条**章号由图件登记表决定**（q6a 按图号
    # 现算写入），那是有依据的，不算待定。
    DERIVED_FROM_FIG = {"state/T4.3_图注数字.json"}
    todo, n_derived = [], 0
    for e in E:
        target, _ = target_of(e.get("source_artifact"))
        if target is not None:
            continue
        if str(e.get("source_artifact")) in DERIVED_FROM_FIG:
            n_derived += 1
            continue
        for it in flat(e.get("used_in")):
            c = chapter_of(it) if isinstance(it, str) and "论文" in it else None
            if c:
                todo.append({"id": e["id"], "现有标签": it,
                             "来源": e.get("source_artifact")})

    print(f"E01 归属：改动条目 {n_ent}（token {n_tok}），迁移表 {len(mig)} 行")
    print(f"     图注派生（章由图件登记表决定，已正确）：{n_derived} 条")
    print(f"     待定（元统计却已写章号）：{len(todo)} 条"
          + (f" → {[t['id'] for t in todo[:4]]}" if todo else ""))
    print("     跳过分类：" + "、".join(f"{k} {v}" for k, v in sorted(skipped.items())))
    print(f"E02 章号复检：不符 {len(bad)} 条" + (f" → {bad[:5]}" if bad else ""))
    print(f"E04 值指纹：{h_before[:16]} → {h_after[:16]}  {'一致' if h_before == h_after else '★变了★'}")
    print(f"E05 迁移表自洽：Σ改动 token {sum_tok} vs 实际 {n_tok}；"
          f"回放不符 {len(replay_bad)} 条" + (f" → {replay_bad[:5]}" if replay_bad else ""))
    if mig:
        print("\n改动样例（前 6 行）：")
        for r in mig[:6]:
            print(f"  {r['id']:22s} 章{r['目标章']:1s} {r['原 token']}  →  {r['新 token']}")

    if args.dry_run:
        print("\n--dry-run：未写盘")
        return 0
    if bad or h_before != h_after or sum_tok != n_tok or replay_bad:
        print("\n断言失败，拒绝写盘")
        return 1

    # 迁移表是**一次性审计记录**：没有改动时绝不覆盖它（覆盖式写会永久丢审计面）
    n_prev = 0
    if mig:
        with MIG.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLS)
            w.writeheader()
            w.writerows(mig)
    elif MIG.exists():
        with MIG.open(encoding="utf-8-sig", newline="") as fh:
            n_prev = sum(1 for _ in csv.DictReader(fh))
        print(f"\n本次 0 改动：保留既有迁移表（{n_prev} 行），不覆盖")
    if n_ent:
        PASS.write_text(json.dumps(pas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summ = {"口径": "state/model_plan.md §3.4.11", "生成": GEN, "生成时刻": at,
            "改动条目数": n_ent, "改动token数": n_tok, "迁移表行数": len(mig),
            "跳过": dict(sorted(skipped.items())),
            "E02不符": bad, "E04值指纹": {"前": h_before, "后": h_after,
                                        "一致": h_before == h_after},
            "E05": {"Σ改动token": sum_tok, "实际改动token": n_tok,
                    "回放不符": replay_bad},
            "本次改动条目": n_ent, "保留既有迁移表行数": n_prev,
            "图注派生条数": n_derived, "待定清单": todo,
            "说明": "元统计（复现性声明 / 引用面自身计数 / 图件排版口径 / T4.3 派生数）"
                    "不属任何一问，跳过不给章号"}
    SUMM.write_text(json.dumps(summ, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n落盘：{MIG.relative_to(ROOT)} / {SUMM.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
