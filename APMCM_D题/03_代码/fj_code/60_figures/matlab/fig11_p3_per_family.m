function fig11_p3_per_family()
%FIG11_P3_PER_FAMILY P3 的三个 per-X 最优（并列条形）
%
%   数据源：fig11_best.csv 列 = [V_hat, g]（O3, FO2, NO2 顺序）
%           fig11_labels.csv = "族: A-B" 文本
%   口径：每个 X 族独立构造 QUBO 后取精确最优；P3 选 O3 是族水平差异，
%         不是同族内 A/B 的比较。
%
%   渲染：MATLAB 与 GNU Octave 通用。不用 yline。

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

d  = dlmread(fullfile(FD, 'fig11_best.csv'));
lb = fig_lines(fullfile(FD, 'fig11_labels.csv'));
assert(size(d, 1) == 3, 'fig11: 应为 3 个族');

W = 5.9;  H = 3.7;
f = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);
ax = fig_panel(f, 0.145, 0.80, 0.17, 0.74);
hold(ax, 'on');

% 按 V_hat 升序排（O3 < FO2 < NO2），与论文叙述顺序一致
[v, ix] = sort(d(:, 1));
% 3 个族 ⇒ 每根柱一种不同颜色（n<=10 规则）。
cols = fig_barcat(3);
for k = 1:3
    bar(ax, k, v(k), 0.55, 'FaceColor', cols(k, :), 'EdgeColor', 'w');
    text(ax, k, v(k) + 0.09, sprintf('%.3f', v(k)), ...
        'FontSize', 9, 'Color', C.ink, 'HorizontalAlignment', 'center');
end
set(ax, 'XTick', 1:3, 'XTickLabel', lb(ix));
ylim(ax, [0, max(v) * 1.20]);
xlabel(ax, 'X family : selected pair');
% octave/MATLAB 的 tex 解释器对 \hat{V} 与 \^{V} 都不可靠（实测前者掉成 "hatV"、
% 后者掉成 "^V"）⇒ 直接用纯文本，字形一致且不会被解释器改写
ylabel(ax, 'best V-hat in family');
title(ax, 'P3: per-family optima (lower is better)');
fig_style(ax, C);
fig_clean(ax);

xl = xlim(ax);  yl = ylim(ax);
text(ax, xl(2) * 0.99, yl(2) * 0.95, ...
    'P3 selects O3: family-level gap', 'FontSize', 7, 'Color', C.gray, ...
    'HorizontalAlignment', 'right');

fig_export(f, fullfile(OUT, 'fig11_p3_per_family.png'), W, H);
close(f);
fprintf('WROTE %s\n', fullfile(OUT, 'fig11_p3_per_family.png'));
end
