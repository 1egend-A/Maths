function fig13_lambda_sweep()
%FIG13_LAMBDA_SWEEP λ 扫描：可行性、margin 与最优能量
%
%   数据源：fig13_lambda.csv 列 = [lam_ratio, margin, viol_min_energy, feasible]
%           fig13_scalars.csv = [lam_critical, lam_used, used_over_crit, obj_star]
%   口径：λ/λ*=0.9 不可行、1.0 起可行；论文取 2λ* 是安全余量，不是临界值本身。
%
%   渲染：MATLAB 与 GNU Octave 通用。不用 yyaxis；两面板分别画 margin 与能量。

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

d  = dlmread(fullfile(FD, 'fig13_lambda.csv'));
sc = dlmread(fullfile(FD, 'fig13_scalars.csv'));
crit = sc(1);  usedRatio = sc(3);  objStar = sc(4);

W = 9.4;  H = 3.5;
f = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);
b = 0.185;  h = 0.70;  w = 0.355;  XS = [0.075 0.545];

% ---- (a) margin vs λ/λ*（近临界区，x 截断到 2.2）-------------------
ax1 = fig_panel(f, XS(1), w, b, h);
hold(ax1, 'on');
sel = d(:, 1) <= 2.2;
plot(ax1, [min(d(sel,1)) max(d(sel,1))], [0 0], ':', 'Color', C.gray, 'LineWidth', 1.0);
h1 = plot(ax1, d(sel, 1), d(sel, 3), 'o-', 'Color', C.blue, 'LineWidth', 1.6, ...
    'MarkerFaceColor', C.blue, 'MarkerSize', 6);
bad = sel & (d(:, 4) == 0);
plot(ax1, d(bad, 1), d(bad, 3), 's', 'Color', C.red, 'MarkerFaceColor', C.red, 'MarkerSize', 7);
yl1 = ylim(ax1);                  % 必须先画数据再取 ylim，否则竖线只到默认高度
plot(ax1, [1 1], yl1, '--', 'Color', C.green, 'LineWidth', 1.1);
plot(ax1, [usedRatio usedRatio], yl1, '--', 'Color', C.orange, 'LineWidth', 1.1);
ylim(ax1, yl1);
set(ax1, 'XScale', 'log');
xlabel(ax1, '\lambda / \lambda^*');
ylabel(ax1, 'constraint margin  (g - target)');
title(ax1, sprintf('(a) Feasible only from ratio = 1'));
text(ax1, 1.03, max(d(sel, 3)) * 0.82, '\lambda^*', 'Color', C.green, 'FontSize', 7);
text(ax1, usedRatio * 1.04, max(d(sel, 3)) * 0.60, '2\lambda^* used', ...
    'Color', C.orange, 'FontSize', 7);
fig_style(ax1, C);
fig_clean(ax1);

% ---- (b) 次优间隙 δ₂ 与 margin 的关系（解释为何 2λ* 有余量）----------
% 原全范围图被 ratio=10^4 处的 margin~1.3e6 拉平，近临界区完全看不见；
% 论文论点是「λ/λ*≥1 可行、取 2λ* 留安全余量」，因此截断到 2.5。
ax2 = fig_panel(f, XS(2), w, b, h);
hold(ax2, 'on');
sel2 = d(:, 1) <= 2.5;
plot(ax2, [min(d(sel2,1)) max(d(sel2,1))], [0 0], ':', 'Color', C.gray, 'LineWidth', 1.0);
h3 = plot(ax2, d(sel2, 1), d(sel2, 3), 'o-', 'Color', C.blue, 'LineWidth', 1.6, ...
    'MarkerFaceColor', C.blue, 'MarkerSize', 6);
plot(ax2, [1 1], ylim(ax2), '--', 'Color', C.green, 'LineWidth', 1.0);
set(ax2, 'XScale', 'log');
xlabel(ax2, '\lambda / \lambda^*');
ylabel(ax2, 'constraint margin');
title(ax2, sprintf('(b) \\lambda^* = %.2f, g* = %.4f', crit, objStar));
for k = find(sel2)'
    r = d(k, 1);
    if r == 1 || r == 2
        text(ax2, r, d(k, 3) + 14, sprintf('ratio=%g', r), ...
            'FontSize', 6.8, 'Color', C.ink, 'HorizontalAlignment', 'center');
    end
end
lg = legend(ax2, h3, 'margin at min-energy state');
try, set(lg, 'Location', 'southeast', 'FontSize', 9, 'Box', 'off'); catch, end
fig_style(ax2, C);
fig_clean(ax2);

fig_export(f, fullfile(OUT, 'fig13_lambda_sweep.png'), W, H);
close(f);
fprintf('WROTE %s\n', fullfile(OUT, 'fig13_lambda_sweep.png'));
end
