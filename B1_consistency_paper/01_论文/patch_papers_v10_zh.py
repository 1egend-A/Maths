# -*- coding: utf-8 -*-
"""v10 (ZH draft): six-part expansion mirroring the English patch."""
import io, os, re
import pandas as pd
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, "paper_zh.tex")

ABSTRACT = r"""跨窗口一致率（cross-window consistency, CWC）——信号必须在足够高比例的窗口中同向才被保留——是实务中常见的抗过拟合经验判据，但“$\ge 80\%$”这条阈值本身缺少校准。本文给出 CWC 的精确二项零分布与相关高斯窗口下零方差的闭式（命题 1），证明 AR(1) 有效窗口数修正在重叠窗口下系统性低估方差一致的有效窗口数（命题 2），并证明随机化 $p$ 值精确服从均匀分布但不能修复本身无效的基础检验（命题 3）。我们用 20{,}000 次蒙特卡洛模拟评估窗口重叠、AR(1) 持续、厚尾与波动聚集下的 size 失真，比较十一种判据，并在 60 个 A 股价量因子 $\times$ 8 个 22 月窗口（480 个因子—窗口单元）上，对预注册前 1000 池与全 A 股 4{,}574 只复制样本作实证。结果：同一阈值的精确 $p$ 值跨 $W$ 相差四个数量级；重叠窗口把名义 0.0022 抬高到 0.379（步长 1 日时 174 倍）；随机化 AR(1) 自助在独立与中等依赖下恢复校准，重度重叠下无修正可用；预注册池无一单元通过 80\% 规则，全 A 股上信号更强（41/60 因子 $|t|\ge3$，22 个朴素 BH 发现）但均经不起依赖稳健 $p$ 值；分半门槛评估显示，越过校准门槛对样本外 $IC$ 的预测力全部来自筛选期 $|IC|$。文末给出按 $W$ 与依赖诊断查阈值的查用表与报告规程。"""

INTRO = r"""\section{引言}
\label{sec:intro}

在因子挖掘、技术信号筛选与策略回测中，一条常见的自律规则是：把样本切成若干窗口分别估计，只有“在足够高比例的窗口里方向一致”的信号才被保留。实务中这条门槛常被写成“跨窗口一致率 $\ge 80\%$”，而一致率接近 $50\%$ 的信号则被判为噪声。这条规则直观、廉价，也被用来替代或补充常规的显著性检验。但它是一个\emph{经验阈值}：文献没有回答三个问题。

在没看数据之前，代价就已经可以算出来。取 $W=12$ 个月度窗口、20 个纯噪声候选信号。80\% 规则要求 12 个符号中至少 10 个一致；零假设下其单侧概率为 0.0193，方向未知时（双侧）为 0.0386。若 20 个信号相互独立，至少一个通过规则的概率为 $1-(1-0.0386)^{20}=0.545$（方向预指定时 0.323）。换成 $W=22$，同一句话要求 22 个中 18 个一致（双侧 $p=0.0043$），20 个噪声信号中至少一个通过的概率降到 0.083（单侧 0.043）。同一规则在第一个窗口出现之前就已是 55\% 或 8\% 的假警报风险，差别只来自 $W$。

第一，\textbf{同一个阈值在不同窗口数下意味着什么？} 若把 $W$ 个窗口的符号看作零假设下的独立对称随机变量，一致率达到 $c$ 的单侧精确 $p$ 值是二项尾概率 $P(\mathrm{Bin}(W,1/2)\ge \lceil cW\rceil)$。$c=0.80$ 在 $W=8$ 时是 $7/8$（$p=0.035$），在 $W=22$ 时是 $18/22$（$p=0.0022$），在 $W=52$ 时是 $42/52$（$p=4.5\times10^{-6}$）：同一句“80\%”对应的证据强度相差四个数量级（图~\ref{fig:fig1}）。换言之，阈值离开窗口数就没有确定含义。

第二，\textbf{窗口不独立时会怎样？} 当研究者用滚动窗口（步长小于窗口长度）或在相邻窗口间存在持续性的数据上计算一致率时，窗口统计量是相关的。此时一致率的标准差远大于二项零分布，80\% 规则的名义 $p$ 值不再有效，实际第一类错误可能高出两个数量级。

第三，\textbf{能不能修，代价是什么？} 如果对依赖结构做修正——用 AR(1) 有效窗口数、参数自助或块自助得到校准的 $p$ 值——能否把 size 拉回名义水平？哪种修正能处理重叠、哪种会失效？在多重检验（$K$ 个候选信号）下，FDR 与功效各是多少？若把修正后的门槛用于筛选因子，它选出的因子在样本外是否确实更好？

本文围绕这些问题展开：(i) 建立 CWC 的精确二项零分布与临界阈值表；(ii) 推导相关高斯窗口下零方差的闭式（命题 1）、AR(1) 有效窗口数修正的重叠偏差（命题 2），以及随机化 $p$ 值的精确性（命题 3）；(iii) 用全因子模拟网格量化依赖结构下的 size 失真并比较十一种判据；(iv) 在 A 股 60 个价量因子、8 个 22 月窗口上，对预注册前 1000 池与全 A 股 4{,}574 只复制样本作实证，并对门槛“选出了什么”做分半评估。结论不是“一致率无用”，而是：它必须被当作一个\emph{带窗口数参数的检验}来使用，阈值要按 $(W,\text{依赖})$ 校准；并且在窗口重叠或强持续的场景下，这个判据要么极其保守（阈值被推到 1 也不可得），要么干脆失去鉴别力。

\paragraph{贡献。} 本文贡献有五。
\begin{enumerate}
\item 精确零分布与依赖修正的系统评估：证明二项零分布下阈值跨 $W$ 不可移植，量化重叠窗口与 AR(1) 持续性造成的 size 膨胀（最高 174 倍），同时指出 $W_{\rm eff}$ 与 AR(1) 参数自助的适用边界。
\item 两个分布结果解释这条边界：命题 2 证明对独立同分布日收益构造的滚动窗口，AR(1) 代入式 $W_{\rm eff}$ 以总体因子 $\kappa(L,s)=0.37$--$0.47$（$L=60$）低估方差一致的有效窗口数，这正是它在重叠下保守的原因；命题 3 证明随机化 $p$ 值精确服从 $\mathrm{Unif}(0,1)$，当基础检验有效时可恢复 BH 控制，但不能修复基础检验本身无效（如重叠下的 $W_{\rm eff}$）的情形。
\item 阈值 $c\to(\mathrm{FDR},\mathrm{TPR})$ 的校准曲线与十一种判据在同一 DGP 下的横向对照，并附 CSCV/PBO 对照与功效规划表。
\item A 股 60 因子 $\times$ 8 窗口（480 个单元）的实证（预注册前 1000 池）：80\% 规则无一通过、双侧二项零分布的期望为 2.08 个，且 BH 校正后所有判据均无发现；扩到全 A 股 4,574 只的复制（\ref{sec:robust} 节）信号更强、出现 22 个朴素 BH 发现，但都经不起依赖稳健 $p$ 值；分半门槛评估（\ref{sec:gate} 节）显示四个判据的通过集只部分重合，越过门槛对样本外 $IC$ 的预测力全部来自筛选期 $|IC|$，控制后门槛没有增量。
\item 报告规程（\ref{sec:discussion} 节）：先诊断后查表的流程、报告清单表，以及分析前选择 $W$ 所需的功效表。
\end{enumerate}

\paragraph{结果预览。} 三点值得先提。第一，size 问题真实且巨大（日度滚动下最高 174 倍），但对非重叠月度窗口，规则偏保守而非膨胀，它的问题是功效：$W=22$ 时对 $\delta=0.25$ 的功效只有 0.16。第二，两条修正路线失效的原因不同：AR(1) 代入式因假设了错误的相关形状而在重叠下过度修正（命题 2），而把 $W_{\rm eff}$ 的 $p$ 值随机化会更糟，因为它只是把本身无效的 $p$ 值铺开（命题 3）。第三，校准后的门槛只是对信号幅度的过滤，不是持续性的证书：控制筛选期 $|IC|$ 后，门槛不再携带样本外增量信息（\ref{sec:gate} 节）。

\paragraph{结构。} 第~\ref{sec:related} 节综述三支相关文献。第~\ref{sec:method} 节定义判据、推导零分布与三种修正，并陈述命题 1--3。第~\ref{sec:design}、\ref{sec:results} 节给出模拟设计与结果。第~\ref{sec:empirical} 节报告 A 股实证、稳健性与门槛评估。第~\ref{sec:discussion} 节讨论局限并给出报告规程；第~\ref{sec:conclusion} 节总结。命题证明见附录~\ref{app:proof}，其余表格与复现说明见附录~\ref{app:pilot}--\ref{app:repro}。

\begin{figure}[H]
\centering
\includegraphics[width=0.92\textwidth]{fig1_threshold_p.pdf}
\caption{同一阈值 $c$ 在不同窗口数 $W$ 下的精确单侧 $p$ 值（纵轴对数）。阶梯状来自 $\lceil cW\rceil$ 的取整；$c=0.80$ 处已标注 $W=12/22/52$ 的 $p$ 值。$W\in\{8,12,22,36,52\}$，解析计算，无需模拟。}
\label{fig:fig1}
\end{figure}

"""

RELATED = r"""\section{相关工作}
\label{sec:related}

本文的问题落在三支文献的交汇处：依赖下的多重检验、收益横截面中的复制与回溯过拟合、以及滚动窗口与重抽样推断。以下依次综述，最后给出本文的落点。

\subsection{依赖下的多重检验与离散 $p$ 值}
\label{sec:rw-mt}

因子动物园已使多重检验成为实证资产定价的一阶问题。Harvey, Liu 与 Zhu \cite{harvey2016cross} 论证因子检验需要更高的 $t$ 阈值；Green, Hand 与 Zhang \cite{green2017characteristics} 记录了数百个携带独立信息的特征；后续工作讨论了错误发现与错失发现 \cite{harvey2020false}、因子选择 \cite{feng2020taming}、可复制性 \cite{hou2020replicating,jensen2023replication}、发表后预测力的侵蚀 \cite{mclean2016does,linnainmaa2018history}，以及用自助法挑选“幸运因子” \cite{harvey2021lucky}。这一支文献关注“整体上应如何校正”，但默认检验统计量是 $t$ 或 $p$ 值；像“窗口符号一致率”这样的计数类判据没有得到校准。就中国市场而言，Liu, Stambaugh 与 Yuan \cite{liu2019size} 指出规模与价值因子需要重新定义；本文的 60 个价量因子同样在 A 股截面上计算，属于同一因子挖掘传统。

在方法层面，Benjamini 与 Hochberg \cite{benjamini1995controlling} 在独立检验下控制错误发现率；Benjamini 与 Yekutieli \cite{benjamini2001control} 在正回归依赖（PRDS）下建立控制，并给出任意依赖下的 BY 程序；Storey \cite{storey2002direct,storey2004strong} 补充了本文报告的 $\pi_0$ 估计量。这些程序都以“有效的 $p$ 值”为输入，对 $p$ 值如何产生保持沉默。当统计量离散——二项符号计数、置换或自助计数——精确 $p$ 值保守且并列众多；mid-$p$ 修正 \cite{agresti2001exact} 与随机化是标准补救。命题 3 把两件常被混为一谈的事分开：随机化消除离散性，在基础检验有效时给出精确均匀的 $p$ 值；但它不能修复因零分布设错而反保守的 $p$ 值——重叠下的 $W_{\rm eff}$ 正是如此。

\subsection{复制、样本外一致性与回溯过拟合}
\label{sec:rw-rep}

另一支平行文献追问一个发现能否在其他样本和其他设定下存活。规格曲线与 multiverse 分析 \cite{simonsohn2020specification,steegen2016increasing} 报告结论随分析选择的分布；Gelman 与 Carlin \cite{gelman2014beyond} 关于 Type S 与 Type M 错误的工作量化了低功效下符号和幅度有多常出错；复制研究 \cite{hou2020replicating,jensen2023replication} 与发表后衰减 \cite{mclean2016does,linnainmaa2018history} 记录了横截面中多大比例是脆弱的。数据窥探修正——White 的现实检验 \cite{white2000reality}、Sullivan--Timmermann--White 的自助方法 \cite{sullivan1999data}、逐步多重检验 \cite{romano2005stepwise}——与回溯过拟合度量——回测过拟合概率 \cite{bailey2017probability}、去偏 Sharpe 比率 \cite{bailey2014deflated}、回测规范 \cite{arnott2019backtesting}——构成相应的工具箱。

跨窗口一致率属于这一家族：它是实务者在更重的工具之前（或替代它们）使用的一种廉价逐信号过滤器，但从未被当作检验来研究。我们在与替代判据相同的条件下评估它（\ref{sec:results} 节），在同一数据上与 CSCV/PBO 对照（\ref{sec:cscv} 节），并回答因子委员会会问的问题：越过门槛的因子在样本外是否更好？（\ref{sec:gate} 节）。答案是——越过门槛选中了高 $|\overline{IC}|$ 因子，一旦控制筛选期估计便没有增量——这提醒人们：应基于连续估计而非二元门槛作选择，这与用自助法挑选幸运因子的问题一脉相承 \cite{harvey2021lucky}。

\subsection{滚动窗口、有效样本量与重抽样}
\label{sec:rw-overlap}

重叠观测降低有效样本量，这是计量经济学的经典问题 \cite{hansen1980forward,valkanov2003long}。HAC 估计 \cite{newey1987simple} 修复给定样本下的推断，刀切法与块/平稳自助 \cite{kunsch1989jackknife,politis1994stationary} 修复依赖下的抽样分布。要点在于：把长度 $L$ 的窗口每 $s$ 天滚动一次所诱导的依赖具有已知的有限阶形式 $\rho_k=\max\{1-ks/L,0\}$，它不是 AR(1)；把它的滞后一阶相关代入 AR(1) 有效窗口数公式，就会误判有效样本量。命题 2 把这一偏差精确化，\ref{sec:results} 节把它与模拟对应；对横截面定价中的高维因子集合与模型不确定性 \cite{bryzgalovaForest}，同样的担忧正是开展样本外稳健性（含分窗口）检验的动因，而这种检验的统计校准正是本文的对象。

\paragraph{本文定位。} 我们的贡献不是新的选择程序，而是对一条既有规则的校准：精确零分布、解释修正何时成败的两个结果、十一种判据的横向评估、带分半门槛检验的 A 股实证，以及一份报告规程。就我们所知，实务中使用的符号一致率此前没有得到过校准的零分布与功效分析。

"""

PROP2 = r"""下面这个结果把上式所说的“过度修正”精确化。

\medskip
\noindent\textbf{命题 2（AR(1) 有效窗口数的重叠偏差）.} 固定 $L$ 与 $s<L$，令 $\rho_k=\max\{1-ks/L,0\}$ 为独立同分布日收益构造的滚动窗口相关，定义 $\mathrm{VIF}_\infty(L,s)=1+\frac{4}{\pi}\sum_{k=1}^{\lceil L/s\rceil-1}\arcsin(\rho_k)$。记 $W^{\star}_{\rm eff}=W/\mathrm{VIF}$（$\mathrm{VIF}$ 由式~\eqref{eq:vif} 给出）、$W_{\rm eff}^{\rm AR(1)}=W(1-\rho_1)/(1+\rho_1)$。则固定 $L,s$ 令 $W\to\infty$ 时，
\begin{equation}
\frac{W_{\rm eff}^{\rm AR(1)}}{W^{\star}_{\rm eff}}\;\longrightarrow\;\kappa(L,s)=\mathrm{VIF}_\infty(L,s)\,\frac{1-\rho_1}{1+\rho_1}.
\label{eq:kappa}
\end{equation}
对 $L=60$、$s\in\{20,10,5,1\}$，该极限为 $\kappa=0.472,\,0.409,\,0.383,\,0.367$（均小于 1）；在 $W=22$、$s=5$ 处比值已是 $0.957/2.994=0.320$。因此重叠窗口下 AR(1) 代入式系统性低估有效窗口数，用它校准的检验偏保守（表~\ref{tab:corr}）。
\medskip

\noindent 证明只有一行（附录~\ref{app:proof}）：当 $k\ge\lceil L/s\rceil$ 时 $\rho_k=0$，式~\eqref{eq:vif} 的求和截断，故 $\mathrm{VIF}\to\mathrm{VIF}_\infty$；以 $W^\star_{\rm eff}=\mathrm{VIF}_\infty$ 除 $W_{\rm eff}^{\rm AR(1)}$ 即得式~\eqref{eq:kappa}。差异来自相关模型设错的总体性质，而非小样本偶然：AR(1) 按几何级数衰减，重叠相关在有限阶后归零。在实证中观测到的 $IC$ 自相关略为负，两条路线都不提示膨胀（\ref{sec:empirical} 节）。

"""

PROP3 = r"""\paragraph{随机化能修什么、不能修什么。} 随机化 $p$ 值不是权宜之计，它有一条精确性质，正好说明它何时有效。

\medskip
\noindent\textbf{命题 3（随机化 $p$ 值的精确性）.} 设统计量 $T$ 的零分布函数为 $F(t)=P_0(T\le t)$、$F(t-)=P_0(T<t)$，$U\sim\mathrm{Unif}(0,1)$ 且与 $T$ 独立。定义 $p^\ast=F(T-)+U[F(T)-F(T-)]$。则 $H_0$ 下 $p^\ast\sim\mathrm{Unif}(0,1)$ 精确成立。于是，若零假设下的 $p$ 值相互独立（或满足 PRDS），对 $p^\ast$ 施行 Benjamini--Hochberg 可在水平 $\pi_0 q\le q$ 控制 FDR \cite{benjamini1995controlling,benjamini2001control}；证明见附录~\ref{app:proof}。
\medskip

对符号计数的精确二项 $p$ 值，$p^\ast$ 就是通常的均匀化；对参数自助，$F(t-)=G/(B+1)$、$F(t)=(G+E+1)/(B+1)$，故 $p^\ast=(G+U(E+1))/(B+1)$，即正文所用的公式。命题 3 概括了 \ref{sec:fdrtpr} 节经验排序背后的逻辑：基础检验有效但离散（精确二项、AR(1) 自助）时，随机化消除并列，使 $p$ 值达到该检验自身的水平；基础检验因零分布设错而无效（重叠下的 $W_{\rm eff}$，其 size 在表~\ref{tab:corr} 中为 0.088--0.172）时，随机化只是把已经反保守的量铺到 $(0,1)$ 上，无法恢复控制——这正是它的 FDR 比离散版更差的原因。均匀 $p$ 值是 BH 的必要条件，而不是其背后检验有效的充分条件。

"""

GATE = r"""\subsection{门槛选出了什么？通过集与样本外价值}
\label{sec:gate}

门槛只有能帮助挑选信号才有用。我们问实务者面对任何门槛都会问的两个问题：不同校准判据对“哪些单元通过”是否一致？通过是否预测样本外表现？两项分析都在预注册之后追加，由 \texttt{run\_gate\_utility.py} 基于本节相同的分块文件计算。

\paragraph{判据之间一致吗？} 在全 A 股面板 $W=22$ 的 480 个单元中，四个单检验判据在 $p<0.05$ 下分别通过 49（精确二项）、62（$W_{\rm eff}$）、61（块自助）与 124（$t$）个单元；至少通过一个判据的有 140 个，四个全过的有 38 个（表~\ref{tab:overlap}）。计数类判据彼此高度重合——精确二项与 $W_{\rm eff}$ 的 Jaccard 为 0.734，精确二项与块自助为 0.642——而 $t$ 检验宽松得多（124 个；与符号判据的 Jaccard 为 0.331--0.398）。原因在机制而非实质：22 个月的符号计数支撑很粗，同一个 18/22 单元可能过不了精确二项却过了 $W_{\rm eff}$ 或自助。因此一致不能读作稳健；两个计数判据之间的不一致，只是同一弱统计量的边界情形。

\begin{table}[H]
\centering
\caption{全 A 股面板 480 个因子—窗口单元（$W=22$）的通过集重叠（通过 $=p<0.05$）。对角线：通过单元数；下三角：Jaccard 指数 $|\mathcal P_i\cap\mathcal P_j|/|\mathcal P_i\cup\mathcal P_j|$；上三角：交集单元数。四者并集 140 个，四者交集 38 个。}
\label{tab:overlap}
\small
\begin{tabular}{lcccc}
\toprule
 & 精确二项 & $W_{\rm eff}$ & 块自助 & $t$ 检验\\
\midrule
精确二项   & 49  & 47 & 43 & 43\\
$W_{\rm eff}$   & 0.734 & 62 & 47 & 53\\
块自助     & 0.642 & 0.618 & 61 & 49\\
$t$ 检验   & 0.331 & 0.398 & 0.360 & 124\\
\bottomrule
\end{tabular}
\end{table}

\paragraph{通过能预测样本外吗？} 把 8 块分为筛选块 1--4（2012-01 至 2019-04）与验证块 5--8（2019-05 至 2026-08）。某因子只要在 4 个筛选块中至少一块以该判据达到 $p<0.05$ 即算通过；结果为验证期的平均 $IC$，方向取筛选期平均 $IC$ 的符号，从而用纯筛选信息把双侧门槛变成有方向的判断。表~\ref{tab:gate} 报告全 A 股面板上的比较。所有判据下，通过因子的验证期结果都高于未通过者：精确二项 0.0511 对 0.0349（差 0.0162，置换 $p=0.0057$），$W_{\rm eff}$ 0.0495 对 0.0323（0.0172，$p=0.0028$），块自助 0.0511 对 0.0345（0.0166，$p=0.0063$），$t$ 检验 0.0491 对 0.0240（0.0251，$p<0.0001$）。在预注册前 1000 池中仅 3--12 个因子通过，差距更小（0.004--0.015），置换 $p$ 从 0.001 以下（$t$ 检验，12 个通过）到 0.60（精确二项，3 个通过）。

\begin{table}[H]
\centering
\caption{通过门槛能否预测随后四块？全 A 股面板（$W=22$），筛选块 1--4（2012-01 至 2019-04），验证块 5--8（2019-05 至 2026-08）。结果：验证期平均 $IC$ 乘以筛选期平均 $IC$ 的符号。差 $=$ 通过减未通过；置换 $p$ 为双侧、20{,}000 次重排。$\gamma$：把结果对筛选期 $|\overline{IC}|$ 与门槛虚拟变量回归时虚拟变量的系数（OLS，括号为 HC1 $t$）。}
\label{tab:gate}
\small
\begin{tabular}{lcccccc}
\toprule
判据 & 通过 $k/60$ & OOS 通过 & OOS 未通过 & 差 & 置换 $p$ & $\gamma$（HC1 $t$）\\
\midrule
精确二项   & 20 & 0.0511 & 0.0349 & 0.0162 & 0.0057 & $-0.0078$（$-2.24$）\\
$W_{\rm eff}$   & 28 & 0.0495 & 0.0323 & 0.0172 & 0.0028 & $-0.0011$（$-0.35$）\\
块自助     & 21 & 0.0511 & 0.0345 & 0.0166 & 0.0063 & $-0.0022$（$-0.60$）\\
$t$ 检验   & 39 & 0.0491 & 0.0240 & 0.0251 & $<0.0001$ & $-0.0026$（$-0.69$）\\
\bottomrule
\end{tabular}
\end{table}

有两点让乐观解读站不住。第一，筛选期平均 $IC$ 几乎做了全部工作：其绝对值对验证期结果的 Spearman 相关为 0.907，而筛选期一致率只有 0.527。按筛选检验选因子，很大程度上就是在选高 $|\overline{IC}|$ 因子。第二，把验证期结果对筛选期 $|\overline{IC}|$ 与门槛虚拟变量回归，门槛系数为零或为负——精确二项 $-0.0078$（$t=-2.24$），$W_{\rm eff}$ $-0.0011$（$t=-0.35$），块自助 $-0.0022$（$t=-0.60$），$t$ 检验 $-0.0026$（$t=-0.69$）——即控制筛选期估计后，越过门槛对样本外 $IC$ 没有增量信息；若说有，精确二项门槛还带一点“赢家诅咒”折价。

因此门槛是对信号幅度的过滤，而不是持续性的证书。这不是反对使用阈值：能选出过去与未来 $IC$ 都更大的因子的筛选是有用的；但它的价值来自幅度筛选，报告校准 $p$ 值关乎过滤的诚实性，而不是创造筛选估计中本不存在的信息。

"""

DISCUSSION = r"""\section{讨论、局限与使用建议}
\label{sec:discussion}

这个判据既非无用，也不能自我担保：它就是在少量窗口上做的单侧或双侧符号检验，性质由样本量 $W$ 决定。这样写下来，实务问题就有明确答案。

\paragraph{它是什么、不是什么。} 另一个互补工具是 CSCV/PBO：它评价“选择程序”层面的过拟合（IS 最优在 OOS 是否仍居前），而不是单信号门槛。本文实证里 PBO$=0$ 而一致率 0/480 通过，正说明两者回答不同的问题；在依赖结构下 PBO 也会乐观（零假设 0.497$\to$0.405），但幅度远小于一致率 size 的膨胀。校准后的门槛也不是选择引擎：\ref{sec:gate} 节表明，控制筛选期 $|\overline{IC}|$ 后，越过门槛没有样本外增量。

\paragraph{给实践者的规则。} 依据表~\ref{tab:critical}、表~\ref{tab:size22}、表~\ref{tab:corr}、表~\ref{tab:gate}、表~\ref{tab:checklist} 与命题 1--3：
\begin{enumerate}
\item 报告一致率时必须同时报告 $W$ 与精确二项 $p$（若方向预指定用单侧，否则双侧）；
\item 阈值按 $W$ 查表，而不是固定 80\%；
\item 先诊断依赖再选修正：计算窗口统计量的 $\hat\rho_1$，重叠窗口用式~\eqref{eq:vif} 的 $W^\star_{\rm eff}$（命题 1）；记住 AR(1) 代入式~\eqref{eq:weff} 会按命题 2 的因子 $\kappa(L,s)$ 过度修正重叠；
\item 若 $\rho>0.2$ 或窗口重叠，用 AR(1) 参数自助；mid-$p$ 与随机化 $p$ 作为敏感性分析（命题 3）；不要单独报告 $W_{\rm eff}$——其随机化版本更差而非更好；
\item 当 $\rho>0.9$ 或 $s\le L/10$ 时不要使用一致率判据（此时 $W_{\rm eff}\approx1$，不存在有意义的阈值）；
\item 多重检验下报告 $K$、$\hat\pi_0$、BH 水平 $q$ 以及 BH 施加在哪种 $p$ 值上；优先用随机化 $p$ 打破并列，默认用保守自助；
\item 报告功效：$W=22$ 时校准规则对 $\delta=0.25$ 的功效为 0.16（表~\ref{tab:power}）；在见数据之前按表~\ref{tab:power} 选 $W$。
\end{enumerate}

\begin{table}[H]
\centering
\caption{跨窗口一致率结论的报告清单。}
\label{tab:checklist}
\small
\begin{tabular}{p{0.16\textwidth}p{0.44\textwidth}p{0.32\textwidth}}
\toprule
项目 & 报告什么 & 为什么\\
\midrule
设计 & $W$、$L$、步长 $s$、$\theta_w$ 定义、是否重叠 & 阈值依赖 $W$；重叠驱动 size（表~\ref{tab:critical}、\ref{tab:size22}）\\
统计量 & $\CWC^+$ 还是 $\CWC^{\mathrm{abs}}$，观测 $k/W$，阈值 $c$ & 单双侧相差因子 2（\ref{sec:method} 节）\\
零分布 $p$ & 精确二项 $p$（单/双侧）；模拟/自助版本 & 精确 $p$ 是基准（\ref{sec:method} 节）\\
依赖 & $\theta_w$ 的 $\hat\rho_1$；是否重叠；$W_{\rm eff}$、$W^\star_{\rm eff}$、VIF & 决定用哪种修正（命题 1--2）\\
修正 & AR(1) 自助 $p$（默认）；mid-$p$、随机化 $p$ 作敏感性；$W\ge20$ 才用块自助 & 仅在中等依赖下恢复 size（表~\ref{tab:corr}）\\
多重性 & $K$、$\hat\pi_0$、BH $q$，BH 用哪种 $p$ & BH 的前提；离散并列（表~\ref{tab:mix}）\\
功效 & 该 $W$ 下的功效，或合理 $\delta$ 下 80\% 功效所需 $W$ & $W=22$ 检测不到 $\delta=0.25$（表~\ref{tab:power}）\\
选择 & 若作门槛，报告相对筛选估计的样本外表现 & 门槛在筛选 $|\overline{IC}|$ 之外没有增量（表~\ref{tab:gate}）\\
\bottomrule
\end{tabular}
\end{table}

\paragraph{如何选 $W$。} 功效由二项尾概率读出，因此 $W$ 必须在见数据前确定。表~\ref{tab:power} 是规划工具：以 80\% 功效检测 $\delta=0.25$ 需要 $W=160$ 个窗口，即 13.3 年非重叠月度数据，此时校准阈值为 $c^*=0.57$。重叠窗口买不到功效——买到的是依赖；$s=L/12$ 时 22 个窗口的方差一致计数只有约 3 个。

\paragraph{局限。}
\begin{enumerate}
\item 模拟只覆盖 $W\le52$、单一窗口长度 $L=60$ 与平稳高斯 AR(1)/GARCH 依赖；真实数据的依赖结构可能更复杂（结构断点、机制切换），但方向一致：依赖越强，二项校准越不可信。
\item 实证为“当前在市、流通市值前 1000、未剔除 ST”的股票池（有效 985 只），存在幸存者偏差与选择偏差；全 A 股复制（5,225 只中的 4,574 只）缓解但未消除，且因子只含价量因子、不含财务因子。
\item 实证用 $\CWC^{\mathrm{abs}}$ 而非 $\CWC^{+}$，两者零分布相差因子 2，结论方向不变。
\item \ref{sec:gate} 节的门槛评估是事后分析，仅一个市场、60 个因子，置换检验把 60 个因子视为可交换（只是近似成立）；应读作选择价值的描述性检查，而非预注册检验。
\item 本文不对“一致率判据在文献中的流行程度”作任何断言——它是一个内部规范式的规则，我们只研究其统计性质。
\item 随机化 $p$ 的保证仅在基础检验有效时精确；重度重叠下所考察的检验没有一个是正确水平的，随机化无法补救（\ref{sec:fdrtpr} 节）。
\end{enumerate}

\paragraph{对预注册的偏离。} 预注册（\texttt{05\_记录/preregistration.md}）写于全网格运行前。实施中只做了一处口径修改并已登记：实证由计划中的 $\CWC^+$ 改为 $\CWC^{\mathrm{abs}}$（因子方向无法逐一预指定）。原计划把 AR(1) 参数自助作为“主修正”，实际结果表明它在中等依赖下可用、重度依赖下失效，故文中并列报告方法而不是推单一方法，推荐的是“先诊断、再查表”的流程。前一版已如实标明四项追加：命题 1、表~\ref{tab:mix} 的随机化 $p$ 变体、功效表（表~\ref{tab:power}）与全 A 股稳健性检验（\ref{sec:robust} 节）。本版新增命题 2、命题 3、分半门槛评估（\ref{sec:gate} 节）、报告清单（表~\ref{tab:checklist}）以及符号与因子级附表；均不改变预注册终点。全 A 股抓取因接口限流止于 5,225 只中的 4,574 只（\ref{sec:robust} 节）。全部追加已记入 \texttt{params.yaml} 的 \texttt{addendum\_v2} 与 \texttt{addendum\_v3}。

"""

PROOFS = r"""\section{命题 1--3 的证明}
\label{app:proof}

\subsection*{命题 1}
记 $\CWC^+=\frac12+\frac{1}{2W}\sum_{w=1}^W s_w$，$s_w=\mathrm{sign}(\theta_w)$，则
$\mathrm{Var}(\CWC^+)=\frac{1}{4W^2}\sum_{w,w'}\mathbb{E}[s_ws_{w'}]$；由 $\mathbb{E}s_w^2=1$ 与平稳性 $g_k=\mathbb{E}[s_ws_{w+k}]$ 得
$\sum_{w,w'}\mathbb{E}[s_ws_{w'}]=W+2\sum_{k=1}^{W-1}(W-k)g_k$。
对相关为 $\rho$ 的中心化高斯变量对 $(X,Y)$，写 $X=U$、$Y=\rho U+\sqrt{1-\rho^2}V$（$U,V$ 独立标准正态）。二项正态的象限概率给出 $P(X>0,Y>0)=\frac14+\frac{1}{2\pi}\arcsin\rho$，故 $P(\mathrm{sign}X=\mathrm{sign}Y)=\frac12+\frac{1}{\pi}\arcsin\rho$，$g(\rho)=2P(\text{同号})-1=\frac{2}{\pi}\arcsin\rho$ \cite{sheppard1899application}。代入 $g_k=(2/\pi)\arcsin(\rho_k)$ 再除以 $4W^2$ 即得 \eqref{eq:var}。$\square$

\subsection*{命题 2}
由式~\eqref{eq:vif}，$\mathrm{VIF}=1+\frac{4}{\pi W}\sum_{k=1}^{W-1}(W-k)\arcsin(\rho_k)$。当 $\rho_k=\max\{1-ks/L,0\}$ 时，凡 $k\ge\lceil L/s\rceil$ 的项为零，故对 $W>K:=\lceil L/s\rceil-1$，
\[
\mathrm{VIF}=1+\frac{4}{\pi}\sum_{k=1}^{K}\Big(1-\frac{k}{W}\Big)\arcsin(\rho_k)\;\xrightarrow[W\to\infty]{}\;1+\frac{4}{\pi}\sum_{k=1}^{K}\arcsin(\rho_k)=\mathrm{VIF}_\infty(L,s).
\]
于是 $W^\star_{\rm eff}/W=1/\mathrm{VIF}\to1/\mathrm{VIF}_\infty$，$W_{\rm eff}^{\rm AR(1)}/W=(1-\rho_1)/(1+\rho_1)$，二者之比趋于式~\eqref{eq:kappa} 的 $\kappa(L,s)$。对 $L=60$、$s=5$ 有 $K=11$、$\mathrm{VIF}_\infty=8.820$、$\kappa=8.820\times(5/115)=0.383$；其余三种情形直接代入即可。$\square$

\subsection*{命题 3}
设 $T$ 取值 $t_1<t_2<\cdots$，$p_j=P_0(T=t_j)>0$，$F_j=F(t_j)=\sum_{l\le j}p_l$，$F_0=0$。给定 $T=t_j$，$p^\ast=F_{j-1}+U\,p_j$ 在 $(F_{j-1},F_j]$ 上均匀。对任意 $\alpha\in(0,1)$，令 $j(\alpha)=\min\{j:F_j\ge\alpha\}$，则
\[
P(p^\ast\le\alpha)=\sum_{j<j(\alpha)}p_j+p_{j(\alpha)}\frac{\alpha-F_{j(\alpha)-1}}{p_{j(\alpha)}}=F_{j(\alpha)-1}+(\alpha-F_{j(\alpha)-1})=\alpha,
\]
故 $p^\ast\sim\mathrm{Unif}(0,1)$。各检验的 $U$ 独立时，零假设下的 $p^\ast$ 独立同分布均匀，BH 在水平 $q$ 下把 FDR 控制在 $\pi_0 q$ \cite{benjamini1995controlling}，PRDS 推广见 \cite{benjamini2001control}。对参数自助，$F(t-)=G/(B+1)$、$F(t)=(G+E+1)/(B+1)$ 给出 $p^\ast=(G+U(E+1))/(B+1)$。$\square$

"""

NOTATION = r"""\section{符号表与随机化算法}
\label{app:notation}

表~\ref{tab:notation} 汇总全文符号；下面的步骤给出命题 3 的随机化 $p$ 值在 \texttt{criteria.py} 中的实现形式。

\begin{table}[H]
\centering
\caption{全文符号。}
\label{tab:notation}
\small
\begin{tabular}{ll}
\toprule
符号 & 含义\\
\midrule
$W$ & 窗口（窗口统计量）个数\\
$L$、$s$ & 窗口长度与步长（日）；$s<L$ 表示重叠\\
$\theta_w$ & 窗口统计量（月频 $IC$ 或窗口内多空平均收益）\\
$K^+$ & $\theta_w>0$ 的窗口数\\
$\CWC^+$、$\CWC^{\mathrm{abs}}$ & 单侧与双侧一致率\\
$c$、$k=\lceil cW\rceil$ & 阈值与所需同号窗口数\\
$\rho_k$ & 窗口统计量滞后 $k$ 阶相关\\
$\mathrm{VIF}$、$W^{\star}_{\rm eff}$ & 方差膨胀因子与 $W/\mathrm{VIF}$（式~\eqref{eq:vif}）\\
$W_{\rm eff}^{\rm AR(1)}$、$\kappa(L,s)$ & AR(1) 代入式及其重叠偏差因子（命题 2）\\
$B$、$b$ & 自助次数（199）与块长（$\lceil W^{1/3}\rceil$）\\
$K$、$\pi_0$、$q$ & 候选个数、零比例、BH 水平\\
$\delta$ & 窗口层面效应 $\mathbb{E}[\theta_w]/\mathrm{sd}(\theta_w)$\\
\bottomrule
\end{tabular}
\end{table}

\noindent\textbf{随机化 $p$ 值（命题 3）.} 给定统计量 $t$、零分布 $F$ 与 $U\sim\mathrm{Unif}(0,1)$：
\begin{enumerate}
\item 计算 $F(t-)=P_0(T<t)$ 与 $F(t)=P_0(T\le t)$；对 $K^+$ 的二项尾概率，$F(t-)=P(\mathrm{Bin}(W,\frac12)>K^+)$，$F(t)=P(\mathrm{Bin}(W,\frac12)\ge K^+)$；
\item 抽取 $U$，令 $p^\ast=F(t-)+U[F(t)-F(t-)]$；
\item 参数自助时，把 $F(t-)$、$F(t)$ 换成 $G/(B+1)$ 与 $(G+E+1)/(B+1)$，其中 $G=\#\{T^\ast>t\}$，$E=\#\{T^\ast=t\}$。
\end{enumerate}

"""

FACTORFULL_HEAD = r"""\section{因子级完整结果}
\label{app:factorfull}
表~\ref{tab:factorfull} 给出预注册前 1000 池全部 60 个因子的结果：月频平均秩 $IC$、Newey--West $t$（滞后 6）、全样本同号占比 $\CWC^+_{\rm full}=K^+/179$，以及该符号计数的双侧精确二项 $p$ 值。因子族顺序与附录~\ref{app:factors} 一致。这些全样本检验是描述性的；第~\ref{sec:empirical} 节使用 8 个 22 月分块与双侧 $\CWC^{\mathrm{abs}}$。

\begin{longtable}{@{}llcccc@{}}
\caption{前 1000 池全部 60 个因子（$T=179$ 个月度 IC 观测）。$\CWC^+_{\rm full}$ 为正 $IC$ 月份占比；末列为符号计数的双侧精确二项 $p$ 值。}\label{tab:factorfull}\\
\toprule
因子 & 因子族 & $\overline{IC}$ & NW $t$ & $\CWC^+_{\rm full}$ & 双侧 $p$\\
\midrule
\endfirsthead
\toprule
因子 & 因子族 & $\overline{IC}$ & NW $t$ & $\CWC^+_{\rm full}$ & 双侧 $p$\\
\midrule
\endhead
\bottomrule
\endfoot
"""

FACTORFULL_TAIL = "\\end{longtable}\n\n"


def replace_between(s, start, end, new):
    i = s.index(start)
    j = s.index(end, i + len(start))
    return s[:i] + new + s[j:]


def factor_rows():
    df = pd.read_csv(os.path.join(HERE, "..", "03_结果", "empirical", "factor_summary.csv"),
                     dtype={"factor": str, "family": str})
    order = ["动量趋势", "反转与风险", "流动性与量能", "振幅与形态", "市场关联"]
    fl = pd.read_csv(os.path.join(HERE, "..", "03_结果", "empirical", "factor_list.csv"))
    pos = {f: (order.index(fam), i) for i, (f, fam) in enumerate(zip(fl.factor, fl.family))}
    df["_o"] = df["factor"].map(lambda x: pos[x])
    df = df.sort_values("_o")
    rows = []
    for _, r in df.iterrows():
        T = int(float(r["T"]))
        k = int(round(float(r["cwc_full"]) * T))
        kmax = max(k, T - k)
        p2 = min(1.0, 2 * st.binom.sf(kmax - 1, T, 0.5))
        fac = r["factor"].replace("_", r"\_")
        pstr = ("%.4f" % p2) if p2 >= 1e-4 else ("%.2e" % p2)
        rows.append("%s & %s & %.4f & %.2f & %.4f & %s\\\\" % (
            fac, r["family"], float(r["mean_ic"]), float(r["nw_t"]), float(r["cwc_full"]), pstr))
    return "\n".join(rows) + "\n"


def main():
    s = io.open(P, encoding="utf-8").read()
    orig = s
    fr = factor_rows()

    s = re.sub(r"\\begin\{abstract\}.*?\\end\{abstract\}",
               lambda m: "\\begin{abstract}\n\\noindent " + ABSTRACT.strip() + "\n\\end{abstract}",
               s, count=1, flags=re.S)

    s = replace_between(s, r"\section{引言}", r"\section{相关工作}", INTRO)
    s = replace_between(s, r"\section{相关工作}", r"\section{判据、零分布与修正}", RELATED)

    anchor = r"\subsection{三种修正}"
    assert s.count(anchor) == 1
    s = s.replace(anchor, PROP2 + anchor)

    anchor = r"\section{模拟设计}"
    assert s.count(anchor) == 1
    s = s.replace(anchor, PROP3 + anchor)

    old = r"正文引用的汇总数在 \texttt{empirical\_summary.json} 与 \texttt{empirical\_all\_summary.json}（均在仓库 \texttt{03\_结果/empirical/} 下）。"
    new = old[:-1] + r"\ref{sec:gate} 节的通过集重叠与分半门槛分析由 \texttt{run\_gate\_utility.py} 计算，结果存于同一目录的 \texttt{gate\_overlap\_cells.csv}、\texttt{gate\_split\_factor.csv}、\texttt{gate\_split\_summary.csv} 与 \texttt{gate\_utility.json}。"
    assert old in s
    s = s.replace(old, new)

    anchor = r"\subsection{讨论}"
    assert s.count(anchor) == 1
    s = s.replace(anchor, GATE + anchor)

    s = replace_between(s, r"\section{讨论、局限与使用建议}", r"\section{结论}", DISCUSSION)

    old = r"并优先使用对依赖更稳健的均值类检验而非符号计数规则。"
    new = old + r"校准后的门槛同样不提供超出筛选估计的选择价值：控制筛选期 $|\overline{IC}|$ 后，越过门槛没有样本外增量信息（\ref{sec:gate} 节）。"
    assert old in s
    s = s.replace(old, new)

    s = replace_between(s, r"\section{命题 1 的证明}", r"\section{Pilot 与正式结果的对照}", PROOFS)

    anchor = r"\section{60 个因子的完整定义}\label{app:factors}"
    assert s.count(anchor) == 1
    s = s.replace(anchor, NOTATION + anchor)

    anchor = r"\section{复现说明}"
    assert s.count(anchor) == 1
    s = s.replace(anchor, FACTORFULL_HEAD + fr + FACTORFULL_TAIL + anchor)

    old = r"环境：Python 3.13，numpy 2.6，scipy 1.18，pandas 3.1，matplotlib 3.11（见 \texttt{requirements.txt}）。"
    assert old in s
    new = old + r" \ref{sec:gate} 节的分半门槛分析由 \texttt{02\_代码/empirical/run\_gate\_utility.py} 从两个分块文件复现；符号与随机化材料见附录~\ref{app:notation}，因子级完整结果见附录~\ref{app:factorfull}。"
    assert old in s
    s = s.replace(old, new)

    s = s.replace(r"\date{2026年12月31日}", r"\date{2027年1月1日}")

    assert s != orig
    io.open(P, "w", encoding="utf-8", newline="\n").write(s)
    print("patched", P, len(s))


if __name__ == "__main__":
    main()
