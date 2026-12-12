# 图表选型：按“要回答的问题”选图

> 目标不是图多，而是**每种数据结构都有更准确的默认图型**。先回答五个问题，再查矩阵；不要先选图再找数据。

## 选型五问

1. **变量结构**：一个变量、两个变量、还是多维/多组？
2. **比较对象**：组间、时间前后、个体内部、还是与基线/阈值比？
3. **要不要看分布**：只关心中心趋势，还是尾部、离群、双峰也重要？
4. **不确定性**：有没有误差、置信区间、样本量差异？
5. **读者要做的判断**：排序、显著性、趋势、组成、异常，还是模型校准？

## 选型矩阵

| 数据结构 / 问题 | 首选 | 备选 | 避免 |
| --- | --- | --- | --- |
| 单变量分布 | 小提琴 + 箱线 + 散点（raincloud）、ECDF | 直方图（标 n） | 只画均值柱、3D 饼图 |
| 少量组间比较 | 点图 + 95% CI、带散点的柱 | 带误差棒的柱（基线为 0 时） | 截断纵轴的柱、只标星号 |
| 配对/前后 | 配对斜率图、差值图（Gardner–Altman） | 哑铃图 | 两组独立柱状图 |
| 多组 × 多指标 | small multiples、效应量热图 | 分组点图 | 把十几个系列塞进一张折线 |
| 时间趋势 | 折线 + 不确定性带 | 阶梯图（离散事件） | 堆叠面积遮住系列、双轴 |
| 组成/比例 | 100% 堆叠条（≤5 类）、treemap | 分组堆叠条 | 3D 饼图、环形图占比过多 |
| 相关性 | 散点 + 密度/hexbin + 拟合与 CI | 等高线、PCA biplot | 双轴折线冒充相关 |
| 排名 | 点-杆/棒棒糖、bump chart | 排序条 | 按字母排序的条 |
| 高维/多特征 | 热图（带数值）、平行坐标、相关矩阵 | 雷达图（≤6 轴） | 雷达轴过多、无刻度 |
| 分类性能 | 行归一化混淆矩阵 + 每类 F1 点图 | ROC/PR、校准曲线 | 只报 accuracy、混淆矩阵不归一化 |
| 不确定性 | 误差棒/CI 带、bootstrap 分布、forest plot | 箱线 + 散点 | 用 SD 冒充 95% CI |
| 个体异质性 | 每人一条线、small multiples | 按人分面 | 只报总体均值 |
| 模型比较/显著性 | forest plot、配对差值图 | 点图 + 检验注释 | 柱 + 星号、无效应量 |
| 消融 | waterfall、点图（相对基线） | 分组条 | 堆叠条掩盖基线 |
| 流程/结构 | 示意图、流程图 | 网络图（有图例） | 用数据图硬画流程 |

## 十个可复用模板（matplotlib）

### 1. Raincloud（分布 + 箱线 + 散点）

```python
def raincloud(ax, groups, values, colors):
    for i, (g, v, c) in enumerate(zip(groups, values, colors)):
        parts = ax.violinplot(v, positions=[i], widths=0.7, showextrema=False)
        for pc in parts["bodies"]:
            pc.set_facecolor(c); pc.set_alpha(0.25); pc.set_edgecolor("none")
        ax.boxplot(v, positions=[i], widths=0.12, showfliers=False,
                   medianprops=dict(color=c, lw=1.2))
        jitter = (np.random.RandomState(0).rand(len(v)) - 0.5) * 0.18
        ax.scatter(i + jitter, v, s=5, color=c, alpha=0.55, linewidths=0)
    ax.set_xticks(range(len(groups))); ax.set_xticklabels(groups)
```

### 2. 点图 + 95% CI

```python
ax.errorbar(means, range(len(labels)), xerr=[means - los, his - means],
            fmt="o", ms=4, color=c, ecolor=c, elinewidth=0.9, capsize=2)
ax.set_yticks(range(len(labels))); ax.set_yticklabels(labels)
ax.axvline(baseline, color="#7A7F87", lw=0.7, ls=":")
```

### 3. 配对斜率图

```python
for a, b in zip(pre, post):
    ax.plot([0, 1], [a, b], color="#7A7F87", lw=0.7, alpha=0.6)
ax.scatter(np.zeros(len(pre)), pre, s=10, color=c1)
ax.scatter(np.ones(len(post)), post, s=10, color=c2)
ax.set_xticks([0, 1]); ax.set_xticklabels(["前", "后"])
```

### 4. ECDF（比直方图更精确）

```python
x = np.sort(v); y = np.arange(1, len(x) + 1) / len(x)
ax.step(x, y, where="post", color=c, lw=1.2)
ax.set_ylabel("累积比例"); ax.set_xlabel("指标")
```

### 5. Forest plot（多模型/多组效应）

```python
ax.errorbar(effects, range(len(labels)), xerr=cis, fmt="s", ms=4,
            color=c, ecolor=c, capsize=2)
ax.axvline(0, color="#7A7F87", lw=0.7)
ax.set_yticks(range(len(labels))); ax.set_yticklabels(labels)
```

### 6. 带数值的热图

```python
im = ax.imshow(mat, cmap=seq_blue(), vmin=0, vmax=1, aspect="auto")
for i in range(mat.shape[0]):
    for j in range(mat.shape[1]):
        ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center",
                fontsize=6, color="white" if mat[i, j] > 0.6 else "#1A1A1A")
```

### 7. 校准曲线

```python
ax.plot([0, 1], [0, 1], ls=":", color="#7A7F87", lw=0.8)
ax.plot(mean_pred, frac_pos, "o-", color=c, ms=3, lw=1.0)
ax.fill_between(mean_pred, lo, hi, color=c, alpha=0.15, linewidth=0)
ax.set_xlabel("预测概率"); ax.set_ylabel("实际频率")
```

### 8. 按受试者（每人一条线）

```python
for sid, g in df.groupby("subject"):
    g = g.sort_values("x")
    ax.plot(g["x"], g["y"], color="#7A7F87", lw=0.5, alpha=0.5)
ax.plot(overall_x, overall_y, color=c, lw=1.6, label="总体")
```

### 9. 消融 waterfall

```python
delta = np.diff([baseline] + ablations)
ax.bar(range(len(delta)), delta, color=[pos if d > 0 else neg for d in delta])
ax.axhline(0, color="#1A1A1A", lw=0.8)
```

### 10. 混淆矩阵（行归一化 + 支持数）

```python
cm = cm / cm.sum(1, keepdims=True)
im = ax.imshow(cm, cmap="Blues", vmin=0, vmax=1)
for i in range(cm.shape[0]):
    for j in range(cm.shape[1]):
        ax.text(j, i, f"{cm[i, j]*100:.0f}", ha="center", va="center",
                fontsize=6, color="white" if cm[i, j] > 0.55 else "#1A1A1A")
ax.set_xlabel("预测"); ax.set_ylabel("真实")
```

## 组合原则

- 同一张图最多两种图型（如 raincloud + 点图）；三种以上先拆面板。
- 能直接标在图上就不放图例；图例超过 6 项改为直接标注或分面。
- 比较同一指标时共享坐标轴；确实要不同尺度，明确标注并避免并排误导。
- 多面板的图型可以不同，但**颜色语义、字体、线宽、点大小必须一致**。
