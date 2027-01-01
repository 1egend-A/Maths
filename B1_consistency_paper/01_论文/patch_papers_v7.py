# -*- coding: utf-8 -*-
"""
patch_papers_v7.py — 排版优化（依据第二大脑 skill：math-typesetting + text-layout）
math-typesetting（R2 同一符号同一写法）：c^\\ast→c^*、k^\\ast→k^* 全稿统一。
text-layout（R1 编号条目逐行）：六处"挤成一段"的编号内容改为 enumerate/itemize：
  贡献 / 局限 / 给实践者的规则 / 三条读法 / CSCV 结果有三点 / 依赖来源；
  中文讨论段 (1)(2)(3) 一并拆行。摘要与引言三个研究问题的行内轻枚举按 R5 保留。
"""
FILES = ['paper_zh.tex', 'paper_en.tex', 'paper_en_csda.tex']
BASE = r'D:/HuaweiMoveData/Users/26313/Desktop/workbuddy论文撰写/01_论文'
import os

misses = []


def sub(fn, old, new):
    s = open(os.path.join(BASE, fn), encoding='utf-8').read()
    n = s.count(old)
    if n != 1:
        misses.append('%s x%d: %r...' % (fn, n, old[:60]))
        return
    s = s.replace(old, new)
    open(os.path.join(BASE, fn), 'w', encoding='utf-8').write(s)


def sub_maybe(fn, old, new):
    """apply only if present"""
    s = open(os.path.join(BASE, fn), encoding='utf-8').read()
    if old in s:
        sub(fn, old, new)


# ---------------------------------------------------------------- 0) math unify (all files)
for fn in FILES:
    s = open(os.path.join(BASE, fn), encoding='utf-8').read()
    n1, n2 = s.count('c^\\ast'), s.count('k^\\ast')
    s = s.replace('c^\\ast', 'c^*').replace('k^\\ast', 'k^*')
    open(os.path.join(BASE, fn), 'w', encoding='utf-8').write(s)
    print(fn, 'math unify: c^%d k^%d' % (n1, n2))

# ---------------------------------------------------------------- EN texts
EN = {}

EN['contrib_new'] = (
    "\\paragraph{Contributions.} Our contributions are threefold.\n\\begin{enumerate}\n"
    "\\item An exact null distribution and a systematic evaluation of dependence corrections: we show that a binomial-calibrated threshold is not portable across $W$, and quantify size inflation from overlapping windows and AR(1) persistence (up to 174-fold), while identifying where $W_{\\rm eff}$ and the AR(1) bootstrap do and do not work.\n"
    "\\item Calibration curves mapping the threshold $c$ to (FDR, TPR), and a head-to-head comparison of eleven criteria on the same DGP.\n"
    "\\item An empirical study with 60 A-share factors $\\times$ 8 windows (480 cells) in the pre-registered top-1000 pool: no cell passes the 80\\% rule, against 2.08 expected under the two-sided binomial null, and no criterion survives BH adjustment; a full-share replication (4{,}574 stocks; Section~\\ref{sec:robust}) shows stronger signals and 22 naive BH discoveries, none of which survives the dependence-robust $p$ values---at the 22-month granularity the rule is powerless in either direction.\n"
    "\\end{enumerate}")

EN['contrib_old'] = (
    "\\paragraph{Contributions.} (1) An exact null distribution and a systematic evaluation of dependence corrections: we show that a binomial-calibrated threshold is not portable across $W$, and quantify size inflation from overlapping windows and AR(1) persistence (up to 174-fold), while identifying where $W_{\\rm eff}$ and the AR(1) bootstrap do and do not work. (2) Calibration curves mapping the threshold $c$ to (FDR, TPR), and a head-to-head comparison of eleven criteria on the same DGP. (3) An empirical study with 60 A-share factors $\\times$ 8 windows (480 cells) in the pre-registered top-1000 pool: no cell passes the 80\\% rule, against 2.08 expected under the two-sided binomial null, and no criterion survives BH adjustment; a full-share replication (4{,}574 stocks; Section~\\ref{sec:robust}) shows stronger signals and 22 naive BH discoveries, none of which survives the dependence-robust $p$ values---at the 22-month granularity the rule is powerless in either direction.")

EN['limit_old'] = (
    "\\paragraph{Limitations.} (1) Simulations cover $W\\le52$, a single window length $L=60$ and Gaussian AR(1)/GARCH dependence; real dependence may be richer (breaks, regimes), but the direction is unchanged. (2) The empirical pool---currently listed, top 1{,}000 by float capitalisation, no ST exclusion, 985 usable---carries survivorship and selection bias, and includes price--volume factors only. (3) The empirical part uses $\\CWC^{\\mathrm{abs}}$ rather than $\\CWC^{+}$; the two nulls differ by a factor of two and conclusions are unchanged. (4) We make no claim about how widespread the consistency heuristic is in the literature; it is an internal protocol whose statistical properties we study.")

EN['limit_new'] = (
    "\\paragraph{Limitations.}\n\\begin{enumerate}\n"
    "\\item Simulations cover $W\\le52$, a single window length $L=60$ and Gaussian AR(1)/GARCH dependence; real dependence may be richer (breaks, regimes), but the direction is unchanged.\n"
    "\\item The empirical pool---currently listed, top 1{,}000 by float capitalisation, no ST exclusion, 985 usable---carries survivorship and selection bias, and includes price--volume factors only.\n"
    "\\item The empirical part uses $\\CWC^{\\mathrm{abs}}$ rather than $\\CWC^{+}$; the two nulls differ by a factor of two and conclusions are unchanged.\n"
    "\\item We make no claim about how widespread the consistency heuristic is in the literature; it is an internal protocol whose statistical properties we study.\n"
    "\\end{enumerate}")

EN['rules_old'] = (
    "\\paragraph{Rules for practitioners.} From Tables~\\ref{tab:critical}, \\ref{tab:size22} and \\ref{tab:corr}: (i) always report $W$ together with the exact binomial $p$ (one-sided if the direction is pre-specified, two-sided otherwise); (ii) look up the threshold by $W$ rather than using a fixed 80\\%; (iii) if windows overlap or window statistics have $\\rho>0.2$, estimate $W_{\\rm eff}$ from \\eqref{eq:weff} or use the AR(1) parametric bootstrap, and avoid overlapping windows in the first place; (iv) for $\\rho>0.9$ do not use the consistency criterion---$W_{\\rm eff}\\approx1$ and no meaningful threshold exists.")

EN['rules_new'] = (
    "\\paragraph{Rules for practitioners.} From Tables~\\ref{tab:critical}, \\ref{tab:size22} and \\ref{tab:corr}:\n\\begin{enumerate}\n"
    "\\item always report $W$ together with the exact binomial $p$ (one-sided if the direction is pre-specified, two-sided otherwise);\n"
    "\\item look up the threshold by $W$ rather than using a fixed 80\\%;\n"
    "\\item if windows overlap or window statistics have $\\rho>0.2$, estimate $W_{\\rm eff}$ from \\eqref{eq:weff} or use the AR(1) parametric bootstrap, and avoid overlapping windows in the first place;\n"
    "\\item for $\\rho>0.9$ do not use the consistency criterion---$W_{\\rm eff}\\approx1$ and no meaningful threshold exists.\n"
    "\\end{enumerate}")

EN['readings_old'] = (
    "Three readings are honest. (i) The zero-discovery result of Section~\\ref{sec:empirical} belongs to the top-1000 pool, not to the cross-section: the wider pool carries stronger price--volume signals and does cross the 80\\% line five times. (ii) The 22 naive BH discoveries are what Section~\\ref{sec:results} predicts when a binomial threshold meets dependent windows; the dependence-robust tests do not confirm them. (iii) The zero counts of the robust procedures are not evidence of absence either: at $W=22$ their power for $\\delta=0.25$ is 0.10--0.16 (Table~\\ref{tab:power}), and BH on bootstrap $p$ values is itself governed by the $1/(B+1)=0.005$ floor---at $W=12$ the 42 cells at the floor are all rejected because the required rank is exactly 42, at $W=22$ only 15 sit at the floor and none is rejected. Splitting the eight")

EN['readings_new'] = (
    "Three readings are honest.\n\\begin{enumerate}\n"
    "\\item The zero-discovery result of Section~\\ref{sec:empirical} belongs to the top-1000 pool, not to the cross-section: the wider pool carries stronger price--volume signals and does cross the 80\\% line five times.\n"
    "\\item The 22 naive BH discoveries are what Section~\\ref{sec:results} predicts when a binomial threshold meets dependent windows; the dependence-robust tests do not confirm them.\n"
    "\\item The zero counts of the robust procedures are not evidence of absence either: at $W=22$ their power for $\\delta=0.25$ is 0.10--0.16 (Table~\\ref{tab:power}), and BH on bootstrap $p$ values is itself governed by the $1/(B+1)=0.005$ floor---at $W=12$ the 42 cells at the floor are all rejected because the required rank is exactly 42, at $W=22$ only 15 sit at the floor and none is rejected.\n"
    "\\end{enumerate}\n\nSplitting the eight")

EN['threepoints_old'] = (
    "Three points. (i) Under the independent null PBO$=0.497$ (MCSE 0.009) with $\\bar\\omega=0.503$, matching the theoretical 0.5: with pure noise the IS-best is random; at $\\delta=0.25$ PBO drops to 0.025 and $\\bar\\omega$ rises to 0.894. (ii) Dependence pushes PBO down: under the AR(1) $\\rho=0.4$ null PBO$=0.482$ ($\\bar\\omega=0.511$), whereas under overlap $s=5$ the null PBO falls to 0.405 ($\\bar\\omega=0.569$)---adjacent blocks correlate, making IS and OOS look consistent and noise look replicable; at $s=20$ the null PBO is 0.466. CSCV also assumes exchangeable sub-samples, so heavy overlap makes it optimistic, but the distortion ($\\approx0.50\\to0.40$) is far smaller than the size inflation of the consistency rule ($0.0022\\to0.19$). (iii) Side by side on the same A-share data: PBO$=0$ ($\\bar\\omega=0.923$, the IS-best factor stays in the OOS top 8\\% in every split), while the 80\\% consistency rule passes 0/480 cells. The two are not contradictory: PBO evaluates only the selected winner, whereas the consistency rule demands every signal to clear a threshold; PBO is a diagnostic of the selection procedure, calibrated consistency or $t$-tests are per-signal gates.")

EN['threepoints_new'] = (
    "Three points.\n\\begin{enumerate}\n"
    "\\item Under the independent null PBO$=0.497$ (MCSE 0.009) with $\\bar\\omega=0.503$, matching the theoretical 0.5: with pure noise the IS-best is random; at $\\delta=0.25$ PBO drops to 0.025 and $\\bar\\omega$ rises to 0.894.\n"
    "\\item Dependence pushes PBO down: under the AR(1) $\\rho=0.4$ null PBO$=0.482$ ($\\bar\\omega=0.511$), whereas under overlap $s=5$ the null PBO falls to 0.405 ($\\bar\\omega=0.569$)---adjacent blocks correlate, making IS and OOS look consistent and noise look replicable; at $s=20$ the null PBO is 0.466. CSCV also assumes exchangeable sub-samples, so heavy overlap makes it optimistic, but the distortion ($\\approx0.50\\to0.40$) is far smaller than the size inflation of the consistency rule ($0.0022\\to0.19$).\n"
    "\\item Side by side on the same A-share data: PBO$=0$ ($\\bar\\omega=0.923$, the IS-best factor stays in the OOS top 8\\% in every split), while the 80\\% consistency rule passes 0/480 cells. The two are not contradictory: PBO evaluates only the selected winner, whereas the consistency rule demands every signal to clear a threshold; PBO is a diagnostic of the selection procedure, calibrated consistency or $t$-tests are per-signal gates.\n"
    "\\end{enumerate}")

EN['dep_old'] = (
    "Window statistics are rarely independent: (i) \\textbf{window overlap}---an $L$-day window rolled with step $s<L$ shares $L-s$ days, so $\\rho=(L-s)/L$; (ii) \\textbf{window-level persistence}---autocorrelation of monthly $IC$; (iii) \\textbf{fat tails and volatility clustering}---they leave the mean independent but change the distribution of window statistics. $W$ highly correlated windows do not carry $W$ pieces of information; the effective number is approximately")

EN['dep_new'] = (
    "Window statistics are rarely independent:\n\\begin{itemize}\n"
    "\\item \\textbf{window overlap}---an $L$-day window rolled with step $s<L$ shares $L-s$ days, so $\\rho=(L-s)/L$;\n"
    "\\item \\textbf{window-level persistence}---autocorrelation of monthly $IC$;\n"
    "\\item \\textbf{fat tails and volatility clustering}---they leave the mean independent but change the distribution of window statistics.\n"
    "\\end{itemize}\n\n$W$ highly correlated windows do not carry $W$ pieces of information; the effective number is approximately")

# ---------------------------------------------------------------- ZH texts
ZH = {}

ZH['contrib_old'] = (
    "\\paragraph{贡献。} (1) 精确零分布与依赖修正的系统评估：证明二项零分布下阈值跨 $W$ 不可移植，并量化重叠窗口与 AR(1) 持续性造成的 size 膨胀（最高 174 倍），同时指出 $W_{\\rm eff}$ 与 AR(1) 参数自助的适用边界。(2) 阈值 $c\\to(\\mathrm{FDR},\\mathrm{TPR})$ 的校准曲线，以及十一种判据在同一 DGP 下的横向对照。(3) A 股 60 因子 $\\times$ 8 窗口（480 个单元）的实证（预注册前 1000 池）：80\\% 规则无一通过、双侧二项零分布的期望为 2.08 个，且 BH 校正后所有判据均无发现；扩到全 A 股 4,574 只的复制（\\ref{sec:robust} 节）信号更强、出现 22 个朴素 BH 发现，但都经不起依赖稳健 $p$ 值——在 22 个月度窗口的粒度上该规则无论真伪都无鉴别力。")

ZH['contrib_new'] = (
    "\\paragraph{贡献。} 本文贡献有三。\n\\begin{enumerate}\n"
    "\\item 精确零分布与依赖修正的系统评估：证明二项零分布下阈值跨 $W$ 不可移植，并量化重叠窗口与 AR(1) 持续性造成的 size 膨胀（最高 174 倍），同时指出 $W_{\\rm eff}$ 与 AR(1) 参数自助的适用边界。\n"
    "\\item 阈值 $c\\to(\\mathrm{FDR},\\mathrm{TPR})$ 的校准曲线，以及十一种判据在同一 DGP 下的横向对照。\n"
    "\\item A 股 60 因子 $\\times$ 8 窗口（480 个单元）的实证（预注册前 1000 池）：80\\% 规则无一通过、双侧二项零分布的期望为 2.08 个，且 BH 校正后所有判据均无发现；扩到全 A 股 4,574 只的复制（\\ref{sec:robust} 节）信号更强、出现 22 个朴素 BH 发现，但都经不起依赖稳健 $p$ 值——在 22 个月度窗口的粒度上该规则无论真伪都无鉴别力。\n"
    "\\end{enumerate}")

ZH['limit_old'] = (
    "\\paragraph{局限。} (1) 模拟只覆盖 $W\\le52$、单一窗口长度 $L=60$ 与高斯 AR(1)/GARCH 依赖；真实数据的依赖结构可能更复杂（结构断点、机制切换），但方向一致：依赖越强，二项校准越不可信。(2) 实证为“当前在市、流通市值前 1000、未剔除 ST”的股票池，存在幸存者偏差与选择偏差（ST 未剔除一事与名单来源见第~\\ref{sec:data} 节）；因子只含价量因子，未含财务因子，样本 985 只（原计划 1000）。(3) 实证用 $\\CWC^{\\mathrm{abs}}$ 而非 $\\CWC^{+}$，两者零分布相差因子 2，结论方向不变。(4) 本文不对“一致率判据在文献中的流行程度”作任何断言——它是一个内部规范式的规则，我们只研究其统计性质。")

ZH['limit_new'] = (
    "\\paragraph{局限。}\n\\begin{enumerate}\n"
    "\\item 模拟只覆盖 $W\\le52$、单一窗口长度 $L=60$ 与高斯 AR(1)/GARCH 依赖；真实数据的依赖结构可能更复杂（结构断点、机制切换），但方向一致：依赖越强，二项校准越不可信。\n"
    "\\item 实证为“当前在市、流通市值前 1000、未剔除 ST”的股票池，存在幸存者偏差与选择偏差（ST 未剔除一事与名单来源见第~\\ref{sec:data} 节）；因子只含价量因子，未含财务因子，样本 985 只（原计划 1000）。\n"
    "\\item 实证用 $\\CWC^{\\mathrm{abs}}$ 而非 $\\CWC^{+}$，两者零分布相差因子 2，结论方向不变。\n"
    "\\item 本文不对“一致率判据在文献中的流行程度”作任何断言——它是一个内部规范式的规则，我们只研究其统计性质。\n"
    "\\end{enumerate}")

ZH['rules_old'] = (
    "\\paragraph{给实践者的规则。} 依据表~\\ref{tab:critical}、表~\\ref{tab:size22} 与表~\\ref{tab:corr}，我们把结论压缩为四条可操作的规则（表~\\ref{tab:guide}）：①报告一致率时必须同时报告 $W$ 与精确二项 $p$（若方向预指定用单侧，否则双侧）；②阈值按 $W$ 查表，而不是固定 80\\%；③若窗口重叠或窗口统计量自相关 $\\rho>0.2$，用式~\\eqref{eq:weff} 估计 $W_{\\rm eff}$ 或做 AR(1) 参数自助，并优先避免重叠窗口；④当 $\\rho>0.9$ 时不要使用一致率判据（此时 $W_{\\rm eff}\\approx1$，不存在有意义的阈值）。")

ZH['rules_new'] = (
    "\\paragraph{给实践者的规则。} 依据表~\\ref{tab:critical}、表~\\ref{tab:size22} 与表~\\ref{tab:corr}，我们把结论压缩为四条可操作的规则（表~\\ref{tab:guide}）：\n\\begin{enumerate}\n"
    "\\item 报告一致率时必须同时报告 $W$ 与精确二项 $p$（若方向预指定用单侧，否则双侧）；\n"
    "\\item 阈值按 $W$ 查表，而不是固定 80\\%；\n"
    "\\item 若窗口重叠或窗口统计量自相关 $\\rho>0.2$，用式~\\eqref{eq:weff} 估计 $W_{\\rm eff}$ 或做 AR(1) 参数自助，并优先避免重叠窗口；\n"
    "\\item 当 $\\rho>0.9$ 时不要使用一致率判据（此时 $W_{\\rm eff}\\approx1$，不存在有意义的阈值）。\n"
    "\\end{enumerate}")

ZH['readings_old'] = (
    "三条读法都应如实写出。(i) \\ref{sec:empirical} 节的“零发现”属于前 1000 池而非全截面：更宽的池子信号更强，确实有 5 次越过 80\\% 线。(ii) 22 个朴素 BH 发现正是 \\ref{sec:results} 节所预言的“二项阈值遇上相关窗口”的产物，依赖稳健检验并不确认它们。(iii) 稳健程序的零计数同样不能读作“不存在”：$W=22$ 时它们对 $\\delta=0.25$ 的功效只有 0.10--0.16（表~\\ref{tab:power}），而自助 $p$ 的 BH 自身受 $1/(B+1)=0.005$ 下界支配——$W=12$ 时处于下界的 42 个单元全部被拒（所需秩恰为 42），$W=22$ 时只有 15 个处于下界、一个也不拒。把 8 个 $W=22$ 块分成前四个")

ZH['readings_new'] = (
    "三条读法都应如实写出。\n\\begin{enumerate}\n"
    "\\item \\ref{sec:empirical} 节的“零发现”属于前 1000 池而非全截面：更宽的池子信号更强，确实有 5 次越过 80\\% 线。\n"
    "\\item 22 个朴素 BH 发现正是 \\ref{sec:results} 节所预言的“二项阈值遇上相关窗口”的产物，依赖稳健检验并不确认它们。\n"
    "\\item 稳健程序的零计数同样不能读作“不存在”：$W=22$ 时它们对 $\\delta=0.25$ 的功效只有 0.10--0.16（表~\\ref{tab:power}），而自助 $p$ 的 BH 自身受 $1/(B+1)=0.005$ 下界支配——$W=12$ 时处于下界的 42 个单元全部被拒（所需秩恰为 42），$W=22$ 时只有 15 个处于下界、一个也不拒。\n"
    "\\end{enumerate}\n\n把 8 个 $W=22$ 块分成前四个")

ZH['threepoints_old'] = (
    "结果有三点。(i) 独立零假设下 PBO$=0.497$（MCSE 0.009），IS 最优信号的 OOS 排名分位均值 $\\bar\\omega=0.503$——与“纯噪声下最优即随机”的理论一致；$\\delta=0.25$ 时 PBO 降到 0.025、$\\bar\\omega$ 升到 0.894，因为 IS 最优几乎总是真信号。(ii) 依赖结构让 PBO 系统性偏低：AR(1) $\\rho=0.4$ 的零假设下 PBO$=0.482$（变化很小，$\\bar\\omega=0.511$），而重叠 $s=5$ 的零假设下 PBO$=0.405$（$\\bar\\omega=0.569$）——相邻块相关使 IS 与 OOS 表现“同步”，纯噪声在 OOS 看起来也能外推；$s=20$ 为 0.466。也就是说 CSCV 同样依赖“子样本可交换”的假设，重度重叠会让它乐观，但扭曲幅度（约 0.50$\\to$0.40）远小于一致率规则 size 的膨胀（0.0022$\\to$0.19）。(iii) 把两者并置：A 股实证的 PBO$=0$（$\\bar\\omega=0.923$，IS 最优因子在各划分下 OOS 仍居前 8\\%），而同一批数据上 80\\% 一致率规则 0/480 通过。二者不矛盾——PBO 只评价“被选出的那一个”，一致率要求“每个都要过门槛”；实务上应把 PBO 当作选择程序层面的诊断，把校准后的一致率/$t$ 检验当作单信号门槛，互为补充。")

ZH['threepoints_new'] = (
    "结果有三点。\n\\begin{enumerate}\n"
    "\\item 独立零假设下 PBO$=0.497$（MCSE 0.009），IS 最优信号的 OOS 排名分位均值 $\\bar\\omega=0.503$——与“纯噪声下最优即随机”的理论一致；$\\delta=0.25$ 时 PBO 降到 0.025、$\\bar\\omega$ 升到 0.894，因为 IS 最优几乎总是真信号。\n"
    "\\item 依赖结构让 PBO 系统性偏低：AR(1) $\\rho=0.4$ 的零假设下 PBO$=0.482$（变化很小，$\\bar\\omega=0.511$），而重叠 $s=5$ 的零假设下 PBO$=0.405$（$\\bar\\omega=0.569$）——相邻块相关使 IS 与 OOS 表现“同步”，纯噪声在 OOS 看起来也能外推；$s=20$ 为 0.466。也就是说 CSCV 同样依赖“子样本可交换”的假设，重度重叠会让它乐观，但扭曲幅度（约 0.50$\\to$0.40）远小于一致率规则 size 的膨胀（0.0022$\\to$0.19）。\n"
    "\\item 把两者并置：A 股实证的 PBO$=0$（$\\bar\\omega=0.923$，IS 最优因子在各划分下 OOS 仍居前 8\\%），而同一批数据上 80\\% 一致率规则 0/480 通过。二者不矛盾——PBO 只评价“被选出的那一个”，一致率要求“每个都要过门槛”；实务上应把 PBO 当作选择程序层面的诊断，把校准后的一致率/$t$ 检验当作单信号门槛，互为补充。\n"
    "\\end{enumerate}")

ZH['dep_old'] = (
    "真实研究里 $\\theta_w$ 很少独立：(i) \\textbf{窗口重叠}——$L$ 日窗口按步长 $s<L$ 滑动时，相邻均值共享 $L-s$ 天，$\\rho=(L-s)/L$；(ii) \\textbf{窗口层面的持续性}——例如月度 $IC$ 的自相关或多头拥挤；(iii) \\textbf{厚尾与波动聚集}——不改变均值独立性，但影响窗口统计量的分布。$W$ 个高度相关的窗口并不携带 $W$ 份信息，有效窗口数近似为")

ZH['dep_new'] = (
    "真实研究里 $\\theta_w$ 很少独立：\n\\begin{itemize}\n"
    "\\item \\textbf{窗口重叠}——$L$ 日窗口按步长 $s<L$ 滑动时，相邻均值共享 $L-s$ 天，$\\rho=(L-s)/L$；\n"
    "\\item \\textbf{窗口层面的持续性}——例如月度 $IC$ 的自相关或多头拥挤；\n"
    "\\item \\textbf{厚尾与波动聚集}——不改变均值独立性，但影响窗口统计量的分布。\n"
    "\\end{itemize}\n\n$W$ 个高度相关的窗口并不携带 $W$ 份信息，有效窗口数近似为")

ZH['discuss_old'] = (
    "它显示：(1) 在非重叠月度窗口、且 $IC$ 自相关为负的现实数据上，80\\% 规则不会造成假阳性膨胀，但它的功效低到几乎不会发现任何东西；(2) 真正危险的是把滚动窗口（步长小于窗口长度）的一致率直接当成独立证据——此时名义 0.0022 的规则实际 $\\alpha$ 可达 0.2--0.4；(3) 采用本实验室内部的“22 个月度窗口”设定时，风险不在假发现而在功效：如果团队要用一致率做筛选，应同时报告 $W$ 与精确二项 $p$ 值，并避免使用“80\\%”这一与窗口数脱钩的口头阈值。")

ZH['discuss_new'] = (
    "它显示：\n\\begin{enumerate}\n"
    "\\item 在非重叠月度窗口、且 $IC$ 自相关为负的现实数据上，80\\% 规则不会造成假阳性膨胀，但它的功效低到几乎不会发现任何东西；\n"
    "\\item 真正危险的是把滚动窗口（步长小于窗口长度）的一致率直接当成独立证据——此时名义 0.0022 的规则实际 $\\alpha$ 可达 0.2--0.4；\n"
    "\\item 采用本实验室内部的“22 个月度窗口”设定时，风险不在假发现而在功效：如果团队要用一致率做筛选，应同时报告 $W$ 与精确二项 $p$ 值，并避免使用“80\\%”这一与窗口数脱钩的口头阈值。\n"
    "\\end{enumerate}")

# ---------------------------------------------------------------- apply
sub_maybe('paper_zh.tex', ZH['contrib_old'], ZH['contrib_new'])
sub_maybe('paper_zh.tex', ZH['limit_old'], ZH['limit_new'])
sub_maybe('paper_zh.tex', ZH['rules_old'], ZH['rules_new'])
sub_maybe('paper_zh.tex', ZH['readings_old'], ZH['readings_new'])
sub_maybe('paper_zh.tex', ZH['threepoints_old'], ZH['threepoints_new'])
sub_maybe('paper_zh.tex', ZH['dep_old'], ZH['dep_new'])
sub_maybe('paper_zh.tex', ZH['discuss_old'], ZH['discuss_new'])

for fn in ['paper_en.tex', 'paper_en_csda.tex']:
    sub_maybe(fn, EN['contrib_old'], EN['contrib_new'])
    sub_maybe(fn, EN['limit_old'], EN['limit_new'])
    sub_maybe(fn, EN['rules_old'], EN['rules_new'])
    sub_maybe(fn, EN['readings_old'], EN['readings_new'])
    sub_maybe(fn, EN['threepoints_old'], EN['threepoints_new'])
    sub_maybe(fn, EN['dep_old'], EN['dep_new'])

print('MISSES:' if misses else 'ALL APPLIED')
for m in misses:
    print(' ', m)
