# 版本记录

## v1.0.0 — 2026-11-29

首个版本，来源：2026 APMCM 论文图表美化第一轮。

**新增**

- `SKILL.md`：三条硬规则（柱状图配色 / 网格减法 / 色板同族）、工作流、验收清单。
- `references/palette.md`：12 色分类色板 + 语义色；逐柱规则与明度分级；可访问性边界。
- `references/matlab-recipes.md`：`fig_barcat.m`、逐柱循环、L 形定位线、`fig_paths.m`、300 dpi 导出、批处理命令、7 类常见坑。
- `references/python-recipes.md`：matplotlib 等价配方（色板、`bar(color=list)`、关次网格、L 形线、字体嵌入）。
- `references/case-apmcm-2026-d.md`：APMCM 实例（4 张柱状图 + 图 1(c)，含"没改什么"与复现命令）。

**验证**

- MATLAB R2025b 重渲 4 张图，像素尺寸与旧图一致。
- `n=34` 时相邻两色最小 RGB 距离 0.249，相邻同色 0 对。
- 图 1(c) 由满幅十字线改为 L 形定位线，文字不再被穿过。

## v1.1.0 — 2026-12-13

来源：9 张高水平论文图表样本（机器学习 + 材料筛选方向）的吸收。

**新增**

- `SKILL.md`：R4「期刊级多面板图」——统一网格、面板字母、结论式标题、实体→颜色固定、空心/实心第二编码、字体三级、图上标注；description 扩展到多面板/期刊风格/配色语义。
- `references/journal-style.md`：版式、字体、色彩语义、图型选择、标注、matplotlib 配方（`journal_style()`、`panel_label()`、`seq_blue()`）、验收清单。
- `references/case-journal-samples-2026.md`：9 张样本的图型与可吸收点，明确“不临摹具体数据”。
- 验收清单新增 4 条（面板等高、跨面板同色、第二编码、最小字号）。

**兼容**

- R1–R3 不变：R1–R3 管单图配色与网格减法，R4 管整张图的版式与语义一致性，叠加使用。

## Unreleased

- 通用经验：截断纵轴的柱状图改点-杆图；引线设 `HandleVisibility='off'` 防图例污染；次刻度/次网格统一由 `fig_clean` 关闭，关键节点用 `fig_cross` 十字定位；多面板拼图要按最终论文宽度检查字号。
- 案例补充：脚本名与论文图号常错位（APMCM 里 `fig1`→图 1、`fig11`→图 7、`fig8`→图 9、`fig10`→图 10）；回填论文 `figures/` 前先核对映射，别按文件名猜图号。
- 待补：柱数 >60 时的分段/小多图策略；Excel/Origin 配方；"实体→色号"映射表模板。
- 待验证：截断纵轴柱状图改点图/棒棒糖图的统一写法（APMCM 图 8(a) 仍是截断轴）。

## 升级协议

1. 新经验先写进本文件 `Unreleased`，标明来源项目与日期。
2. 稳定后合并到对应 `references/*.md`；`SKILL.md` 只保留跨项目通用的规则。
3. 每次发版递增版本号（语义化：规则变更 = minor，纠错/补充 = patch），并同步 `skills/README.md` 的版本表。
4. 旧版内容不删，用「更正：」追加，保留判断轨迹。
