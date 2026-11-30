# -*- coding: utf-8 -*-
"""T4.2 成文前：把 `used_in` 的章/节号按章节骨架一次性裁定。

口径：`state/T4.2_章节骨架.md`（21 节：4.1–4.7 / 5.1–5.7 / 6.1–6.7）

三类要改的写法
--------------
1. **占位符** `论文 N.x`（49 条，T3.0/T3.1/T3.2/T3.5b/T3.6/T3.6b）→ 落到具体节。
2. **只到章** `论文 5 章`（54 条 Q2 数）→ 补到 5.1–5.6。
3. **错标**：Q1 的 acc/QWK 标到 4.3（骨架在 4.4）、T3.0 的 CH/DB 标到 5.3（Q3 在第 6 章）、
   复现性台账标到 5.7（Q3 方法，应在 6.2）。

硬规矩
------
1. 只改 `used_in` 里含「论文」的 token；`摘要` / `报告 NN` / `图注 Fx_y` 原样保留。
2. 一个数若两章都要引（如 q36_kstar：4.1 定标尺、6.6 反解），给两个 token，**前一个定主章**。
3. 值不动：写盘前用「除 used_in 以外全部字段的 md5」自证（E04 同款）。
4. 幂等：已是目标写法就 0 改动；迁移表只在有改动时写（不覆盖历史审计面）。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）编写；节号归属按 `T4.2_章节骨架.md` 的
「引用点」逐条落位，未新增骨架之外的节；裁定结果由人工复核。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from datetime import datetime
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
PASS = ROOT / "state" / "numbers.json"
MIG = ROOT / "state" / "T4.2_used_in节号裁定.csv"
SUMM = ROOT / "state" / "T4.2_节号裁定汇总.json"
BASE = ROOT / "state" / "numbers.json.bak-merge-20261024"   # q9a 之前的本地 290 条基线
GEN = "证据/Q4/q9a_used_in节号裁定.py"
COLS = ["id", "目标节", "原 used_in", "新 used_in"]

MAP: dict[str, list[str]] = {}


def put(ids, labels):
    if isinstance(ids, str):
        ids = [ids]
    for i in ids:
        assert i not in MAP, f"{i} 重复登记"
        MAP[i] = list(labels) if isinstance(labels, list) else [labels]


# ---------------- 第 4 章（Q1） ----------------
put("q1_rho_median", ["论文 4.3 节", "论文 4 章图注"])
put("q1_qwk_median", ["论文 4.4 节", "论文 4 章图注"])
put("q1_f1_macro_median", ["论文 4.4 节"])
put("q1_acc_median", ["论文 4.4 节", "论文 4 章图注"])
put("q1_acc_baseline_median", ["论文 4.4 节", "论文 4 章图注"])

# ---------------- 第 5 章（Q2） ----------------
put(["q2_pool_aroma_218", "q2_graph_edges_218", "q2_collinear_ari",
     "q2_soft_beta", "q2_soft_r2"], "论文 5.1 节")
put(["q2_sample_n", "q2_graph_m_tests_218", "q2_graph_modularity_sd",
     "q2_graph_n_communities", "q2_graph_largest_module_share",
     "q2_graph_neg_edge_share", "q2_graph_tau_fdr_q001", "q2_graph_edges_q001",
     "q2_graph_min_eigen_218", "q2_graph_neg_eigen_218", "q2_betweenness_cv_q05",
     "t43_f51_density", "t43_f51_sig_share", "t43_f51_modularity",
     "t43_f51_absr"], "论文 5.2 节")
put(["q2_p1_candidates_218", "q2_p2_lt3_dims_218", "q2_p2_nonzero_median_218",
     "q2_p3_distinct_top3_218", "q2_p3_top1_isoborneol",
     "q2_p1p2_jaccard_median", "q2_p1p2_jaccard_mean", "q2_p1p2_bootstrap_median",
     "q2_p1p2_zero_overlap", "q2_p1p3_zero_overlap", "q2_p3_distinct_combos",
     "q2_p1p3_zero_count_full", "q2_p1p2_defined", "q2_p1p3q001_defined",
     "q2_p2p3q001_defined", "t43_f53_nonzero_p1p2", "t43_f53_jac_med_p1p2",
     "t43_f53_zero_p1p3", "t43_f53_zero_p2p3"], "论文 5.3 节")
put(["q2_bootstrap_B", "q2_grade_line", "q2_p1_A_dims_218", "q2_p1_B_dims_218",
     "q2_p1_C_dims_218", "q2_p2_A_dims_218", "q2_p2_C_dims_218",
     "q2_p3_C_dims_218", "q2_p1_A_dims_217", "q2_dedup_3same_cluster_rate",
     "q2_dedup_3same_origin_rate", "q2_dedup_random_baseline",
     "q2_dedup_3same_origin_p", "t43_f52_freq_lo", "t43_f52_freq_hi"],
    "论文 5.4 节")
put(["q2_oav_computable", "q2_oav_pool_share", "q2_oav_p1_share",
     "q2_oav_p2_share", "q2_oav_p3_share", "q2_oav_median_gt1"], "论文 5.5 节")
put(["q2_enrich_tests", "q2_enrich_bh_sig", "q2_enrich_yeast_p",
     "q2_enrich_yeast_oe", "q2_enrich_malt_p", "q2_enrich_malt_oe"], "论文 5.6 节")

# ---------------- 第 6 章（Q3） ----------------
put(["q3_base_silhouette_k2"], "论文 6.1 节（作反例/旁证）")
put(["q3_base_minor_cluster_size", "q3_body_silhouette_k2", "q3_body_silhouette_best",
     "q3_perm_null_silhouette_k2", "q3_base_calinski_harabasz",
     "q3_base_davies_bouldin"], "论文 6.1 节")
put(["q3_style_tierA_count"], ["论文 6.1 节", "论文 6.2 节"])
put(["q3_cgroup_floor_value"], "论文 6.2 节（生成模型口径）")
put(["q3_cgroup_floor_share", "q3_cvae_mmd2_median", "q3_base_mmd2_median",
     "q3_truetrue_mmd2_median", "q3_cvae_win_folds", "q3_stylemean_win_share",
     "q3_diversity_ratio", "q3_floor_gap", "q3_style_probe_acc",
     "q3_gen_self_style_rate"], "论文 6.2 节")
put(["t40c_r0_same", "t40c_pmig_r0", "t40c_pmig_r1", "t40c_dis_r0", "t40c_dis_r1",
     "t40c_anchor_abs", "t40c_c5_dia_r0", "t40c_c5_dia_r1"],
    ["论文 6.4 节", "论文 6.4 图注"])
put(["t40c_a04a_new"], "论文 6.4 节")
put(["t43_f61_c14_min", "t43_f61_pmig_top", "t43_f61_c0_pmig"], "论文 6.4 图注")
put(["q35b_delta", "q35b_hiT_r1", "q35b_dT_r1"],
    ["论文 6.5 节", "论文 6.5 图注"])
put(["q36_kstar", "q36_u_min", "q36_u_max"], ["论文 4.1 节", "论文 6.6 节"])
put(["q36_pred28", "q36_unc22", "q36_rho_med"], ["论文 4.3 节", "论文 6.6 节"])
put(["q36_sens_J2", "q36_sens_J3", "q36_sens_C0gen"], "论文 6.6 节 附录")
put(["q36b_D1"], "论文 6.6 节 局限")
put(["q36b_D2_J1", "q36b_D2_50"], "论文 6.6 节")
put(["q36_J1_dim", "q36_J3_dim", "q36_p0_Dobs", "q36_p0_q95", "q36_p0_med",
     "q36_p0_p", "q36_p1_R", "q36_p1_lo", "q36_p1_hi", "q36_p1_DC5",
     "q36_p1_DC0", "q36_p1b_Rabs", "q36_p1b_Dhalf", "q36_rs_med", "q36_rs_min",
     "q36_rs_max", "q36_band_hit", "q36_dims"], "论文 6.6 节")
put(["t43_f65_dmax", "t43_f65_ymax", "t43_f65_ymed", "t43_f65_rho",
     "t43_f65_p"], "论文 6.6 图注")
# 复现性台账（固定权重/线程/输入 sha）与引用面治理计数：都属 Q3 方法，移出第 5 章
put(["t40_total", "t40_meas_untested", "t40_seg_single", "t40_seg_default",
     "t40_seg_insens", "t40_ckpt_sha", "t40_in_chem_sha", "t40_in_3_sha",
     "t40_in_8_sha", "t40b_p1", "t40b_ref_total", "t40b_ref_a1"],
    "论文 6.2 节")
put(["t40b_a1_ch5", "t40b_a1_ch6", "t40b_p4"], "论文 6.4 节")


def paper_tokens(items) -> list[str]:
    return [str(x) for x in (items or []) if "论文" in str(x)]


def rewrite(items, labels: list[str]) -> list:
    """把所有含「论文」的 token 整体换成 labels；非论文 token 原序保留。"""
    out, placed = [], False
    for it in (items or []):
        if "论文" in str(it):
            if not placed:
                out.extend(labels)
                placed = True
        else:
            out.append(it)
    assert placed, "目标条目没有论文 token"
    return out


def val_md5(entries) -> str:
    keep = sorted(json.dumps({k: v for k, v in e.items() if k != "used_in"},
                             ensure_ascii=False, sort_keys=True) for e in entries)
    return hashlib.md5("\n".join(keep).encode("utf-8")).hexdigest()


def old_from_baseline(eid: str, cur_items) -> list | None:
    """迁移表要记「原文」：本地 290 条读合并前备份，交接新增的 Q2 条目按合并包口径还原。"""
    base = {}
    if BASE.exists():
        base = {str(e["id"]): e for e in json.loads(BASE.read_text(encoding="utf-8"))["entries"]}
    # 合并时改过名的两条（q3_t6_* → q36_*），基线里是旧 id
    base_id = {"q36_band_hit": "q3_t6_band_hit", "q36_dims": "q3_t6_dims"}.get(eid, eid)
    if base_id in base:
        return json.loads(json.dumps(base[base_id].get("used_in") or []))
    if eid.startswith("q2_"):
        old = "论文 5.2 节" if eid in {"q2_graph_edges_218", "q2_p1p2_jaccard_median"} else "论文 5 章"
        out, placed = [], False
        for it in (cur_items or []):
            if "论文" in str(it):
                if not placed:
                    out.append(old)
                    placed = True
            else:
                out.append(it)
        return out if placed else None
    if eid in {"q36_band_hit", "q36_dims"}:      # T4.3 包新增，基线里没有
        out, placed = [], False
        for it in (cur_items or []):
            if "论文" in str(it):
                if not placed:
                    out.append("论文 6 章")
                    placed = True
            else:
                out.append(it)
        return out if placed else None
    return None


def read_mig() -> dict[str, dict]:
    if not MIG.exists():
        return {}
    with MIG.open(encoding="utf-8-sig", newline="") as fh:
        return {r["id"]: r for r in csv.DictReader(fh)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild-migration", action="store_true",
                    help="按合并前基线重建整张迁移表（用于补回被覆盖的历史审计面）")
    args = ap.parse_args()

    at = datetime.now().astimezone().isoformat(timespec="seconds")
    doc = json.loads(PASS.read_text(encoding="utf-8"))
    E = doc["entries"]
    by_id = {str(e["id"]): e for e in E}
    h_before = val_md5(E)

    missing = sorted(set(MAP) - set(by_id))
    assert not missing, f"MAP 里的 id 不在护照：{missing}"

    mig, changed = [], 0
    for eid, labels in MAP.items():
        e = by_id[eid]
        old = json.loads(json.dumps(e.get("used_in") or []))
        new = rewrite(old, labels)
        if new == old:
            continue
        e["used_in"] = new
        changed += 1
        mig.append({"id": eid, "目标节": labels[0],
                    "原 used_in": json.dumps(old, ensure_ascii=False),
                    "新 used_in": json.dumps(new, ensure_ascii=False)})

    # E02：全护照不再有 .x 占位符；Q2/Q3 主节号落在各自章
    leftover = [(e["id"], t) for e in E for t in paper_tokens(e.get("used_in"))
                if ".x" in t]
    bad_sec = []
    for e in E:
        eid = str(e["id"])
        if eid not in MAP:
            continue
        want = MAP[eid][0]
        got = next((t for t in paper_tokens(e.get("used_in"))), "")
        if got != want:
            bad_sec.append(f"{eid}: {got!r} ≠ {want!r}")
    h_after = val_md5(E)

    print(f"E01 改动条目 {changed} / 登记 {len(MAP)}；迁移表 {len(mig)} 行")
    print(f"E02 残留 .x 占位符 {len(leftover)} 条" + (f" → {leftover[:4]}" if leftover else ""))
    print(f"E03 主节号复检：不符 {len(bad_sec)} 条" + (f" → {bad_sec[:4]}" if bad_sec else ""))
    print(f"E04 值指纹：{h_before[:16]} → {h_after[:16]}  {'一致' if h_before == h_after else '★变了★'}")
    assert not leftover and not bad_sec and h_before == h_after, "断言失败，拒绝写盘"

    # 迁移表是累计审计面：本次改动 upsert，绝不把历史行冲掉；
    # --rebuild-migration 按合并前基线把「原 used_in」补回（首版曾被一次单条重跑覆盖过）。
    prev = read_mig()
    if args.rebuild_migration:
        prev = {}
        for eid in MAP:
            cur = json.loads(json.dumps(by_id[eid].get("used_in") or []))
            old = old_from_baseline(eid, cur)
            if old is None:
                continue
            prev[eid] = {"id": eid, "目标节": MAP[eid][0],
                         "原 used_in": json.dumps(old, ensure_ascii=False),
                         "新 used_in": json.dumps(cur, ensure_ascii=False)}
    for row in mig:
        old_row = prev.get(row["id"])
        if old_row:                       # 保留第一次登记的「原值」，只刷新新值
            old_row["新 used_in"] = row["新 used_in"]
            old_row["目标节"] = row["目标节"]
        else:
            prev[row["id"]] = row
    rows = sorted(prev.values(), key=lambda r: r["id"])

    if mig or args.rebuild_migration:
        with MIG.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLS)
            w.writeheader()
            w.writerows(rows)
    if mig:
        PASS.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        print("本次 0 改动：护照未重写")

    summ = {"口径": "state/T4.2_章节骨架.md（4.1–4.7 / 5.1–5.7 / 6.1–6.7）",
            "生成": GEN, "生成时刻": at, "登记条目": len(MAP),
            "本次改动": changed, "迁移表行数": len(rows),
            "残留占位符": leftover, "主节号不符": bad_sec,
            "值指纹一致": h_before == h_after,
            "说明": "只改 used_in 的论文 token；值/display/来源一律不动"}
    SUMM.write_text(json.dumps(summ, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    print(f"落盘：{MIG.relative_to(ROOT)}（{len(rows)} 行）/ {SUMM.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
