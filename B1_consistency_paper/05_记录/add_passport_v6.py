# -*- coding: utf-8 -*-
"""Append v11 (second-round review) quantities to the number passport (idempotent)."""
import json, os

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


# P0-1 randomized AR(1) bootstrap single-test sizes
for i, (fam, v) in enumerate([("iid", 0.035), ("overlap s=20", 0.039), ("overlap s=5", 0.100),
                              ("overlap s=1", 0.204), ("ar1 rho=0.4", 0.056), ("ar1 rho=0.6", 0.077)]):
    add("v11_arboot_rand_%d" % i, "随机化AR(1)自助单检验size（%s）" % fam, v,
        "03_结果/sim/s2b_corrections.csv", "size05_arboot_rand[row=%d]" % i, "表3/§5.3/摘要")

# P0-3 BY rows (delta=0.25)
add("v11_by_fdr_iid", "BY精确二项FDR（独立，δ=0.25）", 0.0070, "03_结果/sim/s3_mixture.csv",
    "rule=binom_by,delta=0.25,family=iid", "表4/§5.4")
add("v11_by_tpr_iid", "BY精确二项TPR（独立，δ=0.25）", 0.0023, "03_结果/sim/s3_mixture.csv",
    "rule=binom_by,delta=0.25,family=iid", "表4/§5.4")
add("v11_by_fdr_s20", "BY精确二项FDR（重叠s=20，δ=0.25）", 0.4016, "03_结果/sim/s3_mixture.csv",
    "rule=binom_by,delta=0.25,family=overlap,step=20", "表4/§5.4")
add("v11_by_fdr_s5", "BY精确二项FDR（重叠s=5，δ=0.25）", 0.8521, "03_结果/sim/s3_mixture.csv",
    "rule=binom_by,delta=0.25,family=overlap,step=5", "表4/§5.4")
add("v11_by_fdr_ar1", "BY精确二项FDR（AR(1) ρ=0.4，δ=0.25）", 0.1657, "03_结果/sim/s3_mixture.csv",
    "rule=binom_by,delta=0.25,family=ar1", "表4/§5.4")
add("v11_by_tpr_ar1", "BY精确二项TPR（AR(1) ρ=0.4，δ=0.25）", 0.0189, "03_结果/sim/s3_mixture.csv",
    "rule=binom_by,delta=0.25,family=ar1", "表4/§5.4")
add("v11_by_tpr_d40", "BY精确二项TPR（独立，δ=0.40）", 0.0079, "03_结果/sim/s3_mixture.csv",
    "rule=binom_by,delta=0.40,family=iid", "§5.4")

# P2-1 MCSE maxima (delta=0.25 rows of Table 4)
add("v11_mcse_fdr", "表4各判据FDR的MCSE最大值（δ=0.25）", 0.0151, "03_结果/sim/s3_mixture.csv",
    "max(fdr_mcse) where delta=0.25", "表4注")
add("v11_mcse_tpr", "表4各判据TPR的MCSE最大值（δ=0.25）", 0.0051, "03_结果/sim/s3_mixture.csv",
    "max(tpr_mcse) where delta=0.25", "表4注")

# P1-4 family-stratified permutation
for k, label, v in [("full_A_exact_binom", "族内置换p（全A，精确二项）", 0.00545),
                    ("full_A_weff", "族内置换p（全A，W_eff）", 0.0036),
                    ("full_A_block", "族内置换p（全A，块自助）", 0.00445),
                    ("full_A_t_test", "族内置换p（全A，t检验）", 5e-05),
                    ("top1000_exact_binom", "族内置换p（前1000池，精确二项）", 0.56077),
                    ("top1000_weff", "族内置换p（前1000池，W_eff）", 0.12789),
                    ("top1000_block", "族内置换p（前1000池，块自助）", 0.37508),
                    ("top1000_t_test", "族内置换p（前1000池，t检验）", 0.00035)]:
    add("v11_gate_fam_%s" % k, label, v, "03_结果/empirical/gate_utility.json",
        "split_gate[panel=%s,criterion=%s].perm_p_family" % tuple(k.split("_", 1) if False else (k.split("_")[0] + ("_A" if k.startswith("full") else "1000"), k.split("_", 1)[1])),
        "表11/§6.6")

# P2-8 false-pass probability (analytic)
add("v11_falsepass", "筛选期假通过率 1-0.95^4（解析）", 0.185, "解析（精确二项，4个筛选块，α=0.05）",
    "1-(0.95)^4", "§6.6")

# P2-7 nominal level at W=52
add("v11_nominal_w52", "80%规则名义p（W=52，双侧）", 9.06e-06, "解析（二项尾概率）",
    "2*P(Bin(52,.5)>=42)", "§5.2")

# new references
for i, (key, note) in enumerate([
        ("lehmann2005testing", "Lehmann & Romano, Testing Statistical Hypotheses 3rd ed., Springer 2005, DOI 10.1007/0-387-27605-X（Crossref核验）"),
        ("shi2020factor", "石川/刘洋溢/连祥斌《因子投资：方法与实践》电子工业出版社2020，ISBN 978-7-121-39428-7（书目核验，无DOI）"),
        ("htsc2018singlefactor", "华泰证券金工《华泰单因子测试之资金流向因子》2018，IC>0占比判据（原文核验，无DOI）"),
        ("hc2021six", "华创证券金工《基本面量化研究系列——六维共振》2021，IC>0占比判据（原文核验，无DOI）")]):
    add("v11_ref_%d" % i, "新增文献：%s" % key, note, "01_论文/refs.bib", key, "§1/§2/§3/§7")

if new:
    p.extend(new)
    json.dump(p, open(PASS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("passport: +%d -> %d" % (len(new), len(p)))
