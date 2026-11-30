function fig3_budget_curve()
%FIG3_BUDGET_CURVE 稀有目标召回 vs 标注预算（含随机基线）
%
%   数据源：figdata/fig3_budget.csv 列 = [labels, recall@10, @50, @200]
%           fig3_scalars.csv = [n_pool, reps]
%   口径：随机基线 = k / n_pool（无放回抽 k 个命中近靶的期望比例）
%
%   渲染：MATLAB 与 Octave 通用。无 yline：用 plot + text 手画基线。

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

d  = dlmread(fullfile(FD, 'fig3_budget.csv'));
sc = dlmread(fullfile(FD, 'fig3_scalars.csv'));
nPool = sc(1);
reps  = sc(2);

W = 5.8;  H = 3.6;
f  = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);
ax = fig_panel(f, 0.135, 0.815, 0.165, 0.745);
hold(ax, 'on');

xlim(ax, [d(1,1) * 0.72, d(end,1) * 1.45]);
ylim(ax, [0, max(d(:,4)) * 1.22]);
set(ax, 'XScale', 'log');

b50 = 50 / nPool;
b10 = 10 / nPool;
% 两条随机基线只差 0.015，在 0-0.86 的轴上贴标签必然重叠。
% 改放进图例：既分得开，也不必在轴上抢位置。
hr1 = plot(ax, xlim(ax), [b50 b50], ':', 'Color', C.gray, 'LineWidth', 1.4);
hr2 = plot(ax, xlim(ax), [b10 b10], '--', 'Color', C.gray, 'LineWidth', 1.4);

h1 = plot(ax, d(:,1), d(:,2), 'o-', 'Color', C.blue,  'LineWidth', 1.6, ...
    'MarkerFaceColor', C.blue,  'MarkerSize', 5);
h2 = plot(ax, d(:,1), d(:,3), 's-', 'Color', C.orange, 'LineWidth', 1.6, ...
    'MarkerFaceColor', C.orange, 'MarkerSize', 5);
h3 = plot(ax, d(:,1), d(:,4), '^-', 'Color', C.green, 'LineWidth', 1.6, ...
    'MarkerFaceColor', C.green, 'MarkerSize', 5);

xlabel(ax, 'labeled samples (DFT calls)');
ylabel(ax, 'recall of near-targets (V<1)');
title(ax, sprintf('Rare-target recall vs budget (NO_2, pool=%s)', grpdigits(nPool)));

lg = legend(ax, [h1 h2 h3 hr1 hr2], 'recall@10', 'recall@50', 'recall@200', ...
    'random@10', 'random@50');
try, set(lg, 'Location', 'northwest', 'FontSize', 9, 'Box', 'off'); catch, end
try, set(lg, 'Box', 'off'); catch, end
fig_style(ax, C);
fig_clean(ax);
fig_cross(ax, d(1,1), d(1,3));
fig_cross(ax, d(end,1), d(end,3));

xl = xlim(ax);  yl = ylim(ax);
text(ax, xl(2) * 0.97, yl(1) + 0.03 * (yl(2) - yl(1)), sprintf('reps = %d', reps), ...
    'FontSize', 6.5, 'Color', C.gray, ...
    'HorizontalAlignment', 'right', 'VerticalAlignment', 'bottom');

fig_export(f, fullfile(OUT, 'fig3_budget_curve.png'), W, H);
close(f);
fprintf('WROTE %s\n', fullfile(OUT, 'fig3_budget_curve.png'));
end

% ------------------------------------------------------------------ local
function s = grpdigits(x)
s = sprintf('%d', round(x));
if numel(s) > 3
    s = [s(1:end-3) ',' s(end-2:end)];
end
end
