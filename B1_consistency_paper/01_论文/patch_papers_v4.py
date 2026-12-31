# -*- coding: utf-8 -*-
"""patch_papers_v4.py — 随机化 p 结果（§5.4、表 3/表 4、图 4 注、摘要）、功效小节（§5.6 + 表 6）、表 2/表 3 的 MCSE 与随机化列。"""
import os, re

HERE = os.path.dirname(os.path.abspath(__file__))


def rep(s, old, new, tag):
    assert s.count(old) == 1, 'anchor miss (%s): %r count=%d' % (tag, old[:60], s.count(old))
    return s.replace(old, new)


# ============================================================ English (paper_en.tex, paper_en_csda.tex)
EN_POW = r"""
\subsection{Power: how many windows does a signal need?}
\label{sec:power}

The calibrated rule is a sign test, so its power is available in closed form. If a signal has window-level effect $\delta=\mathbb{E}[\theta_w]/\mathrm{sd}(\theta_w)$ with a known direction and Gaussian $\theta_w$, then $p=\Phi(\delta)$ and the power of the exact level-$\alpha$ rule is $P(\mathrm{Bin}(W,p)\ge k^\ast(W,\alpha))$. Table~\ref{tab:power} reports it. Three numbers summarise the difficulty. With the eight 22-month blocks of our empirical design ($W=8$) the power is 0.105 at $\delta=0.25$ and 0.177 at $\delta=0.40$: even a large effect is missed four times in five, and the smallest effect detectable with 80\% power is $\delta=1.26$. At $W=22$ the power is 0.155 for $\delta=0.25$; reaching 50\% power takes $W=71$ windows (5.9 years of monthly data), reaching 80\% takes $W=160$ (13.3 years), by which time the calibrated threshold has drifted down to $c^\ast=0.57$. One-sided and two-sided rules have nearly the same power (one-sided values in Table~\ref{tab:power}; the two-sided power differs by at most 0.02 at $W=8$ and by at most 0.002 for $W\ge22$), and at a given $\alpha$ the power-maximising threshold is the calibrated $k^\ast$ itself, so there is nothing to tune. The practical reading: a consistency threshold is not a small-sample instrument; with 22 monthly windows or fewer it certifies at best one large effect in three, which is one reason the A-share application finds nothing (Section~\ref{sec:empirical}).

\begin{table}[H]
\centering
\caption{Power of the calibrated consistency rule (one-sided $\alpha=0.05$) at window-level effect $\delta$, $P(\mathrm{Bin}(W,\Phi(\delta))\ge k^\ast)$. Last column: windows needed for 80\% power (years at monthly frequency). Exact binomial enumeration, no simulation.}
\label{tab:power}
\small
\begin{tabular}{lcccccc}
\toprule
$\delta$ & $W=8$ & $W=12$ & $W=22$ & $W=36$ & $W=52$ & 80\% power\\
\midrule
0.15 & 0.070 & 0.048 & 0.084 & 0.130 & 0.171 & 442 (36.8 yr)\\
0.25 & 0.105 & 0.082 & 0.156 & 0.256 & 0.353 & 160 (13.3 yr)\\
0.40 & 0.177 & 0.161 & 0.321 & 0.521 & 0.682 & 62 (5.2 yr)\\
\bottomrule
\end{tabular}
\end{table}

"""

EN_RAND = r"""
Fourth, \textbf{randomized $p$ values: a remedy for the bootstrap, not for $W_{\rm eff}$.} For a discrete statistic we replaced $p$ by its uniformized version: $p^\ast=P(T>k)+U\,P(T=k)$ with $U\sim\mathrm{U}(0,1)$ for binomial-type $p$ values, and $p^\ast=(G+U(E+1))/(B+1)$ for the AR(1) bootstrap, where $G$ and $E$ count bootstrap draws strictly above and equal to the observed consistency. Randomization leaves the null unchanged and only spreads ties. Two findings follow (Table~\ref{tab:mix}; single-test sizes in the last column of Table~\ref{tab:corr}). For $W_{\rm eff}$ it backfires: FDR rises from 0.030, 0.112, 0.431 and 0.206 to 0.075, 0.277, 0.674 and 0.325, because the uniformized $p$ value has size 0.049, 0.088, 0.135, 0.172, 0.075 and 0.109 across the six settings of Table~\ref{tab:corr}. When $W_{\rm eff}$ is rounded to 1--2 the $p$ value takes only two or three values; that coarse grid is not a conservative discretization of a valid test but the visible symptom of a noisy plug-in, and spreading it only exposes the anti-conservativeness. For the AR(1) bootstrap randomization is a modest improvement: FDR 0.068 and 0.107 under independence and $s=20$ (against 0.000 and 0.000 for the conservative version, 0.155 and 0.280 for mid-$p$), TPR 0.010 and 0.005 (against 0.000/0.000 and 0.027/0.018). It does not repair overlap (0.598 at $s=5$) and is not controlled under AR(1) $\rho=0.4$ (0.197). The ordering of the variants is thus: mid-$p$ over-rejects most; the randomized bootstrap behaves best at independence and mild dependence; the conservative version is safest against false discoveries; and $W_{\rm eff}$ should not be used in any form.
"""


def patch_en(fn):
    p = os.path.join(HERE, fn)
    s = open(p, encoding='utf-8').read()
    if 'Fourth, \\textbf{randomized' in s:
        print('already patched', fn); return

    # (a) design paragraph: eleven criteria
    s = rep(s, 'The mixture compares nine criteria: $\\CWC$ thresholds $c\\in\\{0.60,0.70,0.75,0.80,0.85,0.90\\}$; BH on exact binomial $p$; BH on $W_{\\rm eff}$ $p$; BH on AR(1)-bootstrap $p$ (conservative); BH on AR(1)-bootstrap mid-$p$; BH on block-bootstrap $p$; raw pooled $t$ at $p<0.05$; BH on $t$ ($q=0.10$); and $t>3$.',
        'The mixture compares eleven criteria: $\\CWC$ thresholds $c\\in\\{0.60,0.70,0.75,0.80,0.85,0.90\\}$; BH on exact binomial $p$; BH on $W_{\\rm eff}$ $p$; BH on randomized $W_{\\rm eff}$ $p$; BH on AR(1)-bootstrap $p$ (conservative); BH on AR(1)-bootstrap mid-$p$; BH on randomized AR(1)-bootstrap $p$; BH on block-bootstrap $p$; raw pooled $t$ at $p<0.05$; BH on $t$ ($q=0.10$); and $t>3$.', 'design')

    # (b) Table 2: MCSE column
    i = s.index('\\label{tab:size22}'); j = s.index('\\end{table}', i)
    blk = s[i:j]
    blk2 = blk.replace('& Empirical size & Inflation &', '& Empirical size & MCSE & Inflation &').replace('\\begin{tabular}{lcccc}', '\\begin{tabular}{lccccc}')
    for pv, mc in [('0.0023', '0.0003'), ('0.0331', '0.0013'), ('0.0904', '0.0020'), ('0.1902', '0.0028'), ('0.3789', '0.0034'),
                   ('0.0066', '0.0006'), ('0.0177', '0.0009'), ('0.0478', '0.0015'), ('0.0024', '0.0003'), ('0.0030', '0.0004'),
                   ('0.1858', '0.0028'), ('0.1925', '0.0028')]:
        assert blk2.count('& %s &' % pv) == 1, (pv, blk2.count('& %s &' % pv))
        blk2 = blk2.replace('& %s &' % pv, '& %s & %s &' % (pv, mc))
    s = s[:i] + blk2 + s[j:]
    s = rep(s, 'under $H_0$ (20{,}000 replications; nominal $p=0.002172$).',
            'under $H_0$ (20{,}000 replications; nominal $p=0.002172$; MCSE is the Monte Carlo standard error $\\sqrt{p(1-p)/20000}$).', 'tab2cap')

    # (c) Table 3: W_eff randomized column + caption "six"
    i = s.index('\\label{tab:corr}'); j = s.index('\\end{table}', i)
    blk = s[i:j]
    blk2 = blk.replace('Setting & Exact binomial & $W_{\\rm eff}$ & AR(1) boot (conservative)', 'Setting & Exact binomial & $W_{\\rm eff}$ & $W_{\\rm eff}$ rand. & AR(1) boot (conservative)')
    blk2 = blk2.replace('\\begin{tabular}{lccccc}', '\\begin{tabular}{lcccccc}')
    for pv, rv in [('0.024', '0.049'), ('0.022', '0.088'), ('0.041', '0.135'), ('0.065', '0.172'), ('0.039', '0.075'), ('0.056', '0.109')]:
        assert blk2.count('& %s &' % pv) == 1, (pv, blk2.count('& %s &' % pv))
        blk2 = blk2.replace('& %s &' % pv, '& %s & %s &' % (pv, rv))
    s = s[:i] + blk2 + s[j:]
    s = rep(s, '\\caption{Empirical rejection rates of five $p$ values under $H_0$', '\\caption{Empirical rejection rates of six $p$ values under $H_0$', 'tab3cap')

    # (d) Table 4: two rows + caption
    s = rep(s, '\\caption{FDR / TPR of nine criteria under the mixture', '\\caption{FDR / TPR of eleven criteria under the mixture', 'tab4cap')
    s = rep(s, 'BH, $W_{\\rm eff}$        & 0.030 & 0.008 & 0.112 & 0.007 & 0.431 & 0.012 & 0.206 & 0.017\\\\',
            'BH, $W_{\\rm eff}$        & 0.030 & 0.008 & 0.112 & 0.007 & 0.431 & 0.012 & 0.206 & 0.017\\\\\nBH, $W_{\\rm eff}$ rand.  & 0.075 & 0.016 & 0.277 & 0.017 & 0.674 & 0.042 & 0.325 & 0.035\\\\', 'tab4row1')
    s = rep(s, 'BH, AR(1) mid-$p$        & 0.155 & 0.027 & 0.280 & 0.018 & 0.806 & 0.067 & 0.390 & 0.037\\\\',
            'BH, AR(1) mid-$p$        & 0.155 & 0.027 & 0.280 & 0.018 & 0.806 & 0.067 & 0.390 & 0.037\\\\\nBH, AR(1) rand.          & 0.068 & 0.010 & 0.107 & 0.005 & 0.598 & 0.051 & 0.197 & 0.015\\\\', 'tab4row2')

    # (e) §5.4 text
    s = rep(s, 'If $W_{\\rm eff}$ is used at all it should be randomized/continuized; the better recommendation is the AR(1) parametric bootstrap (conservative version; FDR $\\le0.002$ under independence and moderate dependence, at the cost of power).',
            'Whether randomizing the discrete $p$ values repairs this is tested in the next paragraph: it repairs the bootstrap but not $W_{\\rm eff}$. The better recommendation is the AR(1) parametric bootstrap (conservative or randomized version; FDR $\\le0.002$ and 0.068 under independence, at the cost of power).', 'para2')
    s = rep(s, 'We therefore keep the conservative version as the default and report mid-$p$ as a sensitivity analysis for independent or weakly dependent settings.',
            'We therefore keep the conservative version as the default and report mid-$p$ as a sensitivity analysis for independent or weakly dependent settings.' + EN_RAND, 'para3')

    # (f) fig4 caption
    s = rep(s, '\\caption{FDR--TPR comparison of nine criteria ($K=100$', '\\caption{FDR--TPR comparison of eleven criteria ($K=100$', 'fig4cap')

    # (g) abstract clause
    s = rep(s, 'and a mid-$p$ variant of the AR(1) bootstrap lifts the TPR at $\\delta=0.25$ from 0 to 0.027 at the cost of FDR 0.155.',
            'a mid-$p$ variant of the AR(1) bootstrap lifts the TPR at $\\delta=0.25$ from 0 to 0.027 at the cost of FDR 0.155, randomizing the bootstrap $p$ gives TPR 0.010 at FDR 0.068 for independent windows, while randomizing $W_{\\rm eff}$ fails (FDR 0.075--0.674)', 'abstract')

    # (h) power subsection
    s = rep(s, '\\section{Empirical Application: A-share Factors}\n\\label{sec:empirical}', EN_POW + '\\section{Empirical Application: A-share Factors}\n\\label{sec:empirical}', 'power-ins')

    open(p, 'w', encoding='utf-8').write(s)
    print('patched', fn)


# ============================================================ Chinese (paper_zh.tex)
ZH_POW = r"""
\subsection{功效：一个信号需要多少个窗口？}
\label{sec:power}

校准后的一致率规则就是符号检验，功效有闭式。若信号的窗口层效应为 $\delta=\mathbb{E}[\theta_w]/\mathrm{sd}(\theta_w)$、方向已知且 $\theta_w$ 服从正态，则 $p=\Phi(\delta)$，精确水平 $\alpha$ 的功效为 $P(\mathrm{Bin}(W,p)\ge k^\ast(W,\alpha))$，数值见表~\ref{tab:power}。三个数字足以说明难度：在本文实证设计的 8 个 22 月块（$W=8$）下，$\delta=0.25$ 的功效仅 0.105，$\delta=0.40$ 也只有 0.177——大效应同样五次里漏掉四次，80\% 功效对应的最小可检效应是 $\delta=1.26$。$W=22$ 时 $\delta=0.25$ 的功效为 0.155；要做到 50\% 功效需要 $W=71$ 个窗口（月度数据 5.9 年），80\% 需要 $W=160$（13.3 年），届时校准阈值已漂移到 $c^\ast=0.57$。单侧与双侧几乎同功（表~\ref{tab:power} 列单侧值；双侧相差至多 0.02（$W=8$），$W\ge22$ 时至多 0.002），且给定 $\alpha$ 下使功效最大的阈值就是校准值 $k^\ast$ 本身，没有可调余量。实务含义：一致率判据不是小样本工具；在 22 个窗口以内，它最多只能确认约三分之一的大效应，这也是 A 股实证一无所获的原因之一（见 \ref{sec:empirical} 节）。

\begin{table}[H]
\centering
\caption{校准后一致率判据（单侧 $\alpha=0.05$）在窗口层效应 $\delta$ 下的功效 $P(\mathrm{Bin}(W,\Phi(\delta))\ge k^\ast)$；末列为达到 80\% 功效所需的窗口数（括号内为月度数据折合年数）。精确二项枚举，无模拟。}
\label{tab:power}
\small
\begin{tabular}{lcccccc}
\toprule
$\delta$ & $W=8$ & $W=12$ & $W=22$ & $W=36$ & $W=52$ & 80\% 功效\\
\midrule
0.15 & 0.070 & 0.048 & 0.084 & 0.130 & 0.171 & 442（36.8 年）\\
0.25 & 0.105 & 0.082 & 0.156 & 0.256 & 0.353 & 160（13.3 年）\\
0.40 & 0.177 & 0.161 & 0.321 & 0.521 & 0.682 & 62（5.2 年）\\
\bottomrule
\end{tabular}
\end{table}

"""

ZH_RAND = r"""
第四，\textbf{随机化 $p$ 值：救得了自助，救不了 $W_{\rm eff}$。} 对离散统计量把 $p$ 换成均匀化版本：二项型用 $p^\ast=P(T>k)+U\,P(T=k)$（$U\sim\mathrm{U}(0,1)$），AR(1) 自助用 $p^\ast=(G+U(E+1))/(B+1)$（$G$、$E$ 分别为自助样本严格大于、等于观测一致率的次数）。随机化不改变零假设，只把并列摊开。由此得到两点（表~\ref{tab:mix}；单检验 size 见表~\ref{tab:corr} 末列）。对 $W_{\rm eff}$ 随机化适得其反：FDR 从 0.030、0.112、0.431、0.206 升到 0.075、0.277、0.674、0.325，因为均匀化后的 $p$ 值在表~\ref{tab:corr} 的六个设定下 size 为 0.049、0.088、0.135、0.172、0.075、0.109。当 $W_{\rm eff}$ 取整到 1--2 时 $p$ 只剩两三个取值，这不是一个有效检验的保守离散化，而是“代入式估计量太嘈杂”的可见症状，摊开它只会暴露反保守性。对 AR(1) 自助，随机化是小幅改善：独立与 $s=20$ 下 FDR 为 0.068、0.107（保守版 0.000、0.000，mid-p 版 0.155、0.280），TPR 0.010、0.005（对应 0.000/0.000 与 0.027/0.018）。它救不了重叠（$s=5$ 为 0.598），AR(1) $\rho=0.4$ 下也未受控（0.197）。因此各变体的排序是：mid-p 过度拒绝最多，随机化自助在独立与弱依赖下行为最好，保守版最不容易出现假发现，而 $W_{\rm eff}$ 在任何形式下都不该使用。
"""


def patch_zh(fn):
    p = os.path.join(HERE, fn)
    s = open(p, encoding='utf-8').read()
    if '第四，\\textbf{随机化' in s:
        print('already patched', fn); return

    s = rep(s, '混合设定下比较九种判据：一致率 $c\\in\\{0.60,0.70,0.75,0.80,0.85,0.90\\}$；二项精确 $p$ 的 BH；$W_{\\rm eff}$ 的 BH；AR(1) 自助（保守版）的 BH；AR(1) 自助 mid-p 的 BH；块自助的 BH；',
            '混合设定下比较十一种判据：一致率 $c\\in\\{0.60,0.70,0.75,0.80,0.85,0.90\\}$；二项精确 $p$ 的 BH；$W_{\\rm eff}$ 的 BH；$W_{\\rm eff}$ 随机化的 BH；AR(1) 自助（保守版）的 BH；AR(1) 自助 mid-p 的 BH；AR(1) 自助随机化的 BH；块自助的 BH；', 'design')

    # Table 2
    i = s.index('\\label{tab:size22}'); j = s.index('\\end{table}', i)
    blk = s[i:j]
    blk2 = blk.replace('& 实测 size & 膨胀倍数 &', '& 实测 size & MCSE & 膨胀倍数 &').replace('\\begin{tabular}{lcccc}', '\\begin{tabular}{lccccc}')
    for pv, mc in [('0.0023', '0.0003'), ('0.0331', '0.0013'), ('0.0904', '0.0020'), ('0.1902', '0.0028'), ('0.3789', '0.0034'),
                   ('0.0066', '0.0006'), ('0.0177', '0.0009'), ('0.0478', '0.0015'), ('0.0024', '0.0003'), ('0.0030', '0.0004'),
                   ('0.1858', '0.0028'), ('0.1925', '0.0028')]:
        assert blk2.count('& %s &' % pv) == 1, (pv, blk2.count('& %s &' % pv))
        blk2 = blk2.replace('& %s &' % pv, '& %s & %s &' % (pv, mc))
    s = s[:i] + blk2 + s[j:]
    s = rep(s, '在零假设下的拒绝率（20{,}000 次；名义 $p=0.002172$）。', '在零假设下的拒绝率（20{,}000 次；名义 $p=0.002172$；MCSE 列为蒙特卡洛标准误 $\\sqrt{p(1-p)/20000}$）。', 'tab2cap')

    # Table 3
    i = s.index('\\label{tab:corr}'); j = s.index('\\end{table}', i)
    blk = s[i:j]
    blk2 = blk.replace('设定 & 精确二项 & $W_{\\rm eff}$ & AR(1) 自助（保守）', '设定 & 精确二项 & $W_{\\rm eff}$ & $W_{\\rm eff}$ 随机化 & AR(1) 自助（保守）')
    blk2 = blk2.replace('\\begin{tabular}{lccccc}', '\\begin{tabular}{lcccccc}')
    for pv, rv in [('0.024', '0.049'), ('0.022', '0.088'), ('0.041', '0.135'), ('0.065', '0.172'), ('0.039', '0.075'), ('0.056', '0.109')]:
        assert blk2.count('& %s &' % pv) == 1, (pv, blk2.count('& %s &' % pv))
        blk2 = blk2.replace('& %s &' % pv, '& %s & %s &' % (pv, rv))
    s = s[:i] + blk2 + s[j:]
    s = rep(s, '\\caption{五种 $p$ 值在零假设下的实际拒绝率', '\\caption{六种 $p$ 值在零假设下的实际拒绝率', 'tab3cap')

    # Table 4
    s = rep(s, '\\caption{混合设定（$K=100$，$\\pi_1=0.10$，$\\delta=0.25$，1{,}000 次）下九种判据的 FDR / TPR。}',
            '\\caption{混合设定（$K=100$，$\\pi_1=0.10$，$\\delta=0.25$，1{,}000 次）下十一种判据的 FDR / TPR。}', 'tab4cap')
    s = rep(s, '$W_{\\rm eff}$ 的 BH     & 0.030 & 0.008 & 0.112 & 0.007 & 0.431 & 0.012 & 0.206 & 0.017\\\\',
            '$W_{\\rm eff}$ 的 BH     & 0.030 & 0.008 & 0.112 & 0.007 & 0.431 & 0.012 & 0.206 & 0.017\\\\\n$W_{\\rm eff}$ 随机化的 BH & 0.075 & 0.016 & 0.277 & 0.017 & 0.674 & 0.042 & 0.325 & 0.035\\\\', 'tab4row1')
    s = rep(s, 'AR(1) 自助 mid-p 的 BH  & 0.155 & 0.027 & 0.280 & 0.018 & 0.806 & 0.067 & 0.390 & 0.037\\\\',
            'AR(1) 自助 mid-p 的 BH  & 0.155 & 0.027 & 0.280 & 0.018 & 0.806 & 0.067 & 0.390 & 0.037\\\\\nAR(1) 自助随机化的 BH    & 0.068 & 0.010 & 0.107 & 0.005 & 0.598 & 0.051 & 0.197 & 0.015\\\\', 'tab4row2')

    # §5.4 text
    s = rep(s, '因此若要用 $W_{\\rm eff}$，应配合随机化/连续化，而更值得推荐的是 AR(1) 参数自助（保守版；独立与中等依赖下 FDR 均 $\\le0.002$ 且不失控，代价是功效低）。',
            '随机化能否补救见下一段：它能改善自助，却救不了 $W_{\\rm eff}$。更值得推荐的是 AR(1) 参数自助（保守版或随机化版；独立下 FDR 分别 $\\le0.002$ 与 0.068，代价是功效低）。', 'para2')
    s = rep(s, '因此默认仍报保守版（宁可功效低也不虚高 FDR），mid-p 只作为独立/弱依赖时的敏感性分析。',
            '因此默认仍报保守版（宁可功效低也不虚高 FDR），mid-p 只作为独立/弱依赖时的敏感性分析。' + ZH_RAND, 'para3')

    s = rep(s, '\\caption{九种判据的 FDR--TPR 对照（$K=100$', '\\caption{十一种判据的 FDR--TPR 对照（$K=100$', 'fig4cap')

    s = rep(s, 'AR(1) 自助的 mid-p 版本把 $\\delta=0.25$ 的 TPR 从 0 提到 0.027、FDR 升至 0.155。',
            'AR(1) 自助的 mid-p 版本把 $\\delta=0.25$ 的 TPR 从 0 提到 0.027、FDR 升至 0.155；随机化自助在独立窗口下 TPR 0.010、FDR 0.068，而随机化 $W_{\\rm eff}$ 反而更差（FDR 0.075--0.674）。', 'abstract')

    s = rep(s, '\\section{A 股实证}\n\\label{sec:empirical}', ZH_POW + '\\section{A 股实证}\n\\label{sec:empirical}', 'power-ins')

    open(p, 'w', encoding='utf-8').write(s)
    print('patched', fn)


if __name__ == '__main__':
    patch_en('paper_en.tex')
    patch_en('paper_en_csda.tex')
    patch_zh('paper_zh.tex')
