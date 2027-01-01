# -*- coding: utf-8 -*-
"""
patch_papers_v8.py — 第 1 批自检修复（50 轮循环的修复载体 #1）
  1. 摘要压到 ≤250 词（英文）/ ~600 字（中文），保留 0.379 等关键数字 token
  2. csda 稿关键词改用 elsarticle 的 \\sep 分隔
  3. csda 稿加入「生成式 AI 使用声明」（Elsevier 政策要求）
  4. 补两个从未被正文引用的浮动体引用：fig:fig2（3 稿）与 tab:guide（2 份英文稿）
  5. csda 稿加行号（lineno），便于审稿定位
"""
import os, re
BASE = r'D:/HuaweiMoveData/Users/26313/Desktop/workbuddy论文撰写/01_论文'
miss = []

EN_ABS = r"""Cross-window consistency (CWC)---keeping a signal only if it points in the same direction in a sufficiently large fraction of rolling windows---is a common self-discipline rule against overfitting in factor mining and strategy backtesting, yet the ``$\ge80\%$'' threshold itself has never been calibrated. We derive the exact binomial null distribution of CWC and a closed-form null variance for correlated Gaussian windows (Proposition~1), use 20{,}000 Monte Carlo replications to measure size distortion under window overlap, AR(1) persistence, fat tails and volatility clustering, compare eleven criteria (three corrections and their randomized variants), and apply the criterion to 60 A-share price--volume factors over eight 22-month windows (480 factor--window cells). The same threshold spans four orders of magnitude in exact $p$ across $W$; overlapping windows inflate the nominal 0.0022 level to 0.379 (174-fold at 1-day steps); a randomized AR(1) bootstrap restores calibration under independent and moderate dependence, while under heavy overlap no correction works. In the pre-registered top-1000 A-share pool no cell passes the 80\% rule and no criterion survives multiple testing; on the full 4{,}574-stock cross-section stronger signals appear (41/60 factors with $|t|\ge3$, 22 naive BH discoveries), none of which survives dependence-robust $p$ values. At $W=22$ the power is only 0.10--0.16, so the criterion cannot separate signal from noise in either direction. We close with a look-up table of thresholds and practical reporting rules."""

ZH_ABS = r"""\noindent 跨窗口一致率（cross-window consistency, CWC）——信号必须在足够高比例的窗口中同向才被保留——是实务中常见的抗过拟合经验判据，但“$\ge 80\%$”这条阈值本身缺少校准。本文给出 CWC 的精确二项零分布与相关高斯窗口下零方差的闭式（命题 1），用 20{,}000 次蒙特卡洛模拟评估窗口重叠、AR(1) 持续、厚尾与波动聚集下的第一类错误（size）失真，比较三种修正及其随机化变体（共十一种判据），并在 60 个 A 股价量因子 $\times$ 8 个 22 月窗口（480 个因子—窗口单元）上实证。结果：同一阈值的精确 $p$ 值跨 $W$ 相差四个数量级；重叠窗口把名义 0.0022 抬高到 0.379（步长 1 日时 174 倍）；随机化 AR(1) 自助在独立与中等依赖下恢复校准，重度重叠下无修正可用；预注册前 1000 池无一单元通过 80\% 规则、BH 校正后无发现，全 A 股 4{,}574 只上信号更强（41/60 因子 $|t|\ge3$，22 个朴素 BH 发现）但均经不起依赖稳健 $p$ 值；$W=22$ 时功效仅 0.10--0.16。文末给出按 $W$ 与依赖诊断查阈值的查用表与报告规则。"""


def read(fn):
    return open(os.path.join(BASE, fn), encoding='utf-8').read()


def write(fn, s):
    open(os.path.join(BASE, fn), 'w', encoding='utf-8').write(s)


def sub(fn, old, new, cnt=1):
    s = read(fn)
    n = s.count(old)
    if n != cnt:
        miss.append('%s x%d %r' % (fn, n, old[:60]))
        return
    write(fn, s.replace(old, new))


# 1) abstracts
for fn in ['paper_en.tex', 'paper_en_csda.tex']:
    s = read(fn)
    i = s.find('\\begin{abstract}') + len('\\begin{abstract}')
    j = s.find('\\end{abstract}')
    s = s[:i] + '\n' + EN_ABS + '\n' + s[j:]
    write(fn, s)
    print(fn, 'abstract words:', len(re.findall(r'[A-Za-z0-9]+', re.sub(r'\\[a-zA-Z]+', '', EN_ABS))))

s = read('paper_zh.tex')
i = s.find('\\begin{abstract}') + len('\\begin{abstract}')
j = s.find('\\end{abstract}')
s = s[:i] + '\n' + ZH_ABS + '\n' + s[j:]
write('paper_zh.tex', s)
print('zh abstract chars:', len(ZH_ABS))

# 2) keywords in csda -> \sep
s = read('paper_en_csda.tex')
i = s.find('\\begin{keyword}')
j = s.find('\\end{keyword}')
old_kw = s[i:j + len('\\end{keyword}')]
new_kw = ('\\begin{keyword}\n'
          'cross-window consistency \\sep multiple testing \\sep false discovery rate \\sep '
          'rolling windows \\sep block bootstrap \\sep factor zoo\n'
          '\\end{keyword}')
s = s.replace(old_kw, new_kw)
write('paper_en_csda.tex', s)

# 3) generative-AI declaration + 5) lineno (csda)
s = read('paper_en_csda.tex')
anchor = '\\section*{Funding}'
ai_decl = ("\\section*{Declaration of generative AI and AI-assisted technologies in the writing process}\n"
           "During the preparation of this work the author used an AI writing assistant to draft and revise text "
           "and to implement the analysis code. After using this tool, the author reviewed and edited the content "
           "as needed and takes full responsibility for the content of the publication.\n\n")
if 'generative AI' not in s:
    assert s.count(anchor) == 1
    s = s.replace(anchor, ai_decl + anchor)
if 'lineno' not in s:
    s = s.replace('\\usepackage{longtable}', '\\usepackage{longtable}\n\\usepackage{lineno}')
    s = s.replace('\\end{frontmatter}', '\\end{frontmatter}\n\\linenumbers')
write('paper_en_csda.tex', s)

# 4) missing refs
sub('paper_en_csda.tex',
    'reports rejection rates at $W=22$, $c=0.80$ (nominal 0.00217).',
    'reports rejection rates at $W=22$, $c=0.80$ (nominal 0.00217; Figure~\\ref{fig:fig2}).')
sub('paper_en.tex',
    'reports rejection rates at $W=22$, $c=0.80$ (nominal 0.00217).',
    'reports rejection rates at $W=22$, $c=0.80$ (nominal 0.00217; Figure~\\ref{fig:fig2}).')
sub('paper_zh.tex',
    '报告 $W=22$、$c=0.80$ 时零假设拒绝率（名义 0.00217）。',
    '报告 $W=22$、$c=0.80$ 时零假设拒绝率（名义 0.00217；图~\\ref{fig:fig2}）。')
for fn in ['paper_en.tex', 'paper_en_csda.tex']:
    sub(fn,
        'From Tables~\\ref{tab:critical}, \\ref{tab:size22} and \\ref{tab:corr}:',
        'From Tables~\\ref{tab:critical}, \\ref{tab:size22}, \\ref{tab:corr} and \\ref{tab:guide}:')

print('MISSES:', miss if miss else 'none')
