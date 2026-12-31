# -*- coding: utf-8 -*-
"""patch_papers_v2.py — 把 mid-p、CSCV/PBO 的结果写进中英文两稿（字符串断言，失败即报）。"""
import re, sys, os

D = os.path.dirname(os.path.abspath(__file__))

ZH_NEW_T3 = r"""\caption{五种 $p$ 值在零假设下的实际拒绝率（$\alpha=0.05$，$W=22$，2{,}000 次重复，$B=199$，$b=3$；名义水平均为 0.05）。}
\label{tab:corr}
\small
\begin{tabular}{lccccc}
\toprule
设定 & 精确二项 & $W_{\rm eff}$ & AR(1) 自助（保守） & AR(1) 自助 mid-p & 循环块自助\\
\midrule
独立窗口                         & 0.021 & 0.024 & 0.019 & 0.034 & 0.036\\
重叠 $s=20$                      & 0.113 & 0.022 & 0.028 & 0.037 & 0.073\\
重叠 $s=5$                       & 0.275 & 0.041 & 0.080 & 0.094 & 0.203\\
重叠 $s=1$                       & 0.419 & 0.065 & 0.149 & 0.185 & 0.374\\
AR(1) $\rho=0.4$                 & 0.066 & 0.039 & 0.037 & 0.051 & 0.059\\
AR(1) $\rho=0.6$                 & 0.141 & 0.056 & 0.057 & 0.073 & 0.100\\
\bottomrule
\end{tabular}"""

EN_NEW_T3 = r"""\caption{Empirical rejection rates of five $p$ values under $H_0$ ($\alpha=0.05$, $W=22$, 2{,}000 replications, $B=199$, $b=3$; nominal level 0.05 for all).}
\label{tab:corr}
\small
\begin{tabular}{lccccc}
\toprule
Setting & Exact binomial & $W_{\rm eff}$ & AR(1) boot (conservative) & AR(1) boot mid-p & Block boot\\
\midrule
Independent        & 0.021 & 0.024 & 0.019 & 0.034 & 0.036\\
Overlap $s=20$     & 0.113 & 0.022 & 0.028 & 0.037 & 0.073\\
Overlap $s=5$      & 0.275 & 0.041 & 0.080 & 0.094 & 0.203\\
Overlap $s=1$      & 0.419 & 0.065 & 0.149 & 0.185 & 0.374\\
AR(1) $\rho=0.4$   & 0.066 & 0.039 & 0.037 & 0.051 & 0.059\\
AR(1) $\rho=0.6$   & 0.141 & 0.056 & 0.057 & 0.073 & 0.100\\
\bottomrule
\end{tabular}"""

ZH_CSCV = r"""
\subsection{与 CSCV/PBO 的对照}
\label{sec:cscv}
CSCV/PBO \cite{bailey2017probability} 是另一个层面的过拟合度量：它不问单个信号是否显著，而问“在训练集（IS）上选出的最优信号，在测试集（OOS）上是否掉到中位数以下”。按原文设定取 $S=8$ 个子样本、$T=176$ 期（每块 22 期）、$\binom{8}{4}=70$ 种划分，在与前文相同的 DGP 下对 $K=100$ 个信号各做 300 次重复；并在 A 股 60 个因子 $\times$ 176 个月（2012-01 至 2026-08）的 $IC$ 面板上做实证版本（表~\ref{tab:cscv}）。

\begin{table}[H]
\centering
\caption{CSCV/PBO 对照（$S=8$，$T=176$，每块 22 期，70 种划分；$K=100$，300 次重复；末行为 60 因子 $\times$ 176 月 $IC$ 的实证）。$PBO=P(\lambda<0)$；$\bar\omega$ 为 IS 最优信号 OOS 排名分位的均值（0.5 为无信息）。}
\label{tab:cscv}
\small
\begin{tabular}{lcccc}
\toprule
情景 & 效应 $\delta$ & PBO & MCSE & $\bar\omega$\\
\midrule
独立窗口 & 0 & 0.497 & 0.009 & 0.503\\
独立窗口 & 0.25 & 0.025 & 0.002 & 0.894\\
AR(1) $\rho=0.4$ & 0 & 0.482 & 0.010 & 0.511\\
AR(1) $\rho=0.4$ & 0.25 & 0.159 & 0.006 & 0.758\\
重叠 $L=60$，$s=5$ & 0 & 0.405 & 0.010 & 0.569\\
重叠 $L=60$，$s=5$ & 0.25 & 0.342 & 0.009 & 0.611\\
重叠 $L=60$，$s=20$ & 0 & 0.466 & 0.010 & 0.524\\
\midrule
A 股实证（60 因子 $\times$ 176 月） & -- & 0.000 & -- & 0.923\\
\bottomrule
\end{tabular}
\end{table}

结果有三点。(i) 独立零假设下 PBO$=0.497$（MCSE 0.009），IS 最优信号的 OOS 排名分位均值 $\bar\omega=0.503$——与“纯噪声下最优即随机”的理论一致；$\delta=0.25$ 时 PBO 降到 0.025、$\bar\omega$ 升到 0.894，因为 IS 最优几乎总是真信号。(ii) 依赖结构让 PBO 系统性偏低：AR(1) $\rho=0.4$ 的零假设下 PBO$=0.482$（变化很小，$\bar\omega=0.511$），而重叠 $s=5$ 的零假设下 PBO$=0.405$（$\bar\omega=0.569$）——相邻块相关使 IS 与 OOS 表现“同步”，纯噪声在 OOS 看起来也能外推；$s=20$ 为 0.466。也就是说 CSCV 同样依赖“子样本可交换”的假设，重度重叠会让它乐观，但扭曲幅度（约 0.50$\to$0.40）远小于一致率规则 size 的膨胀（0.0022$\to$0.19）。(iii) 把两者并置：A 股实证的 PBO$=0$（$\bar\omega=0.923$，IS 最优因子在各划分下 OOS 仍居前 8\%），而同一批数据上 80\% 一致率规则 0/480 通过。二者不矛盾——PBO 只评价“被选出的那一个”，一致率要求“每个都要过门槛”；实务上应把 PBO 当作选择程序层面的诊断，把校准后的一致率/$t$ 检验当作单信号门槛，互为补充。
"""

EN_CSCV = r"""
\subsection{Comparison with CSCV/PBO}
\label{sec:cscv}
CSCV/PBO \cite{bailey2017probability} is an overfitting measure at another level: it does not ask whether an individual signal is significant, but whether the strategy that is best in-sample (IS) falls below the median out-of-sample (OOS). With $S=8$ sub-samples, $T=176$ periods (22 per block) and $\binom{8}{4}=70$ splits, we run 300 replications with $K=100$ signals on the same DGPs as above, and an empirical version on the $60\times176$ A-share monthly-$IC$ panel (2012-01 to 2026-08); see Table~\ref{tab:cscv}.

\begin{table}[H]
\centering
\caption{CSCV/PBO comparison ($S=8$, $T=176$, 22 per block, 70 splits; $K=100$; 300 replications; last row: 60 factors $\times$ 176 months of $IC$). $PBO=P(\lambda<0)$; $\bar\omega$ is the mean OOS rank percentile of the IS-best signal (0.5 = uninformative).}
\label{tab:cscv}
\small
\begin{tabular}{lcccc}
\toprule
Scenario & Effect $\delta$ & PBO & MCSE & $\bar\omega$\\
\midrule
Independent & 0 & 0.497 & 0.009 & 0.503\\
Independent & 0.25 & 0.025 & 0.002 & 0.894\\
AR(1) $\rho=0.4$ & 0 & 0.482 & 0.010 & 0.511\\
AR(1) $\rho=0.4$ & 0.25 & 0.159 & 0.006 & 0.758\\
Overlap $L=60$, $s=5$ & 0 & 0.405 & 0.010 & 0.569\\
Overlap $L=60$, $s=5$ & 0.25 & 0.342 & 0.009 & 0.611\\
Overlap $L=60$, $s=20$ & 0 & 0.466 & 0.010 & 0.524\\
\midrule
A-share empirical (60 factors $\times$ 176 months) & -- & 0.000 & -- & 0.923\\
\bottomrule
\end{tabular}
\end{table}

Three points. (i) Under the independent null PBO$=0.497$ (MCSE 0.009) with $\bar\omega=0.503$, matching the theoretical 0.5: with pure noise the IS-best is random; at $\delta=0.25$ PBO drops to 0.025 and $\bar\omega$ rises to 0.894. (ii) Dependence pushes PBO down: under the AR(1) $\rho=0.4$ null PBO$=0.482$ ($\bar\omega=0.511$), whereas under overlap $s=5$ the null PBO falls to 0.405 ($\bar\omega=0.569$)---adjacent blocks correlate, making IS and OOS look consistent and noise look replicable; at $s=20$ the null PBO is 0.466. CSCV also assumes exchangeable sub-samples, so heavy overlap makes it optimistic, but the distortion ($\approx0.50\to0.40$) is far smaller than the size inflation of the consistency rule ($0.0022\to0.19$). (iii) Side by side on the same A-share data: PBO$=0$ ($\bar\omega=0.923$, the IS-best factor stays in the OOS top 8\% in every split), while the 80\% consistency rule passes 0/480 cells. The two are not contradictory: PBO evaluates only the selected winner, whereas the consistency rule demands every signal to clear a threshold; PBO is a diagnostic of the selection procedure, calibrated consistency or $t$-tests are per-signal gates.
"""

def patch(fn, pairs, regexes, inserts):
    p = os.path.join(D, fn)
    s = open(p, encoding='utf-8').read()
    miss = []
    for old, new in pairs:
        if old not in s:
            miss.append(('pair', old[:60])); continue
        s = s.replace(old, new)
    for pat, new in regexes:
        s2, n = re.subn(pat, lambda m: new, s, count=1, flags=re.S)
        if n != 1:
            miss.append(('regex', pat[:60]))
        s = s2
    for anchor, ins in inserts:
        if anchor not in s:
            miss.append(('insert', anchor[:60])); continue
        s = s.replace(anchor, ins + anchor, 1)
    open(p, 'w', encoding='utf-8').write(s)
    print(fn, 'misses:', miss)
    return miss


# ------------------------------------------------------------------ Chinese
zh_pairs = [
    ("文末给出按 $(W,\\text{依赖})$ 查用的阈值表与使用建议。",
     "此外，与 CSCV/PBO 的对照显示二者互补（独立零假设下 PBO=0.497，重叠 $s=5$ 的零假设降至 0.405；A 股实证 PBO=0 而一致率 0/480 通过）；AR(1) 自助的 mid-p 版本把 $\\delta=0.25$ 的 TPR 从 0 提到 0.027、FDR 升至 0.155。文末给出按 $(W,\\text{依赖})$ 查用的阈值表与使用建议。"),
    ("以重抽样本的一致率为零分布计算单侧 $p$ 值。",
     "以重抽样本的一致率为零分布计算单侧 $p$ 值。对 AR(1) 自助另报 mid-p 版本 $p=(\\#\\{\\CWC^*>\\CWC_{\\rm obs}\\}+\\tfrac12\\#\\{\\CWC^*=\\CWC_{\\rm obs}\\})/B$，用于诊断整数栅格造成的保守性。"),
    ("独立窗口下四种 $p$ 值都保守（0.018--0.035；精确二项因离散性只能取 0.026 的拒绝域，故偏保守）。",
     "独立窗口下前四种 $p$ 值都保守（0.019--0.036；精确二项因离散性只能取 0.026 的拒绝域，故偏保守）。"),
    ("把 size 拉回 0.022--0.057，循环块自助只部分修正（0.061--0.096）",
     "把 size 拉回 0.022--0.059，循环块自助只部分修正（0.059--0.100）"),
    ("时 AR(1) 自助 0.083、$W_{\\rm eff}$ 0.041、块自助 0.197、精确二项 0.275；$s=1$ 时 AR(1) 自助 0.150、$W_{\\rm eff}$ 0.065、块自助 0.375、精确二项 0.419。",
     "时 AR(1) 自助 0.080、$W_{\\rm eff}$ 0.041、块自助 0.203、精确二项 0.275；$s=1$ 时 AR(1) 自助 0.149、$W_{\\rm eff}$ 0.065、块自助 0.374、精确二项 0.419。mid-p 版把保守性换成功效：独立 0.034、$s=20$ 0.037、AR(1) 0.4 为 0.051、AR(1) 0.6 为 0.073；但在 $s=5$、$s=1$ 下反而更大（0.094、0.185）——它放大的是真实依赖而非栅格。"),
    ("但 $W_{\\rm eff}$ 的 BH 为 0.112、块自助 0.069、AR(1) 自助 0.000（保守）；$s=5$ 时 80\\% 规则 FDR 0.852，$W_{\\rm eff}$ 的 BH 仍 0.431，AR(1) 自助 0.144，块自助 0.844，$t$ 的 BH 0.865。AR(1) $\\rho=0.4$ 下 80\\% 规则 FDR 0.582，AR(1) 自助 0.004，块自助 0.077，$W_{\\rm eff}$ 0.206。",
     "但 $W_{\\rm eff}$ 的 BH 为 0.112、块自助 0.072、AR(1) 自助 0.000（保守）；$s=5$ 时 80\\% 规则 FDR 0.852，$W_{\\rm eff}$ 的 BH 仍 0.431，AR(1) 自助 0.167，块自助 0.848，$t$ 的 BH 0.865。AR(1) $\\rho=0.4$ 下 80\\% 规则 FDR 0.582，AR(1) 自助 0.002，块自助 0.079，$W_{\\rm eff}$ 0.206。"),
    ("若要用 $W_{\\rm eff}$，应配合随机化/连续化，而更值得推荐的是 AR(1) 参数自助（独立与中等依赖下 FDR 均 $\\le0.004$ 且不失控，代价是功效低）。",
     "若要用 $W_{\\rm eff}$，应配合随机化/连续化，而更值得推荐的是 AR(1) 参数自助（保守版；独立与中等依赖下 FDR 均 $\\le0.002$ 且不失控，代价是功效低）。\n\n第三，\\textbf{保守版与 mid-p 版的权衡（回应“TPR 为 0”）。}保守版 AR(1) 自助在 $\\delta=0.25$ 时 TPR 为 0：离散的一致率使 $p$ 值只能取 $1/B,2/B,\\dots$ 的粗粒度，$\\CWC=16/22$ 与 $17/22$ 之间没有中间档。换成 mid-p 后（表~\\ref{tab:mix} 第 6 行），独立窗口下 FDR 0.155、TPR 0.027，与 80\\% 规则（0.163/0.028）几乎相同；$s=20$、AR(1) 0.4 下 FDR 0.280、0.390，仍不合格；$s=5$ 下 0.806。可见 mid-p 恢复的功效只到“与 80\\% 规则相当”为止，同时把 FDR 从 $\\le0.002$ 推到 0.15--0.39——它治的是离散性，不是依赖。因此默认仍报保守版（宁可功效低也不虚高 FDR），mid-p 只作为独立/弱依赖时的敏感性分析。"),
    ("AR(1) 自助的 BH         & 0.000 & 0.000 & 0.000 & 0.000 & 0.144 & 0.014 & 0.004 & 0.000\\\\",
     "AR(1) 自助的 BH         & 0.000 & 0.000 & 0.000 & 0.000 & 0.167 & 0.017 & 0.002 & 0.001\\\\\nAR(1) 自助 mid-p 的 BH  & 0.155 & 0.027 & 0.280 & 0.018 & 0.806 & 0.067 & 0.390 & 0.037\\\\"),
    ("块自助的 BH             & 0.012 & 0.003 & 0.069 & 0.015 & 0.844 & 0.222 & 0.077 & 0.017\\\\",
     "块自助的 BH             & 0.013 & 0.004 & 0.072 & 0.016 & 0.848 & 0.222 & 0.079 & 0.016\\\\"),
    ("\\caption{混合设定（$K=100$，$\\pi_1=0.10$，$\\delta=0.25$，1{,}000 次）下八种判据的 FDR / TPR。}",
     "\\caption{混合设定（$K=100$，$\\pi_1=0.10$，$\\delta=0.25$，1{,}000 次）下九种判据的 FDR / TPR。}"),
    ("\\caption{四种 $p$ 值在零假设下的实际 size（$\\alpha=0.05$，$W=22$，2{,}000 次）。虚线为名义水平。}",
     "\\caption{五种 $p$ 值在零假设下的实际 size（$\\alpha=0.05$，$W=22$，2{,}000 次）。虚线为名义水平。}"),
    ("\\caption{八种判据的 FDR--TPR 对照（$K=100$，$\\pi_1=0.10$，$\\delta=0.25$，$W=22$）。",
     "\\caption{九种判据的 FDR--TPR 对照（$K=100$，$\\pi_1=0.10$，$\\delta=0.25$，$W=22$）。"),
    ("混合设定下比较八种判据：一致率 $c\\in\\{0.60,0.70,0.75,0.80,0.85,0.90\\}$；二项精确 $p$ 的 BH；$W_{\\rm eff}$ 的 BH；AR(1) 自助的 BH；块自助的 BH；池化 $t$ 原始 $p<0.05$；$t$ 的 BH（$q=0.10$）；$t>3$。BH 一律取 $q=0.10$。",
     "混合设定下比较九种判据：一致率 $c\\in\\{0.60,0.70,0.75,0.80,0.85,0.90\\}$；二项精确 $p$ 的 BH；$W_{\\rm eff}$ 的 BH；AR(1) 自助（保守版）的 BH；AR(1) 自助 mid-p 的 BH；块自助的 BH；池化 $t$ 原始 $p<0.05$；$t$ 的 BH（$q=0.10$）；$t>3$。BH 一律取 $q=0.10$。CSCV/PBO 对照另设 $S=8$、$T=176$、$K=100$、300 次重复（§5.5）。"),
    ("（5）与 CSCV/PBO 对照", "（5）与 CSCV/PBO 对照"),
    ("\\texttt{run\\_all.py} 一键重跑模拟、实证与图件。",
     "\\texttt{run\\_all.py} 一键重跑模拟、实证与图件（CSCV/PBO 由 \\texttt{02\\_代码/sim/run\\_cscv.py} 单独运行）。"),
    ("因此项没有", "因此项没有"),
]
zh_regex = [
    (r"\\caption\{四种 \$p\$ 值在零假设下的实际拒绝率.*?\\end\{tabular\}", ZH_NEW_T3),
]
zh_inserts = [
    ("\\section{A 股实证}", ZH_CSCV + "\n"),
    ("\\paragraph{给实践者的规则。}", "另一个互补工具是 CSCV/PBO：它评价“选择程序”层面的过拟合（IS 最优在 OOS 是否仍居前），而不是单信号门槛。本文实证里 PBO$=0$ 而一致率 0/480 通过，正说明两者回答不同的问题；在依赖结构下 PBO 也会乐观（零假设 0.497$\\to$0.405），但幅度远小于一致率 size 的膨胀。\n\n"),
    ("\\paragraph{局限。}", ""),
]
zh_pairs = [p for p in zh_pairs if p[0] != p[1]]

# ------------------------------------------------------------------ English
en_pairs = [
    ("We close with a look-up table of thresholds by $(W,\\text{dependence})$ and practical recommendations.",
     "In addition, a comparison with CSCV/PBO shows the two tools are complementary (PBO$=0.497$ under the independent null, 0.405 under the $s=5$ null; in the A-share data PBO$=0$ while the consistency rule passes 0/480), and a mid-$p$ variant of the AR(1) bootstrap lifts the TPR at $\\delta=0.25$ from 0 to 0.027 at the cost of FDR 0.155. We close with a look-up table of thresholds by $(W,\\text{dependence})$ and practical recommendations."),
    ("and compute one-sided $p$ values from the resampled consistency rate.",
     "and compute one-sided $p$ values from the resampled consistency rate. For the AR(1) bootstrap we also report a mid-$p$ version, $p=(\\#\\{\\CWC^*>\\CWC_{\\rm obs}\\}+\\tfrac12\\#\\{\\CWC^*=\\CWC_{\\rm obs}\\})/B$, which diagnoses the conservativeness induced by the integer grid."),
    ("Under independence all four $p$ values are conservative (0.018--0.035; exact binomial can only reject at $p\\le0.026$, hence conservative).",
     "Under independence the first four $p$ values are conservative (0.019--0.036; exact binomial can only reject at $p\\le0.026$, hence conservative)."),
    ("$W_{\\rm eff}$ and the AR(1) bootstrap restore size to 0.022--0.057; the block bootstrap corrects only partially (0.061--0.096); exact binomial remains 0.066--0.141.",
     "$W_{\\rm eff}$ and the AR(1) bootstrap restore size to 0.022--0.059; the block bootstrap corrects only partially (0.059--0.100); exact binomial remains 0.066--0.141."),
    ("at $s=5$, AR(1) bootstrap 0.083, $W_{\\rm eff}$ 0.041, block 0.197, exact 0.275; at $s=1$, 0.150, 0.065, 0.375, 0.419.",
     "at $s=5$, AR(1) bootstrap 0.080, $W_{\\rm eff}$ 0.041, block 0.203, exact 0.275; at $s=1$, 0.149, 0.065, 0.374, 0.419. The mid-$p$ version trades conservativeness for power (0.034, 0.037, 0.051, 0.073 under independence, $s=20$ and AR(1) 0.4/0.6) but is worse under overlap (0.094, 0.185): it amplifies real dependence, not the grid."),
    ("while $W_{\\rm eff}$-BH gives 0.112, block-BH 0.069 and AR(1)-BH 0.000. At $s=5$, the 80\\% rule has FDR 0.852, $W_{\\rm eff}$-BH still 0.431, AR(1)-BH 0.144, block-BH 0.844 and $t$-BH 0.865. Under AR(1) $\\rho=0.4$: 80\\% rule 0.582, AR(1)-BH 0.004, block-BH 0.077, $W_{\\rm eff}$-BH 0.206.",
     "while $W_{\\rm eff}$-BH gives 0.112, block-BH 0.072 and AR(1)-BH 0.000. At $s=5$, the 80\\% rule has FDR 0.852, $W_{\\rm eff}$-BH still 0.431, AR(1)-BH 0.167, block-BH 0.848 and $t$-BH 0.865. Under AR(1) $\\rho=0.4$: 80\\% rule 0.582, AR(1)-BH 0.002, block-BH 0.079, $W_{\\rm eff}$-BH 0.206."),
    ("the better recommendation is the AR(1) parametric bootstrap (FDR $\\le0.004$ under independence and moderate dependence, at the cost of power).",
     "the better recommendation is the AR(1) parametric bootstrap (conservative version; FDR $\\le0.002$ under independence and moderate dependence, at the cost of power).\n\nThird, \\textbf{conservative versus mid-$p$ (the ``TPR $=0$'' question).} The conservative AR(1) bootstrap has TPR $=0$ at $\\delta=0.25$: with a discrete consistency statistic the $p$ value can only take the coarse grid $1/B,2/B,\\dots$, so there is no level between $\\CWC=16/22$ and $17/22$. With mid-$p$ (row 6 of Table~\\ref{tab:mix}) the independent-window FDR is 0.155 and TPR 0.027, practically the same as the 80\\% rule (0.163/0.028); under $s=20$ and AR(1) 0.4 the FDR is 0.280 and 0.390, still unacceptable; under $s=5$ it is 0.806. Mid-$p$ restores power only up to the level of the 80\\% rule and pushes FDR from $\\le0.002$ to 0.15--0.39: it treats discreteness, not dependence. We therefore keep the conservative version as the default and report mid-$p$ as a sensitivity analysis for independent or weakly dependent settings."),
    ("AR(1) 自助的 BH         & 0.000 & 0.000 & 0.000 & 0.000 & 0.144 & 0.014 & 0.004 & 0.000\\\\",
     "AR(1) 自助的 BH         & 0.000 & 0.000 & 0.000 & 0.000 & 0.167 & 0.017 & 0.002 & 0.001\\\\\nAR(1) 自助 mid-p 的 BH  & 0.155 & 0.027 & 0.280 & 0.018 & 0.806 & 0.067 & 0.390 & 0.037\\\\"),
    ("块自助的 BH             & 0.012 & 0.003 & 0.069 & 0.015 & 0.844 & 0.222 & 0.077 & 0.017\\\\",
     "块自助的 BH             & 0.013 & 0.004 & 0.072 & 0.016 & 0.848 & 0.222 & 0.079 & 0.016\\\\"),
    ("\\caption{FDR / TPR of eight criteria under the mixture ($K=100$, $\\pi_1=0.10$, $\\delta=0.25$, 1{,}000 replications).}",
     "\\caption{FDR / TPR of nine criteria under the mixture ($K=100$, $\\pi_1=0.10$, $\\delta=0.25$, 1{,}000 replications).}"),
    ("\\caption{Empirical size of four $p$ values under $H_0$ ($\\alpha=0.05$, $W=22$, 2{,}000 replications). Dashed line is the nominal level.}",
     "\\caption{Empirical size of five $p$ values under $H_0$ ($\\alpha=0.05$, $W=22$, 2{,}000 replications). Dashed line is the nominal level.}"),
    ("\\caption{FDR--TPR comparison of eight criteria ($K=100$, $\\pi_1=0.10$, $\\delta=0.25$, $W=22$).",
     "\\caption{FDR--TPR comparison of nine criteria ($K=100$, $\\pi_1=0.10$, $\\delta=0.25$, $W=22$)."),
    ("The mixture compares eight criteria: $\\CWC$ thresholds $c\\in\\{0.60,0.70,0.75,0.80,0.85,0.90\\}$; BH on exact binomial $p$; BH on $W_{\\rm eff}$ $p$; BH on AR(1)-bootstrap $p$; BH on block-bootstrap $p$; raw pooled $t$ at $p<0.05$; BH on $t$ ($q=0.10$); and $t>3$. BH always uses $q=0.10$.",
     "The mixture compares nine criteria: $\\CWC$ thresholds $c\\in\\{0.60,0.70,0.75,0.80,0.85,0.90\\}$; BH on exact binomial $p$; BH on $W_{\\rm eff}$ $p$; BH on AR(1)-bootstrap $p$ (conservative); BH on AR(1)-bootstrap mid-$p$; BH on block-bootstrap $p$; raw pooled $t$ at $p<0.05$; BH on $t$ ($q=0.10$); and $t>3$. BH always uses $q=0.10$. The CSCV/PBO comparison uses $S=8$, $T=176$, $K=100$ and 300 replications (Section~\\ref{sec:cscv})."),
    ("\\texttt{run\\_all.py} reruns simulation, empirical analysis and figures.",
     "\\texttt{run\\_all.py} reruns simulation, empirical analysis and figures (CSCV/PBO is run separately by \\texttt{02\\_code/sim/run\\_cscv.py})."),
]
en_regex = [
    (r"\\caption\{Empirical rejection rates of four \$p\$ values.*?\\end\{tabular\}", EN_NEW_T3),
]
en_inserts = [
    ("\\section{Empirical Application: A-share Factors}", EN_CSCV + "\n"),
    ("\\paragraph{Rules for practitioners.}", "A complementary tool is CSCV/PBO: it diagnoses overfitting of the \\emph{selection procedure} (whether the IS-best stays near the top OOS) rather than gating individual signals. In our empirical data PBO$=0$ while the consistency rule passes 0/480, precisely because the two answer different questions; under dependence PBO also becomes optimistic (null 0.497$\\to$0.405), though far less than the size explosion of the consistency rule.\n\n"),
]

m1 = patch('paper_zh.tex', zh_pairs, zh_regex, zh_inserts)
m2 = patch('paper_en.tex', en_pairs, en_regex, en_inserts)
print('TOTAL MISSES', len(m1) + len(m2))
