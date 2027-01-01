# -*- coding: utf-8 -*-
"""Layout fixes after v10 expansion: shrink wide tables, split wide equations,
allow breaks in long filenames, trim long inline lists."""
import io, os

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["paper_zh.tex"]


def sub(s, old, new, required=False):
    if old in s:
        return s.replace(old, new)
    if required:
        raise AssertionError("not found: " + old[:80])
    print("  skip:", old[:70].replace("\n", " "))
    return s


for fn in FILES:
    p = os.path.join(HERE, fn)
    s = io.open(p, encoding="utf-8").read()
    en = fn != "paper_zh.tex"
    print("==", fn)

    # --- tab:corr (all files)
    s = sub(s, "\\label{tab:corr}\n\\small\n\\begin{tabular}{lcccccc}",
            "\\label{tab:corr}\n\\footnotesize\n\\setlength{\\tabcolsep}{3.5pt}\n\\begin{tabular}{lcccccc}",
            required=True)
    if en:
        s = sub(s, "Setting & Exact binomial & $W_{\\rm eff}$ & $W_{\\rm eff}$ rand. & AR(1) boot (conservative) & AR(1) boot mid-p & Block boot\\\\",
                "Setting & Exact binomial & $W_{\\rm eff}$ & $W_{\\rm eff}$ rand. & AR(1) boot & AR(1) mid-$p$ & Block boot\\\\")
    else:
        s = sub(s, "设定 & 精确二项 & $W_{\\rm eff}$ & $W_{\\rm eff}$ 随机化 & AR(1) 自助（保守） & AR(1) 自助 mid-p & 循环块自助\\\\",
                "设定 & 精确二项 & $W_{\\rm eff}$ & $W_{\\rm eff}$ 随机化 & AR(1) 自助 & AR(1) mid-$p$ & 循环块自助\\\\")

    if fn == "paper_en_csda.tex":
        # tab:empcorr
        s = sub(s, "\\label{tab:empcorr}\n\\small\n\\begin{tabular}{lccccc}",
                "\\label{tab:empcorr}\n\\footnotesize\n\\setlength{\\tabcolsep}{3.5pt}\n\\begin{tabular}{lccccc}",
                required=True)
        # tab:mix
        s = sub(s, "\\label{tab:mix}\n\\small\n\\setlength{\\tabcolsep}{4pt}",
                "\\label{tab:mix}\n\\footnotesize\n\\setlength{\\tabcolsep}{2.8pt}",
                required=True)
        # tab:cscv
        s = sub(s, "\\label{tab:cscv}\n\\small\n\\begin{tabular}{lcccc}",
                "\\label{tab:cscv}\n\\footnotesize\n\\setlength{\\tabcolsep}{4pt}\n\\begin{tabular}{lcccc}",
                required=True)
        # tab:robust
        s = sub(s, "\\label{tab:robust}\n\\small\n\\begin{tabular}{lcccc}",
                "\\label{tab:robust}\n\\footnotesize\n\\setlength{\\tabcolsep}{2.6pt}\n\\begin{tabular}{lcccc}",
                required=True)
        for a, b in [("BH rejected, exact binomial", "BH rej., exact binomial"),
                     ("BH rejected, block bootstrap", "BH rej., block boot."),
                     ("BH rejected, $W_{\\rm eff}$", "BH rej., $W_{\\rm eff}$"),
                     ("BH rejected, $t$", "BH rej., $t$"),
                     ("$p<0.05$, block bootstrap", "$p<0.05$, block boot."),
                     (" & $W{=}22$, top-1000 & $W{=}22$, full A &", " & $W{=}22$ top-1000 & $W{=}22$ full A &")]:
            if a in s:
                s = s.replace(a, b)
        # eq (1) split in CSDA only
        old = r"""\begin{equation}
\CWC^{+}=\frac{1}{W}\sum_{w=1}^{W}\mathbf{1}\{\theta_w>0\},\qquad
\CWC^{\mathrm{abs}}=\frac{\max\{K^+,W-K^+\}}{W},\quad K^+=\sum_w\mathbf{1}\{\theta_w>0\}.
\end{equation}"""
        new = r"""\begin{equation}
\begin{aligned}
\CWC^{+}&=\frac{1}{W}\sum_{w=1}^{W}\mathbf{1}\{\theta_w>0\},\\
\CWC^{\mathrm{abs}}&=\frac{\max\{K^+,W-K^+\}}{W},\qquad K^+=\sum_w\mathbf{1}\{\theta_w>0\}.
\end{aligned}
\end{equation}"""
        s = sub(s, old, new, required=True)

    # --- eq:vif: two-line in both EN drafts
    if en:
        old = r"""\begin{equation}
\mathrm{VIF}=4W\,\mathrm{Var}(\CWC^{+})=1+\frac{4}{\pi W}\sum_{k=1}^{W-1}(W-k)\arcsin(\rho_k),\qquad W^{\star}_{\rm eff}=W/\mathrm{VIF},
\label{eq:vif}
\end{equation}"""
        new = r"""\begin{equation}
\begin{aligned}
\mathrm{VIF}&=4W\,\mathrm{Var}(\CWC^{+})=1+\frac{4}{\pi W}\sum_{k=1}^{W-1}(W-k)\arcsin(\rho_k),\\
W^{\star}_{\rm eff}&=W/\mathrm{VIF},
\end{aligned}
\label{eq:vif}
\end{equation}"""
        s = sub(s, old, new, required=True)

    # --- mixture criteria sentence
    if en:
        old = r"The mixture compares eleven criteria: $\CWC$ thresholds $c\in\{0.60,0.70,0.75,0.80,0.85,0.90\}$; BH on exact binomial $p$; BH on $W_{\rm eff}$ $p$; BH on randomized $W_{\rm eff}$ $p$; BH on AR(1)-bootstrap $p$ (conservative); BH on AR(1)-bootstrap mid-$p$; BH on randomized AR(1)-bootstrap $p$; BH on block-bootstrap $p$; raw pooled $t$ at $p<0.05$; BH on $t$ ($q=0.10$); and $t>3$. BH always uses $q=0.10$."
        new = r"The mixture compares eleven criteria: six consistency thresholds $c$ from 0.60 to 0.90 in steps of 0.05; BH ($q=0.10$) applied to the exact binomial, $W_{\rm eff}$, randomized $W_{\rm eff}$, conservative, mid-$p$ and randomized AR(1)-bootstrap, block-bootstrap and pooled-$t$ $p$ values; raw pooled $t$ at $p<0.05$; and $t>3$."
        s = sub(s, old, new, required=True)
    else:
        old = r"混合设定下比较十一种判据：一致率 $c\in\{0.60,0.70,0.75,0.80,0.85,0.90\}$；二项精确 $p$ 的 BH；$W_{\rm eff}$ 的 BH；$W_{\rm eff}$ 随机化的 BH；AR(1) 自助（保守版）的 BH；AR(1) 自助 mid-p 的 BH；AR(1) 自助随机化的 BH；块自助的 BH；池化 $t$ 原始 $p<0.05$；$t$ 的 BH（$q=0.10$）；$t>3$。BH 一律取 $q=0.10$。CSCV/PBO 对照另设 $S=8$、$T=176$、$K=100$、300 次重复（§5.5）。"
        new = r"混合设定下比较十一种判据：一致率阈值 $c$ 取 0.60 至 0.90（步长 0.05）共六个；对精确二项、$W_{\rm eff}$、随机化 $W_{\rm eff}$、保守/mid-$p$/随机化 AR(1) 自助、块自助与池化 $t$ 的 $p$ 值做 BH（$q=0.10$）；池化 $t$ 原始 $p<0.05$；$t>3$。CSCV/PBO 对照另设 $S=8$、$T=176$、$K=100$、300 次重复（§5.5）。"
        s = sub(s, old, new, required=True)

    # --- gate source sentence: shorten (all files with corresponding text)
    if en:
        old = r"stored in \texttt{gate\_overlap\_cells.csv}, \texttt{gate\_split\_factor.csv}, \texttt{gate\_split\_summary.csv} and \texttt{gate\_utility.json} in the same folder."
        new = r"stored as \texttt{gate\_*.csv} and \texttt{gate\_utility.json} in the same folder."
        s = sub(s, old, new, required=True)
    else:
        old = r"结果存于同一目录的 \texttt{gate\_overlap\_cells.csv}、\texttt{gate\_split\_factor.csv}、\texttt{gate\_split\_summary.csv} 与 \texttt{gate\_utility.json}。"
        new = r"结果存于同一目录的 \texttt{gate\_*.csv} 与 \texttt{gate\_utility.json}。"
        s = sub(s, old, new, required=True)

    # --- Prop 2 proof display split
    old = r"""\[
\mathrm{VIF}=1+\frac{4}{\pi}\sum_{k=1}^{K}\Big(1-\frac{k}{W}\Big)\arcsin(\rho_k)\;\xrightarrow[W\to\infty]{}\;1+\frac{4}{\pi}\sum_{k=1}^{K}\arcsin(\rho_k)=\mathrm{VIF}_\infty(L,s).
\]"""
    new = r"""\[
\begin{aligned}
\mathrm{VIF}&=1+\frac{4}{\pi}\sum_{k=1}^{K}\Big(1-\frac{k}{W}\Big)\arcsin(\rho_k)\\
&\xrightarrow[W\to\infty]{}\;1+\frac{4}{\pi}\sum_{k=1}^{K}\arcsin(\rho_k)=\mathrm{VIF}_\infty(L,s).
\end{aligned}
\]"""
    s = sub(s, old, new, required=True)

    # --- gate table: shrink in EN drafts
    if en:
        s = sub(s, "\\label{tab:gate}\n\\small\n\\begin{tabular}{lcccccc}",
                "\\label{tab:gate}\n\\footnotesize\n\\setlength{\\tabcolsep}{3pt}\n\\begin{tabular}{lcccccc}",
                required=(fn == "paper_en_csda.tex"))
        # checklist table (CSDA only had it before? both EN have it)
        s = sub(s, "\\label{tab:checklist}\n\\small\n\\begin{tabular}{p{0.16\\textwidth}p{0.44\\textwidth}p{0.32\\textwidth}}",
                "\\label{tab:checklist}\n\\footnotesize\n\\setlength{\\tabcolsep}{4pt}\n\\begin{tabular}{p{0.15\\textwidth}p{0.44\\textwidth}p{0.32\\textwidth}}",
                required=(fn == "paper_en_csda.tex"))
        # factorfull: shrunk + short family labels
        s = sub(s, "\\begin{longtable}{@{}llcccc@{}}",
                "\\footnotesize\\setlength{\\tabcolsep}{4pt}\n\\begin{longtable}{@{}llcccc@{}}")
        for a, b in [("Momentum / trend", "Momentum"), ("Reversal \\& risk", "Reversal"),
                     ("Liquidity \\& volume", "Liquidity"), ("Range \\& candlestick", "Range"),
                     ("Market linkage", "Market")]:
            s = s.replace(a, b)
        # gate table header shortened
        s = s.replace("Criterion & Pass $k/60$ & OOS pass & OOS fail & Diff & Perm.\\ $p$ & $\\gamma$ (HC1 $t$)\\\\",
                      "Criterion & Pass & OOS pass & OOS fail & Diff & $p_{\\rm perm}$ & $\\gamma$ ($t$)\\\\")

    # --- sloppypar around the deviations paragraph & data availability & where-numbers-live
    if en:
        s = sub(s, r"\paragraph{Deviations from the pre-registration.}",
                "\\begin{sloppypar}\n\\paragraph{Deviations from the pre-registration.}", required=True)
        # close sloppypar right before Conclusion
        s = sub(s, "\\section{Conclusion}", "\\end{sloppypar}\n\n\\section{Conclusion}", required=True)
        # data availability paragraph (CSDA only; the generic draft has none)
        if "\\section*{Data availability}" in s:
            s = sub(s, "\\section*{Data availability}\n", "\\section*{Data availability}\n\\begin{sloppypar}\n", required=True)
            s = sub(s, "\n\\bibliographystyle{elsarticle-num}",
                    "\n\\end{sloppypar}\n\\bibliographystyle{elsarticle-num}", required=True)
    else:
        s = sub(s, r"\paragraph{对预注册的偏离。}", "\\begin{sloppypar}\n\\paragraph{对预注册的偏离。}", required=True)
        s = sub(s, "\\section{结论}", "\\end{sloppypar}\n\n\\section{结论}", required=True)
        s = sub(s, r"\paragraph{每个数字在哪里。}", "\\begin{sloppypar}\n\\paragraph{每个数字在哪里。}", required=True)
        # close before next subsection
        i = s.index("\\subsection{因子层的 IC 序列}")
        s = s[:i] + "\\end{sloppypar}\n\n" + s[i:]

    io.open(p, "w", encoding="utf-8", newline="\n").write(s)
    print("  wrote", fn, len(s))
