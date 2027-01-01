# -*- coding: utf-8 -*-
"""
patch_papers_v6.py — 全稿数据来源修缮（对三份 tex 同步应用）
目标：让不了解本项目的读者能追溯论文中每一条数据的来源：
  1. §6.1 重写：股票名单来源（新浪快照）、价格来源（腾讯 hfq 月线）、
     股票池构造规则（流通市值前 1000、无 ST 剔除、幸存者偏差）、
     月线—日历月归并、样本区间与月份账目（179 / 176 / 3）、因子构造与 IC 口径。
  2. 新增附录《60 个因子的完整定义》长表（与 run_empirical.py 的 build_factors 逐条对应）。
  3. §4 模拟设计补一句：每个模拟数字由哪个脚本产出、结果文件在哪。
  4. 复现附录改为指向公开 GitHub 仓库并解释目录含义与"数字护照"。
  5. Data availability（CSDA 稿）补访问日期与接口细节。
  6. 稳健性段补备用域名细节；Limitations 补"未剔除 ST"。
"""
import re
import sys

FILES = ['paper_zh.tex', 'paper_en.tex', 'paper_en_csda.tex']
BASE = r'D:/HuaweiMoveData/Users/26313/Desktop/workbuddy论文撰写/01_论文'

failures = []


def sub(fn, old, new, must=True, count=1):
    s = open(fn, encoding='utf-8').read()
    n = s.count(old)
    if n != count:
        failures.append('%s: anchor x%d not x%d: %r' % (fn, n, count, old[:80]))
        if not must:
            return s
        return s
    s = s.replace(old, new)
    open(fn, 'w', encoding='utf-8').write(s)
    return s


def slice_replace(fn, start, end, new):
    """replace text from (exclusive) start marker to (inclusive) end marker"""
    s = open(fn, encoding='utf-8').read()
    i = s.find(start)
    j = s.find(end, i)
    if i < 0 or j < 0:
        failures.append('%s: slice anchors missing (%r / %r)' % (fn, start[:40], end[:40]))
        return
    j += len(end)
    s = s[:i] + new + s[j:]
    open(fn, 'w', encoding='utf-8').write(s)


# --------------------------------------------------------------- factor table
FAM_EN = [
    ('Momentum / trend', [
        (r'mom$_{nm}$, $n\in\{1,3,6,12,24\}$', r'$P_t/P_{t-n}-1$'),
        (r'mom$_{12\_1}$', r'$P_{t-1}/P_{t-13}-1$ (skip the most recent month)'),
        (r'mom$_{6\_1}$', r'$P_{t-1}/P_{t-7}-1$'),
        (r'ret\_accel', r'mom$_{3m}-$mom$_{6m}$ (acceleration)'),
        (r'ma\_dev$_n$, $n\in\{6,12,24\}$', r'$P_t/\mathrm{MA}_n(P)-1$, $n$-month moving average'),
        (r'price\_pos$_{12}$', r'$(P_t-\min_{12}\mathrm{Low})/(\max_{12}\mathrm{High}-\min_{12}\mathrm{Low})$'),
    ]),
    ('Reversal and risk', [
        (r'rev$_{nm}$, $n\in\{1,3\}$', r'$-$mom$_{nm}$'),
        (r'vol$_{nm}$, $n\in\{3,6,12,24\}$', r'standard deviation of monthly returns over $n$ months'),
        (r'downside\_vol$_{12}$', r'$\big(\overline{\min(r,0)^2}\big)^{1/2}$ over 12 months'),
        (r'skew$_{12}$, kurt$_{12}$', r'skewness / excess kurtosis of monthly returns, 12-month window'),
        (r'max\_ret$_{nm}$, $n\in\{3,12\}$', r'maximum monthly return over $n$ months'),
        (r'min\_ret$_{12m}$', r'minimum monthly return over 12 months'),
    ]),
    ('Liquidity and volume', [
        (r'vratio$_{1\_12}$, vratio$_{3\_12}$', r'$V_t/\overline{V}_{12}$; $\overline{V}_3/\overline{V}_{12}$ (mean volume)'),
        (r'logvol\_std$_{12}$', r'standard deviation of $\log V$ over 12 months'),
        (r'illiq$_{n}$, $n\in\{3,12\}$', r'Amihud: mean of $|r_t|/(P_t V_t)$ over $n$ months'),
        (r'amt\_chg$_{n}$, $n\in\{1,12\}$', r'$\log V_t-\log V_{t-n}$'),
        (r'obv$_{12}$', r'$\sum\mathrm{sign}(r)\,V/\sum V$ over 12 months'),
        (r'upvol$_{n}$, $n\in\{6,12\}$', r'$\sum V\cdot\mathbf{1}[r>0]/\sum V$ over $n$ months'),
        (r'vpc$_{n}$, $n\in\{6,12\}$', r'rolling correlation of $r$ and $\log V$ over $n$ months'),
        (r'amt\_ratio$_{1\_12}$', r'dollar volume $/$ its 12-month mean'),
        (r'logvol\_cv$_{12}$', r'$\mathrm{std}(V)/\mathrm{mean}(V)$ over 12 months'),
    ]),
    ('Range and candlestick', [
        (r'hl\_range$_{1}$, hl\_range$_{12}$', r'$(H_t-L_t)/P_t$; its 12-month mean'),
        (r'gap\_open$_{1}$', r'$|O_t/P_{t-1}-1|$'),
        (r'upper\_shadow$_{12}$', r'12-month mean of $(H-\max(O,C))/P$'),
        (r'lower\_shadow$_{12}$', r'12-month mean of $(\min(O,C)-L)/P$'),
        (r'close\_pos$_{1}$, close\_pos$_{12}$', r'$(P-L)/(H-L)$; its 12-month mean'),
        (r'mdd$_{n}$, $n\in\{6,12\}$', r'$P_t/\max_n P-1$ (drawdown)'),
    ]),
    ('Market linkage', [
        (r'beta$_{12}$', r'12-month rolling beta against the market return'),
        (r'corr\_mkt$_{12}$', r'12-month rolling correlation with the market return'),
        (r'idio\_vol$_{12}$', r'$\mathrm{vol}_{12m}\sqrt{1-\rho_{\rm mkt}^2}$'),
        (r'rel\_str$_{n}$, $n\in\{3,12\}$', r'mom$_{nm}$ minus the market cumulative return over $n$ months'),
        (r'ret\_ac1$_{12}$', r'12-month rolling lag-1 autocorrelation of $r$'),
        (r'winrate$_{n}$, $n\in\{6,12\}$', r'share of positive monthly returns over $n$ months'),
        (r'high\_dist$_{12}$', r'$P_t/\max_{12}\mathrm{High}-1$'),
        (r'low\_dist$_{12}$', r'$P_t/\min_{12}\mathrm{Low}-1$'),
        (r'mom$_{n\_voladj}$, $n\in\{6,12\}$', r'mom$_{nm}$/vol$_{nm}$ (volatility-adjusted momentum)'),
        (r'vol\_ratio$_{6\_24}$', r'vol$_{6m}$/vol$_{24m}$'),
    ]),
]

FAM_ZH = [
    ('动量趋势', [
        (r'mom$_{nm}$，$n\in\{1,3,6,12,24\}$', r'$P_t/P_{t-n}-1$'),
        (r'mom$_{12\_1}$', r'$P_{t-1}/P_{t-13}-1$（跳过最近一月）'),
        (r'mom$_{6\_1}$', r'$P_{t-1}/P_{t-7}-1$'),
        (r'ret\_accel', r'mom$_{3m}-$mom$_{6m}$（动量加速度）'),
        (r'ma\_dev$_n$，$n\in\{6,12,24\}$', r'$P_t/\mathrm{MA}_n(P)-1$，$n$ 月均线偏离'),
        (r'price\_pos$_{12}$', r'$(P_t-\min_{12}\mathrm{Low})/(\max_{12}\mathrm{High}-\min_{12}\mathrm{Low})$'),
    ]),
    ('反转与风险', [
        (r'rev$_{nm}$，$n\in\{1,3\}$', r'$-$mom$_{nm}$'),
        (r'vol$_{nm}$，$n\in\{3,6,12,24\}$', r'近 $n$ 个月月收益的标准差'),
        (r'downside\_vol$_{12}$', r'12 个月内 $\big(\overline{\min(r,0)^2}\big)^{1/2}$'),
        (r'skew$_{12}$、kurt$_{12}$', r'12 个月月收益的偏度 / 超额峰度'),
        (r'max\_ret$_{nm}$，$n\in\{3,12\}$', r'近 $n$ 个月的最大月收益'),
        (r'min\_ret$_{12m}$', r'近 12 个月的最小月收益'),
    ]),
    ('流动性与量能', [
        (r'vratio$_{1\_12}$、vratio$_{3\_12}$', r'$V_t/\overline{V}_{12}$；$\overline{V}_3/\overline{V}_{12}$（成交量均值比）'),
        (r'logvol\_std$_{12}$', r'12 个月 $\log V$ 的标准差'),
        (r'illiq$_{n}$，$n\in\{3,12\}$', r'Amihud 非流动性：$|r_t|/(P_tV_t)$ 的 $n$ 月均值'),
        (r'amt\_chg$_{n}$，$n\in\{1,12\}$', r'$\log V_t-\log V_{t-n}$'),
        (r'obv$_{12}$', r'12 个月 $\sum\mathrm{sign}(r)\,V/\sum V$'),
        (r'upvol$_{n}$，$n\in\{6,12\}$', r'$n$ 个月内 $\sum V\cdot\mathbf{1}[r>0]/\sum V$'),
        (r'vpc$_{n}$，$n\in\{6,12\}$', r'$r$ 与 $\log V$ 的 $n$ 月滚动相关'),
        (r'amt\_ratio$_{1\_12}$', r'成交额 $/$ 其 12 月均值'),
        (r'logvol\_cv$_{12}$', r'12 个月 $\mathrm{std}(V)/\mathrm{mean}(V)$'),
    ]),
    ('振幅与形态', [
        (r'hl\_range$_{1}$、hl\_range$_{12}$', r'$(H_t-L_t)/P_t$；其 12 月均值'),
        (r'gap\_open$_{1}$', r'$|O_t/P_{t-1}-1|$'),
        (r'upper\_shadow$_{12}$', r'$(H-\max(O,C))/P$ 的 12 月均值'),
        (r'lower\_shadow$_{12}$', r'$(\min(O,C)-L)/P$ 的 12 月均值'),
        (r'close\_pos$_{1}$、close\_pos$_{12}$', r'$(P-L)/(H-L)$；其 12 月均值'),
        (r'mdd$_{n}$，$n\in\{6,12\}$', r'$P_t/\max_n P-1$（回撤）'),
    ]),
    ('市场关联', [
        (r'beta$_{12}$', r'对市场收益的 12 月滚动 beta'),
        (r'corr\_mkt$_{12}$', r'与市场收益的 12 月滚动相关'),
        (r'idio\_vol$_{12}$', r'$\mathrm{vol}_{12m}\sqrt{1-\rho_{\rm mkt}^2}$'),
        (r'rel\_str$_{n}$，$n\in\{3,12\}$', r'mom$_{nm}$ 减市场 $n$ 月累计收益'),
        (r'ret\_ac1$_{12}$', r'$r$ 的 12 月滚动一阶自相关'),
        (r'winrate$_{n}$，$n\in\{6,12\}$', r'$n$ 个月内正收益月占比'),
        (r'high\_dist$_{12}$', r'$P_t/\max_{12}\mathrm{High}-1$'),
        (r'low\_dist$_{12}$', r'$P_t/\min_{12}\mathrm{Low}-1$'),
        (r'mom$_{n\_voladj}$，$n\in\{6,12\}$', r'mom$_{nm}$/vol$_{nm}$（波动率调整动量）'),
        (r'vol\_ratio$_{6\_24}$', r'vol$_{6m}$/vol$_{24m}$'),
    ]),
]

TABLE_NOTE_EN = (r'\smallskip\noindent\footnotesize $P,O,H,L,V$: month-end close, open, high, low, volume (back-adjusted); '
                 r'$r$: monthly return; $n$: look-back in months; ``market'' is the equal-weighted mean of panel returns. '
                 r'Definitions follow \texttt{build\_factors()} in \texttt{run\_empirical.py}; family assignment matches '
                 r'\texttt{factor\_list.csv} (12 + 12 + 12 + 11 + 13 $=$ 60 factors).')


def factor_table_en():
    rows = []
    for fam, items in FAM_EN:
        rows.append(r'\multicolumn{2}{l}{\textit{%s}}\\' % fam)
        for a, b in items:
            rows.append(r'\quad \texttt{%s} & %s\\' % (a.replace('\\_', '\\_'), b))
        rows.append(r'\addlinespace[2pt]')
    return (
        r'\section{Factor Definitions}\label{app:factors}' '\n'
        r'Table~\ref{tab:factordef} lists all 60 factors exactly as computed by \texttt{run\_empirical.py} '
        r'(\texttt{build\_factors()}); every factor is a transformation of the monthly OHLCV panel of '
        r'Section~\ref{sec:data} and nothing else.' '\n\n'
        r'\begin{longtable}{@{}p{0.30\textwidth}p{0.62\textwidth}@{}}' '\n'
        r'\caption{The 60 price--volume factors and their exact definitions.}\label{tab:factordef}\\' '\n'
        r'\toprule' '\n' r'Factor & Definition\\' '\n' r'\midrule' '\n' r'\endfirsthead' '\n'
        r'\toprule' '\n' r'Factor & Definition\\' '\n' r'\midrule' '\n' r'\endhead' '\n'
        r'\bottomrule' '\n' r'\endfoot' '\n'
        + '\n'.join(rows) + '\n' + TABLE_NOTE_EN + '\n' + r'\end{longtable}')


def factor_table_zh():
    rows = []
    for fam, items in FAM_ZH:
        rows.append(r'\multicolumn{2}{l}{\textit{%s}}\\' % fam)
        for a, b in items:
            rows.append(r'\quad \texttt{%s} & %s\\' % (a, b))
        rows.append(r'\addlinespace[2pt]')
    return (
        r'\section{60 个因子的完整定义}\label{app:factors}' '\n'
        r'表~\ref{tab:factordef} 逐条列出 \texttt{run\_empirical.py}（\texttt{build\_factors()}）实际计算的 60 个因子；'
        r'每个因子都只由第~\ref{sec:data} 节的月频 OHLCV 面板变换而来，不使用任何其他数据。' '\n\n'
        r'\begin{longtable}{@{}p{0.30\textwidth}p{0.62\textwidth}@{}}' '\n'
        r'\caption{60 个价量因子及其精确定义。}\label{tab:factordef}\\' '\n'
        r'\toprule' '\n' r'因子 & 定义\\' '\n' r'\midrule' '\n' r'\endfirsthead' '\n'
        r'\toprule' '\n' r'因子 & 定义\\' '\n' r'\midrule' '\n' r'\endhead' '\n'
        r'\bottomrule' '\n' r'\endfoot' '\n'
        + '\n'.join(rows) + '\n' +
        r'\smallskip\noindent\footnotesize $P,O,H,L,V$：月末收盘、开盘、最高、最低、成交量（后复权）；$r$：月收益；'
        r'$n$：回看月数；``市场''指面板内全部股票月收益的等权平均。定义与 \texttt{build\_factors()} 一致；'
        r'族别与 \texttt{factor\_list.csv} 相同（12 + 12 + 12 + 11 + 13 $=$ 60 个）。' '\n'
        + r'\end{longtable}')


# --------------------------------------------------------------- new section texts
DATA_EN = r"""All raw data come from two public endpoints, both accessed on 2026-12-31 and logged with URL and parameters in \texttt{sources.md} of the replication repository.

\paragraph{Stock universe.} The candidate list is the full A-share snapshot returned by Sina Finance's public quote endpoint (\texttt{Market\_Center.getHQNodeData}, node \texttt{hs\_a}; 5{,}225 symbols across all boards). We keep the top 1{,}000 by free-float market capitalisation (field \texttt{nmc}) as reported by that snapshot. The list is a current-listing universe---delisted stocks are absent and ST-flagged names are \emph{not} excluded---so the panel inherits survivorship bias; this is quantified in Section~\ref{sec:robust} and acknowledged in Section~\ref{sec:discussion}.

\paragraph{Prices.} Monthly bars (open, high, low, close, volume) come from Tencent's public kline endpoint (\texttt{fqkline}, back-adjusted \texttt{hfq} mode), 260 bars per symbol; bars are assigned to calendar months (last observation within the month). Of the top-1{,}000, 985 returned at least 24 monthly bars and enter the panel; the raw file holds 173{,}074 symbol--month rows from 1998-09 to 2026-12. The IC sample uses 2012-01 to 2026-11 ($T=179$ months): the first 24 months are consumed by factor look-backs, the last 3 remain unused because $8\times22=176$ months fill the eight pre-registered blocks.

\paragraph{Factors and IC.} The 60 factors are transformations of these monthly OHLCV series only and are defined exactly as in Appendix~\ref{app:factors} (five families of 12, 12, 12, 11 and 13). At month-end $t$ each factor uses information up to $t$ only; the target is the cross-sectional Spearman rank correlation ($IC$) between the factor at $t$ and month $t+1$ returns; months with fewer than 30 valid stocks are dropped (average valid stocks per month: 720). Factor-level $t$ statistics use Newey--West with a fixed lag of 6. Windows are 22 calendar months; eight non-overlapping blocks run from 2012-01 to 2026-08, giving $60\times8=480$ factor--window cells. Because direction is unknown we use $\CWC^{\mathrm{abs}}$ with two-sided $p$ values.

\paragraph{Where every number lives.} All empirical tables in this section and Section~\ref{sec:robust} are computed by \texttt{run\_empirical.py} and \texttt{run\_empirical\_all.py} from the raw price file; the per-cell records behind every count appear in \texttt{factor\_block22.csv} and \texttt{factor\_block\_all\_W\{12,22,36\}.csv}, and \texttt{empirical\_summary.json} / \texttt{empirical\_all\_summary.json} hold the aggregates quoted in the text (all files in \texttt{03\_results/empirical/} of the repository)."""

DATA_ZH = r"""全部原始数据来自两个公开接口，均于 2026-12-31 访问，URL 与参数登记在复现仓库的 \texttt{sources.md} 中。

\paragraph{股票池。}候选名单来自新浪财经公开行情接口（\texttt{Market\_Center.getHQNodeData}，节点 \texttt{hs\_a}）的全 A 股快照（5{,}225 只，覆盖各板块），取其中流通市值（字段 \texttt{nmc}）前 1{,}000 只。该名单是当前上市名单——不含已退市股票，也\emph{未}剔除 ST——因此面板带有幸存者偏差；其影响在第~\ref{sec:robust} 节量化、在第~\ref{sec:discussion} 节说明。

\paragraph{价格。}月线（开、高、低、收、量）来自腾讯公开 K 线接口（\texttt{fqkline}，后复权 \texttt{hfq} 模式），每只取 260 根；按日历月归并（取月内最后一根）。前 1{,}000 只中 985 只返回不少于 24 根月线、进入面板；原始文件共 173{,}074 条“股票—月”记录（1998-09 至 2026-12）。IC 样本使用 2012-01 至 2026-11（$T=179$ 个月）：前 24 个月被因子回看期消耗，末尾 3 个月未用，因为预注册的 8 块 $\times22$ 月 $=176$ 个月在 2026-08 结束。

\paragraph{因子与 IC。}60 个因子只由上述月频 OHLCV 面板变换得到，定义与附录~\ref{app:factors} 逐条对应（五族分别为 12、12、12、11、13 个）。每个因子在月末 $t$ 只用 $t$ 及之前的信息；检验目标为因子值与 $t+1$ 月收益的横截面 Spearman 秩相关（$IC$）；每月有效标的少于 30 只的月份剔除（每月有效标的均值 720 只）。因子层 $t$ 统计量用固定滞后 6 的 Newey--West。窗口为 22 个日历月一块，从 2012-01 起共 8 块（2012-01 至 2026-08），得到 $60\times8=480$ 个因子—窗口单元。方向未知，使用 $\CWC^{\mathrm{abs}}$ 与双侧 $p$ 值。

\paragraph{每个数字在哪里。}本节与第~\ref{sec:robust} 节的全部实证表格均由 \texttt{run\_empirical.py} 与 \texttt{run\_empirical\_all.py} 从原始价格文件计算；每个计数背后的逐单元记录在 \texttt{factor\_block22.csv} 与 \texttt{factor\_block\_all\_W\{12,22,36\}.csv}，正文引用的汇总数在 \texttt{empirical\_summary.json} 与 \texttt{empirical\_all\_summary.json}（均在仓库 \texttt{03\_results/empirical/} 下）。"""

REPRO_EN = r"""The full pipeline---data download, simulation, empirical analysis, figures and number-level checks---lives in the public repository \url{https://github.com/1egend-A/Maths/tree/main/B1\_consistency\_paper} and is archived as \texttt{06\_replication/B1\_replication.zip}. Folder map: \texttt{02\_code/} holds the code (\texttt{config/params.yaml} freezes every parameter and logs later amendments; \texttt{run\_all.py} reruns everything end to end, \texttt{--nofetch} skips the network download); \texttt{03\_results/} holds the raw monthly prices and every result table behind the numbers in this paper; \texttt{04\_figures/} holds both label sets of every figure plus the per-figure data (\texttt{figdata/*.csv}); \texttt{05\_records/} holds the pre-registration, a \emph{number passport} (\texttt{passport.json}) that maps every quantity quoted in the text to its source file and locator, the reference-verification log and the reviewer-rehearsal notes. Figures read only \texttt{04\_figures/figdata/*.csv} and never recompute data. Environment: Python 3.13, numpy 2.6, scipy 1.18, pandas 3.1, matplotlib 3.11 (see \texttt{requirements.txt})."""

REPRO_ZH = r"""完整流水线——数据下载、模拟、实证、图件与数字级校验——位于公开仓库 \url{https://github.com/1egend-A/Maths/tree/main/B1\_consistency\_paper}，并打包为 \texttt{06\_replication/B1\_replication.zip}。目录说明：\texttt{02\_code/} 为代码（\texttt{config/params.yaml} 冻结全部参数并记录后续修订；\texttt{run\_all.py} 一键重跑全流程，\texttt{--nofetch} 跳过联网下载）；\texttt{03\_results/} 保存原始月线与本文每个数字背后的结果表；\texttt{04\_figures/} 保存每张图的中英文两套标签与图数据（\texttt{figdata/*.csv}）；\texttt{05\_records/} 保存预注册、把正文每个数字映射到其来源文件与位置的\emph{数字护照}（\texttt{passport.json}）、文献核验记录与审稿人预演笔记。绘图只读 \texttt{04\_figures/figdata/*.csv}，不重算数据。环境：Python 3.13，numpy 2.6，scipy 1.18，pandas 3.1，matplotlib 3.11（见 \texttt{requirements.txt}）。"""

SIM_EN = (r' Every simulation number in this paper is produced by \texttt{run\_sim.py} (exact binomial and null size), '
          r'\texttt{run\_sim\_s3.py} (correction sizes and mixture), \texttt{run\_cscv.py} (CSCV/PBO), \texttt{theory.py} '
          r'(Proposition~1 checks) and \texttt{power\_plan.py} (power table), with the seeds above; the full grids behind '
          r'every table are the \texttt{s1*--s6*.csv} files in \texttt{03\_results/sim/} of the repository.')
SIM_ZH = (r' 本文每个模拟数字均由以下脚本产出：\texttt{run\_sim.py}（精确二项与零分布 size）、\texttt{run\_sim\_s3.py}'
          r'（修正 size 与混合设定）、\texttt{run\_cscv.py}（CSCV/PBO）、\texttt{theory.py}（命题 1 校验）、'
          r'\texttt{power\_plan.py}（功效表），种子同上；每张表背后的完整网格是仓库 \texttt{03\_results/sim/} 下的 '
          r'\texttt{s1*--s6*.csv} 文件。')

DA_EN = r"""No proprietary data were used. The stock universe comes from Sina Finance's public quote endpoint (\texttt{hs\_a} snapshot, 5{,}225 symbols) and monthly back-adjusted prices from Tencent's public kline endpoint (\texttt{fqkline}, \texttt{hfq}); both were accessed on 2026-12-31 and the exact URLs and parameters are logged in \texttt{sources.md}. All simulation code, derived data, figure data and result tables are included in the replication package (\texttt{06\_replication/B1\_replication.zip}) and are publicly available at \url{https://github.com/1egend-A/Maths/tree/main/B1\_consistency\_paper}; \texttt{02\_code/run\_all.py} reruns the entire analysis."""

THROTTLE_EN = (r'the price endpoint throttled after about 4{,}600 requests (the primary host \texttt{web.ifzq.gtimg.cn} '
               r'began returning HTTP 501 from its web-application firewall; the mirror \texttt{ifzq.gtimg.cn} served '
               r'the remainder before throttling in turn), so the pool is the largest 4{,}574 by free-float market '
               r'capitalisation, 88\% of the list)')
THROTTLE_ZH = (r'行情接口在第约 4{,}600 次请求后限流（主域名 \texttt{web.ifzq.gtimg.cn} 的防火墙开始返回 HTTP 501；'
               r'改用镜像 \texttt{ifzq.gtimg.cn} 抓取余下部分后亦被限流），故该池是流通市值最大的 4{,}574 只，占名单 88\%）')

# --------------------------------------------------------------- apply
for fn in FILES:
    zh = fn.startswith('paper_zh')

    # 1) longtable package (before xcolor or after float)
    s = open(fn, encoding='utf-8').read()
    if 'longtable' not in s:
        sub(fn, '\\usepackage{float}', '\\usepackage{float}\n\\usepackage{longtable}')

    # 2) §6.1 data paragraph rewrite (slice replace)
    if zh:
        slice_replace(fn, '样本为 2026-12-31 流通市值前', '与双侧 $p$ 值。', DATA_ZH)
    else:
        slice_replace(fn, 'The sample consists of the 985 stocks', 'with two-sided $p$ values.', DATA_EN)

    # 3) simulation design provenance sentence
    if zh:
        sub(fn, '种子从 20261231 派生。', '种子从 20261231 派生。' + SIM_ZH, must=False)
        sub(fn, '种子均派生自 20261231。', '种子均派生自 20261231。' + SIM_ZH, must=False)
    else:
        sub(fn, 'All seeds derive from 20261231.', 'All seeds derive from 20261231.' + SIM_EN, must=False)

    # 4) robustness throttle detail
    if zh:
        s = open(fn, encoding='utf-8').read()
        if '行情接口在第约' not in s and '未能下载，故该池' in s:
            slice_replace(fn, '因接口限流而未能下载，故该池', '占名单 88\\%）', THROTTLE_ZH)
        elif '限流而未能下载' in s:
            i = s.find('限流而未能下载')
            # keep it simple: only patch if the exact EN-style sentence exists
            pass
    else:
        s = open(fn, encoding='utf-8').read()
        if 'the price endpoint throttled after about 4{,}600 requests, so the pool' in s:
            sub(fn, 'the price endpoint throttled after about 4{,}600 requests, so the pool is the largest 4{,}574 by free-float market capitalisation, 88\\% of the list)',
                THROTTLE_EN)

    # 5) limitations: ST note
    s = open(fn, encoding='utf-8').read()
    if zh and '未剔除 ST' not in s:
        sub(fn, '当前上市、流通市值前 1{,}000、可用 985 只', '当前上市、流通市值前 1{,}000、未剔除 ST、可用 985 只', must=False)
    if not zh and 'no ST exclusion' not in s:
        sub(fn, 'currently listed, top 1{,}000 by float capitalisation, 985 usable',
            'currently listed, top 1{,}000 by float capitalisation, no ST exclusion, 985 usable', must=False)

    # 6) reproducibility appendix rewrite
    if zh:
        slice_replace(fn, '代码与数据位于 \\texttt{02\\_代码/}', '（见 \\texttt{requirements.txt}）。', REPRO_ZH)
    else:
        slice_replace(fn, 'Code and data live in \\texttt{02\\_code/}', '(see \\texttt{requirements.txt}).', REPRO_EN)

    # 7) data availability (csda only)
    if fn == 'paper_en_csda.tex':
        slice_replace(fn, 'All simulation code, derived data', '(see \\texttt{sources.md}).', DA_EN)

    # 8) appendix factor table before Reproducibility section
    s = open(fn, encoding='utf-8').read()
    if 'app:factors' not in s:
        anchor = '\\section{Reproducibility}' if not zh else '\\section{复现}'
        i = s.find(anchor)
        if i >= 0:
            tbl = factor_table_zh() if zh else factor_table_en()
            s = s[:i] + tbl + '\n\n' + s[i:]
            open(fn, 'w', encoding='utf-8').write(s)
        else:
            failures.append('%s: reproducibility anchor missing' % fn)

print('FAILURES:' if failures else 'ALL ANCHORS OK')
for f in failures:
    print(' ', f)
