# matplotlib 配方

> 版本 v1.0.0 · 2026-11-29 · matplotlib 3.9 / 3.11

## 1. 色板与取色

```python
PALETTE = [
    "#004571", "#AD8542", "#00685D", "#A8322A",   # 前四色 = 项目主色
    "#6A4C93", "#4F7A28", "#B03A6E", "#2C7D9D",
    "#7B5A3C", "#BE7A22", "#4A5D8A", "#2E7D5B",
]

def cat_colors(n):
    """n<=10 逐项异色；n>10 循环并做明度分级，保证相邻不同。"""
    import colorsys
    cols = []
    for i in range(n):
        c = PALETTE[i % len(PALETTE)]
        cyc = i // len(PALETTE)
        fac = [1.00, 1.16, 0.84, 1.30, 0.72][cyc % 5]
        r, g, b = (int(c[j:j+2], 16) / 255 for j in (1, 3, 5))
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        r, g, b = colorsys.hls_to_rgb(h, min(max(l * fac, 0), 1), s)
        cols.append((r, g, b))
    return cols
```

## 2. 柱状图

```python
cols = cat_colors(len(values))
bars = ax.bar(x, values, width=0.72, color=cols,
              edgecolor="white", linewidth=0.6)
```

- `color=` 直接收 list，按柱逐个上色，不需要循环。
- 数值标注仍要保留：`ax.bar_label(bars, fmt="%.3f", padding=2, fontsize=7)`。

## 3. 网格减法 + L 形定位线

```python
ax.grid(False)
ax.minorticks_off()                 # 关次刻度
# log 轴还要显式清掉次刻度定位器
from matplotlib.ticker import NullLocator
ax.xaxis.set_minor_locator(NullLocator())
ax.yaxis.set_minor_locator(NullLocator())

x1, y1 = 1.0, 113
ax.vlines(x1, ax.get_ylim()[0], y1, colors="#7A7F87",
          linestyles="--", linewidth=0.8)
ax.hlines(y1, ax.get_xlim()[0], x1, colors="#7A7F87",
          linestyles="--", linewidth=0.8)
ax.text(x1 * 1.12, y1 * 0.55, r"$\tau=1$", color="#7A7F87", fontsize=7)
```

- 不要 `ax.grid(True, which="both")`；log 轴的 `which="both"` 是虚线灾难的源头。
- `axhline/axvline` 默认画满整幅；定位节点用 `hlines/vlines` 限定端点。

## 4. 字体与导出

```python
import matplotlib
matplotlib.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans"],
    "pdf.fonttype": 42,          # TrueType，文字可编辑可检索
    "ps.fonttype": 42,
    "svg.fonttype": "none",
    "mathtext.fontset": "custom",
    "mathtext.rm": "Arial", "mathtext.it": "Arial:italic",
    "mathtext.bf": "Arial:bold",
    "axes.linewidth": 0.6,
})
fig.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
```

## 5. 常见坑

| 现象 | 根因 | 处理 |
| --- | --- | --- |
| 同图两套无衬线体 | mathtext 回落到 DejaVu | 显式设 `mathtext.fontset="custom"` 并钉 Arial |
| 网格线压住柱子 | 网格 zorder 高于 patch | `ax.set_axisbelow(True)` |
| 颜色循环被覆盖 | 多次 `bar` 调用重置 cycle | 一次性传 `color=list` |
| PDF 文字不可搜 | 默认 Type 3 | `pdf.fonttype=42` |
| 导出裁掉标注 | `bbox_inches` 默认 | `bbox_inches="tight"`，并留 `pad_inches` |
