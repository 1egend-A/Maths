# 期刊级多面板图（Nature / Science 风格）

> 来源：2026-12-13 吸收 9 张高水平论文图表样本（机器学习 + 材料筛选方向）。样本不是用来临摹某一张，而是提炼跨图共有的版式、字体、配色与标注规则。

## 1. 版式：先搭网格，再放图

- 多面板用**统一网格**：同一行面板等高、同一列等宽，面板间距一致；组与组之间用一条极细的浅灰线分隔。
- 面板标签用**小写粗体 a、b、c**，放在坐标区左上角**外侧**（`x≈-0.12, y≈1.05`，`transform=ax.transAxes`），不与标题抢位置。
- 每个面板标题用**陈述句**，一句话说结论（如 “A-site chemistry and recurring Q3 pairs”），不是 “柱状图”“结果对比” 这种图型名。
- 图宽按期刊栏宽设计：单栏约 89 mm，双栏约 183 mm；字号按**最终印刷尺寸**定，不按屏幕。
- 图例优先放面板内空白处或独立图例列；不得压住数据、不得跨面板重复。

## 2. 字体：一套无衬线，三级字号

- 全文统一 Arial / Helvetica（中文图用思源黑体或苹方），不要同图混宋体与无衬线。
- 字号层级建议：面板标题 8–9 pt；轴标签 7–8 pt；刻度与图例 6–7 pt；面板字母 10–11 pt 粗体。
- 只有三类内容加粗：面板字母、关键数值、结论性短语；坐标轴标题不加粗。
- 数字与单位用同一字体；`n = 1,000`、`P < 0.05`、`95% CI` 这类格式全文统一。

## 3. 色彩：一个实体一种颜色，颜色要有语义

- **实体→颜色映射**跨所有面板固定：同一材料/模型/分组在 a、b、c 中始终同色；排序变了颜色也不变。
- 分类色不超过 5–6 种；基线、对照、不显著结果统一用**中性灰**。
- 连续量（误差、命中次数、violation）用**单色渐变**（浅→深蓝/青），不要彩虹色。
- 强调用暖色点缀（金/橙/砖红），与冷色主体形成对比；同图避免两种相近色相邻。
- 颜色不是唯一编码：配合实心/空心、线型、形状、纹理，保证色盲与黑白打印可读。
- 样本中反复出现的组合：蓝 `#3B6FB6`、青 `#2A8C82`、金 `#C0902F`、橙 `#C4622D`、紫 `#6E4B8B`、中性灰 `#7A7F87`、墨色 `#1A1A1A`。

## 4. 图型：按“要回答的问题”选，不按好看选

- 分布比较：小提琴 / 山脊图 + 中位数点 + 原始点；不要只画均值柱。
- 命中/未命中：**空心圆 = 未命中，实心圆 = 命中**；点阵图比热图更易读。
- 多组小比较：small multiples，共享坐标轴；不要把所有系列塞进一张折线图。
- 结构关系（材料对、模型一致性）才用网络图/弦图/径向图；节点大小/连线粗细要有图例。
- 不确定性：半透明带（alpha 0.12–0.18）或带帽误差棒；在图内标注 `n`、区间与检验方法。

## 5. 标注：把结论写在图上

- 关键数值用**带边框的小标签**贴在对应元素旁；阈值/基线用细参考线 + 文字。
- 箭头只指向被解释的元素，箭头数量 ≤ 3；不要用箭头串讲整个流程。
- 每个面板只回答一个问题；标题给出答案，图注补充数据来源、样本量与统计口径。
- 轴只用左/下，去掉上/右框线与多余网格；需要网格时用点线、置于数据下方。

## 6. matplotlib 配方

```python
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

JOURNAL = {
    "ink": "#1A1A1A", "muted": "#7A7F87", "grid": "#D9DDE3",
    "blue": "#3B6FB6", "teal": "#2A8C82", "gold": "#C0902F",
    "orange": "#C4622D", "purple": "#6E4B8B",
}

def journal_style():
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 7,
        "axes.titlesize": 8.5,
        "axes.labelsize": 7.5,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "legend.fontsize": 6.5,
        "axes.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 2.5,
        "ytick.major.size": 2.5,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "mathtext.fontset": "custom",
        "mathtext.rm": "Arial", "mathtext.it": "Arial:italic",
        "mathtext.bf": "Arial:bold",
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "savefig.facecolor": "white",
    })

def panel_label(ax, s, x=-0.12, y=1.04):
    ax.text(x, y, s, transform=ax.transAxes, fontsize=10.5,
            fontweight="bold", va="bottom", ha="left", color=JOURNAL["ink"])

def seq_blue():
    return LinearSegmentedColormap.from_list(
        "seq_blue", ["#EEF3F9", "#B8D1E8", "#5C8FC4", "#2E5F9E", "#16365F"])
```

- 面板字母用 `panel_label(ax, "a")`；同一行统一 `y`，避免高低不齐。
- 网格：默认关闭；确需时 `ax.grid(axis="y", ls=":", lw=0.5, color=JOURNAL["grid"])` + `ax.set_axisbelow(True)`。
- 点阵：`ax.scatter(hit_x, hit_y, s=18, facecolors=color, edgecolors="none")` 表示命中；
  `facecolors="white", edgecolors=color, linewidths=0.7` 表示未命中。
- 小提琴：`ax.violinplot(..., showextrema=False)` 后叠加中位数点与 `n`；不要同时画箱线图。

## 7. 验收清单

- [ ] 面板等高、等宽、标签位置一致；字母在坐标区外左上角
- [ ] 同实体跨面板同色；基线/不显著统一灰色
- [ ] 只有面板字母、关键数值、结论短语加粗
- [ ] 字号按最终印刷宽度检查，最小刻度 ≥ 6 pt
- [ ] 图例不压数据；每面板只回答一个问题
- [ ] 颜色之外还有形状/线型编码；黑白打印仍可读
- [ ] 所有 `n`、单位、区间、检验方法可在图内或图注找到
