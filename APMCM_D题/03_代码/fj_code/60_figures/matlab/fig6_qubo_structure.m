function fig6_qubo_structure()
%FIG6_QUBO_STRUCTURE QUBO 结构：(a) 交互矩阵 W 热图，(b) Q 矩阵稀疏结构
%
%   数据源：figdata/fig6_W.csv（52x52，结构化低秩 W = Z*Theta*Z'，X = NO2）
%           figdata/fig6_Q.csv（104x104 的 0/1 稀疏模式，来自 q2_matrix_main_v2.npz）
%           figdata/fig6_scalars.csv = [n_vars, n_nonzeros]
%   口径：Q 用 v2 规范上三角矩阵（契约 §5.1）
%
%   渲染：MATLAB 与 Octave 通用。
%     不用 spy：marker 尺寸由图形尺寸反推、落盘分辨率不可控；
%     Q 是 0/1 模式，按像素画最稳（每个单元一格）。
%     不用 clim：用 caxis（两边都有）。
%     不用 axis image(ax,...)：先 axes(ax) 再 axis image/ij。

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

Wm = dlmread(fullfile(FD, 'fig6_W.csv'));
Q  = dlmread(fullfile(FD, 'fig6_Q.csv'));
sc = dlmread(fullfile(FD, 'fig6_scalars.csv'));
nVar = sc(1);
nnzQ = sc(2);

assert(isequal(size(Q), [nVar nVar]), ...
    'fig6: Q 尺寸 %dx%d 与 fig6_scalars 的 n_vars=%d 不一致', size(Q,1), size(Q,2), nVar);

W = 9.0;  H = 3.8;
f = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);

b = 0.150;  h = 0.760;  w = 0.355;

% ---- (a) W 热图（发散色标，98% 分位截断） ----------------------------
ax1 = fig_panel(f, 0.070, w, b, h);
q98 = quantile(abs(Wm(:)), 0.98);
axes(ax1);
imagesc(ax1, Wm);
fig_colormap(ax1, fig_divmap(C, 256));
caxis(ax1, [-q98 q98]);
axis image;  axis ij;
cb = colorbar();
try, ylabel(cb, 'W_{ij}'); catch, end
xlabel(ax1, 'B index');
ylabel(ax1, 'A index');
title(ax1, '(a) Interaction matrix W (X = NO_2)');
fig_style(ax1, C);
fig_clean(ax1);

% ---- (b) Q 的稀疏结构 ------------------------------------------------
% 本面板用 **truecolor 图像**，不用色标：Octave 的 colormap 是图级而非轴级，
% 与 (a) 的发散色标共用一个 figure 时，(b) 会被 (a) 的色标染色。
% truecolor 直接把 0/1 映成 白 / ink，与色标彻底解耦，两侧引擎结果一致。
ax2 = fig_panel(f, 0.560, w, b, h);
nQ  = size(Q, 1);
rgb = ones(nQ, nQ, 3);
msk = (Q ~= 0);
for ch = 1:3
    tmp = rgb(:, :, ch);
    tmp(msk) = C.blue(ch);
    rgb(:, :, ch) = tmp;
end
axes(ax2);
image(ax2, rgb);
axis image;  axis ij;
tk = unique([1, 26, 52, 78, 104]);
tk = tk(tk <= nVar);
set(ax2, 'XTick', tk, 'YTick', tk);
xlabel(ax2, 'variable index');
ylabel(ax2, 'variable index');
title(ax2, sprintf('(b) Q structure: %d vars, %s nonzeros (dense upper)', ...
    round(nVar), grpdigits(nnzQ)));
fig_style(ax2, C);
fig_clean(ax2);
hold(ax2, 'on');
plot(ax2, [52.5 52.5], [0.5 nQ+0.5], '-', 'Color', 'w', 'LineWidth', 1.1);
plot(ax2, [0.5 52.5], [52.5 52.5], '-', 'Color', 'w', 'LineWidth', 1.1);
text(ax2, 26, 7, 'A x A', 'Color', 'w', 'FontSize', 7, 'HorizontalAlignment', 'center');
text(ax2, 78, 7, 'A x B', 'Color', 'w', 'FontSize', 7, 'HorizontalAlignment', 'center');
text(ax2, 78, 60, 'B x B', 'Color', 'w', 'FontSize', 7, 'HorizontalAlignment', 'center');

fig_export(f, fullfile(OUT, 'fig6_qubo_structure.png'), W, H);
close(f);
fprintf('WROTE %s\n', fullfile(OUT, 'fig6_qubo_structure.png'));
end

% ------------------------------------------------------------------ local
function s = grpdigits(x)
s = sprintf('%d', round(x));
if numel(s) > 3
    s = [s(1:end-3) ',' s(end-2:end)];
end
end
