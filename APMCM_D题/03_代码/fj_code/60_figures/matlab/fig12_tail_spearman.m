function fig12_tail_spearman()
%FIG12_TAIL_SPEARMAN 尾部 Spearman ρ 随阈值衰减（局限性主图）
%
%   数据源：fig12_tail.csv 列 = [tail_rho(V<5), tail_rho(V<2)]，5 个 arm
%           fig12_scalars.csv = [n_pos(V<1), n(V<5), n_total]
%   口径：NO2 族 OOF；V<1 正例仅 14 个，尾部 ρ 低是数据上限而非模型失败。
%
%   渲染：MATLAB 与 GNU Octave 通用。不用分组 bar 的复杂参数，改并列两条线。

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

d  = dlmread(fullfile(FD, 'fig12_tail.csv'));
lb = fig_lines(fullfile(FD, 'fig12_tail_labels.csv'));
sc = dlmread(fullfile(FD, 'fig12_scalars.csv'));
xt = 1:size(d, 1);

W = 6.6;  H = 3.8;
f = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);
ax = fig_panel(f, 0.135, 0.80, 0.175, 0.735);
hold(ax, 'on');

h1 = plot(ax, xt, d(:, 1), 'o-', 'Color', C.blue, 'LineWidth', 1.8, ...
    'MarkerFaceColor', C.blue, 'MarkerSize', 5.5);
h2 = plot(ax, xt, d(:, 2), 's-', 'Color', C.orange, 'LineWidth', 1.8, ...
    'MarkerFaceColor', C.orange, 'MarkerSize', 5.5);
set(ax, 'XTick', xt, 'XTickLabel', lb);
try, set(ax, 'XTickLabelRotation', 15); catch, end
ylim(ax, [0, 0.80]);
xlabel(ax, 'surrogate rank d');
ylabel(ax, 'Spearman \rho within tail');
title(ax, sprintf('Tail predictability collapses (V<1 positives n=%d)', round(sc(1))));
lg = legend(ax, [h1 h2], 'V < 5', 'V < 2');
try, set(lg, 'Location', 'northeast', 'FontSize', 9, 'Box', 'off'); catch, end
fig_style(ax, C);
fig_clean(ax);

for k = 1:numel(xt)
    if d(k, 2) < 0.10
        if k == numel(xt)
            text(ax, xt(k) - 0.18, d(k, 2), sprintf('%.3f', d(k, 2)), ...
                'FontSize', 6.5, 'Color', C.orange, 'HorizontalAlignment', 'right', ...
                'VerticalAlignment', 'middle');
        else
            text(ax, xt(k) + 0.18, d(k, 2), sprintf('%.3f', d(k, 2)), ...
                'FontSize', 6.5, 'Color', C.orange, 'HorizontalAlignment', 'left', ...
                'VerticalAlignment', 'middle');
        end
    else
        text(ax, xt(k), d(k, 2) + 0.018, sprintf('%.3f', d(k, 2)), ...
            'FontSize', 6.5, 'Color', C.orange, 'HorizontalAlignment', 'center', ...
            'VerticalAlignment', 'bottom');
    end
end
xl = xlim(ax);  yl = ylim(ax);
text(ax, mean(xl), yl(2) * 0.94, ...
    'near-zero regime for V<2: data limit (n=14 positives), not model failure', ...
    'FontSize', 7, 'Color', C.gray, 'HorizontalAlignment', 'center');

fig_export(f, fullfile(OUT, 'fig12_tail_spearman.png'), W, H);
close(f);
fprintf('WROTE %s\n', fullfile(OUT, 'fig12_tail_spearman.png'));
end
