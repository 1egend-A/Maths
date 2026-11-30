function fig10_bootstrap_coverage()
%FIG10_BOOTSTRAP_COVERAGE 候选集合的入选频率与累计覆盖（"为什么不能报唯一最优"主图）
%
%   数据源：fig10_freq.csv / fig10_labels.csv  = top5 入选频率
%           fig10_coverage.csv = [k, cumulative coverage]
%           fig10_scalars.csv  = [top1, top3, top5, k@0.5, k@0.8, n_distinct]
%   口径：(A,B) 对重采样 500 次；n_distinct_argmin=35。
%
%   渲染：MATLAB 与 GNU Octave 通用。

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

fr = dlmread(fullfile(FD, 'fig10_freq.csv'));   fr = fr(:);
lb = fig_lines(fullfile(FD, 'fig10_labels.csv'));
cv = dlmread(fullfile(FD, 'fig10_coverage.csv'));
sc = dlmread(fullfile(FD, 'fig10_scalars.csv'));

W = 9.4;  H = 3.6;
f = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);
b = 0.185;  h = 0.70;  w = 0.355;  XS = [0.075 0.545];

% ---- (a) top5 入选频率 ----------------------------------------------
ax1 = fig_panel(f, XS(1), w, b, h);
hold(ax1, 'on');
% 5 个候选 ⇒ 每根柱一种不同颜色（n<=10 规则）。
cols = fig_barcat(numel(fr));
for k = 1:numel(fr)
    bar(ax1, k, fr(k), 0.62, 'FaceColor', cols(k, :), 'EdgeColor', 'w');
end
plot(ax1, [0.5 numel(fr)+0.5], [0.5 0.5], '--', 'Color', C.gray, 'LineWidth', 1.1);
text(ax1, numel(fr)+0.45, 0.515, '0.5', 'Color', C.gray, 'FontSize', 7, ...
    'HorizontalAlignment', 'right');
set(ax1, 'XTick', 1:numel(fr), 'XTickLabel', lb);
try, set(ax1, 'XTickLabelRotation', 18); catch, end
ylim(ax1, [0, 0.30]);
ylabel(ax1, 'selection frequency');
title(ax1, sprintf('(a) Top-5 candidates (n_{distinct}=%d)', round(sc(6))));
for k = 1:numel(fr)
    text(ax1, k, fr(k) + 0.008, sprintf('%.3f', fr(k)), 'FontSize', 7, ...
        'Color', C.ink, 'HorizontalAlignment', 'center');
end
fig_style(ax1, C);
fig_clean(ax1);

% ---- (b) 累计覆盖曲线 ------------------------------------------------
ax2 = fig_panel(f, XS(2), w, b, h);
hold(ax2, 'on');
h1 = plot(ax2, cv(:, 1), cv(:, 2), 'o-', 'Color', C.blue, 'LineWidth', 1.8, ...
    'MarkerFaceColor', C.blue, 'MarkerSize', 6);
% 参考线的横跨范围与 xlim 都必须由数据长度决定：曲线点数是候选数（v3 为 top-8），
% 写死 7.5/7.3 会让第 8 个点和 k=8 标注落到坐标框外（原图瑕疵，2026-11-26 修）。
KMAX = max(cv(:, 1));
plot(ax2, [0.5 KMAX + 0.5], [0.5 0.5], ':', 'Color', C.gray, 'LineWidth', 1.0);
plot(ax2, [0.5 KMAX + 0.5], [0.8 0.8], ':', 'Color', C.gray, 'LineWidth', 1.0);
k08 = NaN;
for lev = [0.5 0.8]
    kk = cv(find(cv(:, 2) >= lev, 1), 1);
    if lev == 0.8, k08 = kk; end
    plot(ax2, [kk kk], [0 lev], '--', 'Color', C.green, 'LineWidth', 0.9);
    % 放右侧：xlim 已按 KMAX 右扩 0.6，末端的 k 也不会被框线裁掉；放左侧会压在曲线上
    text(ax2, kk + 0.14, lev + 0.03, sprintf('k=%d', kk), 'Color', C.green, 'FontSize', 7);
end
xlim(ax2, [0.5 KMAX + 0.6]);  ylim(ax2, [0, 0.92]);
set(ax2, 'XTick', 1:KMAX);
xlabel(ax2, 'number of candidates k');
ylabel(ax2, 'cumulative selection coverage');
% 标题里的"needs N pairs"必须与红线一致，不能写死（v2 的 7 → v3 的 8）
title(ax2, sprintf('(b) Coverage: 0.8 needs %d pairs', k08));
% 图例必须让开右上的 k@0.8 标注（默认 northeast 会压在 k=8 的红字上）
lg2 = legend(ax2, h1, 'bootstrap coverage');
try, set(lg2, 'Location', 'southeast', 'FontSize', 9, 'Box', 'off'); catch, end
try, set(gca, 'Box', 'off'); catch, end
fig_style(ax2, C);
fig_clean(ax2);

fig_export(f, fullfile(OUT, 'fig10_bootstrap_coverage.png'), W, H);
close(f);
fprintf('WROTE %s\n', fullfile(OUT, 'fig10_bootstrap_coverage.png'));
end
