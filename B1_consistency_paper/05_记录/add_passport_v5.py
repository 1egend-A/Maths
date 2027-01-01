# -*- coding: utf-8 -*-
"""Append v10 expansion quantities to the number passport (idempotent)."""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
PASS = os.path.join(HERE, "数字护照.json")

p = json.load(open(PASS, encoding="utf-8"))
have = {e["id"] for e in p}
new = []


def add(i, label, value, source, locator, cited):
    if i not in have:
        new.append(dict(id=i, label=label, value=value, source=source,
                        locator=locator, cited_in=cited))
        have.add(i)


# hook probabilities
for W, p2, any2, p1 in [(12, 0.0386, 0.545, 0.0193), (22, 0.00434, 0.083, 0.0022)]:
    add(f"hook_p2_W{W}", f"80%规则双侧精确p，W={W}", p2,
        "03_结果/sim/s1_exact_binom.csv", f"W={W};c=0.80（双侧=2×单侧）", "§1 引言")
    add(f"hook_any20_W{W}", f"20个纯噪声信号至少一个通过80%规则的概率，W={W}", any2,
        "由s1_exact_binom.csv推算：1-(1-p2)^20", f"W={W}", "§1 引言")
    add(f"hook_p1_W{W}", f"80%规则单侧精确p，W={W}", p1,
        "03_结果/sim/s1_exact_binom.csv", f"W={W};c=0.80", "§1 引言")

# Proposition 2
for s, k, vif in [(20, 0.472, 2.362), (10, 0.409, 4.496), (5, 0.383, 8.820), (1, 0.367, 43.652)]:
    add(f"prop2_kappa_s{s}", f"命题2重叠偏差因子kappa(L=60,s={s})", k,
        "02_代码/empirical/run_gate_utility.py 同口径公式；verify_numbers.py复算", f"L=60;s={s}", "§3.4 命题2")
    add(f"prop2_vifinf_s{s}", f"命题2 VIF_inf(L=60,s={s})", vif,
        "verify_numbers.py 复算：1+(4/pi)*sum arcsin(rho_k)", f"L=60;s={s}", "§3.4 命题2；附录A")
add("prop2_ratio_W22_s5", "W=22,s=5时 W_eff^AR1/W*_eff", 0.320,
    "03_结果/sim/s5_theory_curve_overlap.csv / verify_numbers.py", "W=22;s=5", "§3.4 命题2")

# Gate utility
gj = json.load(open(os.path.join(ROOT, "03_结果/empirical/gate_utility.json"), encoding="utf-8"))
fc = gj["full_A_W22_cells"]
for k, v in fc["pass_counts"].items():
    add(f"gate_pass_{k}", f"全A W=22 单元通过数（{k}, p<0.05）", v,
        "03_结果/empirical/factor_block_all_W22.csv", "各p列<0.05计数", "§6.6 表10")
add("gate_union", "至少通过一个判据的单元数", fc["union_any"],
    "03_结果/empirical/gate_utility.json", "full_A_W22_cells.union_any", "§6.6 表10")
add("gate_all4", "四个判据全过的单元数", fc["all_four"],
    "03_结果/empirical/gate_utility.json", "full_A_W22_cells.all_four", "§6.6 表10")
for r in gj["overlap_rows"]:
    add(f"gate_jaccard_{r['crit_a']}_{r['crit_b']}",
        f"通过集Jaccard（{r['crit_a']} vs {r['crit_b']}）", r["jaccard"],
        "03_结果/empirical/gate_overlap_cells.csv",
        f"{r['crit_a']};{r['crit_b']}", "§6.6 表10")
for r in gj["split_gate"]:
    panel = r["panel"]; c = r["criterion"]
    add(f"gate_{panel}_{c}_k", f"门槛分半通过数（{panel},{c}）", r["k_pass"],
        "03_结果/empirical/gate_split_summary.csv", f"{panel};{c}", "§6.6 表11")
    for key in ["oos_pass", "oos_fail", "diff", "perm_p", "gamma_incremental", "gamma_t"]:
        add(f"gate_{panel}_{c}_{key}", f"门槛分半 {key}（{panel},{c}）", r[key],
            "03_结果/empirical/gate_split_summary.csv", f"{panel};{c}", "§6.6 表11")
add("gate_spearman_absIC", "筛选期|IC|与验证期定向IC的Spearman", gj["spearman_screen_absIC_vs_OOS"]["rho"],
    "03_结果/empirical/gate_utility.json", "spearman_screen_absIC_vs_OOS.rho", "§6.6")
add("gate_spearman_cwc", "筛选期CWC与验证期定向IC的Spearman", gj["spearman_screen_CWC_vs_OOS"]["rho"],
    "03_结果/empirical/gate_utility.json", "spearman_screen_CWC_vs_OOS.rho", "§6.6")

p.extend(new)
json.dump(p, open(PASS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("passport entries added:", len(new), "total:", len(p))
