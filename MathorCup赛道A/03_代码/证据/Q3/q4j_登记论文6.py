# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 AI 编码助手 WorkBuddy（模型 DeepSeek-V4.1-Flash，开发机构 深度求索（DeepSeek），使用日期 2026-10-25）辅助生成；口径、判据与数值结论由参赛队复核。
"""q4j_登记论文6.py  —  把 6.1–6.4 要引的数登记进数字护照（幂等 upsert）

为什么要有这一件：
  * 6.1/6.2 的多数锚点在护照里已有（q3_base_* / q3_style_tierA_count），只补缺的 9 + 12 条。
  * 6.4 的麻烦在于「同名不同口径」：护照里的 q3_tr_div_c1/c4/c5、q3_tr_k_c5、q3_tr_mmd_c0/c5
    全部是**默认线程（R0）**的值，而 6.4 的写法约束是「一律引 R1 单线程」。两者是不同的量，
    故 R1 另立 id（后缀 _r1），不覆盖、不复用、也不改名（改既有 id 的值会让 5 份旧报告失锚）。
  * 判据 D 的修正口径另立 *_fix 一族：T3.4 原式已作废（Z 空间 z 值直比物理阈值），
    原式的两条 id（t40c_c5_t2n_r1、q3_tr_defect_real_dms）保留但 6.4 不引。

前置：先跑 q4i_论文6取数.py 生成 证据/Q3/论文6取数.json（本脚本只从该文件取值，不手抄）。
"""
from __future__ import annotations

import json
from pathlib import Path

COMP = Path(__file__).resolve().parents[2]
NUM = COMP / "state" / "numbers.json"
ART = COMP / "证据" / "Q3" / "论文6取数.json"
AT = "2026-10-25T09:06:45+08:00"

# (id, 锚点键, display, used_in, meaning)
SPEC: list[tuple[str, str, str, list[str], str]] = [
    # ---------------- 6.1 底座诊断 ----------------
    ("q3_base_silhouette_k3", "base_k3", "0.1267", ["论文 6.1 节"],
     "T3.0 全样本 K=3 的轮廓系数（K=2 的 0.5061 是 6 只样本造成的假信号，K=3 起断崖）"),
    ("q3_base_rand_mean", "base_rand_mean", "0.3009", ["论文 6.1 节"],
     "随机剔 6 点（200 次）后 K=2 轮廓系数的零分布均值"),
    ("q3_base_rand_min", "base_rand_min", "0.0721", ["论文 6.1 节"],
     "随机剔 6 点零分布的最小值（主体 0.0646 低于它 ⇒ A05b 判据成立）"),
    ("q3_base_rand_reps", "base_rand_reps", "200", ["论文 6.1 节"],
     "随机剔 6 点零模型的重复次数"),
    ("q3_body_n", "base_body_n", "244", ["论文 6.1 节"],
     "剔除 6 只非检出最多样本后的主体样本数"),
    ("q3_base_minor_low_min", "base_minor_low_min", "32", ["论文 6.1 节"],
     "小簇 6 只中「逐点 z<−3 的特征数」的最小值"),
    ("q3_base_minor_low_max", "base_minor_low_max", "47", ["论文 6.1 节"],
     "小簇 6 只中「逐点 z<−3 的特征数」的最大值"),
    ("q3_base_minor_share", "base_minor_share", "2.4%", ["论文 6.1 节"],
     "全样本 K=2 最小簇的样本占比"),
    ("q3_base_minor_maxz", "base_minor_maxz_med", "9.0709", ["论文 6.1 节"],
     "小簇成员「逐点最大绝对 z」的中位数（9 个标准差的量级）"),
    # ---------------- 6.2 条件生成与退化方案 ----------------
    ("q3_style_n", "style_n", "22", ["论文 6.1 节", "论文 6.2 节"],
     "tasting_category_fine 的风格数（与 T3.1 的 13+7+2 自洽）"),
    ("q3_style_tierB_count", "style_B_count", "7", ["论文 6.2 节"],
     "B 档（5≤n<10）的风格数：只报画像、不生成"),
    ("q3_style_tierC_count", "style_C_count", "2", ["论文 6.2 节"],
     "C 档（n<5）的风格数：不生成、不画像"),
    ("q3_style_tierB_samples", "style_B_samples", "48", ["论文 6.2 节"],
     "B 档样本合计"),
    ("q3_style_tierC_samples", "style_C_samples", "7", ["论文 6.2 节"],
     "C 档样本合计（Brut 4 + Faro 3）"),
    ("q3_style_max_n", "style_max_n", "31", ["论文 6.2 节"],
     "最大风格的样本量（Blond）"),
    ("q3_style_tierA_min_n", "style_A_min_n", "10", ["论文 6.2 节", "论文 6.4 节"],
     "A 档内最小风格的样本量（Dubbel / Kriek / Saison 各 10，恰压在门槛上）"),
    ("q3_style_min_n", "style_min_n", "3", ["论文 6.2 节"],
     "最小风格的样本量（Faro）"),
    ("q3_cvB_units", "cv_b_units", "65", ["论文 6.2 节"],
     "主判据 B 的单元数（5 折 × 13 个 A 档风格）"),
    ("q3_cvae_d", "cvae_d", "16", ["论文 6.2 节"],
     "CVAE 潜维（T3.2 配置，§3.3.3 冻结）"),
    ("q3_cvae_epochs_max", "cvae_epochs_max", "1500", ["论文 6.2 节"],
     "CVAE 训练轮次上限；不启用早停，跑满即停"),
    ("q3_gen_per_style", "gen_per_style", "200", ["论文 6.2 节", "论文 6.3 节"],
     "每风格生成条数（与真实样本量脱钩，使核检验样本量可比）"),
    # ---------------- 6.4 迁移六路线（R1 单线程 = 现役口径） ----------------
    ("q3_style_pils_n", "style_pils_n", "11", ["论文 6.4 节"],
     "源风格 Pils/Lager 的样本量"),
    ("q3_style_tripel_n", "style_tripel_n", "28", ["论文 6.4 节"],
     "目标风格 Tripel 的样本量"),
    ("q3_tr_div_c0_r1", "r1_div_c0", "0.769068", ["论文 6.4 节"],
     "T3.4（R1 单线程）C0 不迁移路线的离散度比中位——「什么都不做」的参照"),
    ("q3_tr_div_c1_r1", "r1_div_c1", "0.368242", ["论文 6.4 节"],
     "T3.4（R1）C1 直接换条件的离散度比中位（默认线程为 q3_tr_div_c1 = 0.3719，不同口径）"),
    ("q3_tr_div_c2_r1", "r1_div_c2", "0.367728", ["论文 6.4 节"],
     "T3.4（R1）C2 朴素平移的离散度比中位"),
    ("q3_tr_div_c3_r1", "r1_div_c3", "0.366625", ["论文 6.4 节"],
     "T3.4（R1）C3 去风格化的离散度比中位"),
    ("q3_tr_div_c4_r1", "r1_div_c4", "0.292439", ["论文 6.4 节"],
     "T3.4（R1）C4 OT 路线的离散度比中位（最低，凸组合导致收缩更重）"),
    ("q3_tr_k_c5_r1", "r1_k_c5", "2.654933", ["论文 6.4 节"],
     "T3.4（R1）C5 尺度校准 k 的均值（默认线程为 q3_tr_k_c5 = 2.668319）"),
    ("q3_tr_mmd_c0_r1", "r1_mmd_c0", "0.250249", ["论文 6.4 节"],
     "T3.4（R1）事后诊断：C0 源谱与真实 Tripel 的同核宽 MMD²"),
    ("q3_tr_mmd_c5_r1", "r1_mmd_c5", "0.018713", ["论文 6.4 节"],
     "T3.4（R1）事后诊断：C5 与真实 Tripel 的同核宽 MMD²（默认线程为 q3_tr_mmd_c5 = 0.020011）"),
    ("q3_tr_destyle_drop", "tr_destyle_drop", "0.014354", ["论文 6.4 节"],
     "T3.4：C3−C2 的 η 差里为负那两折的跌幅（另三折为 0，中位 0 ⇒「必须先去风格化」撤回）"),
    ("q3_tr_c5_dms_fix", "fix_c5_dms", "0.9751", ["论文 6.4 节"],
     "判据 D 修正口径：C5 的 DMS 超阈比例（五折均值，T3.5b R1 订正对照）"),
    ("q3_tr_true_dms_fix", "fix_true_dms", "0.8929", ["论文 6.4 节"],
     "判据 D 修正口径：真实 Tripel 的 DMS 超阈比例"),
    ("q3_tr_over_dms", "fix_over_dms", "0.082207", ["论文 6.4 节"],
     "判据 D 修正口径：C5 在 DMS 上超出 max(源谱, 真实T) 的量（实质量级）"),
    ("q3_tr_c5_x4vg_fix", "fix_c5_x4vg", "0.0029", ["论文 6.4 节"],
     "判据 D 修正口径：C5 的 X4VG 超阈比例（上界为 0，故该值即越界量；绝对量不到一条样本）"),
    ("q3_tr_c5_diac_fix", "fix_c5_diac", "0.3850", ["论文 6.4 节"],
     "判据 D 修正口径：C5 的双乙酰超阈比例"),
    ("q3_tr_true_diac_fix", "fix_true_diac", "0.4644", ["论文 6.4 节"],
     "判据 D 修正口径：真实 Tripel 的双乙酰超阈比例"),
    ("q3_tr_c5_t2n_fix", "fix_c5_t2n", "0.0689", ["论文 6.4 节"],
     "判据 D 修正口径：C5 的 t2n 超阈比例（作废口径曾把它算成 0.950207，方向相反）"),
    ("q3_tr_true_t2n_fix", "fix_true_t2n", "0.1075", ["论文 6.4 节"],
     "判据 D 修正口径：真实 Tripel 的 t2n 超阈比例（作废口径 0.928854）"),
    # 注：离散度比最大位移与「R1 异于 R0 的件数」在护照里已有 t40c_dis_abs / t40c_changed，
    # 同一个量不另立 id（首版曾误立 q3_tr_dis_shift / q3_t40c_diff_files，已在 DROP 段删除）。
]

# 首版误立的重复 id：与既有条目同量同值，删新留旧（删前断言两值相等，防误删真变更）
DROP: dict[str, str] = {
    "q3_tr_dis_shift": "t40c_dis_abs",          # 位移.离散比最大绝对
    "q3_t40c_diff_files": "t40c_changed",       # 线程差异.R1异于R0件数
}

# 既有条目的 used_in 需要补章号的（值不动，只补引用面归属）
USED_ADD: dict[str, list[str]] = {
    "q2_pool_all_227": ["论文 6.1 节", "论文 6.3 节"],
    "q2_sample_n": ["论文 6.1 节"],
    "q3_t5_a195": ["论文 6.2 节"],
    "t40c_dis_abs": ["论文 6.4 节"],
    "t40c_changed": ["论文 6.4 节"],
}


def main() -> int:
    raw = NUM.read_text(encoding="utf-8")
    d = json.loads(raw)
    # 逐字节复现断言：只有能原样还原才允许整体重写（见工作区记忆「numbers.json 只能 dump 复现」）
    assert json.dumps(d, ensure_ascii=False, indent=2) + "\n" == raw, "numbers.json 无法逐字节复现，停止"

    art = json.loads(ART.read_text(encoding="utf-8"))
    A = art["登记锚点"]
    E = d["entries"]
    by_id = {e["id"]: e for e in E}
    assert len(by_id) == len(E), "护照内已有重复 id，先修再去重"

    add, upd = [], []
    for pid, key, disp, used, meaning in SPEC:
        assert key in A, f"锚点 {key} 不在 {ART.name} 里"
        val = A[key]
        ent = {
            "id": pid,
            "value": val,
            "display": disp,
            "meaning": meaning,
            "source_artifact": "证据/Q3/论文6取数.json",
            "json_path": "登记锚点." + key,
            "generated_by": "python 证据/Q3/q4i_论文6取数.py",
            "at": AT,
            "used_in": used,
        }
        if pid in by_id:
            old = by_id[pid]
            if old.get("value") != val or old.get("display") != disp:
                raise SystemExit(f"[FATAL] {pid} 已存在且值/写法不同："
                                 f"{old.get('value')}/{old.get('display')} vs {val}/{disp}")
            merged = list(dict.fromkeys(list(old.get("used_in", [])) + used))
            if merged != old.get("used_in"):
                old["used_in"] = merged
                upd.append(pid)
            continue
        add.append(ent)

    # 删掉首版误立的重复 id：删前必须断言它与保留者同值，否则说明不是重复而是真变更
    dropped: list[str] = []
    for dup, keep in DROP.items():
        if dup not in by_id:
            continue
        if keep not in by_id:
            raise SystemExit(f"[FATAL] DROP 的保留项不存在：{keep}")
        assert by_id[dup]["value"] == by_id[keep]["value"], f"{dup} 与 {keep} 值不同，不是重复"
        E.remove(by_id[dup])
        by_id.pop(dup)
        dropped.append(dup)

    # 已存在同值同义但不同 id 的（重复登记）必须报出来，不能静默新增
    for pid, key, disp, used, meaning in SPEC:
        if pid in by_id:
            continue
        val = A[key]
        twin = [e["id"] for e in E
                if isinstance(e.get("value"), (int, float)) and isinstance(val, (int, float))
                and abs(e["value"] - val) < 1e-12
                and e["id"] not in {s[0] for s in SPEC}]
        if twin:
            print(f"[提示] {pid} = {val} 与既有 {twin} 同值；若为同一个量应复用而非新增")

    if not add and not upd and not dropped:
        print("无需改动（全部已登记且 used_in 一致）")
        return 0

    E.extend(add)
    for pid, extra in USED_ADD.items():
        e = by_id.get(pid)
        if e is None:
            raise SystemExit(f"[FATAL] USED_ADD 指向不存在的 id：{pid}")
        merged = list(dict.fromkeys(list(e.get("used_in", [])) + extra))
        if merged != e.get("used_in"):
            e["used_in"] = merged
            upd.append(pid)

    NUM.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 写完立刻复核：条数、重复 id、逐条值可从 json_path 取回
    d2 = json.loads(NUM.read_text(encoding="utf-8"))
    E2 = d2["entries"]
    ids = [e["id"] for e in E2]
    assert len(ids) == len(set(ids)), f"写后出现重复 id：{[i for i in ids if ids.count(i) > 1][:5]}"
    assert len(E2) == len(E) , f"写后条数不符：{len(E2)} vs {len(E)}"
    for e in E2:
        if e["source_artifact"] == "证据/Q3/论文6取数.json":
            node = art
            for seg in e["json_path"].split("."):
                node = node[seg]
            assert abs(float(node) - float(e["value"])) < 1e-15, f"{e['id']} 取回值与登记值不符"
    print(f"新增 {len(add)} 条、删除重复 {len(dropped)} 条 "
          f"（{', '.join(dropped) if dropped else '无'}）、used_in 变更 {len(set(upd))} 条；"
          f"护照 {len(E2)} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
