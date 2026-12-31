# -*- coding: utf-8 -*-
"""patch_papers_v3.py — 把 Proposition 1（解析零方差）、图 7、以及 §5.2/§5.3 的两段说明写入中英文稿。"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def sub_once(s, old, new, name):
    assert s.count(old) == 1, 'anchor %s: count=%d in %s' % (old[:50], s.count(old), name)
    return s.replace(old, new)


EN_PROP = r"""
\subsection{An analytic null variance for dependent windows}
\label{sec:prop}

The binomial null of Section~\ref{sec:method} assumes independent window signs. With correlated windows the variance of $\CWC^+$ is still available in closed form, because the sign of a centred Gaussian vector has a known pair probability.

\medskip
\noindent\textbf{Proposition 1.} Let $\theta_1,\dots,\theta_W$ be jointly Gaussian with zero mean, equal variance and $\mathrm{Corr}(\theta_w,\theta_{w+k})=\rho_k$ for $k=1,\dots,W-1$. Then under $H_0$
\begin{equation}
\mathrm{Var}(\CWC^{+})=\frac{1}{4W}\left[1+\frac{4}{\pi W}\sum_{k=1}^{W-1}(W-k)\arcsin(\rho_k)\right].
\label{eq:var}
\end{equation}
\medskip

\noindent The proof (Appendix~\ref{app:proof}) uses only $\mathbb{E}[s_ws_{w+k}]=(2/\pi)\arcsin(\rho_k)$ for $s_w=\mathrm{sign}(\theta_w)$, Sheppard's sign-correlation identity \cite{sheppard1899application}. Two limits check the formula: $\rho_k=0$ returns the binomial variance $1/(4W)$; $\rho_k\equiv1$ returns $1/4$, the variance of a fair coin. It is convenient to rewrite \eqref{eq:var} as a variance-inflation factor and an equivalent number of windows,
\begin{equation}
\mathrm{VIF}=4W\,\mathrm{Var}(\CWC^{+})=1+\frac{4}{\pi W}\sum_{k=1}^{W-1}(W-k)\arcsin(\rho_k),\qquad W^{\star}_{\rm eff}=W/\mathrm{VIF},
\label{eq:vif}
\end{equation}
where $W^{\star}_{\rm eff}$ is the number of independent windows that would produce the same null variance. Both quantities are driven by the whole sequence $(\rho_k)$. For rolling windows built from i.i.d.\ daily returns, windows $k$ steps apart share $\max\{L-ks,0\}$ days and nothing more, so $\rho_k=\max\{1-ks/L,0\}$; for a window-level AR(1), $\rho_k=\rho^k$. Two consequences matter in practice. First, the same lag-one correlation can hide very different long-run structure: $s=5$ ($\rho_1=0.917$) gives $\mathrm{sd}=0.289$, whereas an AR(1) with $\rho=0.917$ gives $0.326$, because overlap correlations vanish once $ks\ge L$ (lag 12 at $s=5$) while AR(1) correlations never vanish. Second, plugging $\rho_1$ into $W_{\rm eff}=W(1-\rho)/(1+\rho)$ assumes the AR(1) structure; at $s=5$ it returns $0.96$ against $W^{\star}_{\rm eff}=2.99$ from \eqref{eq:vif}, i.e.\ the AR(1) route over-corrects overlapping windows. Section~\ref{sec:results} validates \eqref{eq:var} against the simulation (Figure~\ref{fig:fig7}) and uses it to explain the size inflation of Table~\ref{tab:size22}.
"""

ZH_PROP = r"""
\subsection{依赖下零方差的解析式}
\label{sec:prop}

\S\ref{sec:method} 的二项零分布假定窗口符号独立。窗口相关时 $\CWC^+$ 的方差仍可闭式得到——中心化高斯向量取符号后的两两联合概率是已知的。

\medskip
\noindent\textbf{命题 1.} 设 $\theta_1,\dots,\theta_W$ 联合高斯、均值 0、方差相等，且 $\mathrm{Corr}(\theta_w,\theta_{w+k})=\rho_k$（$k=1,\dots,W-1$）。则在 $H_0$ 下
\begin{equation}
\mathrm{Var}(\CWC^{+})=\frac{1}{4W}\left[1+\frac{4}{\pi W}\sum_{k=1}^{W-1}(W-k)\arcsin(\rho_k)\right].
\label{eq:var}
\end{equation}
\medskip

\noindent 证明见附录~\ref{app:proof}，只用到 $\mathbb{E}[s_ws_{w+k}]=(2/\pi)\arcsin(\rho_k)$（$s_w=\mathrm{sign}(\theta_w)$；Sheppard 的符号相关公式 \cite{sheppard1899application}）。两个极限可作校验：$\rho_k=0$ 退回二项方差 $1/(4W)$；$\rho_k\equiv1$ 退回 $1/4$（公平硬币的方差）。把 \eqref{eq:var} 改写成方差膨胀因子与等价窗口数更便于使用：
\begin{equation}
\mathrm{VIF}=4W\,\mathrm{Var}(\CWC^{+})=1+\frac{4}{\pi W}\sum_{k=1}^{W-1}(W-k)\arcsin(\rho_k),\qquad W^{\star}_{\rm eff}=W/\mathrm{VIF},
\label{eq:vif}
\end{equation}
其中 $W^{\star}_{\rm eff}$ 表示“与依赖数据有相同零方差”的独立窗口数。两者都由整条相关序列 $(\rho_k)$ 决定。对由独立同分布日收益构成的滚动窗口，相隔 $k$ 步的两个窗口只共享 $\max\{L-ks,0\}$ 天，故 $\rho_k=\max\{1-ks/L,0\}$；对窗口层面 AR(1)，$\rho_k=\rho^k$。两条推论对实务有意义：其一，同一阶相关可以对应完全不同的长程结构——$s=5$（$\rho_1=0.917$）给出 $\mathrm{sd}=0.289$，而 $\rho=0.917$ 的 AR(1) 给出 $0.326$，因为重叠相关在 $ks\ge L$ 后（$s=5$ 时第 12 阶）归零，而 AR(1) 相关永不归零；其二，把 $\rho_1$ 直接代入 $W_{\rm eff}=W(1-\rho)/(1+\rho)$ 等于假定 AR(1) 结构，$s=5$ 时它给出 $0.96$，而 \eqref{eq:vif} 给出 $W^{\star}_{\rm eff}=2.99$，即 AR(1) 路线对重叠窗口过度修正。\S\ref{sec:results} 用模拟校验 \eqref{eq:var}（图~\ref{fig:fig7}），并据此解释表~\ref{tab:size22} 的膨胀。
"""

EN_FIG7 = r"""
\begin{figure}[H]
\centering
\includegraphics[width=0.95\textwidth]{fig7_theory.pdf}
\caption{Validation of Proposition~1 at $W=22$. Points: simulated standard deviation of $\CWC^+$ (50{,}000 replications); lines: the closed form \eqref{eq:var}. (a) AR(1) family $\rho_k=\rho^k$; (b) rolling windows $\rho_k=\max\{1-ks/L,0\}$ ($L=60$) against the AR(1) curve evaluated at the same $\rho_1$ (dashed): the two coincide only as $s\to1$. The Monte Carlo standard error of each point is below $0.0005$.}
\label{fig:fig7}
\end{figure}
"""

ZH_FIG7 = r"""
\begin{figure}[H]
\centering
\includegraphics[width=0.95\textwidth]{fig7_theory.pdf}
\caption{命题 1 的模拟校验（$W=22$）。点为 $\CWC^+$ 的模拟标准差（50{,}000 次重复），线为闭式 \eqref{eq:var}。(a) AR(1) 族 $\rho_k=\rho^k$；(b) 滚动窗口族 $\rho_k=\max\{1-ks/L,0\}$（$L=60$），虚线为把同一 $\rho_1$ 代入 AR(1) 的结果：两者只在 $s\to1$ 时重合。每个点的蒙特卡洛标准误小于 $0.0005$。}
\label{fig:fig7}
\end{figure}
"""

EN_VALID = r"""
Proposition~1 reproduces this picture without any simulation. Figure~\ref{fig:fig7} compares \eqref{eq:var} with the standard deviation of $\CWC^+$ over 50{,}000 replications in twelve settings at $W=22$ (both dependence families, $t_5$, GARCH, and the cross terms) and in a sweep over $W\in\{12,22,36,52\}$ at AR(1) $\rho=0.6$ and $s=5$: the analytic value is within 0.5\% of the simulated one everywhere (simulated/analytic ratios 0.996--1.003, against a Monte Carlo standard error of the simulated standard deviation of at most 0.0005), including the elliptical $t_5$ data, for which the sign identity is exact; GARCH deviates by 0.4\%, as the formula presumes an elliptical copula. The magnitude of the inflation also follows from \eqref{eq:var}: at $s=5$ the standard deviation rises 2.71-fold ($\mathrm{VIF}=7.35$, $W^{\star}_{\rm eff}=3.0$), so the 80\% line, which lies 2.99 standard deviations above $1/2$ under independence, lies only 1.10 above it at $s=5$; a normal approximation to \eqref{eq:var} then gives $P(\CWC^+\ge0.818)\approx0.136$ against 0.190 simulated (the lattice $\{0,1/22,\dots\}$ adds mass at $18/22$). The 87.6-fold size inflation of Table~\ref{tab:size22} therefore needs no mechanism beyond the variance of the window signs.
"""

ZH_VALID = r"""
命题 1 不需要任何模拟就能复现这一图景。图~\ref{fig:fig7} 把 \eqref{eq:var} 与 $W=22$ 下 50{,}000 次重复的 $\CWC^+$ 标准差逐设定对照（十二个设定：两类依赖结构、$t_5$、GARCH 及其交叉；另加 AR(1) $\rho=0.6$ 与 $s=5$ 下 $W\in\{12,22,36,52\}$ 的扫描）：解析值与模拟值相差均在 0.5\% 以内（模拟/解析比 0.996--1.003，而模拟标准差的蒙特卡洛标准误至多 0.0005），包括椭圆分布 $t_5$（符号恒等式对其精确成立）；GARCH 偏离 0.4\%，因为公式预设椭圆 copula。膨胀的量级同样由 \eqref{eq:var} 给出：$s=5$ 时标准差升到 2.71 倍（$\mathrm{VIF}=7.35$，$W^{\star}_{\rm eff}=3.0$），于是 80\% 这条线在独立零分布下位于 $1/2$ 之上 2.99 个标准差，在 $s=5$ 下只位于 1.10 个标准差；用正态近似代入 \eqref{eq:var} 得 $P(\CWC^+\ge0.818)\approx0.136$，模拟为 0.190（格点 $\{0,1/22,\dots\}$ 在 $18/22$ 处加了质量）。表~\ref{tab:size22} 的 87.6 倍膨胀不需要方差之外的机制。
"""

EN_WEFF = r""" For overlapping windows the plug-in is also biased by construction: by \eqref{eq:vif} the variance-consistent count at $s=5$ is $W^{\star}_{\rm eff}=3.0$, against $0.96$ from the AR(1) formula---which is why $W_{\rm eff}$ is conservative there (0.041) instead of anti-conservative."""

ZH_WEFF = r"""重叠窗口下这一代入还有构造性偏差：由 \eqref{eq:vif}，$s=5$ 时与方差一致的有效窗口数是 $W^{\star}_{\rm eff}=3.0$，而 AR(1) 公式给出 $0.96$——这正是 \eqref{eq:vif} 那种“过度修正”导致 $W_{\rm eff}$ 在 $s=5$ 下偏保守（0.041）而非膨胀的原因。"""

EN_PROOF = r"""\section{Proof of Proposition~1}
\label{app:proof}

Write $\CWC^+=\frac12+\frac{1}{2W}\sum_{w=1}^W s_w$ with $s_w=\mathrm{sign}(\theta_w)$. Then
$\mathrm{Var}(\CWC^+)=\frac{1}{4W^2}\sum_{w,w'}\mathbb{E}[s_ws_{w'}]$, and with $\mathbb{E}s_w^2=1$ and stationarity $g_k=\mathbb{E}[s_ws_{w+k}]$,
$\sum_{w,w'}\mathbb{E}[s_ws_{w'}]=W+2\sum_{k=1}^{W-1}(W-k)g_k$.
For a pair of centred Gaussian variables $(X,Y)$ with correlation $\rho$, write $X=U$ and $Y=\rho U+\sqrt{1-\rho^2}\,V$ with independent standard normals $U,V$. The signs agree unless $U$ and $Y$ have opposite signs; the orthant probability of a bivariate normal gives $P(X>0,Y>0)=\frac14+\frac{1}{2\pi}\arcsin\rho$, hence $P(\mathrm{sign}\,X=\mathrm{sign}\,Y)=\frac12+\frac{1}{\pi}\arcsin\rho$ and $g(\rho)=2P(\text{agree})-1=\frac{2}{\pi}\arcsin\rho$ \cite{sheppard1899application}. Substituting $g_k=(2/\pi)\arcsin(\rho_k)$ and dividing by $4W^2$ gives \eqref{eq:var}. $\square$

\section{Pilot versus Full-Grid Results}"""

ZH_PROOF = r"""\section{命题 1 的证明}
\label{app:proof}

记 $\CWC^+=\frac12+\frac{1}{2W}\sum_{w=1}^W s_w$，$s_w=\mathrm{sign}(\theta_w)$，则
$\mathrm{Var}(\CWC^+)=\frac{1}{4W^2}\sum_{w,w'}\mathbb{E}[s_ws_{w'}]$；由 $\mathbb{E}s_w^2=1$ 与平稳性 $g_k=\mathbb{E}[s_ws_{w+k}]$ 得
$\sum_{w,w'}\mathbb{E}[s_ws_{w'}]=W+2\sum_{k=1}^{W-1}(W-k)g_k$。
对相关为 $\rho$ 的中心化高斯变量对 $(X,Y)$，写 $X=U$、$Y=\rho U+\sqrt{1-\rho^2}V$（$U,V$ 独立标准正态）。二项正态的象限概率给出 $P(X>0,Y>0)=\frac14+\frac{1}{2\pi}\arcsin\rho$，故 $P(\mathrm{sign}X=\mathrm{sign}Y)=\frac12+\frac{1}{\pi}\arcsin\rho$，$g(\rho)=2P(\text{同号})-1=\frac{2}{\pi}\arcsin\rho$ \cite{sheppard1899application}。代入 $g_k=(2/\pi)\arcsin(\rho_k)$ 再除以 $4W^2$ 即得 \eqref{eq:var}。$\square$

\section{Pilot 与正式结果的对照}"""


def patch_en(fn):
    s = open(os.path.join(HERE, fn), encoding='utf-8').read()
    if 'Proposition~1' in s:
        print('already patched', fn); return
    # abstract
    s = sub_once(s,
        'We derive the exact binomial null distribution of CWC, use 20{,}000 Monte Carlo replications',
        'We derive the exact binomial null distribution of CWC and a closed-form null variance for correlated Gaussian windows (Proposition~1), use 20{,}000 Monte Carlo replications',
        fn)
    # proposition after the W_eff=0.95 sentence
    anchor = "For $s=5$, $L=60$ ($\\rho=0.917$), $W_{\\rm eff}\\approx0.95$: 22 windows contain about as much information as a single window.\n"
    s = sub_once(s, anchor, anchor + EN_PROP, fn)
    # figure 7 after fig6
    anchor = "\\label{fig:fig6}\n\\end{figure}\n"
    s = sub_once(s, anchor, anchor + EN_FIG7, fn)
    # validation paragraph in 5.2
    anchor = "The 87.6-fold size inflation of Table~\\ref{tab:size22} therefore needs no mechanism beyond the variance of the window signs."  # not present yet
    # actual anchor: end of table 2 paragraph
    anchor2 = "0.072 at $W=52$, $s=5$, i.e.\\ $1.6\\times10^{4}$ times nominal).\n"
    s = sub_once(s, anchor2, anchor2 + EN_VALID, fn)
    # weff note in 5.3: after "(Section~\ref{sec:fdrtpr})."
    anchor3 = "rounding $W_{\\rm eff}$ down to 1--2 produces discrete $p$ values that make BH explode (Section~\\ref{sec:fdrtpr})."
    s = sub_once(s, anchor3, anchor3 + EN_WEFF, fn)
    # proof + appendix anchor
    s = sub_once(s, "\\appendix\n\\section{Pilot versus Full-Grid Results}", "\\appendix\n" + EN_PROOF, fn)
    open(os.path.join(HERE, fn), 'w', encoding='utf-8').write(s)
    print('patched', fn)


def patch_zh(fn):
    s = open(os.path.join(HERE, fn), encoding='utf-8').read()
    if '命题 1' in s:
        print('already patched', fn); return
    s = sub_once(s,
        '本文先给出 CWC 在零假设下的精确二项零分布，再用 20{,}000 次蒙特卡洛模拟',
        '本文先给出 CWC 在零假设下的精确二项零分布与相关高斯窗口下的零方差闭式（命题 1），再用 20{,}000 次蒙特卡洛模拟',
        fn)
    anchor = "当 $s=5,L=60$（$\\rho=0.917$）时 $W_{\\rm eff}\\approx0.95$：22 个窗口几乎只等于 1 个窗口的信息。\n"
    s = sub_once(s, anchor, anchor + ZH_PROP, fn)
    anchor = "\\label{fig:fig6}\n\\end{figure}\n"
    s = sub_once(s, anchor, anchor + ZH_FIG7, fn)
    anchor2 = "即名义的 $1.6\\times10^{4}$ 倍）。\n"
    s = sub_once(s, anchor2, anchor2 + ZH_VALID, fn)
    anchor3 = "（见 \\ref{sec:fdrtpr} 节）。"
    s = sub_once(s, anchor3, anchor3 + ZH_WEFF, fn)
    s = sub_once(s, "\\appendix\n\\section{Pilot 与正式结果的对照}", "\\appendix\n" + ZH_PROOF, fn)
    open(os.path.join(HERE, fn), 'w', encoding='utf-8').write(s)
    print('patched', fn)


if __name__ == '__main__':
    patch_en('paper_en.tex')
    patch_en('paper_en_csda.tex')
    patch_zh('paper_zh.tex')
