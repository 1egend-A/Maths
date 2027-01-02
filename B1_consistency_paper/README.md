# B1_跨窗口一致率的阈值校准（工作区）

论文《跨窗口一致率的阈值校准：一个过拟合判据的模拟与实证》/ *Calibrating the Cross-Window Consistency Criterion* 的全部产出。

| 目录 | 内容 |
|---|---|
| `01_论文/` | `paper_en_csda.tex/pdf`（**投稿版，CSDA / Elsevier elsarticle，44 页**，英文图集）、`paper_zh.tex/pdf`（中文主稿，38 页；一级模块另起一页）、`paper_en.tex/pdf`（英文通用版，28 页）、`refs.bib`（31 条，全部带 DOI）、`highlights.txt`（Elsevier Highlights，5 条 ≤85 字符）、`B1_实验方案.html`（v1.0 预注册草案）、`patch_papers_v{2..11}.py`（各轮改稿脚本，可复现文本改动） |
| `02_代码/` | `config/params.yaml`（口径冻结 + `addendum_v2/v3` 追加记录）、`sim/`（`criteria.py`、`run_sim.py`、`run_sim_s3.py`、`theory.py`、`power_plan.py`、`run_cscv.py`、`pilot_v1.py`）、`empirical/`（`fetch_data.py`、`fetch_data_all.py`、`run_empirical.py`、`run_empirical_all.py`、`run_gate_utility.py`）、`figures/make_figures.py`（中英双语一套代码）、`run_all.py`、`requirements.txt`、`README.md` |
| `03_结果/` | `sim/`：s1/s2（含 20,000 次零分布）、s2b、s3（216 行，含随机化判据）、s4（CSCV/PBO）、s5（命题 1 校验）、s6（功效规划）、pilot；`empirical/`：top-1000 主实证（`factor_*`）与全 A 稳健性（`factor_block_all_W*`、`empirical_all_summary.json`）、门槛效用（`gate_*.csv`、`gate_utility.json`）、月线（`monthly_raw*.csv.gz`）、股票池（`universe*.csv`） |
| `04_图表/` | `figures/`（中文标签，PDF+PNG 300 dpi）、`figures_en/`（英文标签，同一脚本 `B1_FIG_LANG=en` 生成）、`figdata/`（每张图的数据 CSV） |
| `05_记录/` | `preregistration.md`（+ 追加分析附记）、`数字护照.json`（334 条）、`审稿人预演.md`、`参考文献_核验表.md`（35 条）、`Ledger.md`、`verify_numbers.py`（142 项校验）、`review_cycles.md`、`sources.md`（在根目录） |
| `sources.md` | 外部资源与数据源登记（含第二轮新增：ifzq.gtimg.cn、OpenAlex、Sheppard 1899 DOI） |

复现：`python 02_代码/run_all.py`（`--nofetch` 跳过联网抓数）。

**给人/给模型看的入口文档**：`文件说明.md`（文件职责、三稿关系、图表↔数据对照、红线、运行方式、未清项与建议审阅问题清单）。

**图号与文件名的对应**（正文图号由 LaTeX 自动编号，文件名沿用早期命名）：
图 1 = `fig1_threshold_p`，图 2 = `fig2_overlap_ar1`，图 3 = `fig6_heatmap`，图 4 = `fig7_theory`，图 5 = `fig3_corrections`，图 6 = `fig4_mixture`，图 7 = `fig5_empirical_cwc`。

目标期刊：**Computational Statistics & Data Analysis**（Elsevier）；投稿版 `01_论文/paper_en_csda.pdf`；作者：**林楷烽**（华南理工大学统计学；通讯作者，2631334366@qq.com）；COI / Funding / Data availability / CRediT 均已写入 CSDA 投稿版。

## 相对上一版（2026-12-31 首版）的增量

1. **命题 1**：相关高斯窗口下 CWC⁺ 零方差闭式（Sheppard 符号相关，附录 A 证明），12 设定 + W 扫描与模拟一致（偏差 < 0.5%）；给出 VIF、$W^\star_{\rm eff}$，并说明 AR(1) 代入式对重叠窗口过度修正（$s=5$: 0.96 vs 2.99）。
2. **随机化 p 值**：$W_{\rm eff}$ 随机化反而更差（FDR 0.075/0.277/0.674/0.325）；AR(1) 自助随机化在独立/中等依赖下 FDR 0.068/0.107、TPR 0.010/0.005。
3. **功效表**：W=8 时 δ=0.25 功率 0.105；W=22 为 0.155；50% 功率需 W=71（5.9 年），80% 需 W=160（13.3 年）。
4. **全 A 股稳健性**（4,574 只）：更强的 IC（41/60 因子 |t|≥3），W=22 下 5 个单元达 18/22、22 个朴素 BH 发现、依赖稳健 p 全部为 0；W=12/36 与前后半段见 §6.5 表 9。
5. **呈现**：表 2 增 MCSE 列、表 3 增 $W_{\rm eff}$ 随机化列（六种 p 值）、表 4 增至 11 判据、图 4 增至 11 组、图 7（命题 1 校验）；英文稿改用英文图集；Highlights 文件。


## 相对上一版（v9 → v10 扩容，2027-01-01）

针对「相对顶刊偏短」的判断，按内容维度（非注水）完成六项扩写：① 引言（噪声信号假警报钩子 0.545/0.083、5 条贡献、结果预览、结构）；② 相关工作三小节 + 5 条新文献（BY 2001、Agresti 2001、Harvey–Liu 2021、Liu–Stambaugh–Yuan 2019、Green–Hand–Zhang 2017）；③ 命题 2（重叠下 AR(1) $W_{\rm eff}$ 偏差，$\kappa=0.472/0.409/0.383/0.367$）与命题 3（随机化 $p$ 精确性）+ 附录 A 证明；④ 实证 §6.6 门槛效用（通过集重叠 Jaccard + 分半样本外：控制筛选期 $|IC|$ 后门槛无增量，$\gamma=-0.0078$，$t=-2.24$ 至 $-0.69$）；⑤ 讨论 §7 报告清单表 + 选 $W$ 指南；⑥ 附录 D 符号/随机化算法 + 附录 F 60 因子因子级全表。三稿 0 error / 0 undefined / 0 overfull（中文 38（一级模块分页后）/ 英文 28 / CSDA 44 页）；verify 142/142 PASS；护照 334 条。未推 GitHub。

## 相对上一版（v10 → v11，2027-01-02，第二轮高标复核修复）

外部复核三项 P0 全修：① 摘要随机化 AR(1) 自助声明补证据（`s2b_corrections.csv` 新列 `size05_arboot_rand`：0.035/0.039/0.100/0.204/0.056/0.077；表 3 加列、§5.3 加句、摘要改可核验表述）；② 80% 规则补实践出处（华泰 2018 / 华创 2021 研报、石川等 2020 教材，引言/§2.2/§7 各引）；③ 表 4 加 BY 对照（`binom_by`：独立 FDR 0.007/TPR 0.002，重叠 0.402/0.852——程序层面修正预设 p 值有效）。P1：命题 2/3 降格引理 1/2 + Lehmann–Romano 引文与自白；日频/月频桥接句三处；图 5 补随机化列重画；门槛加族内分层置换（全 A fam-p 0.0055/0.0036/0.0045/<0.0001，结论不变）。P2：MCSE 实数、名义水平标注、假通过率 18.5%、§5.2 名义 p 注。三稿 0/0/0（中 40 / 英 29 / CSDA 46 页）；verify 142/142；护照 334 条。新脚本：`run_sim_s2b_rand.py`、`run_sim_by.py`；`patch_papers_v11.py`。
