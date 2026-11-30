function fig7_p2_landscape()
%FIG7_P2_LANDSCAPE  Figure 6: P2 响应面三联图（与 try/figure6_try_3panel.png 同版式）
%
%   三个面板各自 300 dpi 渲染，再按 try 文件夹的拼法横向拼接：
%     (a) 52x52 log10(Vhat+1e-2) 热力图 + 两条 3x3 平均等值线
%     (b) 同一响应面的原始 52x52 曲面（旗杆式星标）
%     (c) 下坡方向单位箭头（每 4 格一个）
%
%   数据：figdata/fig7_land.csv, fig7_argmin.csv, fig7_labels.csv, elements.csv
%   口径：fig7_argmin.csv 是 0-based，MATLAB 取矩阵要 +1（La-Si = 23,41）。
%         Vhat_Q 不是 V 的估计。
%
%   输出：outputs/figures/matlab/fig7_p2_landscape.png（3000 px 宽）

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

L  = dlmread(fullfile(FD, 'fig7_land.csv'));
am = dlmread(fullfile(FD, 'fig7_argmin.csv'));
i0 = round(am(1)) + 1;          % 0-based -> 1-based
j0 = round(am(2)) + 1;
elems = fig_lines(fullfile(FD, 'elements.csv'));
lab   = fig_lines(fullfile(FD, 'fig7_labels.csv')); lab = lab{1};
nE = size(L, 1);
assert(L(i0, j0) == min(L(:)), 'argmin 下标对不上：L(%d,%d)=%.6f', i0, j0, L(i0, j0));

% 次优 La-Zr
tmp = L; tmp(i0, j0) = Inf; [~, k2] = min(tmp(:));
[iR, jR] = ind2sub(size(L), k2);

% 两次 3x3 对称补边平滑（只给热力图的等值线用）
idx = [2, 1, 1:nE, nE, nE-1];
Lp  = L(idx, idx);  K = ones(3)/9;
Ls2 = conv2(conv2(Lp, K, 'same'), K, 'same');  Ls2 = Ls2(3:end-2, 3:end-2);

tmpdir = fullfile(OUT, '_fig6_panels');
if ~exist(tmpdir, 'dir'), mkdir(tmpdir); end

render_a(FD, tmpdir, C, L, Ls2, i0, j0, iR, jR, elems, lab);
render_b(tmpdir, C, L, i0, j0, iR, jR, elems, lab);
render_c(tmpdir, C, L, i0, j0, iR, jR, elems, lab);

compose(tmpdir, OUT);
fprintf('WROTE %s\n', fullfile(OUT, 'fig7_p2_landscape.png'));
end

% ======================================================================
function render_a(FD, tmpdir, C, L, Ls2, i0, j0, iR, jR, elems, lab)
nE = size(L, 1);
ticks = 1:5:nE;
W = 6.0;  H = 5.1;
f = figure('Visible','off','Color','w','Units','inches','Position',[1 1 W H]);
ax = axes('Parent',f,'Position',[0.115 0.115 0.62 0.775]);

imagesc(ax, 1:nE, 1:nE, L);
axis(ax, 'ij');  axis(ax, 'image');
colormap(ax, fig_seqmap(C, 256));
caxis(ax, [min(L(:)), max(L(:))]);
hold(ax, 'on');

sv  = sort(Ls2(:));
lev = sv(round([0.25 0.50] * numel(sv)));
contour(ax, 1:nE, 1:nE, Ls2, lev, 'LineColor', C.gray, 'LineWidth', 0.7);

plot(ax, j0, i0, 'p', 'MarkerSize', 15, 'MarkerEdgeColor', 'k', ...
     'MarkerFaceColor', C.orange, 'LineWidth', 0.9, 'Clipping', 'off');
text(ax, j0 + 1.2, i0 - 1.4, sprintf('%s 5.15', lab), ...
     'FontName', 'Arial', 'FontSize', 7.5, 'FontWeight', 'bold', ...
     'Color', C.ink, 'VerticalAlignment', 'bottom');

plot(ax, jR, iR, 'o', 'MarkerSize', 9, 'MarkerEdgeColor', C.ink, ...
     'MarkerFaceColor', 'w', 'LineWidth', 0.9, 'Clipping', 'off');
text(ax, jR - 0.8, iR + 2.0, 'La-Zr 5.23', ...
     'FontName', 'Arial', 'FontSize', 7, 'Color', C.ink, ...
     'HorizontalAlignment', 'right', 'VerticalAlignment', 'top');

set(ax, 'XTick', ticks, 'YTick', ticks, ...
        'XTickLabel', elems(ticks), 'YTickLabel', elems(ticks), ...
        'FontName', 'Arial', 'FontSize', 7.5, 'Box', 'off', ...
        'TickDir', 'out', 'Color', 'w', ...
        'XColor', C.ink, 'YColor', C.ink);
xlabel(ax, 'B site');  ylabel(ax, 'A site');
title(ax, '(a) Vhat_Q heatmap, raw 52 x 52 (X = NO_2)', ...
      'FontName', 'Arial', 'FontSize', 9, 'FontWeight', 'bold', 'Color', C.ink);

cb = colorbar(ax);
set(cb, 'FontName', 'Arial', 'FontSize', 7);
ylabel(cb, 'log_{10}(Vhat + 10^{-2})', 'FontName', 'Arial', 'FontSize', 7.5);

fig_export(f, fullfile(tmpdir, '_a.png'), W, H);
close(f);
end

% ======================================================================
function render_b(tmpdir, C, L, i0, j0, iR, jR, elems, lab)
nE = size(L,1);
ticks = 1:5:nE;
W = 6.4;  H = 5.0;
f = figure('Visible','off','Color','w','Units','inches','Position',[1 1 W H]);
ax = axes('Parent',f,'Position',[0.045 0.10 0.88 0.80]);

[X, Y] = meshgrid(1:nE, 1:nE);
surf(ax, X, Y, L, 'EdgeColor','none', 'FaceColor','interp');
shading(ax, 'interp');
colormap(ax, fig_seqmap(C, 256));
caxis(ax, [min(L(:)), max(L(:))]);
daspect(ax, [1 1 0.085]);
axis(ax, 'tight');
zlim(ax, [min(L(:)), max(L(:)) + 0.14]);
view(ax, -37, 30);
xlabel(ax,'B site'); ylabel(ax,'A site');
zlabel(ax,'log_{10}(Vhat + 10^{-2})');
set(ax,'XTick',ticks,'YTick',ticks, ...
       'XTickLabel',elems(ticks),'YTickLabel',elems(ticks), ...
       'FontName','Arial','FontSize',7.5,'Box','off', ...
       'Color','w','XColor',C.ink,'YColor',C.ink,'ZColor',C.ink);
grid(ax,'on');
try, set(ax,'GridColor',C.gray,'GridAlpha',0.18,'Layer','bottom'); catch, end
camlight(ax,'headlight'); lighting(ax,'gouraud'); material(ax,'dull');

hold(ax,'on');
zTop = max(L(:)) + 0.04;
plot3(ax,[j0 j0],[i0 i0],[L(i0,j0) zTop],'--','Color',C.orange,'LineWidth',1.0);
plot3(ax,j0,i0,L(i0,j0),'.','Color',C.orange,'MarkerSize',14);
plot3(ax,j0,i0,zTop,'p','MarkerSize',15,'MarkerEdgeColor','k', ...
      'MarkerFaceColor',C.orange,'LineWidth',0.9);
text(ax,j0+1.5,i0,zTop,sprintf('%s 5.15',lab), ...
     'FontName','Arial','FontSize',8,'FontWeight','bold', ...
     'Color',C.ink,'Clipping','off');

plot3(ax,[jR jR],[iR iR],[L(iR,jR) zTop],':','Color',C.gray,'LineWidth',0.8);
plot3(ax,jR,iR,zTop,'o','MarkerSize',8,'MarkerEdgeColor',C.gray, ...
      'MarkerFaceColor','w','LineWidth',0.9);

title(ax, 'P2 landscape, raw 52 x 52 cells (X = NO_2)', ...
      'FontName','Arial','FontSize',9,'FontWeight','bold','Color',C.ink);

fig_export(f, fullfile(tmpdir,'_b.png'), W, H);
close(f);
end

% ======================================================================
function render_c(tmpdir, C, L, i0, j0, iR, jR, elems, lab)
nE = size(L,1);
ticks = 1:5:nE;
W = 6.0;  H = 5.1;
f = figure('Visible','off','Color','w','Units','inches','Position',[1 1 W H]);
ax = axes('Parent',f,'Position',[0.105 0.115 0.72 0.775]);

axis(ax, [0.5 nE+0.5 0.5 nE+0.5]);
axis(ax, 'ij');  hold(ax, 'on');

[GX, GY] = gradient(L);
U = -GX;  V = -GY;
N = hypot(U, V);  N(N == 0) = 1;
U = U ./ N;  V = V ./ N;
step = 4;  ii = 1:step:nE;
[QX, QY] = meshgrid(ii, ii);
quiver(ax, QX, QY, U(ii,ii), V(ii,ii), 0.55, ...
       'Color', C.blue, 'LineWidth', 0.55, 'MaxHeadSize', 0.45);

plot(ax, j0, i0, 'p', 'MarkerSize', 21, 'MarkerEdgeColor', 'w', ...
     'MarkerFaceColor', 'w', 'LineWidth', 3.0, 'Clipping', 'off');
plot(ax, j0, i0, 'p', 'MarkerSize', 15, 'MarkerEdgeColor', 'k', ...
     'MarkerFaceColor', C.orange, 'LineWidth', 0.9, 'Clipping', 'off');
text(ax, j0 + 1.4, i0 - 1.6, sprintf('%s 5.15', lab), ...
     'FontName', 'Arial', 'FontSize', 7.5, 'FontWeight', 'bold', ...
     'Color', C.ink, 'VerticalAlignment', 'bottom', ...
     'BackgroundColor', 'w', 'Margin', 0.3);

plot(ax, jR, iR, 'o', 'MarkerSize', 13, 'MarkerEdgeColor', 'w', ...
     'MarkerFaceColor', 'w', 'LineWidth', 2.5, 'Clipping', 'off');
plot(ax, jR, iR, 'o', 'MarkerSize', 9, 'MarkerEdgeColor', C.ink, ...
     'MarkerFaceColor', 'w', 'LineWidth', 0.9, 'Clipping', 'off');
text(ax, jR - 1.2, iR + 2.2, 'La-Zr 5.23', ...
     'FontName', 'Arial', 'FontSize', 7, 'Color', C.ink, ...
     'HorizontalAlignment', 'right', 'VerticalAlignment', 'top', ...
     'BackgroundColor', 'w', 'Margin', 0.3);

set(ax, 'XTick', ticks, 'YTick', ticks, ...
        'XTickLabel', elems(ticks), 'YTickLabel', elems(ticks), ...
        'FontName', 'Arial', 'FontSize', 7.5, 'Box', 'off', ...
        'TickDir', 'out', 'Color', 'w', ...
        'XColor', C.ink, 'YColor', C.ink);
xlabel(ax, 'B site');  ylabel(ax, 'A site');
title(ax, '(c) Downhill field, unit -grad every 4th cell', ...
      'FontName', 'Arial', 'FontSize', 9, 'FontWeight', 'bold', 'Color', C.ink);

fig_export(f, fullfile(tmpdir,'_c.png'), W, H);
close(f);
end

% ======================================================================
function compose(tmpdir, OUT)
files = {fullfile(tmpdir,'_a.png'), fullfile(tmpdir,'_b.png'), fullfile(tmpdir,'_c.png')};
ims = cellfun(@imread, files, 'UniformOutput', false);
H = max(cellfun(@(x) size(x,1), ims));
for k = 1:numel(ims)
    ims{k} = fig_zoom(ims{k}, H, round(size(ims{k},2) * H / size(ims{k},1)));
end
sheet = [ims{:}];
sheet = fig_zoom(sheet, round(size(sheet,1) * 3000 / size(sheet,2)), 3000);
imwrite(sheet, fullfile(OUT, 'fig7_p2_landscape.png'));

for k = 1:numel(files)
    try, delete(files{k}); catch, end
end
try, rmdir(tmpdir); catch, end
end

% ----------------------------------------------------------------------
function out = fig_zoom(img, newH, newW)
% 线性重采样，不依赖 Image Processing Toolbox 的 imresize
[h, w, ~] = size(img);
[X, Y] = meshgrid(linspace(1, w, newW), linspace(1, h, newH));
out = zeros(newH, newW, 3, 'uint8');
for c = 1:3
    tmp = interp2(double(img(:,:,c)), X, Y, 'linear');
    tmp(isnan(tmp)) = 0;
    out(:,:,c) = uint8(min(max(tmp, 0), 255));
end
end
