# -*- coding: utf-8 -*-
"""patch_papers_v11.py — 第二轮复核（高标）修复补丁
P0-1 随机化AR(1)自助size + 摘要可核验化；P0-2 80%规则实务出处；P0-3 BY对照；
P1-1 命题2/3降格引理+引文；P1-2 桥接句；P1-3 图5六列；P1-4 族内置换；
P2-1 MCSE实数；P2-3 名义水平；P2-6 §6.1功效前置；P2-7 1.6e4来源；P2-8 假通过率
"""
import io
import re

BASE = "."

FILES = {
    "csda": "01_论文/paper_en_csda.tex",
    "en": "01_论文/paper_en.tex",
    "zh": "01_论文/paper_zh.tex",
}
cache = {}


def load(k):
    if k not in cache:
        cache[k] = io.open(FILES[k], encoding="utf-8").read()
    return cache[k]


def save(k):
    io.open(FILES[k], "w", encoding="utf-8", newline="\n").write(cache[k])


fails = []


def rep(k, old, new, n=1, tag=""):
    s = cache[k]
    c = s.count(old)
    if c != n:
        fails.append((k, tag, old[:60], c))
        return
    cache[k] = s.replace(old, new)


# ============ refs.bib ============
s = io.open("01_论文/refs.bib", encoding="utf-8").read()
add = """
@book{lehmann2005testing,
  author  = {Lehmann, Erich L. and Romano, Joseph P.},
  title   = {Testing Statistical Hypotheses},
  edition = {3rd},
  publisher = {Springer},
  address = {New York},
  year    = {2005},
  doi     = {10.1007/0-387-27605-X}
}
@book{shi2020factor,
  author  = {{Shi, Chuan} and {Liu, Yangyi} and {Lian, Xiangbin}},
  title   = {Factor Investing: Methods and Practice},
  publisher = {Publishing House of Electronics Industry},
  address = {Beijing},
  year    = {2020},
  note    = {In Chinese; ISBN 978-7-121-39428-7}
}
@techreport{htsc2018singlefactor,
  author      = {Lin, Xiaoming and Chen, Ye and Li, Ziyu},
  title       = {Single-Factor Testing: Money-Flow Factors (Multi-Factor Series No.~7)},
  institution = {Huatai Securities, Financial Engineering Research},
  type        = {Research report},
  year        = {2018},
  note        = {In Chinese; reports the share of periods with a positive information coefficient (IC win rate) as a standard factor-screening criterion}
}
@techreport{hc2021six,
  author      = {Wang, Xiaochuan},
  title       = {Six-Dimensional Resonance: A Fundamental Quant Multi-Factor Framework},
  institution = {Huachuang Securities, Quantitative Research},
  type        = {Research report},
  year        = {2021},
  note        = {In Chinese; factor screening uses the share of periods with IC $>0$ as an explicit criterion}
}
"""
if "htsc2018singlefactor" not in s:
    s = s.rstrip("\n") + "\n" + add
    io.open("01_论文/refs.bib", "w", encoding="utf-8", newline="\n").write(s)
    print("refs.bib: +4")
else:
    print("refs.bib: already patched")

# ============ 命题降格（全局替换，先做以免与其它编辑冲突） ============
for k in ("csda", "en"):
    s = load(k)
    s = s.replace("Proofs of Propositions 1--3", "Proofs of Proposition 1 and Lemmas 1--2")
    s = s.replace("Propositions~1--3", "Proposition~1 and Lemmas~1--2")
    s = s.replace("Propositions~1--2", "Proposition~1 and Lemma~1")
    s = s.replace("Proposition~2", "Lemma~1")
    s = s.replace("Proposition~3", "Lemma~2")
    s = s.replace("\\textbf{Proposition 2 (overlap", "\\textbf{Lemma 1 (overlap")
    s = s.replace("\\textbf{Proposition 3 (exactness", "\\textbf{Lemma 2 (exactness")
    s = s.replace("\\subsection*{Proposition 2}", "\\subsection*{Lemma 1}")
    s = s.replace("\\subsection*{Proposition 3}", "\\subsection*{Lemma 2}")
    cache[k] = s
    assert "Proposition~2" not in s and "Proposition~3" not in s, k

s = load("zh")
s = s.replace("命题 1--3 的证明", "命题 1 与引理 1--2 的证明")
s = s.replace("命题 1--3", "命题 1 与引理 1--2")
s = s.replace("命题 1--2", "命题 1 与引理 1")
s = s.replace("命题 2", "引理 1")
s = s.replace("命题 3", "引理 2")
cache["zh"] = s
assert "命题 2" not in s and "命题 3" not in s
print("proposition relabel done")

# ============ EN 两稿共同编辑 ============
EN_EDITS = [
    # 摘要
    ("abstract eleven", "compare eleven criteria, and apply them to",
     "compare twelve criteria, and apply them to"),
    ("abstract bridge", "(480 cells) on a pre-registered",
     "(480 cells)---windows do not overlap here, so the danger is power rather than size---on a pre-registered"),
    ("abstract claim",
     "a randomized AR(1) bootstrap restores calibration under independent and moderate dependence, while under heavy overlap no correction works.",
     "a randomized AR(1) bootstrap restores single-test size under independent and moderate dependence, but its Benjamini--Hochberg FDR is not controlled under AR(1) persistence, and under heavy overlap no correction works."),
    # 引言
    ("intro cite",
     "The rule is intuitive, cheap, and is used in place of, or alongside, conventional significance tests. But it is an",
     "The rule is intuitive, cheap, and is used in place of, or alongside, conventional significance tests: A-share factor research reports the share of periods with a positive information coefficient---the ``IC win rate''---as a standard screening diagnostic, with informal 70--80\\% thresholds \\cite{htsc2018singlefactor,hc2021six,shi2020factor}. But it is an"),
    ("intro twelve", "compare eleven criteria, and examine 60", "compare twelve criteria, and examine 60"),
    ("contrib twelve", "a head-to-head comparison of eleven criteria", "a head-to-head comparison of twelve criteria"),
    ("preview bridge",
     "at $W=22$ it detects a $\\delta=0.25$ signal with probability 0.16.",
     "at $W=22$ it detects a $\\delta=0.25$ signal with probability 0.16. The size explosion of the simulations thus belongs to daily-frequency rolling backtests, while the monthly, non-overlapping screens of the empirical part face the opposite problem---conservativeness and low power."),
    # 相关工作
    ("rw position cite",
     "a cheap per-signal filter that practitioners apply before, or instead of, the heavier tools, although",
     "a cheap per-signal filter that practitioners apply before, or instead of, the heavier tools \\cite{htsc2018singlefactor,hc2021six}, although"),
    ("rw midp cite",
     "the mid-$p$ modification \\cite{agresti2001exact} and randomization are the standard remedies",
     "the mid-$p$ modification \\cite{agresti2001exact} and randomization \\cite{lehmann2005testing} are the standard remedies"),
    ("position twelve", "a head-to-head evaluation of eleven criteria", "a head-to-head evaluation of twelve criteria"),
    # §3 引理引文与自白
    ("lemma2 cite", "Then under $H_0$, $p^\\ast\\sim\\mathrm{Unif}(0,1)$ exactly.",
     "Then under $H_0$, $p^\\ast\\sim\\mathrm{Unif}(0,1)$ exactly \\cite{lehmann2005testing}."),
    ("candor",
     "A uniform $p$ value is necessary for BH, not sufficient for the test behind it to be valid.",
     "A uniform $p$ value is necessary for BH, not sufficient for the test behind it to be valid. We label these two results lemmas rather than propositions: Lemma~2 restates a classical exactness result \\cite{lehmann2005testing} and Lemma~1 is a one-line limit computation; their value lies in what they separate, not in novel asymptotics."),
    # §5.2
    ("s52 twelve",
     "The mixture compares eleven criteria: six consistency thresholds $c$ from 0.60 to 0.90 in steps of 0.05; BH ($q=0.10$) applied to the exact binomial, $W_{\\rm eff}$,",
     "The mixture compares twelve criteria: six consistency thresholds $c$ from 0.60 to 0.90 in steps of 0.05; BH ($q=0.10$) applied to the exact binomial (and, for arbitrary dependence, Benjamini--Yekutieli at the same level), $W_{\\rm eff}$,"),
    ("s52 p2_7",
     "(0.072 at $W=52$, $s=5$, i.e.\\ $1.6\\times10^{4}$ times nominal)",
     "(0.072 at $W=52$, $s=5$, against a nominal level of $4.5\\times10^{-6}$, i.e.\\ $1.6\\times10^{4}$ times nominal)"),
    # 表3
    ("tab3 caption", "Empirical rejection rates of six $p$ values under $H_0$",
     "Empirical rejection rates of seven $p$ values under $H_0$"),
    ("tab3 spec", "\\begin{tabular}{lcccccc}\n\\toprule\nSetting & Exact binom.",
     "\\begin{tabular}{lccccccc}\n\\toprule\nSetting & Exact binom."),
    ("tab3 head", "AR(1) boot & AR(1) mid-$p$ & Block boot\\\\",
     "AR(1) boot & AR(1) mid-$p$ & AR(1) rand. & Block boot\\\\"),
    ("tab3 r1", "Independent        & 0.021 & 0.024 & 0.049 & 0.019 & 0.034 & 0.036\\\\",
     "Independent        & 0.021 & 0.024 & 0.049 & 0.019 & 0.034 & 0.035 & 0.036\\\\"),
    ("tab3 r2", "Overlap $s=20$     & 0.113 & 0.022 & 0.088 & 0.028 & 0.037 & 0.073\\\\",
     "Overlap $s=20$     & 0.113 & 0.022 & 0.088 & 0.028 & 0.037 & 0.039 & 0.073\\\\"),
    ("tab3 r3", "Overlap $s=5$      & 0.275 & 0.041 & 0.135 & 0.080 & 0.094 & 0.203\\\\",
     "Overlap $s=5$      & 0.275 & 0.041 & 0.135 & 0.080 & 0.094 & 0.100 & 0.203\\\\"),
    ("tab3 r4", "Overlap $s=1$      & 0.419 & 0.065 & 0.172 & 0.149 & 0.185 & 0.374\\\\",
     "Overlap $s=1$      & 0.419 & 0.065 & 0.172 & 0.149 & 0.185 & 0.204 & 0.374\\\\"),
    ("tab3 r5", "AR(1) $\\rho=0.4$   & 0.066 & 0.039 & 0.075 & 0.037 & 0.051 & 0.059\\\\",
     "AR(1) $\\rho=0.4$   & 0.066 & 0.039 & 0.075 & 0.037 & 0.051 & 0.056 & 0.059\\\\"),
    ("tab3 r6", "AR(1) $\\rho=0.6$   & 0.141 & 0.056 & 0.109 & 0.057 & 0.073 & 0.100\\\\",
     "AR(1) $\\rho=0.6$   & 0.141 & 0.056 & 0.109 & 0.057 & 0.073 & 0.077 & 0.100\\\\"),
    ("fig3 caption", "Empirical size of five $p$ values under $H_0$",
     "Empirical size of six $p$ values under $H_0$"),
    # §5.3 随机化 size 句
    ("s53 sentence",
     "We therefore keep the conservative version as the default and report mid-$p$ as a sensitivity analysis for independent or weakly dependent settings.",
     "We therefore keep the conservative version as the default and report mid-$p$ as a sensitivity analysis for independent or weakly dependent settings. The randomized variant of the AR(1) bootstrap sits closer to the nominal level than the conservative version wherever the base test is roughly valid---0.035 under independence, 0.039 at $s=20$ and 0.056 at AR(1) $\\rho=0.4$, against 0.05 nominal (Table~\\ref{tab:corr})---but inherits the overlap bias under heavy overlap (0.100 at $s=5$, 0.204 at $s=1$) and runs somewhat high at $\\rho=0.6$ (0.077)."),
    # §5.4
    ("s54 pointer", "(Table~\\ref{tab:mix}; single-test sizes in the last column of Table~\\ref{tab:corr})",
     "(Table~\\ref{tab:mix}; single-test sizes in Table~\\ref{tab:corr})"),
    ("s54 fifth",
     "and $W_{\\rm eff}$ should not be used in any form.",
     "and $W_{\\rm eff}$ should not be used in any form.\n\nFifth, \\textbf{BY: the procedure-level answer presupposes valid $p$ values.} Benjamini--Yekutieli is the standard multiple-testing remedy under arbitrary dependence \\cite{benjamini2001control}. Applied to the exact binomial $p$ values (Table~\\ref{tab:mix}), it does control the FDR under independence---0.007 at $\\delta=0.25$ with TPR 0.002, robustness bought at near-zero power (0.008 at $\\delta=0.40$)---but under overlap it inherits the invalidity of the base test: FDR 0.402 at $s=20$, 0.852 at $s=5$ and 0.166 under AR(1) $\\rho=0.4$. Like randomization, BY is a procedure-level correction and presupposes valid $p$ values; when the null distribution itself is misspecified, no adjustment at the procedure level helps (Lemma~2)."),
    # 表4
    ("tab4 caption", "FDR / TPR of eleven criteria under the mixture",
     "FDR / TPR of twelve criteria under the mixture"),
    ("tab4 byrow",
     "BH, exact binomial $p$   & 0.039 & 0.010 & 0.666 & 0.135 & 0.860 & 0.375 & 0.421 & 0.072\\\\",
     "BH, exact binomial $p$   & 0.039 & 0.010 & 0.666 & 0.135 & 0.860 & 0.375 & 0.421 & 0.072\\\\\nBY, exact binomial $p$   & 0.007 & 0.002 & 0.402 & 0.043 & 0.852 & 0.292 & 0.166 & 0.019\\\\"),
    ("tab4 footnote",
     "MCSE is about 0.01--0.02 (see the \\texttt{fdr\\_mcse} column of s3\\_mixture.csv). $t>3$ is unadjusted and is shown only as a Harvey--Liu--Zhu-type benchmark.",
     "Monte Carlo standard errors (1{,}000 replications) are at most 0.015 for FDR and 0.006 for TPR in this table (\\texttt{fdr\\_mcse}/\\texttt{tpr\\_mcse} columns of s3\\_mixture.csv). All BH and BY rows operate at $q=0.10$, raw $t$ at $p<0.05$; $t>3$ is unadjusted and is shown only as a Harvey--Liu--Zhu-type benchmark."),
    ("fig4 caption", "FDR--TPR comparison of eleven criteria", "FDR--TPR comparison of twelve criteria"),
    # §6.1 桥接
    ("s61 bridge",
     "Because direction is unknown we use $\\CWC^{\\mathrm{abs}}$ with two-sided $p$ values.",
     "Because direction is unknown we use $\\CWC^{\\mathrm{abs}}$ with two-sided $p$ values. Two framing notes carry over from the simulations. The monthly windows here do not overlap, so the size inflation of Section~\\ref{sec:results} is not at issue; the binding constraint is power---at eight blocks ($W=8$) the exact binomial test detects a $\\delta=0.25$ window-level effect with probability 0.105, and at $W=22$ with probability 0.156 (Table~\\ref{tab:power})---so this section is primarily a descriptive calibration of the criteria on real data rather than a battery of discovery claims."),
    # §6.6
    ("s66 falsepass",
     "and permutation $p$ ranges from below 0.001 ($t$-test, 12 pass) to 0.60 (exact binomial, 3 pass).",
     "and permutation $p$ ranges from below 0.001 ($t$-test, 12 pass) to 0.60 (exact binomial, 3 pass). Because a factor passes if any of four screening blocks reaches $p<0.05$, the null false-pass probability is $1-0.95^{4}\\approx18.5\\%$; pass counts are therefore descriptive, and inference rests on the permutation tests and the regression below. The exchangeability premise of the permutation is also checkable: re-permuting pass/fail labels within each factor family leaves the conclusions essentially unchanged (full A-share: $p=0.0055$, 0.0036, 0.0045 and $<0.0001$ for the four criteria, against 0.0057, 0.0028, 0.0063 and $<0.0001$ unstratified)."),
    # 门槛表
    ("gate spec", "\\begin{tabular}{lcccccc}\n\\toprule\nCriterion & Pass & OOS pass",
     "\\begin{tabular}{lccccccc}\n\\toprule\nCriterion & Pass & OOS pass"),
    ("gate head", "Diff & $p_{\\rm perm}$ & $\\gamma$ ($t$)\\\\",
     "Diff & $p_{\\rm perm}$ & $p_{\\rm fam}$ & $\\gamma$ ($t$)\\\\"),
    ("gate r1", "0.0162 & 0.0057 & $-0.0078$", "0.0162 & 0.0057 & 0.0055 & $-0.0078$"),
    ("gate r2", "0.0172 & 0.0028 & $-0.0011$", "0.0172 & 0.0028 & 0.0036 & $-0.0011$"),
    ("gate r3", "0.0166 & 0.0063 & $-0.0022$", "0.0166 & 0.0063 & 0.0045 & $-0.0022$"),
    ("gate r4", "0.0251 & $<0.0001$ & $-0.0026$", "0.0251 & $<0.0001$ & $<0.0001$ & $-0.0026$"),
    ("gate caption",
     "(OLS, HC1 $t$ in parentheses).}",
     "(OLS, HC1 $t$ in parentheses). $p_{\\rm fam}$: permutation $p$ with pass/fail labels permuted within factor families.}"),
    # §7 局限
    ("lim4",
     "which is only approximately true; it should be read as a descriptive check",
     "which is only approximately true (a family-stratified permutation gives the same conclusions); it should be read as a descriptive check"),
    ("lim5",
     "\\item We make no claim about how widespread the consistency heuristic is in the literature; it is an internal protocol whose statistical properties we study.",
     "\\item The sources we cite document the IC win rate as a standard A-share screening diagnostic with informal 70--80\\% thresholds \\cite{htsc2018singlefactor,hc2021six,shi2020factor}, but we have no systematic survey of how often, or where, the exact 80\\% threshold is applied; our calibration covers the rule as stated, not its frequency of use."),
    # 偏离声明
    ("deviation",
     "and the notation and factor-level appendices; none alters a pre-registered endpoint.",
     "and the notation and factor-level appendices; none alters a pre-registered endpoint. This revision adds the single-test size of the randomized AR(1) bootstrap (sixth column of Table~\\ref{tab:corr}), the BY comparison (Table~\\ref{tab:mix}), practice citations for the consistency heuristic, and a family-stratified permutation in the gate evaluation; none alters a pre-registered endpoint either."),
]
for k in ("csda", "en"):
    for tag, old, new in EN_EDITS:
        rep(k, old, new, tag=tag)

# ============ 中文稿编辑 ============
ZH_EDITS = [
    # 摘要
    ("zh abs twelve", "比较十一种判据，并在 60 个 A 股价量因子", "比较十二种判据，并在 60 个 A 股价量因子"),
    ("zh abs bridge", "（480 个因子—窗口单元）上，对预注册前 1000 池",
     "（480 个因子—窗口单元）上——此处窗口不重叠，风险在功效而非 size——对预注册前 1000 池"),
    ("zh abs claim", "随机化 AR(1) 自助在独立与中等依赖下恢复校准，重度重叠下无修正可用；",
     "随机化 AR(1) 自助在独立与中等依赖下恢复单检验 size，但其 BH-FDR 在 AR(1) 持续下不受控，重度重叠下无修正可用；"),
    # 引言
    ("zh intro cite",
     "这条规则直观、廉价，也被用来替代或补充常规的显著性检验。但它是一个",
     "这条规则直观、廉价，也被用来替代或补充常规的显著性检验：A 股因子研究以“IC 为正的期数占比”（IC 胜率）作为标准筛选诊断量，并常用 70--80\\% 的非正式阈值 \\cite{htsc2018singlefactor,hc2021six,shi2020factor}。但它是一个"),
    ("zh intro twelve", "比较十一种判据；(iv)", "比较十二种判据；(iv)"),
    ("zh contrib twelve", "与十一种判据在同一 DGP 下的横向对照", "与十二种判据在同一 DGP 下的横向对照"),
    ("zh preview bridge",
     "$W=22$ 时对 $\\delta=0.25$ 的功效只有 0.16。",
     "$W=22$ 时对 $\\delta=0.25$ 的功效只有 0.16。换言之，模拟中的 size 灾难属于日频滚动回测，而实证部分的月频不重叠筛选面对的是相反的问题——保守与低功效。"),
    # 相关工作
    ("zh rw cite",
     "它是实务者在更重的工具之前（或替代它们）使用的一种廉价逐信号过滤器，但从未被当作检验来研究。",
     "它是实务者在更重的工具之前（或替代它们）使用的一种廉价逐信号过滤器 \\cite{htsc2018singlefactor,hc2021six}，但从未被当作检验来研究。"),
    ("zh rw midp", "mid-$p$ 修正 \\cite{agresti2001exact} 与随机化是标准补救",
     "mid-$p$ 修正 \\cite{agresti2001exact} 与随机化 \\cite{lehmann2005testing} 是标准补救"),
    ("zh position twelve", "十一种判据的横向评估", "十二种判据的横向评估"),
    # §3
    ("zh lemma2 cite", "则 $H_0$ 下 $p^\\ast\\sim\\mathrm{Unif}(0,1)$ 精确成立。",
     "则 $H_0$ 下 $p^\\ast\\sim\\mathrm{Unif}(0,1)$ 精确成立 \\cite{lehmann2005testing}。"),
    ("zh candor",
     "均匀 $p$ 值是 BH 的必要条件，而不是其背后检验有效的充分条件。",
     "均匀 $p$ 值是 BH 的必要条件，而不是其背后检验有效的充分条件。我们把这两个结果标注为引理而非命题：引理 2 复述经典的精确性结论 \\cite{lehmann2005testing}，引理 1 是一行的极限计算；它们的价值在于区分了两件事，而不在于新的渐近理论。"),
    # §5.2
    ("zh s52 twelve",
     "混合设定下比较十一种判据：一致率阈值 $c$ 取 0.60 至 0.90（步长 0.05）共六个；对精确二项、$W_{\\rm eff}$、",
     "混合设定下比较十二种判据：一致率阈值 $c$ 取 0.60 至 0.90（步长 0.05）共六个；对精确二项（并以同水平的 Benjamini--Yekutieli 作任意依赖对照）、$W_{\\rm eff}$、"),
    ("zh s52 p27",
     "（$W=52$、$s=5$ 达 0.072，即名义的 $1.6\\times10^{4}$ 倍）",
     "（$W=52$、$s=5$ 达 0.072，名义为 $4.5\\times10^{-6}$，即名义的 $1.6\\times10^{4}$ 倍）"),
    # 表3
    ("zh tab3 caption", "六种 $p$ 值在零假设下的实际拒绝率", "七种 $p$ 值在零假设下的实际拒绝率"),
    ("zh tab3 spec", "\\begin{tabular}{lcccccc}\n\\toprule\n设定 & 精确二项",
     "\\begin{tabular}{lccccccc}\n\\toprule\n设定 & 精确二项"),
    ("zh tab3 head", "AR(1) 自助 & AR(1) mid-$p$ & 循环块自助\\\\",
     "AR(1) 自助 & AR(1) mid-$p$ & AR(1) 随机化 & 循环块自助\\\\"),
    ("zh tab3 r1", "独立窗口                         & 0.021 & 0.024 & 0.049 & 0.019 & 0.034 & 0.036\\\\",
     "独立窗口                         & 0.021 & 0.024 & 0.049 & 0.019 & 0.034 & 0.035 & 0.036\\\\"),
    ("zh tab3 r2", "重叠 $s=20$                      & 0.113 & 0.022 & 0.088 & 0.028 & 0.037 & 0.073\\\\",
     "重叠 $s=20$                      & 0.113 & 0.022 & 0.088 & 0.028 & 0.037 & 0.039 & 0.073\\\\"),
    ("zh tab3 r3", "重叠 $s=5$                       & 0.275 & 0.041 & 0.135 & 0.080 & 0.094 & 0.203\\\\",
     "重叠 $s=5$                       & 0.275 & 0.041 & 0.135 & 0.080 & 0.094 & 0.100 & 0.203\\\\"),
    ("zh tab3 r4", "重叠 $s=1$                       & 0.419 & 0.065 & 0.172 & 0.149 & 0.185 & 0.374\\\\",
     "重叠 $s=1$                       & 0.419 & 0.065 & 0.172 & 0.149 & 0.185 & 0.204 & 0.374\\\\"),
    ("zh tab3 r5", "AR(1) $\\rho=0.4$                 & 0.066 & 0.039 & 0.075 & 0.037 & 0.051 & 0.059\\\\",
     "AR(1) $\\rho=0.4$                 & 0.066 & 0.039 & 0.075 & 0.037 & 0.051 & 0.056 & 0.059\\\\"),
    ("zh tab3 r6", "AR(1) $\\rho=0.6$                 & 0.141 & 0.056 & 0.109 & 0.057 & 0.073 & 0.100\\\\",
     "AR(1) $\\rho=0.6$                 & 0.141 & 0.056 & 0.109 & 0.057 & 0.073 & 0.077 & 0.100\\\\"),
    ("zh fig3 caption", "五种 $p$ 值在零假设下的实际 size", "六种 $p$ 值在零假设下的实际 size"),
    # §5.3
    ("zh s53 sentence",
     "mid-p 只作为独立/弱依赖时的敏感性分析。",
     "mid-p 只作为独立/弱依赖时的敏感性分析。AR(1) 自助的随机化版本（表~\\ref{tab:corr}）在基础检验大致有效处比保守版更接近名义水平——独立 0.035、$s=20$ 为 0.039、AR(1) $\\rho=0.4$ 为 0.056（名义 0.05）——但重度重叠下继承重叠偏差（$s=5$ 为 0.100、$s=1$ 为 0.204），$\\rho=0.6$ 时偏高（0.077）。"),
    # §5.4
    ("zh s54 pointer", "单检验 size 见表~\\ref{tab:corr} 末列", "单检验 size 见表~\\ref{tab:corr}"),
    ("zh s54 fifth",
     "而 $W_{\\rm eff}$ 在任何形式下都不该使用。",
     "而 $W_{\\rm eff}$ 在任何形式下都不该使用。\n\n第五，\\textbf{BY：程序层面的答案预设 $p$ 值有效。}Benjamini--Yekutieli 是任意依赖下多重检验层面的标准补救 \\cite{benjamini2001control}。把它用于精确二项 $p$ 值（表~\\ref{tab:mix}），独立下确实控制 FDR——$\\delta=0.25$ 时 0.007、TPR 0.002，以近乎为零的功效（$\\delta=0.40$ 时 0.008）换取稳健——但重叠下它继承基础检验的无效性：$s=20$ 为 0.402，$s=5$ 为 0.852，AR(1) $\\rho=0.4$ 为 0.166。与随机化一样，BY 是程序层面的修正、预设 $p$ 值有效；零分布本身设错时，任何程序层面的调整都无济于事（引理 2）。"),
    # 表4
    ("zh tab4 caption", "下十一种判据的 FDR / TPR。", "下十二种判据的 FDR / TPR。"),
    ("zh tab4 byrow",
     "二项 $p$ 的 BH          & 0.039 & 0.010 & 0.666 & 0.135 & 0.860 & 0.375 & 0.421 & 0.072\\\\",
     "二项 $p$ 的 BH          & 0.039 & 0.010 & 0.666 & 0.135 & 0.860 & 0.375 & 0.421 & 0.072\\\\\n二项 $p$ 的 BY          & 0.007 & 0.002 & 0.402 & 0.043 & 0.852 & 0.292 & 0.166 & 0.019\\\\"),
    ("zh tab4 footnote",
     "注：$\\mathrm{MCSE}$ 均在 0.01--0.02 量级（见 03\\_结果/sim/s3\\_mixture.csv 的 fdr\\_mcse 列）。$t>3$ 未做多重检验校正，仅作 Harvey--Liu--Zhu 式阈值的对照。",
     "注：本表中蒙特卡洛标准误最大为 FDR 0.015、TPR 0.006（1{,}000 次重复；见 03\\_结果/sim/s3\\_mixture.csv 的 fdr\\_mcse/tpr\\_mcse 列）。BH 与 BY 各行均在 $q=0.10$ 运行，原始 $t$ 为 $p<0.05$；$t>3$ 未做多重检验校正，仅作 Harvey--Liu--Zhu 式阈值的对照。"),
    ("zh fig4 caption", "十一种判据的 FDR--TPR 对照", "十二种判据的 FDR--TPR 对照"),
    # §6.1
    ("zh s61 bridge",
     "方向未知，使用 $\\CWC^{\\mathrm{abs}}$ 与双侧 $p$ 值。",
     "方向未知，使用 $\\CWC^{\\mathrm{abs}}$ 与双侧 $p$ 值。两点框架性说明承接模拟部分：其一，此处月度窗口不重叠，\\ref{sec:results} 节的 size 膨胀不适用于本节，约束来自功效——8 块（$W=8$）时精确二项检验对 $\\delta=0.25$ 窗口级效应的功效为 0.105、$W=22$ 时为 0.156（表~\\ref{tab:power}）——因此本节主要是判据在真实数据上的描述性校准，而非发现性结论。"),
    # §6.6
    ("zh s66 falsepass",
     "置换 $p$ 从 0.001 以下（$t$ 检验，12 个通过）到 0.60（精确二项，3 个通过）。",
     "置换 $p$ 从 0.001 以下（$t$ 检验，12 个通过）到 0.60（精确二项，3 个通过）。由于“4 个筛选块中任一块 $p<0.05$ 即通过”，零假设下的假通过率为 $1-0.95^{4}\\approx18.5\\%$：通过数本身只是描述量，推断依赖置换检验与下文的回归。置换的可交换性前提也可检验：把通过/未通过标签改为\\emph{族内}置换，结论基本不变（全 A：四判据 $p=0.0055$、0.0036、0.0045、$<0.0001$，未分层为 0.0057、0.0028、0.0063、$<0.0001$）。"),
    ("zh gate spec", "\\begin{tabular}{lcccccc}\n\\toprule\n判据 & 通过 $k/60$",
     "\\begin{tabular}{lccccccc}\n\\toprule\n判据 & 通过 $k/60$"),
    ("zh gate head", "差 & 置换 $p$ & $\\gamma$（HC1 $t$）\\\\",
     "差 & 置换 $p$ & 族内置换 $p$ & $\\gamma$（HC1 $t$）\\\\"),
    ("zh gate r1", "0.0162 & 0.0057 & $-0.0078$", "0.0162 & 0.0057 & 0.0055 & $-0.0078$"),
    ("zh gate r2", "0.0172 & 0.0028 & $-0.0011$", "0.0172 & 0.0028 & 0.0036 & $-0.0011$"),
    ("zh gate r3", "0.0166 & 0.0063 & $-0.0022$", "0.0166 & 0.0063 & 0.0045 & $-0.0022$"),
    ("zh gate r4", "0.0251 & $<0.0001$ & $-0.0026$", "0.0251 & $<0.0001$ & $<0.0001$ & $-0.0026$"),
    # §7 局限
    ("zh lim4", "置换检验把 60 个因子视为可交换（只是近似成立）；应读作选择价值的描述性检查",
     "置换检验把 60 个因子视为可交换（只是近似成立；族内分层置换给出相同结论）；应读作选择价值的描述性检查"),
    ("zh lim5",
     "\\item 本文不对“一致率判据在文献中的流行程度”作任何断言——它是一个内部规范式的规则，我们只研究其统计性质。",
     "\\item 我们引用的出处表明 IC 胜率是 A 股因子筛选的标准诊断量、70--80\\% 的非正式阈值确有使用 \\cite{htsc2018singlefactor,hc2021six,shi2020factor}，但我们没有对“恰为 80\\%”这一阈值的使用频率作系统调查；本文校准的是该规则本身，而非其使用频率。"),
    # 偏离声明
    ("zh deviation",
     "以及符号与因子级附表；均不改变预注册终点。",
     "以及符号与因子级附表；均不改变预注册终点。本版新增：随机化 AR(1) 自助的单检验 size（表~\\ref{tab:corr} 倒数第二列）、BY 对照（表~\\ref{tab:mix}）、一致率判据的实务出处引用，以及门槛评估中的族内分层置换；同样不改变预注册终点。"),
]
for tag, old, new in ZH_EDITS:
    rep("zh", old, new, tag=tag)

# 门槛表题注（正则，中英）
cap_pat = {
    "csda": (r"\\caption\{Does passing a gate predict the next four blocks\?[^\n]*\}", " $p_{\\rm fam}$: permutation $p$ with pass/fail labels permuted within factor families."),
}
for k, (pat, add) in cap_pat.items():
    s = load(k)
    m = re.search(pat, s)
    if not m:
        fails.append((k, "gate caption regex", pat, -1))
    else:
        seg = m.group(0)
        s2 = seg[:-2] + add + "}" + seg[-1] if seg.endswith(")}") else None
        # caption ends with ".}"? 通用做法：在最后一个 } 前插入
        s2 = seg.rstrip()
        assert s2.endswith("}")
        s2 = s2[:-1] + add + "}"
        cache[k] = s.replace(seg, s2)
s = load("zh")
m = re.search(r"\\caption\{越过门槛能否预测其后四块\?[^\n]*\}", s)
if m:
    seg = m.group(0)
    s2 = seg[:-1] + "族内置换 $p$：在因子族内置换通过/未通过标签的置换 $p$（20{,}000 次）。}"
    cache["zh"] = s.replace(seg, s2)
else:
    fails.append(("zh", "gate caption regex", "越过门槛", -1))

for k in FILES:
    save(k)

print("=== FAILS ===")
for f in fails:
    print(f)
print("total fails:", len(fails))
