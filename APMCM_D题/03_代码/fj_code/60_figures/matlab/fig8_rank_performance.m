function fig8_rank_performance()
%FIG8_RANK_PERFORMANCE 秩-性能曲线：ρ 随秩几乎不变，参数量差 18 倍
%
%   数据源：figdata/fig8_rank.csv 列 = [n_params, spearman, recall@50_Vlt1]
%           fig8_rank_labels.csv = 5 个 arm 标签
%   口径：NO2 族 GroupKFold(5) 折外；d=52_shrunk 是两阶段回拟合，单列展示
%
%   渲染：MATLAB 与 GNU Octave 通用。不用 yyaxis（Octave 无）——双指标画两个面板。

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

d = dlmread(fullfile(FD, 'fig8_rank.csv'));
lbl = fig_lines(fullfile(FD, 'fig8_rank_labels.csv'));
assert(size(d, 1) == numel(lbl), 'fig8: 标签与数据行数不一致');

W = 9.4;  H = 3.5;
f = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);
b = 0.185;  h = 0.70;  w = 0.355;  XS = [0.075 0.545];
xt = 1:size(d, 1);

% ---- (a) Spearman ρ --------------------------------------------------
ax1 = fig_panel(f, XS(1), w, b, h);
hold(ax1, 'on');
% 5 个 arm ⇒ 每根柱一种不同颜色（n<=10 规则）。
cols = fig_barcat(numel(xt));
for k = 1:numel(xt)
    bar(ax1, xt(k), d(k, 2), 0.62, 'FaceColor', cols(k, :), 'EdgeColor', 'w');
end
set(ax1, 'XTick', xt, 'XTickLabel', lbl);
try, set(ax1, 'XTickLabelRotation', 20); catch, end
ylim(ax1, [0.84, 0.92]);
ylabel(ax1, 'OOF Spearman \rho');
title(ax1, '(a) Ranking quality barely moves');
for k = 1:numel(xt)
    text(ax1, xt(k), d(k, 2) + 0.003, sprintf('%.4f', d(k, 2)), ...
        'FontSize', 7, 'Color', C.ink, 'HorizontalAlignment', 'center');
end
fig_style(ax1, C);

% ---- (b) 参数量 + recall（两条线量纲不同，分左右标注而不共用轴）----
ax2 = fig_panel(f, XS(2), w, b, h);
hold(ax2, 'on');
yy = d(:, 1) / d(1, 1);                 % 相对参数量，无量纲
h1 = plot(ax2, xt, yy, 's-', 'Color', C.red, 'LineWidth', 1.6, ...
    'MarkerFaceColor', C.red, 'MarkerSize', 6);
h2 = plot(ax2, xt, d(:, 3), 'o-', 'Color', C.green, 'LineWidth', 1.6, ...
    'MarkerFaceColor', C.green, 'MarkerSize', 6);
set(ax2, 'XTick', xt, 'XTickLabel', lbl);
try, set(ax2, 'XTickLabelRotation', 20); catch, end
ylim(ax2, [0, max(yy) * 1.18]);   % 给顶部参数标注留空间，否则 3097 被裁
ylabel(ax2, 'parameters / d=4  (times)');
xlabel(ax2, 'surrogate rank d');
title(ax2, sprintf('(b) Cost x%d, recall non-monotone', round(d(end-1, 1) / d(1, 1))));
off = 1.20 * ones(1, numel(xt));
for k = 1:numel(xt)
    text(ax2, xt(k), yy(k) + off(k), sprintf('%d', round(d(k, 1))), ...
        'FontSize', 6.5, 'Color', C.red, 'HorizontalAlignment', 'center');
end
lg = legend(ax2, [h1 h2], 'relative #params', 'recall@50 (V<1)');
try, set(lg, 'Location', 'northwest', 'FontSize', 9, 'Box', 'off'); catch, end
fig_style(ax2, C);
fig_clean(ax2);

fig_export(f, fullfile(OUT, 'fig8_rank_performance.png'), W, H);
close(f);
fprintf('WROTE %s\n', fullfile(OUT, 'fig8_rank_performance.png'));
end
