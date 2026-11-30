function fig2_surrogate_fit()
%FIG2_SURROGATE_FIT 代理模型折外拟合（NO2 / O3 / FO2）
%
%   数据源：data/processed/figdata/fig2_{no2,o3,fo2}.csv  列 = [true V, OOF Vhat]
%           fig2_spearman.csv = 三族折外 Spearman
%   口径：GroupKFold(5) by (A,B) 的**折外**预测，不是样本内拟合值
%
%   渲染：MATLAB 与 Octave 通用。
%     原 matplotlib 版 hexbin(norm=LogNorm, mincnt=1) 的对应实现：
%       二维计数 -> L = log10(N+1) -> 顺序色标白->blue。
%       计数 0 的格子 L=0 正好落在色标首色（纯白），自然"留白"，
%       因此**不需要 AlphaData**（Octave 的 image 也不支持 AlphaData）。

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

fams = {'no2', 'o3', 'fo2'};
tags = {'NO_2', 'O_3', 'FO_2'};
sp   = dlmread(fullfile(FD, 'fig2_spearman.csv'));  sp = sp(:);
nB   = 36;
ex   = linspace(log10(1e-2), log10(120), nB + 1);
ctr  = (ex(1:end-1) + ex(2:end)) / 2;

W = 9.6;  H = 3.2;
f = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);

b = 0.175;  h = 0.720;  w = 0.205;
XS = [0.055 0.360 0.665];

for q = 1:3
    ax = fig_panel(f, XS(q), w, b, h);
    d  = dlmread(fullfile(FD, ['fig2_' fams{q} '.csv']));
    lx = log10(d(:,1) + 1e-2);
    ly = log10(max(d(:,2), 1e-2));

    N = fig_bin2(lx, ly, ex);          % 行 = y 分箱，列 = x 分箱
    L = log10(N + 1);

    axes(ax);
    imagesc(ax, ctr, ctr, L);
    fig_colormap(ax, fig_seqmap(C, 256));
    caxis(ax, [0, max(L(:))]);
    set(ax, 'YDir', 'normal', 'Color', 'w');
    try, set(ax, 'DataAspectRatio', [1 1 1]); catch, end

    cb = colorbar();
    try, ylabel(cb, 'log_{10}(count+1)'); catch, end

    hold(ax, 'on');
    plot(ax, ctr([1 end]), ctr([1 end]), '--', 'Color', C.gray, 'LineWidth', 1.0);
    xlim(ax, ctr([1 end]));
    ylim(ax, ctr([1 end]));
    xlabel(ax, 'log_{10}(true V)');
    ylabel(ax, 'log_{10}(predicted Vhat)');
    title(ax, sprintf('%s  (Spearman %.3f)', tags{q}, sp(q)));
    fig_style(ax, C);
    fig_clean(ax);
end

fig_export(f, fullfile(OUT, 'fig2_surrogate_fit.png'), W, H);
close(f);
fprintf('WROTE %s\n', fullfile(OUT, 'fig2_surrogate_fit.png'));
end
