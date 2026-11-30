function fig1_data_overview()
%FIG1_DATA_OVERVIEW 数据概览：V 分布 / X 族行数 / 稀有度阶梯
%
%   数据源：data/processed/figdata/fig1*.csv
%   口径：三面板都只用 labeled 15,225 行；holdout 3,703 行无 V，不得进图
%
%   渲染：MATLAB 与 GNU Octave 通用（只使用两者共有的函数）。
%     - 无 tiledlayout：用 fig_panel 手工定位
%     - 无 histogram：用 hist + bar
%     - 无 exportgraphics：用 fig_export(print)
%     - 无 readmatrix：用 dlmread

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

logV  = dlmread(fullfile(FD, 'fig1a_logV.csv'));  logV = logV(:);
names = fig_lines(fullfile(FD, 'fig1b_names.csv'));
cnt   = dlmread(fullfile(FD, 'fig1b_counts.csv')); cnt = cnt(:);
lad   = dlmread(fullfile(FD, 'fig1c_ladder.csv'));
meta  = dlmread(fullfile(FD, 'fig1_meta.csv'));    nLab = meta(2);

assert(numel(names) == numel(cnt), ...
    'fig1: names(%d) 与 counts(%d) 数量不一致', numel(names), numel(cnt));

W = 9.6;  H = 3.1;
f = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);

b = 0.175;  h = 0.700;  w = 0.258;
XS = [0.060 0.393 0.727];

% ---- (a) V 的分布（取对数） ------------------------------------------
% 显式给 bin 边界再 histc，不用 hist(Y,n)：hist 的 n 版会自选"好看"的量程，
% Octave 下把横轴撑到 -3..3，图上一大片空白。
ax1 = fig_panel(f, XS(1), w, b, h);
edg = linspace(-0.7, 2.05, 61);
ctr = (edg(1:end-1) + edg(2:end)) / 2;
bc  = histc(logV, edg);
bc  = bc(1:end-1);                       % 丢掉 "恰好等于最后一个边界" 那一桶
bar(ax1, ctr, bc, 1, 'FaceColor', C.blue, 'EdgeColor', 'none');
hold(ax1, 'on');
xlim(ax1, [edg(1), edg(end)]);
yl = [0, max(bc) * 1.22];
ylim(ax1, yl);
ths = [0.5 1 2];
yof = [0.97 0.86 0.75];                  % 三条标签错开高度，否则 7pt 也叠成一片
for k = 1:numel(ths)
    xv = log10(ths(k));
    plot(ax1, [xv xv], yl, '--', 'Color', C.red, 'LineWidth', 0.8);
    text(ax1, xv, yl(2) * yof(k), sprintf('V=%g', ths(k)), 'Color', C.red, ...
        'FontSize', 7, 'HorizontalAlignment', 'center', 'VerticalAlignment', 'top');
end
xlabel(ax1, 'log_{10}(V + 10^{-3})');
ylabel(ax1, 'count');
title(ax1, sprintf('(a) Violation degree V (n=%s)', grpdigits(nLab)));
fig_style(ax1, C);

% ---- (b) 每个 X 族的行数 ---------------------------------------------
ax2 = fig_panel(f, XS(2), w, b, h);
hold(ax2, 'on');
% 7 根柱 ⇒ 每根一种不同颜色（n<=10 规则）；柱间留白本就存在，白描边让分界更干净。
cols = fig_barcat(numel(cnt));
for k = 1:numel(cnt)
    bar(ax2, k, cnt(k), 0.72, 'FaceColor', cols(k, :), ...
        'EdgeColor', 'w', 'LineWidth', 0.6);
end
set(ax2, 'XTick', 1:numel(cnt), 'XTickLabel', names);
try, xtickangle(ax2, 45); catch, end
ylim(ax2, [0, max(cnt) * 1.15]);
ylabel(ax2, 'rows');
title(ax2, '(b) Rows per X family');
fig_style(ax2, C);

% ---- (c) 稀有度阶梯 ---------------------------------------------------
ax3 = fig_panel(f, XS(3), w, b, h);
semilogy(ax3, lad(:,1), lad(:,2), 'o-', 'Color', C.blue, ...
    'LineWidth', 1.6, 'MarkerFaceColor', C.blue, 'MarkerSize', 5);
hold(ax3, 'on');
xlim(ax3, [8e-3 14]);
ylim(ax3, [1 1200]);
set(ax3, 'XScale', 'log');
for k = 1:size(lad, 1)
    text(ax3, lad(k,1), lad(k,2) * 1.35, sprintf('%d', lad(k,2)), ...
        'FontSize', 7, 'Color', C.ink, 'HorizontalAlignment', 'center');
end
xlabel(ax3, 'threshold \tau');
ylabel(ax3, '# rows with V \leq \tau');
title(ax3, '(c) Rarity ladder');
fig_style(ax3, C);
% 关掉全部网格与 log 轴的次刻度（次刻度就是坐标轴上那些小突起）。
% 每个阶梯节点向 x 轴、y 轴各引一条虚垂线，形成十字定位。
set(ax3, 'XGrid', 'off', 'YGrid', 'off', ...
         'XMinorGrid', 'off', 'YMinorGrid', 'off', ...
         'XMinorTick', 'off', 'YMinorTick', 'off', ...
         'TickLength', [0.010 0.001], ...
         'XTick', [1e-2 1e-1 1 10], ...
         'XTickLabel', {'10^{-2}', '10^{-1}', '10^0', '10^1'});
xl = xlim(ax3);  yl = ylim(ax3);
for k = 1:size(lad, 1)
    plot(ax3, [lad(k,1) lad(k,1)], [yl(1) lad(k,2)], '--', ...
        'Color', C.gray, 'LineWidth', 0.6);
    plot(ax3, [xl(1) lad(k,1)], [lad(k,2) lad(k,2)], '--', ...
        'Color', C.gray, 'LineWidth', 0.6);
end

fig_export(f, fullfile(OUT, 'fig1_data_overview.png'), W, H);
close(f);
fprintf('WROTE %s\n', fullfile(OUT, 'fig1_data_overview.png'));
end

% ------------------------------------------------------------------ local
function s = grpdigits(x)
s = sprintf('%d', round(x));
if numel(s) > 3
    s = [s(1:end-3) ',' s(end-2:end)];
end
end
