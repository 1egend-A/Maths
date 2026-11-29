# MATLAB / Octave 配方

> 版本 v1.0.0 · 2026-11-29 · 已在 MATLAB R2025b 与 GNU Octave 11.x 的兼容约束下验证

## 1. 多色柱：公共函数

放到 `matlab/fig_barcat.m`，与其它 `fig_*` helper 同级：

```matlab
function cols = fig_barcat(n)
%FIG_BARCAT 柱状图分类配色：小样本逐柱异色，大样本相邻异色
%   n<=10 取前 n 色；n>10 循环 12 色并按圈做明度分级。
P = [ ...
      0  69 113; ...   %  1 深靛蓝
    173 133  66; ...   %  2 暗金
      0 104  93; ...   %  3 深青
    168  50  42; ...   %  4 砖红
    106  76 147; ...   %  5 紫
     79 122  40; ...   %  6 橄榄绿
    176  58 110; ...   %  7 洋红
     44 125 157; ...   %  8 青蓝
    123  90  60; ...   %  9 棕
    190 122  34; ...   % 10 琥珀
     74  93 138; ...   % 11 石板蓝
     46 125  91] / 255; % 12 海绿
if n <= 0, cols = zeros(0,3); return; end
k    = mod((1:n)' - 1, size(P,1)) + 1;
cols = P(k, :);
if n > 10
    cyc = floor(((1:n)' - 1) / size(P,1));
    fac = [1.00, 1.16, 0.84, 1.30, 0.72];
    f   = fac(mod(cyc, numel(fac)) + 1)';
    cols = min(max(cols .* f, 0), 1);
end
end
```

**不要**用 `0x` 十六进制字面量：Octave 会返回整数类型，`[0x4C 0x78 0xA8]/255` 变成整数除法，颜色被静默换成纯蓝。用十进制或显式 `double()`。

## 2. 逐柱上色（跨 MATLAB/Octave 最稳）

```matlab
hold(ax, 'on');
cols = fig_barcat(numel(cnt));
for k = 1:numel(cnt)
    bar(ax, k, cnt(k), 0.72, 'FaceColor', cols(k,:), ...
        'EdgeColor', 'w', 'LineWidth', 0.6);
end
set(ax, 'XTick', 1:numel(cnt), 'XTickLabel', labels);
```

- 一次 `bar` 画整组再改 `CData` 只在较新 MATLAB 可用，Octave 不稳；**逐柱循环**两边都能跑。
- 白描边让相邻色块分界更干净；柱间本来有留白时也可用 `'EdgeColor','none'`。
- 柱宽保持原值（常见 0.55–0.72），不要因为换色改几何。

## 3. 网格减法 + L 形定位线

在统一 `fig_style(ax, C)` **之后**覆盖：

```matlab
set(ax, 'XGrid','off', 'YGrid','off', ...
        'XMinorGrid','off', 'YMinorGrid','off');
x1 = 1;  y1 = 113;                 % 关键节点：阈值 tau=1，累计 113 行
xl = xlim(ax);  yl = ylim(ax);
plot(ax, [x1 x1], [yl(1) y1], '--', 'Color', C.gray, 'LineWidth', 0.8);
plot(ax, [xl(1) x1], [y1 y1], '--', 'Color', C.gray, 'LineWidth', 0.8);
text(ax, x1*1.12, y1*0.55, '\tau=1', 'Color', C.gray, ...
    'FontSize', 7, 'HorizontalAlignment', 'left');
```

- 竖线只从底轴到节点、横线只从左轴到节点；**不要画满全图**，否则又变成网格，而且会穿过节点上方的数值标注。
- `ylim(ax)(2)` 这种"函数返回后直接索引"在 MATLAB 不合法，先 `yl = ylim(ax)` 再取。

## 4. 独立图件包的路径解析

脚本原来写死"上三级是仓库根"，抽成独立包后找不到 `data/processed/figdata`。加一个 helper：

```matlab
function [FD, OUT] = fig_paths(here)
pkg  = fileparts(here);
root = fileparts(fileparts(fileparts(here)));
if exist(fullfile(pkg, 'figdata'), 'dir')          % 独立包优先
    FD  = fullfile(pkg, 'figdata');
    OUT = fullfile(pkg, 'outputs', 'figures', 'matlab');
else                                                % 原整仓布局
    FD  = fullfile(root, 'data', 'processed', 'figdata');
    OUT = fullfile(root, 'outputs', 'figures', 'matlab');
end
if ~exist(OUT, 'dir'), mkdir(OUT); end
end
```

调用点统一改成：

```matlab
here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
```

## 5. 导出与批处理

```matlab
function fig_export(f, path, wIn, hIn)
set(f, 'PaperUnits','inches', 'PaperSize',[wIn hIn], ...
       'PaperPosition',[0 0 wIn hIn]);
print(f, '-dpng', '-r300', path);
end
```

命令行（Windows，Git Bash 同样可用）：

```bash
matlab -batch "fig1_data_overview; fig8_rank_performance" \
       -sd "D:/project/figures/matlab"
```

- 脚本内部用 `figure('Visible','off')`，不需要桌面会话。
- 一次跑多张时用分号串起来；某张报错不影响前面已出的图。
- 路径统一用正斜杠，避免反斜杠在 shell 里被转义。

## 6. 自检

```matlab
c = fig_barcat(34);
d = sqrt(sum(diff(c).^2, 2));
fprintf('min adjacent RGB dist = %.3f, identical adjacent = %d\n', ...
        min(d), sum(d < 1e-9));
```

验收线：`min(d)` 建议 ≥ 0.20；`identical adjacent` 必须为 0。

## 7. 常见坑

| 现象 | 根因 | 处理 |
| --- | --- | --- |
| 颜色变成纯蓝/纯红 | Octave 的 `0x` 字面量是整数类型 | 用十进制 RGB |
| 落盘出现未登记色 | 网格/半透明叠在柱面上像素混合 | 网格画在数据之下（`Layer','bottom'`）；半透明先用 `fig_tint` 预混 |
| 第 13 根与第 1 根一样 | 只循环色板没做明度分级 | 按圈乘明度系数 |
| 参考线压住数字 | 十字线画满全图 | 改 L 形，或在节点处留缺口 |
| 柱子整高一片 | 纵轴不从 0 起（截断轴） | 改点图/棒棒糖图，或明确标注截断 |
| 独立包跑不通 | 脚本写死仓库根 | 用 `fig_paths` 兜底 |
| Octave 任何 plot 都崩 | 安装路径含中文 | 用 ASCII 目录联接调用 |
