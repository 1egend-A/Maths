# Ledger（B1，只追加）

| 时间 | 类型 | 任务 | 涉及文件 | 达成 | 验证 | 备注 |
|---|---|---|---|---|---|---|
| 20:49 | 环境 | 建目录、迁入 pilot 种子 | 01_论文..06_复现包；02_代码/config/params_pilot_v1.yaml；sim/pilot_v1.py | 目录结构与依赖就绪（matplotlib/pandas/scipy 安装成功） | python -c import 通过 | — |
| 20:55 | 数据 | A股月K抓取（后复权 hfq） | 02_代码/empirical/fetch_data.py；03_结果/empirical/monthly_raw.csv.gz；universe.csv；fetch_log.json | 985/1000 只，173,074 条月线（1998-09 至 2026-12） | 负价格记录 7 条均在 2006–2007，样本自 2008-01 起无负值 | 首次用 qfq 有负价，改 hfq |
| 20:59 | 模拟 | S1 精确二项表 + S2 零分布 size | 02_代码/sim/run_sim.py, criteria.py；03_结果/sim/s1_*.csv, s2_null_size.csv | 25 个设定 × 20,000 次；W=22,s=5 size 0.190（87.6×） | 与解析二项（W=22 p=0.002172）一致 | 首版 s3 广播 bug，已废弃重写 |
| 21:02 | 模拟（作废） | 首版混合设定 | s3_mixture.csv（旧） | 发现 gen_null 生成的是单信号重复，K 列被广播成相同 → **作废** | 诊断脚本确认 null pass=0.0089 异常 | 记录教训：长任务要留中间校验 |
| 21:04 | 模拟 | s2b size 校准与 s3 重写 | 02_代码/sim/run_sim_s3.py；s2b_corrections.csv；s3_mixture.csv（156 行） | 修正：weff 0.022/0.041/0.065，AR1 自助 0.026/0.083/0.150，块 0.075/0.197/0.375 | CSV 行数 6 与 156；日志与 CSV 一致 | 预跑块长 b=3 由敏感性测试选定 |
| 21:06 | 实证 | 60 因子构造 + IC + 22 月块 | 02_代码/empirical/run_empirical.py；factor_ic.csv, factor_summary.csv, factor_block22.csv, empirical_summary.json | 985 股×179 月×60 因子；480 个因子-窗口单元；80% 规则 0 个 | 与二项理论对照：期望 2.08，观测 0 | weff 的双侧 p 曾漏乘 2，修正后 11 个 |
| 21:10 | 图件 | 6 张主图（300 dpi PDF+PNG）+ figdata | 02_代码/figures/make_figures.py；04_图表/figures/*, figdata/* | 图 1–6 生成；修正中文下标缺字与图内重复标题 | 目检 6 张图 | — |
| 21:20 | 论文 | 中文稿 LaTeX | 01_论文/paper_zh.tex, refs.bib | 15 页，0 undefined citation/reference | xelatex+bibtex 两遍 | 先 13 页，加参考文献与附录 15 页 |
| 21:29 | 论文 | 英文稿 LaTeX | 01_论文/paper_en.tex | 15 页，0 undefined | xelatex+bibtex 两遍 | 与中文稿同数字同图表 |
| 21:31 | 校验 | verify_numbers.py | 05_记录/verify_numbers.py | 18/18 PASS | 独立复算二项/模拟/实证/正文出现性 | — |
| 21:32 | 文献 | 参考文献核验 | 05_记录/参考文献_核验表.md | 5 条机器核验（带 DOI），21 条待补核 | Crossref 1 条 + Semantic Scholar 4 条 | API 限流，如实登记 |
| 21:33 | 文档 | 预注册/护照/审稿人预演/sources | 05_记录/preregistration.md, 数字护照.json(104), 审稿人预演.md, sources.md | 全部落盘 | — | — |
| 22:05 | 文献 | ① 21 条 DOI 补核（OpenAlex） | 01_论文/refs.bib；05_记录/参考文献_核验表.md；05_记录/_openalex_raw.json；verify_refs_openalex.py | 25 条引用全部带 DOI；bessembinder 工作论文无 DOI 已移除；bryzgalova 更新为 JF 2025, 80(5) | OpenAlex 命中：20/21；biblio 卷期页与原 bib 逐项一致 | 期间 Crossref 429、S2 限流，改用 OpenAlex 成功 |
| 22:10 | 模拟 | ② AR(1) 自助 mid-p | 02_代码/sim/criteria.py；run_sim_s3.py；s2b_corrections.csv；s3_mixture.csv(168 行) | size@.05 mid-p：iid .034、s20 .037、s5 .094、s1 .185、AR1 .4 .051、AR1 .6 .073；δ=.25：iid FDR .155/TPR .027，s20 .280/.018，s5 .806/.067，AR1 .4 .390/.037 | 与保守版对比写入 §5.3/§5.4 | 结论：mid-p 治离散不治依赖 |
| 22:12 | 模拟 | ② CSCV/PBO 对照 | 02_代码/sim/run_cscv.py；03_结果/sim/s4_cscv_pbo.csv；s4_cscv_empirical.json | 7 个情景×300 次；实证 PBO=0、omega=.923 | 独立零假设 PBO=.497≈0.5 | 重叠 s=5 零假设 PBO=.405（乐观） |
| 22:18 | 论文 | 中英文稿 v2（17/16 页）+ CSDA 版 | paper_zh.tex/pdf；paper_en.tex/pdf；paper_en_csda.tex/pdf(23 页) | 表3/表4/表7 更新；§3.4/§5.3/§5.4/§5.5/§7 改写；摘要补句；引用更新 | xelatex+bibtex 0 undefined；verify_numbers 26/26 PASS | 目标刊定为 CSDA（Elsevier，elsarticle） |
| 22:20 | 图件 | 图3 五项、图4 九判据重绘 | 04_图表/figures/fig3*, fig4* | 重绘 6 图 | 目检 fig4 | — |
| 22:35 | 理论 | Proposition 1（解析零方差）| 02_代码/sim/theory.py；03_结果/sim/s5_theory_{sdcheck,Wcheck,curve,curve_overlap}.csv；04_图表/figures*/fig7_theory.* | 12 设定×50,000 次 + W 扫描，|sim/analytic−1|≤0.0044；s=5 sd 0.2890 vs iid 0.1066（VIF 7.35，W*=2.99，AR(1) 代入 0.96）；t5 精确、GARCH 差 0.4% | 断言 iid=1/(4W)、ρ→1=1/4；verify 63/63 | 证明见附录 A |
| 22:50 | 模拟 | 随机化 p（W_eff / AR(1) 自助）加入 | criteria.py；run_sim_s3.py；s3_mixture.csv（216 行）；s2b_corrections.csv（新增列） | 旧 168 行逐字节不变（_s3_prev 对比通过）；W_eff 随机化 FDR .075/.277/.674/.325（更差）；自助随机化 .068/.107/.598/.197，TPR .010/.005/.051/.015 | 独立 RNG 流 | 结论：救自助不救 W_eff |
| 22:55 | 模拟 | 功效规划（解析） | power_plan.py；s6_power_plan.csv；s6_minW.csv；s6_mde.csv | W=8 δ=.25 功率 .105；W=22 .155；50%→W=71（5.9 年）；80%→W=160（13.3 年）；W=8 MDE(80%)=1.26 | scipy 独立复算 | 论文 §5.6 表 6 |
| 23:05 | 数据 | 全 A 股月线 | fetch_data_all.py；monthly_raw_all.csv.gz（4,577 只，13.8 MB）；universe_all.csv（5,225）；fetch_log_all.json | 主域名 web.ifzq 约 3,200 次后 WAF 501 → 换 ifzq.gtimg.cn；二次抓取再被限流（0/40）→ 止于 4,577，余 648 最小市值未采 | top-1000 子集重算完全复现 | 断点文件 _fetch_all_partial.jsonl 30 MB（不入 zip） |
| 23:12 | 实证 | 全 A 稳健性 | run_empirical_all.py；factor_block_all_W{12,22,36}.csv；empirical_all_summary.json；factor_ic_all_summary.csv | 4,574 只×180 月×60 因子；W=22：均值 .6273/sd .0895，≥18/22 5 个（期望 2.08），p<.05 49/62/61/124，BH 22/0/0/49；W=12 840 单元 BH 块 42（下界并列）；W=36 BH weff 8；分段均值 .629/.626 | verify 63/63（含 BH 复算） | 论文 §6.5 表 9 |
| 23:25 | 论文 | v5：§6.5+表9、§5.6 表6、表2 MCSE、表3 随机化列、表4 两行、图4 11 组、图7、摘要/贡献/结论/表标题口径 | 01_论文/paper_{zh,en,en_csda}.tex/pdf；patch_papers_v{3,4,5}.py | 中文 21 页 / 英文 19 页 / CSDA 29 页；0 undefined | 目检 5 页 | 英文稿改用 figures_en |
| 23:28 | 合规 | Highlights + 声明（COI/Funding/Data availability） | highlights.txt；paper_en_csda.tex | 5 条 ≤85 字符；声明已进 PDF | pdftotext 计数 3 | CRediT/作者信息待补 |
| 23:30 | 文档 | README/代码说明/sources/预注册附记/护照（220 条）/run_all 更新 | README.md；02_代码/README.md；sources.md；preregistration.md；数字护照.json；run_all.py | 全部落盘 | — | — |
| 00:20 | 合规 | 作者信息与 CRediT | paper_en_csda.tex（\author/cortext/ead/affiliation + CRediT 节）、paper_en.tex、paper_zh.tex；README；审稿人预演 | 作者：林楷烽，华南理工大学统计学，2631334366@qq.com，通讯作者即本人；三稿重编译 0 undefined（中 21 / 英 19 / CSDA 29 页） | 首页目检：姓名、单位、通讯脚注、邮箱均正确 | 无导师 |

| 09:40 | 修缮 | 全稿数据来源修缮（v6） | 01_论文/paper_{zh,en,en_csda}.tex/pdf；patch_papers_v6.py | §6.1 重写为四段来源说明（新浪 hs_a 快照→流通市值前 1000、无 ST 剔除、幸存者偏差；腾讯 fqkline hfq 月线→日历月归并、985/1000、173,074 行、179/176/3 月账目；因子与 IC 口径、NW 滞后 6、MIN_N=30；"每个数字在哪里"段指明逐单元 CSV 与汇总 JSON）；新增附录 D《60 个因子完整定义》长表（与 build_factors() 逐条对应，12+12+12+11+13）；§4 补"每个模拟数字由哪个脚本产出、结果在 s1*–s6*.csv"；复现附录改为指向公开 GitHub 并解释目录含义与数字护照；Data availability 补接口与访问日期；稳健性段补 WAF 501/镜像域名细节；局限段补"未剔除 ST"；目录名统一为仓库真实名（02_代码 等，英文稿加英文注释）；\emergencystretch 修溢出 | 三稿编译 0 undefined（中 23 / 英 21 / CSDA 33 页）；目检 §6.1、表 C.12、附录 D 三页；verify_numbers 63/63 PASS | 因子表首次插入时被 'app:factors' 引用串误判跳过，改为检查 label 后重插成功 |
| 09:55 | 排版 | 调用第二大脑 skill 优化排版（v7） | 01_论文/paper_{zh,en,en_csda}.tex/pdf；patch_papers_v7.py；依据 skills/math-typesetting（v1.0.1）与 skills/text-layout（v1.0.0） | 数学侧：统一 c^\ast→c^*、k^\ast→k^*（各 4 处，R2 同一符号同一写法）；函数名正体、无裸乘号、无 argmax 残留（验收清单逐项过）。文本侧：六处挤成一段的编号条目拆为逐行列表（贡献 3 条、局限 4 条、给实践者的规则 4 条、三条读法 3 条、CSCV 结果三点、依赖来源 itemize）+ 中文讨论段 (1)(2)(3)；摘要与引言三问为行内轻枚举，按 text-layout R5 保留 | 三稿 0 undefined（中 23 / 英 21 / CSDA 33 页）；目检中文稿 p17 列表渲染；verify 63/63 PASS；leftover crammed=0 | 摘要单段为期刊格式约束，属 R5 例外 |
| 17:40 | 循环自检 | 50 轮「自检→修复」循环（CSDA 最高审稿标准） | 05_记录/review_cycles.md；patch_papers_v8.py；01_论文/cover_letter.txt；三稿 tex/pdf | 修复 8 项真问题：摘要 505→245 词（中文 1380→544 字）、摘要 BH 展开全称、关键词改 \sep、加生成式 AI 声明、加 lineno 行号、补 fig:fig2 与 tab:guide 引用、新建投稿信；其余 42 项检查通过或留档 | 三稿 0 undefined（中 23 / 英 21 / CSDA 32 页）；verify 63/63；首页与第 2 页目检 | 已知未清项：2 处轻微 overfull、ORCID 待作者填、全 A 648 只未采 |
