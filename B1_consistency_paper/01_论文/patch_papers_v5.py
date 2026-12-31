# -*- coding: utf-8 -*-
"""patch_papers_v5.py — §6.5 全 A 股稳健性小节 + 摘要/贡献/结论/表格标题的口径限定与措辞修正。"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def rep(s, old, new, tag):
    assert s.count(old) == 1, 'anchor miss (%s): %r count=%d' % (tag, old[:70], s.count(old))
    return s.replace(old, new)


EN_SEC = r"""
\subsection{Robustness: full A-share universe, block length, sub-periods}
\label{sec:robust}

The pre-registered pool is the 985 largest stocks, which cannot speak for the cross-section. We therefore rebuilt the exercise on every A-share in the current list: of 5{,}225 symbols, 4{,}574 have at least 24 monthly bars and enter the panel (the 648 smallest could not be downloaded because the price endpoint throttled after about 4{,}600 requests, so the pool is the largest 4{,}574 by free-float market capitalisation, 88\% of the list). Factor definitions, the IC target and the estimation window are unchanged.

Two things move. First, signals are much stronger in the wider pool: the median $|\overline{IC}|$ rises from 0.0185 to 0.0394 and 41 of 60 factors have Newey--West $|t|\ge3$ (against 13 in the top-1000 pool), so the panel does contain structure. Second, the consistency distribution sits above the binomial null at every block length, in location and in spread (Table~\ref{tab:robust}): at $W=22$ the 480 cells average 0.6273 with s.d.\ 0.0895 (null 0.5841 and 0.0655), 5 cells reach 18/22 against 2.08 expected, and the $p<0.05$ counts are 49 (exact binomial), 62 ($W_{\rm eff}$), 61 (block bootstrap) and 124 ($t$). Under the naive binomial calibration, BH at $q=0.10$ would declare 22 of the 480 cells discoveries (49 with BH on $t$), while BH on the dependence-robust $p$ values declares none.

\begin{table}[H]
\centering
\caption{Full A-share universe (4{,}574 stocks, 60 factors) at three block lengths, with the pre-registered top-1000 sample at $W=22$ for reference. $\CWC^{\mathrm{abs}}$ mean (s.d.); binomial null means (s.d.) are 0.613 (0.090) at $W=12$, 0.584 (0.066) at $W=22$ and 0.566 (0.051) at $W=36$; ``$\ge$80\%'' counts cells at or above the smallest $k/W$ with two-sided binomial $p\le0.05$ ($k=10/12$, $18/22$, $29/36$), null expectation in parentheses; last two columns: cells with $p<0.05$ and cells rejected by BH at $q=0.10$, in the order exact binomial / $W_{\rm eff}$ / block bootstrap / $t$.}
\label{tab:robust}
\small
\setlength{\tabcolsep}{3.2pt}
\begin{tabular}{lccccc}
\toprule
Design & Cells & $\CWC^{\mathrm{abs}}$ mean (s.d.) & $\ge$80\% obs.\ (exp.) & $p<0.05$: binom/$W_{\rm eff}$/block/$t$ & BH: binom/$W_{\rm eff}$/block/$t$\\
\midrule
$W=22$, top-1000 (pre-registered) & 480 & 0.595 (0.068) & 0 (2.08) & 6/11/15/26 & 0/0/0/0\\
$W=22$, full A-share & 480 & 0.627 (0.090) & 5 (2.08) & 49/62/61/124 & 22/0/0/49\\
$W=12$, full A-share & 840 & 0.662 (0.114) & 34 (32.4) & 117/80/85/171 & 6/0/42/41\\
$W=36$, full A-share & 240 & 0.620 (0.075) & 3 (0.1) & 54/54/36/103 & 28/8/0/97\\
\bottomrule
\end{tabular}
\end{table}

Three readings are honest. (i) The zero-discovery result of Section~\ref{sec:empirical} belongs to the top-1000 pool, not to the cross-section: the wider pool carries stronger price--volume signals and does cross the 80\% line five times. (ii) The 22 naive BH discoveries are what Section~\ref{sec:results} predicts when a binomial threshold meets dependent windows; the dependence-robust tests do not confirm them. (iii) The zero counts of the robust procedures are not evidence of absence either: at $W=22$ their power for $\delta=0.25$ is 0.10--0.16 (Table~\ref{tab:power}), and BH on bootstrap $p$ values is itself governed by the $1/(B+1)=0.005$ floor---at $W=12$ the 42 cells at the floor are all rejected because the required rank is exactly 42, at $W=22$ only 15 sit at the floor and none is rejected. Splitting the eight $W=22$ blocks into the first four (2012-01 to 2019-04) and the last four (2019-05 to 2026-08) leaves the picture unchanged (mean 0.629 and 0.626; 1 and 4 cells at 18/22; 25 and 24 cells with binomial $p<0.05$), so the result is not driven by one regime. With eight blocks the consistency machinery cannot separate signal from noise in either direction; what the wider pool adds is proof that the calibration problem is not an artefact of a quiet sample.

"""

ZH_SEC = r"""
\subsection{稳健性：全 A 股、块长与子样本}
\label{sec:robust}

预注册的股票池是流通市值前 1000 中的 985 只，不能代表全截面。为此把全部口径原样搬到当前 A 股名单的全部个股上：5{,}225 只中有 4{,}574 只具备至少 24 个月月线（最小的 648 只因行情接口在约 4{,}600 次请求后限流而未能下载，故该池是流通市值最大的 4{,}574 只，占名单 88\%）。因子定义、IC 目标与估计窗口均不变。

两处变化。第一，更宽的池子里信号强得多：$|\overline{IC}|$ 中位数从 0.0185 升到 0.0394，60 个因子中有 41 个 Newey--West $|t|\ge3$（前 1000 池为 13 个），面板确有结构。第二，一致率分布在每个块长下都高于二项零分布，均值与离散度同时上移（表~\ref{tab:robust}）：$W=22$ 时 480 个单元的均值 0.6273、标准差 0.0895（零分布 0.5841、0.0655），达到 18/22 的 5 个（期望 2.08）；$p<0.05$ 计数为二项 49、$W_{\rm eff}$ 62、块自助 61、$t$ 124。在朴素二项校准下，BH（$q=0.10$）会把 480 个单元中的 22 个判为发现（$t$ 的 BH 为 49 个），而依赖稳健 $p$ 值的 BH 全部为 0。

\begin{table}[H]
\centering
\caption{全 A 股（4{,}574 只、60 因子）在三个块长下的结果，附预注册前 1000 池在 $W=22$ 的对照。$\CWC^{\mathrm{abs}}$ 均值（标准差）；二项零分布均值（标准差）为 $W=12$ 的 0.613（0.090）、$W=22$ 的 0.584（0.066）、$W=36$ 的 0.566（0.051）；“$\ge80\%$”统计达到双侧二项 $p\le0.05$ 的最小 $k/W$（$k=10/12$、$18/22$、$29/36$）的单元数，括号内为零分布期望；后两列为 $p<0.05$ 的单元数与 BH（$q=0.10$）拒绝数，均按 精确二项 / $W_{\rm eff}$ / 块自助 / $t$ 的顺序。}
\label{tab:robust}
\small
\setlength{\tabcolsep}{3.2pt}
\begin{tabular}{lccccc}
\toprule
设计 & 单元数 & $\CWC^{\mathrm{abs}}$ 均值（标准差） & $\ge80\%$ 观测（期望） & $p<0.05$：二项/$W_{\rm eff}$/块/$t$ & BH：二项/$W_{\rm eff}$/块/$t$\\
\midrule
$W=22$，前 1000（预注册） & 480 & 0.595（0.068） & 0（2.08） & 6/11/15/26 & 0/0/0/0\\
$W=22$，全 A 股 & 480 & 0.627（0.090） & 5（2.08） & 49/62/61/124 & 22/0/0/49\\
$W=12$，全 A 股 & 840 & 0.662（0.114） & 34（32.4） & 117/80/85/171 & 6/0/42/41\\
$W=36$，全 A 股 & 240 & 0.620（0.075） & 3（0.1） & 54/54/36/103 & 28/8/0/97\\
\bottomrule
\end{tabular}
\end{table}

三条读法都应如实写出。(i) \ref{sec:empirical} 节的“零发现”属于前 1000 池而非全截面：更宽的池子信号更强，确实有 5 次越过 80\% 线。(ii) 22 个朴素 BH 发现正是 \ref{sec:results} 节所预言的“二项阈值遇上相关窗口”的产物，依赖稳健检验并不确认它们。(iii) 稳健程序的零计数同样不能读作“不存在”：$W=22$ 时它们对 $\delta=0.25$ 的功效只有 0.10--0.16（表~\ref{tab:power}），而自助 $p$ 的 BH 自身受 $1/(B+1)=0.005$ 下界支配——$W=12$ 时处于下界的 42 个单元全部被拒（所需秩恰为 42），$W=22$ 时只有 15 个处于下界、一个也不拒。把 8 个 $W=22$ 块分成前四个（2012-01 至 2019-04）与后四个（2019-05 至 2026-08），图景不变（均值 0.629 与 0.626；18/22 各 1 与 4 个；二项 $p<0.05$ 各 25 与 24 个），说明结果不由某一段行情驱动。八个块的条件下，一致率机制在哪个方向上都分不开信号与噪声；更宽的池子补充的意义在于证明校准问题不是“样本太平静”的假象。

"""


def patch_en(fn):
    p = os.path.join(HERE, fn)
    s = open(p, encoding='utf-8').read()
    if 'Robustness: full A-share universe' in s:
        print('already', fn); return

    s = rep(s, '(3) An empirical study with 60 A-share factors $\\times$ 8 windows (480 cells): no cell passes the 80\\% rule, against 2.08 expected under the two-sided binomial null, and no criterion survives BH adjustment---at the 22-month granularity the rule is powerless.',
            '(3) An empirical study with 60 A-share factors $\\times$ 8 windows (480 cells) in the pre-registered top-1000 pool: no cell passes the 80\\% rule, against 2.08 expected under the two-sided binomial null, and no criterion survives BH adjustment; a full-share replication (4{,}574 stocks; Section~\\ref{sec:robust}) shows stronger signals and 22 naive BH discoveries, none of which survives the dependence-robust $p$ values---at the 22-month granularity the rule is powerless in either direction.', 'contrib3')
    s = rep(s, 'a head-to-head comparison of eight criteria on the same DGP', 'a head-to-head comparison of eleven criteria on the same DGP', 'eight->eleven')

    s = rep(s, '(4) in the A-share sample, none of the 480 cells reaches 18/22 (2.08 expected under the two-sided binomial null), and neither the 80\\% rule nor any corrected or BH-adjusted test makes a single discovery, showing that the criterion is essentially powerless at the 22-month-window granularity.',
            '(4) in the pre-registered top-1000 A-share sample none of the 480 cells reaches 18/22 (2.08 expected under the two-sided binomial null) and no rule makes a single discovery; widening the pool to 4{,}574 stocks strengthens the signals (41/60 factors with $|t|\\ge3$) and yields 5 cells at 18/22 and 22 naive BH discoveries, none of which survives the dependence-robust $p$ values, while the power at $W=22$ is only 0.10--0.16, so the criterion cannot separate signal from noise in either direction.', 'abs4')

    s = rep(s, 'and in 480 A-share factor--window cells not one reaches 18/22, showing that at 22 monthly windows the rule cannot separate strong factors from noise.',
            'and in the 480 factor--window cells of the pre-registered top-1000 sample not one reaches 18/22, showing that at 22 monthly windows the rule cannot separate strong factors from noise; widening the pool to 4{,}574 stocks yields 5 cells at 18/22 and 22 naive BH discoveries, none of which survives the dependence-robust $p$ values, so neither zero nor non-zero counts at this granularity are informative.', 'concl')

    s = rep(s, 'in the A-share data PBO$=0$ while the consistency rule passes 0/480', 'in the top-1000 A-share sample PBO$=0$ while the consistency rule passes 0/480', 'cscv')
    s = rep(s, '\\caption{A-share factors with $|t|\\ge3$ (8 of 60; $T=179$, Newey--West lag 6).}',
            '\\caption{The eight strongest of the 13 A-share factors (top-1000 pool) with Newey--West $|t|\\ge3$ ($T=179$, lag 6); all 13 are in \\texttt{factor\\_summary.csv}.}', 'tabfactors')

    s = rep(s, '\\section{Conclusion}\n\\label{sec:conclusion}', '\\section{Conclusion}\n\\label{sec:conclusion}', 'noop')
    # insert robustness before the empirical subsection "Discussion"
    s = rep(s, '\n\\subsection{Discussion}\n', EN_SEC + '\\subsection{Discussion}\n', 'insert')
    # deviations
    s = rep(s, 'The AR(1) bootstrap, planned as the main correction, turned out to work for moderate but not heavy dependence; we therefore report methods side by side and recommend a diagnostic-then-look-up procedure rather than a single method.',
            'The AR(1) bootstrap, planned as the main correction, turned out to work for moderate but not heavy dependence; we therefore report methods side by side and recommend a diagnostic-then-look-up procedure rather than a single method. Four analyses were added after the pre-registration and are reported as such: Proposition~1, the randomized-$p$ variants of Table~\\ref{tab:mix}, the power table (Table~\\ref{tab:power}) and the full-share robustness check (Section~\\ref{sec:robust}); none alters a pre-registered endpoint. The robustness check was cut short at 4{,}574 of 5{,}225 symbols by endpoint throttling (Section~\\ref{sec:robust}), and all additions are logged in \\texttt{params.yaml} (\\texttt{addendum\\_v2}).', 'deviations')
    open(p, 'w', encoding='utf-8').write(s)
    print('patched', fn)


def patch_zh(fn):
    p = os.path.join(HERE, fn)
    s = open(p, encoding='utf-8').read()
    if '稳健性：全 A 股、块长与子样本' in s:
        print('already', fn); return

    s = rep(s, '(3) A 股 60 因子 $\\times$ 8 窗口（480 个单元）的实证：80\\% 规则无一通过、双侧二项零分布的期望为 2.08 个，且 BH 校正后所有判据均无发现，说明在 22 个月度窗口的粒度上该规则功效极低。',
            '(3) A 股 60 因子 $\\times$ 8 窗口（480 个单元）的实证（预注册前 1000 池）：80\\% 规则无一通过、双侧二项零分布的期望为 2.08 个，且 BH 校正后所有判据均无发现；扩到全 A 股 4,574 只的复制（\\ref{sec:robust} 节）信号更强、出现 22 个朴素 BH 发现，但都经不起依赖稳健 $p$ 值——在 22 个月度窗口的粒度上该规则无论真伪都无鉴别力。', 'contrib3')
    s = rep(s, '(2) 阈值 $c\\to(\\mathrm{FDR},\\mathrm{TPR})$ 的校准曲线，以及八种判据在同一 DGP 下的横向对照。', '(2) 阈值 $c\\to(\\mathrm{FDR},\\mathrm{TPR})$ 的校准曲线，以及十一种判据在同一 DGP 下的横向对照。', 'eight->eleven')

    s = rep(s, '(4) A 股实证中 480 个因子—窗口单元无一达到 18/22（双侧二项零分布期望 2.08 个），80\\% 规则、各修正与 BH 校正的 $t$ 检验均无发现，表明在 22 个月度窗口的粒度上该判据功效极低。',
            '(4) 预注册的 A 股前 1000 池中 480 个因子—窗口单元无一达到 18/22（双侧二项零分布期望 2.08 个），各判据均无发现；把股票池扩到全 A 股 4,574 只后信号更强（41/60 因子 $|t|\\ge3$），有 5 个单元达到 18/22、22 个朴素 BH 发现，但都经不起依赖稳健 $p$ 值，而 $W=22$ 时功效只有 0.10--0.16——在 22 个月度窗口的粒度上该判据无论真伪都分不开。', 'abs4')

    s = rep(s, '实证中 480 个 A 股因子—窗口单元没有一个达到 18/22，说明在 22 个月度窗口上这条规则的功效低到无法区分强因子与噪声。',
            '预注册前 1000 池的 480 个 A 股因子—窗口单元没有一个达到 18/22，说明在 22 个月度窗口上这条规则的功效低到无法区分强因子与噪声；扩到全 A 股 4,574 只后有 5 个单元达到 18/22、22 个朴素 BH 发现，但依赖稳健 $p$ 值全部否定，故这个粒度上的零与非零计数都不具信息量。', 'concl')

    s = rep(s, 'A 股实证 PBO=0 而一致率 0/480 通过', 'A 股前 1000 池实证 PBO=0 而一致率 0/480 通过', 'cscv')
    oldcap = '\\caption{A 股实证：$|t|\\ge3$ 的 8 个因子（$T=179$，月频，Newey--West 滞后 6）。完整 60 因子表见 03\\_结果/empirical/factor\\_summary.csv。}'
    newcap = '\\caption{A 股实证（前 1000 池）：Newey--West $|t|\\ge3$ 的 13 个因子中最强的 8 个（$T=179$，月频，滞后 6）。13 个因子与完整 60 因子表见 03\\_结果/empirical/factor\\_summary.csv。}'
    s = rep(s, oldcap, newcap, 'tabfactors')

    s = rep(s, '\n\\subsection{讨论}\n', ZH_SEC + '\\subsection{讨论}\n', 'insert')

    s = rep(s, '推荐的是“先报告 $W$ 与依赖诊断，再按表查阈值”。',
            '推荐的是“先报告 $W$ 与依赖诊断，再按表查阈值”。此外，预注册之后追加了四项分析并如实标明：命题 1、表~\\ref{tab:mix} 的随机化 $p$ 变体、功效表（表~\\ref{tab:power}）以及全 A 股稳健性检验（\\ref{sec:robust} 节）；均不改变预注册终点；全 A 股抓取因接口限流止于 5,225 只中的 4,574 只（\\ref{sec:robust} 节），全部追加已记入 \\texttt{params.yaml} 的 \\texttt{addendum\\_v2}。', 'deviations')

    open(p, 'w', encoding='utf-8').write(s)
    print('patched', fn)


if __name__ == '__main__':
    patch_en('paper_en.tex')
    patch_en('paper_en_csda.tex')
    patch_zh('paper_zh.tex')
