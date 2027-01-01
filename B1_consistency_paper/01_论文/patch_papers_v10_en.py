# -*- coding: utf-8 -*-
"""v10 (EN drafts): six-part expansion — intro, related work, Prop 2 & 3,
empirical gate-utility subsection, discussion/protocol, appendices."""
import io, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["paper_en.tex", "paper_en_csda.tex"]

ABSTRACT = r"""
Cross-window consistency (CWC)---keeping a signal only if it points in the same direction in a sufficiently large fraction of rolling windows---is a common rule against overfitting in factor mining and strategy backtesting, yet the ``$\ge80\%$'' threshold itself has never been calibrated. We derive the exact binomial null distribution of CWC and a closed-form variance for correlated Gaussian windows (Proposition~1), show that the AR(1) effective-count correction understates the variance-consistent number of windows under overlap (Proposition~2), and prove that a randomized $p$-value is exactly uniform but cannot repair an invalid base test (Proposition~3). Using 20{,}000 Monte Carlo replications we measure size distortion under window overlap, AR(1) persistence, fat tails and volatility clustering, compare eleven criteria, and apply them to 60 A-share price--volume factors over eight 22-month windows (480 cells) on a pre-registered top-1000 pool and a full 4{,}574-stock replication. The same threshold spans four orders of magnitude in exact $p$ across $W$; overlapping windows inflate the nominal 0.0022 level to 0.379 (174-fold); a randomized AR(1) bootstrap restores calibration under independent and moderate dependence, while under heavy overlap no correction works. No cell passes the 80\% rule in the pre-registered pool; on the full cross-section stronger signals appear (41/60 factors with $|t|\ge3$, 22 naive Benjamini--Hochberg discoveries), none surviving dependence-robust $p$ values. A split-sample gate evaluation shows that passing a calibrated gate predicts higher out-of-sample $IC$ only through screening $|IC|$. We close with a look-up table and a reporting protocol.
"""

INTRO = r"""\section{Introduction}
\label{sec:intro}

A common self-discipline rule in factor mining, technical-signal screening and strategy backtesting is to split the sample into windows, estimate the signal in each, and keep it only if it ``points in the same direction in a sufficiently large fraction'' of windows. In practice the rule is written as ``cross-window consistency $\ge80\%$'', while a consistency near $50\%$ is declared noise. The rule is intuitive, cheap, and is used in place of, or alongside, conventional significance tests. But it is an \emph{empirical threshold}: the literature has not answered three questions.

The stakes are visible before any data are looked at. Take $W=12$ monthly windows and twenty candidate signals that are pure noise. The 80\% rule requires at least 10 of 12 signs to agree; under the null this has one-sided probability $0.0193$ and, with unknown direction (two-sided), $0.0386$. If the twenty signals are independent, the probability that at least one clears the rule is $1-(1-0.0386)^{20}=0.545$ (0.323 if the direction is pre-specified). With $W=22$ the same phrase requires 18 of 22 (two-sided $p=0.0043$) and the probability that at least one of the twenty passes falls to $0.083$ (0.043 one-sided). The same rule is therefore a 55\% or an 8\% false-alarm risk before the first window is seen, depending only on $W$.

First, \textbf{what does the same threshold mean for different numbers of windows?} If the signs of $W$ window statistics are independent symmetric random variables under the null, the exact one-sided $p$ value of consistency $c$ is the binomial tail $P(\mathrm{Bin}(W,1/2)\ge\lceil cW\rceil)$. For $c=0.80$ this is $7/8$ at $W=8$ ($p=0.035$), $18/22$ at $W=22$ ($p=0.0022$), and $42/52$ at $W=52$ ($p=4.5\times10^{-6}$): the same phrase ``80\%'' covers four orders of magnitude of evidence (Figure~\ref{fig:fig1}). Without $W$ the threshold has no definite meaning.

Second, \textbf{what happens when windows are not independent?} When researchers use rolling windows (step smaller than window length), or when the data exhibit persistence across adjacent windows, the window statistics are correlated. The standard deviation of the consistency rate then far exceeds that of the binomial null, the nominal $p$ value is invalid, and the actual size can be two orders of magnitude too large.

Third, \textbf{can it be fixed, and at what cost?} If we correct for dependence---via an AR(1) effective number of windows, a parametric bootstrap, or a block bootstrap---do we recover the nominal size? Which correction works for overlap, and which fails? Under multiple testing ($K$ candidate signals), what are the FDR and the power? And if a corrected gate is used to select factors, does it pick factors that do better out of sample?

This paper addresses the three questions. (i) We establish the exact binomial null distribution of CWC and a critical-threshold table. (ii) We derive the closed-form null variance for correlated Gaussian windows (Proposition~1), the overlap bias of the AR(1) effective-count correction (Proposition~2), and an exactness result for randomized $p$ values (Proposition~3). (iii) We quantify size distortion with a full simulation grid, compare eleven criteria, and examine 60 A-share price--volume factors over eight 22-month windows, in the pre-registered top-1000 pool and in a full 4{,}574-stock replication, with a split-sample evaluation of what the gate selects. Our conclusion is not that consistency is useless, but that it must be treated as a test \emph{indexed by the number of windows}, with thresholds calibrated by $(W,\text{dependence})$, and that under overlapping windows or strong persistence the criterion either becomes hopelessly conservative (the required threshold is unattainable) or loses all discriminating power.

\paragraph{Contributions.} Our contributions are fivefold.
\begin{enumerate}
\item An exact null distribution and a systematic evaluation of dependence corrections: we show that a binomial-calibrated threshold is not portable across $W$, quantify size inflation from overlapping windows and AR(1) persistence (up to 174-fold), and identify where $W_{\rm eff}$ and the AR(1) bootstrap do and do not work.
\item Two distributional results that explain that boundary. Proposition~2 shows that for rolling windows built from i.i.d.\ returns the AR(1) plug-in $W_{\rm eff}$ understates the variance-consistent effective count by a population factor $\kappa(L,s)=0.37$--$0.47$ at $L=60$, which is why it is conservative under overlap; Proposition~3 shows that a randomized $p$ value is exactly $\mathrm{Unif}(0,1)$ and restores BH control when the base test is valid, but cannot repair an invalid base test such as $W_{\rm eff}$ under overlap.
\item Calibration curves mapping the threshold $c$ to (FDR, TPR), and a head-to-head comparison of eleven criteria on the same data-generating process, together with a CSCV/PBO comparison and a power-planning table.
\item An empirical study with 60 A-share factors $\times$ 8 windows (480 cells) in the pre-registered top-1000 pool: no cell passes the 80\% rule, against 2.08 expected under the two-sided binomial null, and no criterion survives BH adjustment; a full-share replication (4{,}574 stocks; Section~\ref{sec:robust}) shows stronger signals and 22 naive BH discoveries, none of which survives the dependence-robust $p$ values. A split-sample gate evaluation (Section~\ref{sec:gate}) shows that the four criteria agree only partially and that passing a gate predicts higher out-of-sample $IC$ only through the screening $|IC|$; conditional on it, the gate adds nothing.
\item A reporting protocol (Section~\ref{sec:discussion}): a diagnostic-then-look-up procedure, a reporting checklist, and the power table needed to choose $W$ before the analysis starts.
\end{enumerate}

\paragraph{Preview.} Three results are worth flagging. First, the size problem is real and large (up to 174-fold under daily rolling), yet for non-overlapping monthly windows the rule is conservative, not inflated, and its problem is power: at $W=22$ it detects a $\delta=0.25$ signal with probability 0.16. Second, the two correction routes fail for different reasons: the AR(1) plug-in over-corrects overlap because it assumes the wrong correlation shape (Proposition~2), while randomization of $W_{\rm eff}$ $p$ values makes matters worse because it spreads an invalid $p$ value rather than fixing it (Proposition~3). Third, a calibrated gate is a filter on signal magnitude, not a certificate of persistence: once the screening $|IC|$ is controlled for, the gate carries no incremental out-of-sample information (Section~\ref{sec:gate}).

\paragraph{Roadmap.} Section~\ref{sec:related} reviews the three relevant literatures. Section~\ref{sec:method} defines the criterion, derives its null and the three corrections, and states Propositions~1--3. Sections~\ref{sec:design} and~\ref{sec:results} present the simulation design and results. Section~\ref{sec:empirical} reports the A-share application, including robustness and the gate evaluation. Section~\ref{sec:discussion} discusses limitations and gives a reporting protocol; Section~\ref{sec:conclusion} concludes. Proofs are in Appendix~\ref{app:proof}; supplementary tables and reproducibility notes are in Appendices~\ref{app:pilot}--\ref{app:repro}.

\begin{figure}[H]
\centering
\includegraphics[width=0.92\textwidth]{fig1_threshold_p.pdf}
\caption{Exact one-sided $p$ value of the same threshold $c$ for different numbers of windows $W$ (log scale). Steps come from $\lceil cW\rceil$; values at $c=0.80$ are annotated for $W=12/22/52$. Analytic binomial tails, no simulation.}
\label{fig:fig1}
\end{figure}

"""

RELATED = r"""\section{Related Work}
\label{sec:related}

Our question sits at the intersection of three literatures: multiple testing under dependence, replication and backtest overfitting in the cross-section of returns, and inference with rolling windows and resampling. We review them in turn and close with the gap this paper fills.

\subsection{Multiple testing under dependence and discrete $p$ values}
\label{sec:rw-mt}

The factor zoo has turned multiple testing into a first-order problem in empirical asset pricing. Harvey, Liu and Zhu \cite{harvey2016cross} argue that factor tests need higher $t$-thresholds; Green, Hand and Zhang \cite{green2017characteristics} document hundreds of characteristics with independent information; subsequent work studies false and missed discoveries \cite{harvey2020false}, factor selection \cite{feng2020taming}, replicability \cite{hou2020replicating,jensen2023replication}, the erosion of predictability after publication \cite{mclean2016does,linnainmaa2018history}, and bootstrap selection of lucky factors \cite{harvey2021lucky}. This literature focuses on how to correct overall, but assumes the test statistic is a $t$- or $p$-value; count-based criteria such as the sign-consistency rate have not been calibrated. For the Chinese market, Liu, Stambaugh and Yuan \cite{liu2019size} show that size and value need to be redefined; our 60 price--volume factors are computed on the same A-share universe and belong to the same factor-mining tradition.

On the methodological side, Benjamini and Hochberg \cite{benjamini1995controlling} control the false discovery rate under independent tests; Benjamini and Yekutieli \cite{benjamini2001control} establish control under positive regression dependence (PRDS) and provide the BY procedure for arbitrary dependence; Storey \cite{storey2002direct,storey2004strong} adds the $\pi_0$ estimator we report. Every one of these procedures takes valid $p$ values as inputs and is silent on how they are produced. When the statistic is discrete---a binomial sign count, a permutation or bootstrap count---the exact $p$ value is conservative and ties are plentiful; the mid-$p$ modification \cite{agresti2001exact} and randomization are the standard remedies. Proposition~3 separates two jobs that are easily conflated: randomization removes discreteness and yields an exactly uniform $p$ value if the base test is valid, but it cannot repair a $p$ value that is anti-conservative because its null distribution is misspecified, as $W_{\rm eff}$ is under overlap.

\subsection{Replication, out-of-sample consistency and backtest overfitting}
\label{sec:rw-rep}

A parallel literature asks whether a finding survives in other samples and under other specifications. Specification-curve and multiverse analyses \cite{simonsohn2020specification,steegen2016increasing} report a distribution of results over analytical choices; the Type S and Type M analysis of Gelman and Carlin \cite{gelman2014beyond} quantifies how often signs and magnitudes are wrong when power is low; replication studies \cite{hou2020replicating,jensen2023replication} and post-publication decay \cite{mclean2016does,linnainmaa2018history} document how much of the cross-section is fragile. Data-snooping corrections---White's reality check \cite{white2000reality}, the Sullivan--Timmermann--White bootstrap \cite{sullivan1999data}, stepwise multiple testing \cite{romano2005stepwise}---and backtest-overfitting measures---the probability of backtest overfitting \cite{bailey2017probability}, the deflated Sharpe ratio \cite{bailey2014deflated}, backtesting protocols \cite{arnott2019backtesting}---form the corresponding toolbox.

The cross-window consistency rule belongs to this family as a cheap per-signal filter that practitioners apply before, or instead of, the heavier tools, although it has not been studied as a test. We evaluate it on the same terms as its alternatives (Section~\ref{sec:results}), compare it with CSCV/PBO on the same data (Section~\ref{sec:cscv}), and ask the question a factor committee will ask: does passing the gate select factors that do better out of sample? (Section~\ref{sec:gate}). The answer---passing selects high-$|\overline{IC}|$ factors and adds nothing once the screening estimate is controlled for---is a caution about selecting on a binary gate rather than on the continuous estimate, a theme shared with the bootstrap selection of lucky factors \cite{harvey2021lucky}.

\subsection{Rolling windows, effective sample size and resampling}
\label{sec:rw-overlap}

Overlapping observations reduce the effective sample size; this is classical in econometrics \cite{hansen1980forward,valkanov2003long}. HAC estimators \cite{newey1987simple} repair inference for a given sample, while the jackknife and block or stationary bootstraps \cite{kunsch1989jackknife,politis1994stationary} repair sampling distributions under dependence. What matters here is that the dependence induced by rolling a window of length $L$ every $s$ days is of a known finite-range form, $\rho_k=\max\{1-ks/L,0\}$, which is not AR(1); plugging its lag-one value into the AR(1) effective-count formula therefore misstates the effective sample size. Proposition~2 makes this precise, and Section~\ref{sec:results} connects it to the simulation; for high-dimensional factor sets and model uncertainty in cross-sectional pricing \cite{bryzgalovaForest}, the same concern motivates the out-of-sample robustness checks whose statistical calibration is the object of this paper.

\paragraph{Position.} Our contribution is not a new selection procedure. It is a calibration of an existing rule: an exact null, two results explaining where corrections succeed and fail, a head-to-head evaluation of eleven criteria, an A-share application with a split-sample gate test, and a reporting protocol. To our knowledge the sign-consistency rate used in practice has not previously been given a calibrated null and a power analysis.

"""

PROP2 = r"""
The next result makes the over-correction just described precise.

\medskip
\noindent\textbf{Proposition 2 (overlap bias of the AR(1) effective count).} Fix $L$ and $s<L$, let $\rho_k=\max\{1-ks/L,0\}$ be the correlations of rolling windows built from i.i.d.\ daily returns, and put $\mathrm{VIF}_\infty(L,s)=1+\frac{4}{\pi}\sum_{k=1}^{\lceil L/s\rceil-1}\arcsin(\rho_k)$. Let $W^{\star}_{\rm eff}=W/\mathrm{VIF}$ with $\mathrm{VIF}$ from \eqref{eq:vif} and $W_{\rm eff}^{\rm AR(1)}=W(1-\rho_1)/(1+\rho_1)$. Then, as $W\to\infty$ with $L,s$ fixed,
\begin{equation}
\frac{W_{\rm eff}^{\rm AR(1)}}{W^{\star}_{\rm eff}}\;\longrightarrow\;\kappa(L,s)=\mathrm{VIF}_\infty(L,s)\,\frac{1-\rho_1}{1+\rho_1}.
\label{eq:kappa}
\end{equation}
For $L=60$ and $s\in\{20,10,5,1\}$ the limit is $\kappa=0.472,\,0.409,\,0.383,\,0.367$, all below one; at $W=22$ and $s=5$ the ratio is $0.957/2.994=0.320$. Consequently the AR(1) plug-in systematically understates the effective number of windows under overlap, so a test calibrated with it is conservative (Table~\ref{tab:corr}).
\medskip

\noindent The proof is one line (Appendix~\ref{app:proof}): $\rho_k=0$ beyond $k=\lceil L/s\rceil-1$, so the sum in \eqref{eq:vif} truncates and $\mathrm{VIF}\to\mathrm{VIF}_\infty$; dividing $W_{\rm eff}^{\rm AR(1)}$ by $W^\star_{\rm eff}=\mathrm{VIF}_\infty$ gives \eqref{eq:kappa}. The discrepancy is a population property of the wrong correlation model, not a small-sample accident: an AR(1) decays geometrically, whereas overlap correlations vanish after a finite number of lags. In the empirical application, where observed $IC$ autocorrelations are slightly negative, neither route suggests inflation (Section~\ref{sec:empirical}).

"""

PROP3 = r"""
\paragraph{What randomization does and does not fix.} Randomized $p$ values are not an ad hoc device; they have an exact property that clarifies when they help.

\medskip
\noindent\textbf{Proposition 3 (exactness of randomized $p$ values).} Let $T$ be a statistic with null distribution function $F(t)=P_0(T\le t)$ and $F(t-)=P_0(T<t)$, and let $U\sim\mathrm{Unif}(0,1)$ be independent of $T$. Define $p^\ast=F(T-)+U\,[F(T)-F(T-)]$. Then under $H_0$, $p^\ast\sim\mathrm{Unif}(0,1)$ exactly. Consequently, if the null $p$ values are independent (or satisfy PRDS), Benjamini--Hochberg applied to $p^\ast$ controls the FDR at level $\pi_0 q\le q$ \cite{benjamini1995controlling,benjamini2001control}; the proof is in Appendix~\ref{app:proof}.
\medskip

For the exact binomial $p$ value of a sign count, $p^\ast$ is the usual uniformization; for the parametric bootstrap $F(t-)=G/(B+1)$ and $F(t)=(G+E+1)/(B+1)$, so $p^\ast=(G+U(E+1))/(B+1)$, the formula used in Section~\ref{sec:results}. Proposition~3 isolates the logic behind the empirical ordering of Section~\ref{sec:fdrtpr}. When the underlying test is valid but discrete (exact binomial, AR(1) bootstrap), randomization removes ties and matches the test's own level. When the underlying test is invalid because its null distribution is wrong (the $W_{\rm eff}$ test under overlap, whose size is 0.088--0.172 in Table~\ref{tab:corr}), randomization spreads an already anti-conservative quantity over $(0,1)$ and cannot restore control---which is why its FDR is worse than that of the discrete version. A uniform $p$ value is necessary for BH, not sufficient for the test behind it to be valid.

"""

GATE = r"""\subsection{What does the gate select? Pass sets and out-of-sample value}
\label{sec:gate}

A threshold is useful only if it helps to choose signals. We ask two questions a practitioner will ask of any gate: whether the calibrated criteria agree on which cells pass, and whether passing predicts out-of-sample performance. Both analyses were added after the pre-registration and are computed by \texttt{run\_gate\_utility.py} from the same block files as the rest of this section.

\paragraph{Do the criteria agree?} Among the 480 cells of the full A-share panel at $W=22$, the four single-test criteria pass 49 (exact binomial), 62 ($W_{\rm eff}$), 61 (block bootstrap) and 124 ($t$) cells at $p<0.05$; 140 cells pass at least one criterion and 38 pass all four (Table~\ref{tab:overlap}). The count-based criteria agree closely---Jaccard 0.734 between the exact binomial and $W_{\rm eff}$, 0.642 between the exact binomial and the block bootstrap---whereas the $t$-test is much more permissive (124 cells; Jaccard 0.331--0.398 with the sign criteria). The reason is mechanical rather than substantive: a 22-month sign count has coarse support, so the same 18/22 cell may fail the exact threshold and pass on $W_{\rm eff}$ or on the bootstrap. Agreement therefore cannot be read as robustness; disagreement between two count-based criteria is a boundary case of the same weak statistic.

\begin{table}[H]
\centering
\caption{Pass-set overlap on the 480 factor--window cells of the full A-share panel ($W=22$; pass $=p<0.05$). Diagonal: number of passing cells; below diagonal: Jaccard index $|\mathcal P_i\cap\mathcal P_j|/|\mathcal P_i\cup\mathcal P_j|$; above diagonal: intersection counts. Union of all four: 140 cells; intersection of all four: 38.}
\label{tab:overlap}
\small
\begin{tabular}{lcccc}
\toprule
 & Exact binomial & $W_{\rm eff}$ & Block bootstrap & $t$-test\\
\midrule
Exact binomial  & 49  & 47 & 43 & 43\\
$W_{\rm eff}$   & 0.734 & 62 & 47 & 53\\
Block bootstrap & 0.642 & 0.618 & 61 & 49\\
$t$-test        & 0.331 & 0.398 & 0.360 & 124\\
\bottomrule
\end{tabular}
\end{table}

\paragraph{Does passing predict out of sample?} We split the eight blocks into screening blocks 1--4 (2012-01 to 2019-04) and validation blocks 5--8 (2019-05 to 2026-08). A factor passes a gate if at least one of its four screening blocks has $p<0.05$ under that criterion; its outcome is the validation-period mean $IC$ signed by the screening-period mean $IC$, so that a two-sided gate is turned into a directional bet using screening information only. Table~\ref{tab:gate} reports the comparison on the full A-share panel. Passing factors have higher validation outcomes than failing ones under every criterion: 0.0511 against 0.0349 for the exact binomial (difference 0.0162, permutation $p=0.0057$), 0.0495 against 0.0323 for $W_{\rm eff}$ ($0.0172$, $p=0.0028$), 0.0511 against 0.0345 for the block bootstrap ($0.0166$, $p=0.0063$), and 0.0491 against 0.0240 for the $t$-test ($0.0251$, $p<0.0001$). In the pre-registered top-1000 pool only 3--12 factors pass, the differences are smaller (0.004--0.015), and permutation $p$ ranges from below 0.001 ($t$-test, 12 pass) to 0.60 (exact binomial, 3 pass).

\begin{table}[H]
\centering
\caption{Does passing a gate predict the next four blocks? Full A-share panel ($W=22$), screening $=$ blocks 1--4 (2012-01 to 2019-04), validation $=$ blocks 5--8 (2019-05 to 2026-08). Outcome: validation mean $IC$ signed by the screening mean $IC$. Diff $=$ pass minus fail; permutation $p$: two-sided, 20{,}000 relabellings. $\gamma$: coefficient of the gate dummy in the regression of the outcome on screening $|\overline{IC}|$ and the dummy (OLS, HC1 $t$ in parentheses).}
\label{tab:gate}
\small
\begin{tabular}{lcccccc}
\toprule
Criterion & Pass $k/60$ & OOS pass & OOS fail & Diff & Perm.\ $p$ & $\gamma$ (HC1 $t$)\\
\midrule
Exact binomial  & 20 & 0.0511 & 0.0349 & 0.0162 & 0.0057 & $-0.0078$ ($-2.24$)\\
$W_{\rm eff}$   & 28 & 0.0495 & 0.0323 & 0.0172 & 0.0028 & $-0.0011$ ($-0.35$)\\
Block bootstrap & 21 & 0.0511 & 0.0345 & 0.0166 & 0.0063 & $-0.0022$ ($-0.60$)\\
$t$-test        & 39 & 0.0491 & 0.0240 & 0.0251 & $<0.0001$ & $-0.0026$ ($-0.69$)\\
\bottomrule
\end{tabular}
\end{table}

Two facts qualify the optimistic reading. First, the screening-period mean $IC$ does nearly all of the work: its absolute value ranks factors by validation outcome with Spearman correlation 0.907, against 0.527 for the screening consistency itself. A gate that selects on a screening test is therefore largely selecting high-$|\overline{IC}|$ factors. Second, when the validation outcome is regressed on screening $|\overline{IC}|$ and a gate dummy, the gate coefficient is zero or negative---$-0.0078$ ($t=-2.24$) for the exact binomial, $-0.0011$ ($t=-0.35$) for $W_{\rm eff}$, $-0.0022$ ($t=-0.60$) for the block bootstrap, $-0.0026$ ($t=-0.69$) for the $t$-test---so conditional on the screening estimate, crossing the gate carries no incremental information about out-of-sample $IC$; if anything, the exact-binomial gate carries a small winner's-curse discount.

The gate is thus a filter on the level of the signal, not a certificate of persistence. This is not an argument against thresholds: a screen that selects factors with larger past and future $IC$ can be useful. But its value comes from the magnitude screen, and reporting calibrated $p$ values is about the honesty of the filter, not about creating information that the screening estimate does not contain.

"""

DISCUSSION = r"""\section{Discussion, Limitations and Practical Guidance}
\label{sec:discussion}

The criterion is neither useless nor self-certifying: it is a one- or two-sided sign test on a small number of windows, and its properties are those of a test whose sample size is $W$. Once written that way, the practical questions have definite answers.

\paragraph{What the criterion is, and is not.} A complementary tool is CSCV/PBO: it diagnoses overfitting of the \emph{selection procedure} (whether the IS-best stays near the top OOS) rather than gating individual signals. In our empirical data PBO$=0$ while the consistency rule passes 0/480, precisely because the two answer different questions; under dependence PBO also becomes optimistic (null 0.497$\to$0.405), though far less than the size explosion of the consistency rule. Nor is a calibrated gate a selection engine: Section~\ref{sec:gate} shows that once the screening $|\overline{IC}|$ is controlled for, passing a gate carries no incremental out-of-sample information.

\paragraph{Rules for practitioners.} From Tables~\ref{tab:critical}, \ref{tab:size22}, \ref{tab:corr}, \ref{tab:gate} and \ref{tab:checklist}, and from Propositions~1--3:
\begin{enumerate}
\item always report $W$ together with the exact binomial $p$ (one-sided if the direction is pre-specified, two-sided otherwise);
\item look up the threshold by $W$ rather than using a fixed 80\%;
\item diagnose dependence before choosing a correction: compute $\hat\rho_1$ of the window statistics and, for overlapping windows, $W^\star_{\rm eff}$ from \eqref{eq:vif} (Proposition~1); remember that the AR(1) plug-in \eqref{eq:weff} over-corrects overlap by the factor $\kappa(L,s)$ of Proposition~2;
\item if $\rho>0.2$ or windows overlap, use the AR(1) parametric bootstrap; keep mid-$p$ and randomized $p$ as sensitivity analyses (Proposition~3), and never report $W_{\rm eff}$ alone---its randomized version is worse, not better;
\item for $\rho>0.9$ or $s\le L/10$ do not use the consistency criterion---$W_{\rm eff}\approx1$ and no meaningful threshold exists;
\item under multiple testing, report $K$, $\hat\pi_0$, the BH level $q$ and which $p$ value BH was applied to; prefer randomized $p$ values to break ties and the conservative bootstrap as the default;
\item report power: at $W=22$ the calibrated rule has power 0.16 at $\delta=0.25$ (Table~\ref{tab:power}); choose $W$ from Table~\ref{tab:power} before seeing the data.
\end{enumerate}

\begin{table}[H]
\centering
\caption{Reporting checklist for a cross-window consistency claim.}
\label{tab:checklist}
\small
\begin{tabular}{p{0.16\textwidth}p{0.44\textwidth}p{0.32\textwidth}}
\toprule
Item & What to report & Why\\
\midrule
Design & $W$, $L$, step $s$, definition of $\theta_w$, overlap or not & thresholds depend on $W$; overlap drives size (Tables~\ref{tab:critical}, \ref{tab:size22})\\
Statistic & $\CWC^+$ or $\CWC^{\mathrm{abs}}$, observed $k/W$, threshold $c$ & one- and two-sided differ by a factor of 2 (Section~\ref{sec:method})\\
Null $p$ & exact binomial $p$, one- or two-sided; simulation/bootstrap version & exact $p$ is the benchmark (Section~\ref{sec:method})\\
Dependence & $\hat\rho_1$ of $\theta_w$; overlap? $W_{\rm eff}$, $W^\star_{\rm eff}$, VIF & decides which correction applies (Propositions~1--2)\\
Correction & AR(1) bootstrap $p$ (default); mid-$p$ and randomized $p$ as sensitivity; block bootstrap only if $W\ge20$ & restores size in moderate dependence only (Table~\ref{tab:corr})\\
Multiplicity & $K$, $\hat\pi_0$, BH $q$, and which $p$ value BH uses & BH's premise; discrete ties (Table~\ref{tab:mix})\\
Power & power at $W$ or $W$ needed for 80\% at a plausible $\delta$ & $W=22$ cannot detect $\delta=0.25$ (Table~\ref{tab:power})\\
Selection & if used as a gate, report out-of-sample performance against the screening estimate & the gate adds nothing beyond screening $|\overline{IC}|$ (Table~\ref{tab:gate})\\
\bottomrule
\end{tabular}
\end{table}

\paragraph{Choosing $W$.} Because power is read off a binomial tail, $W$ must be chosen before the data are seen. Table~\ref{tab:power} is a planning device: detecting $\delta=0.25$ with 80\% power requires $W=160$ windows, i.e.\ 13.3 years of non-overlapping monthly data, at which point the calibrated threshold is $c^*=0.57$. Overlapping windows do not buy power---they buy dependence; with $s=L/12$ the variance-consistent count of 22 windows is about three.

\paragraph{Limitations.}
\begin{enumerate}
\item Simulations cover $W\le52$, a single window length $L=60$ and stationary Gaussian AR(1)/GARCH dependence; real dependence may be richer (breaks, regimes), but the direction is unchanged.
\item The empirical pool---currently listed, top 1{,}000 by float capitalisation, no ST exclusion, 985 usable---carries survivorship and selection bias; the full-A replication (4{,}574 of 5{,}225) mitigates but does not eliminate it, and all factors are price--volume factors with no fundamentals.
\item The empirical part uses $\CWC^{\mathrm{abs}}$ rather than $\CWC^{+}$; the two nulls differ by a factor of two and conclusions are unchanged.
\item The gate evaluation of Section~\ref{sec:gate} is post hoc, uses one market and 60 factors, and its permutation test treats the 60 factors as exchangeable, which is only approximately true; it should be read as a descriptive check of selection value, not as a pre-registered test.
\item We make no claim about how widespread the consistency heuristic is in the literature; it is an internal protocol whose statistical properties we study.
\item The randomized-$p$ guarantee is exact only when the base test is valid; under heavy overlap none of the tests considered is correctly sized, and randomization cannot repair that (Section~\ref{sec:fdrtpr}).
\end{enumerate}

\paragraph{Deviations from the pre-registration.} The pre-registration (\texttt{05\_记录/preregistration.md}) was written before the full grid ran. One definitional change was made and logged in \texttt{params.yaml}: the empirical part switched from $\CWC^+$ to $\CWC^{\mathrm{abs}}$ because factor directions cannot be pre-specified. The AR(1) bootstrap, planned as the main correction, turned out to work for moderate but not heavy dependence; we therefore report methods side by side and recommend a diagnostic-then-look-up procedure rather than a single method. Earlier additions---Proposition~1, the randomized-$p$ variants of Table~\ref{tab:mix}, the power table (Table~\ref{tab:power}) and the full-share robustness check (Section~\ref{sec:robust})---were reported as such in the first version. This version adds Proposition~2, Proposition~3, the split-sample gate evaluation (Section~\ref{sec:gate}), the reporting checklist (Table~\ref{tab:checklist}) and the notation and factor-level appendices; none alters a pre-registered endpoint. The robustness check was cut short at 4{,}574 of 5{,}225 symbols by endpoint throttling (Section~\ref{sec:robust}). All additions are logged in \texttt{params.yaml} (\texttt{addendum\_v2} and \texttt{addendum\_v3}).

"""

PROOFS = r"""\section{Proofs of Propositions 1--3}
\label{app:proof}

\subsection*{Proposition 1}
Write $\CWC^+=\frac12+\frac{1}{2W}\sum_{w=1}^W s_w$ with $s_w=\mathrm{sign}(\theta_w)$. Then
$\mathrm{Var}(\CWC^+)=\frac{1}{4W^2}\sum_{w,w'}\mathbb{E}[s_ws_{w'}]$, and with $\mathbb{E}s_w^2=1$ and stationarity $g_k=\mathbb{E}[s_ws_{w+k}]$,
$\sum_{w,w'}\mathbb{E}[s_ws_{w'}]=W+2\sum_{k=1}^{W-1}(W-k)g_k$.
For a pair of centred Gaussian variables $(X,Y)$ with correlation $\rho$, write $X=U$ and $Y=\rho U+\sqrt{1-\rho^2}\,V$ with independent standard normals $U,V$. The signs agree unless $U$ and $Y$ have opposite signs; the orthant probability of a bivariate normal gives $P(X>0,Y>0)=\frac14+\frac{1}{2\pi}\arcsin\rho$, hence $P(\mathrm{sign}\,X=\mathrm{sign}\,Y)=\frac12+\frac{1}{\pi}\arcsin\rho$ and $g(\rho)=2P(\text{agree})-1=\frac{2}{\pi}\arcsin\rho$ \cite{sheppard1899application}. Substituting $g_k=(2/\pi)\arcsin(\rho_k)$ and dividing by $4W^2$ gives \eqref{eq:var}. $\square$

\subsection*{Proposition 2}
From \eqref{eq:vif}, $\mathrm{VIF}=1+\frac{4}{\pi W}\sum_{k=1}^{W-1}(W-k)\arcsin(\rho_k)$. With $\rho_k=\max\{1-ks/L,0\}$ all terms with $k\ge\lceil L/s\rceil$ vanish, so for $W>K:=\lceil L/s\rceil-1$,
\[
\mathrm{VIF}=1+\frac{4}{\pi}\sum_{k=1}^{K}\Big(1-\frac{k}{W}\Big)\arcsin(\rho_k)\;\xrightarrow[W\to\infty]{}\;1+\frac{4}{\pi}\sum_{k=1}^{K}\arcsin(\rho_k)=\mathrm{VIF}_\infty(L,s).
\]
Hence $W^\star_{\rm eff}/W=1/\mathrm{VIF}\to1/\mathrm{VIF}_\infty$ and $W_{\rm eff}^{\rm AR(1)}/W=(1-\rho_1)/(1+\rho_1)$, so their ratio tends to $\kappa(L,s)$ in \eqref{eq:kappa}. For $L=60$, $s=5$ one has $K=11$, $\mathrm{VIF}_\infty=8.820$ and $\kappa=8.820\times(5/115)=0.383$; the other three cases are direct evaluations. $\square$

\subsection*{Proposition 3}
Let $T$ take values $t_1<t_2<\cdots$ with $p_j=P_0(T=t_j)>0$, $F_j=F(t_j)=\sum_{l\le j}p_l$ and $F_0=0$. Given $T=t_j$, $p^\ast=F_{j-1}+U\,p_j$ is uniform on $(F_{j-1},F_j]$. For any $\alpha\in(0,1)$, let $j(\alpha)=\min\{j:F_j\ge\alpha\}$. Then
\[
P(p^\ast\le\alpha)=\sum_{j<j(\alpha)}p_j+p_{j(\alpha)}\frac{\alpha-F_{j(\alpha)-1}}{p_{j(\alpha)}}=F_{j(\alpha)-1}+(\alpha-F_{j(\alpha)-1})=\alpha,
\]
so $p^\ast\sim\mathrm{Unif}(0,1)$. With $U$ independent across tests, the null $p^\ast$ are i.i.d.\ uniform, and BH at level $q$ controls the FDR at $\pi_0 q$ \cite{benjamini1995controlling}; the PRDS extension is in \cite{benjamini2001control}. For the parametric bootstrap, $F(t-)=G/(B+1)$ and $F(t)=(G+E+1)/(B+1)$ yield $p^\ast=(G+U(E+1))/(B+1)$. $\square$

"""

NOTATION = r"""\section{Notation and the randomization algorithm}
\label{app:notation}

Table~\ref{tab:notation} collects the symbols used throughout; the list below states the randomized $p$ value of Proposition~3 in the form implemented in \texttt{criteria.py}.

\begin{table}[H]
\centering
\caption{Symbols used in the paper.}
\label{tab:notation}
\small
\begin{tabular}{ll}
\toprule
Symbol & Meaning\\
\midrule
$W$ & number of windows (window statistics)\\
$L$, $s$ & window length and step (days); $s<L$ means overlap\\
$\theta_w$ & window statistic (monthly $IC$ or mean long--short return)\\
$K^+$ & number of windows with $\theta_w>0$\\
$\CWC^+$, $\CWC^{\mathrm{abs}}$ & one-sided and two-sided consistency\\
$c$, $k=\lceil cW\rceil$ & threshold and required sign count\\
$\rho_k$ & correlation of window statistics at lag $k$\\
$\mathrm{VIF}$, $W^{\star}_{\rm eff}$ & variance inflation factor and $W/\mathrm{VIF}$ (\eqref{eq:vif})\\
$W_{\rm eff}^{\rm AR(1)}$, $\kappa(L,s)$ & AR(1) plug-in and its overlap bias factor (Proposition~2)\\
$B$, $b$ & bootstrap draws (199) and block length ($\lceil W^{1/3}\rceil$)\\
$K$, $\pi_0$, $q$ & number of candidates, null proportion, BH level\\
$\delta$ & window-level effect $\mathbb{E}[\theta_w]/\mathrm{sd}(\theta_w)$\\
\bottomrule
\end{tabular}
\end{table}

\noindent\textbf{Randomized $p$ value (Proposition~3).} Given a statistic $t$, its null distribution $F$, and $U\sim\mathrm{Unif}(0,1)$:
\begin{enumerate}
\item compute $F(t-)=P_0(T<t)$ and $F(t)=P_0(T\le t)$; for the binomial tail of $K^+$ these are $F(t-)=P(\mathrm{Bin}(W,\frac12)>K^+)$ and $F(t)=P(\mathrm{Bin}(W,\frac12)\ge K^+)$;
\item draw $U$ and set $p^\ast=F(t-)+U[F(t)-F(t-)]$;
\item for the parametric bootstrap, replace $F(t-)$ and $F(t)$ by $G/(B+1)$ and $(G+E+1)/(B+1)$, where $G=\#\{T^\ast>t\}$ and $E=\#\{T^\ast=t\}$.
\end{enumerate}

"""

FACTORFULL_HEAD = r"""\section{Full factor-level results}
\label{app:factorfull}
Table~\ref{tab:factorfull} reports all 60 factors of the pre-registered top-1000 panel: mean monthly rank $IC$, Newey--West $t$ (lag 6), the full-sample sign share $\CWC^+_{\rm full}=K^+/179$, and the two-sided exact binomial $p$ value of that sign count. Families follow Appendix~\ref{app:factors}. These full-sample tests are descriptive; Section~\ref{sec:empirical} uses the eight 22-month blocks and the two-sided $\CWC^{\mathrm{abs}}$.

\begin{longtable}{@{}llcccc@{}}
\caption{All 60 factors, pre-registered top-1000 panel ($T=179$ monthly IC observations). $\CWC^+_{\rm full}$ is the share of positive-IC months; the last column is the two-sided exact binomial $p$ value of the sign count.}\label{tab:factorfull}\\
\toprule
Factor & Family & $\overline{IC}$ & NW $t$ & $\CWC^+_{\rm full}$ & two-sided $p$\\
\midrule
\endfirsthead
\toprule
Factor & Family & $\overline{IC}$ & NW $t$ & $\CWC^+_{\rm full}$ & two-sided $p$\\
\midrule
\endhead
\bottomrule
\endfoot
"""

FACTORFULL_TAIL = r"""\end{longtable}

"""


def replace_between(s, start, end, new, include_end=True):
    i = s.index(start)
    j = s.index(end, i + len(start))
    return s[:i] + new + (s[j:] if include_end else s[j:])


def factor_rows():
    import pandas as pd
    from scipy import stats as st
    df = pd.read_csv(os.path.join(HERE, "..", "03_结果", "empirical", "factor_summary.csv"),
                     dtype={"factor": str, "family": str})
    fam_en = {"动量趋势": "Momentum / trend", "反转与风险": "Reversal \\& risk",
              "流动性与量能": "Liquidity \\& volume", "振幅与形态": "Range \\& candlestick",
              "市场关联": "Market linkage"}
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
            fac, fam_en[r["family"]], float(r["mean_ic"]), float(r["nw_t"]),
            float(r["cwc_full"]), pstr))
    return "\n".join(rows) + "\n"


def main():
    fr = factor_rows()
    for fn in FILES:
        p = os.path.join(HERE, fn)
        s = io.open(p, encoding="utf-8").read()
        orig = s

        # abstract
        s = re.sub(r"\\begin\{abstract\}.*?\\end\{abstract\}",
                   lambda m: "\\begin{abstract}\n" + ABSTRACT.strip() + "\n\\end{abstract}",
                   s, count=1, flags=re.S)

        # intro & related work
        s = replace_between(s, r"\section{Introduction}", r"\section{Related Work}", INTRO)
        s = replace_between(s, r"\section{Related Work}",
                            r"\section{The Criterion, its Null Distribution and Corrections}", RELATED)

        # Proposition 2: insert before \subsection{Three corrections}
        anchor = r"\subsection{Three corrections}"
        assert s.count(anchor) == 1, fn
        s = s.replace(anchor, PROP2 + anchor)

        # Proposition 3: insert before \section{Simulation Design}
        anchor = r"\section{Simulation Design}"
        assert s.count(anchor) == 1, fn
        s = s.replace(anchor, PROP3 + anchor)

        # Simulation design: mention theory code unchanged; skip

        # Empirical "where every number lives": add gate utility source
        old = r"\texttt{empirical\_summary.json} / \texttt{empirical\_all\_summary.json} hold the aggregates quoted in the text (all files in \texttt{03\_结果/empirical/} of the repository)."
        new = old[:-1] + r" The pass-set overlap and the split-sample gate analysis of Section~\ref{sec:gate} are computed by \texttt{run\_gate\_utility.py} and stored in \texttt{gate\_overlap\_cells.csv}, \texttt{gate\_split\_factor.csv}, \texttt{gate\_split\_summary.csv} and \texttt{gate\_utility.json} in the same folder."
        assert old in s, fn
        s = s.replace(old, new)

        # Gate subsection before Discussion subsection
        anchor = r"\subsection{Discussion}"
        assert s.count(anchor) == 1, fn
        s = s.replace(anchor, GATE + anchor)

        # Discussion section replacement
        s = replace_between(s, r"\section{Discussion, Limitations and Practical Guidance}",
                            r"\section{Conclusion}", DISCUSSION)

        # Conclusion: add gate sentence
        old = r"and prefer mean-based tests that are more robust to dependence over sign-count rules."
        new = old + r" Nor does a calibrated gate add selection value beyond the screening estimate: once screening $|\overline{IC}|$ is controlled for, passing it carries no incremental out-of-sample information (Section~\ref{sec:gate})."
        assert old in s, fn
        s = s.replace(old, new)

        # Appendix proofs replacement
        s = replace_between(s, r"\section{Proof of Proposition~1}",
                            r"\section{Pilot versus Full-Grid Results}", PROOFS)

        # Insert notation appendix before Factor Definitions
        anchor = r"\section{Factor Definitions}\label{app:factors}"
        assert s.count(anchor) == 1, fn
        s = s.replace(anchor, NOTATION + anchor)

        # Insert full factor table appendix before Reproducibility
        anchor = r"\section{Reproducibility}"
        assert s.count(anchor) == 1, fn
        s = s.replace(anchor, FACTORFULL_HEAD + fr + FACTORFULL_TAIL + anchor)

        # Reproducibility note: gate utility + appendix description
        old = r"Environment: Python 3.13, numpy 2.6, scipy 1.18, pandas 3.1, matplotlib 3.11 (see \texttt{requirements.txt})."
        new = r"The split-sample gate analysis of Section~\ref{sec:gate} is reproduced by \texttt{02\_代码/empirical/run\_gate\_utility.py} from the two block files; the notation and randomization material is in Appendix~\ref{app:notation} and the full factor-level table in Appendix~\ref{app:factorfull}. " + old
        assert old in s, fn
        s = s.replace(old, new)

        # date for generic draft
        s = s.replace(r"\date{December 31, 2026}", r"\date{January 1, 2027}")

        assert s != orig
        io.open(p, "w", encoding="utf-8", newline="\n").write(s)
        print("patched", fn, len(s))


if __name__ == "__main__":
    main()
