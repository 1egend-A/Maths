function fig14_method_pipeline()
%FIG14_METHOD_PIPELINE 方法总览流程图（一条图讲清 数据→代理→QUBO→λ→量化→答案→强度分级）
%
%   数据源：fig14_nodes.csv —— 每行 "标题|说明|claim id"，由 Python 导出脚本固定。
%   无统计计算；节点文字从 CSV 读，避免 .m 里手写中文导致编码不一致。
%
%   渲染：MATLAB 与 GNU Octave 通用。不用 rectangle 的 Curvature（Octave 支持不一致），
%   方框用 plot 四条边手画；箭头用 annotation 的替代方案（plot + text 三角形）。

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();
nodes = fig_lines(fullfile(FD, 'fig14_nodes.csv'));

W = 10.0;  H = 4.2;
f = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);
ax = fig_panel(f, 0.02, 0.96, 0.04, 0.92);
axis(ax, 'off');
xlim(ax, [0 8]);  ylim(ax, [0 3]);
hold(ax, 'on');

% 两行布局：上排 1→2→3→4，下排 5→6→7（4 与 5 之间回折，用一根长箭头）
xs1 = [0.30 2.25 4.20 6.15];
xs2 = [6.15 4.20 2.25];
yw = 1.48;  yh = 0.74;
yTop = 1.72;  yBot = 0.36;

drawbox = @(x, y, t, s, cid, col) local_box(ax, x, y, yw, yh, t, s, cid, col, C);
for k = 1:4
    parts = strsplit(nodes{k}, '|');
    drawbox(xs1(k), yTop, parts{1}, parts{2}, parts{3}, C.blue);
end
for k = 1:3
    parts = strsplit(nodes{4 + k}, '|');
    drawbox(xs2(k), yBot, parts{1}, parts{2}, parts{3}, C.green);
end

% 上排横向箭头
for k = 1:3
    local_arrow(ax, xs1(k) + yw, yTop + yh/2, xs1(k+1), yTop + yh/2, C.gray);
end
% 4 → 5：从右上到下右（竖直）
local_arrow(ax, xs1(4) + yw/2, yTop, xs2(1) + yw/2, yBot + yh, C.gray);
% 下排反向箭头（5 → 6 → 7）
for k = 1:2
    local_arrow(ax, xs2(k), yBot + yh/2, xs2(k+1) + yw, yBot + yh/2, C.gray);
end

text(ax, 0.25, 2.82, 'APMCM D: data -> surrogate -> QUBO -> lambda -> quantization -> answer -> confidence', ...
    'FontSize', 10, 'FontWeight', 'bold', 'Color', C.ink);
text(ax, 7.85, 0.08, 'claim ids in brackets', 'FontSize', 7, 'Color', C.gray, ...
    'HorizontalAlignment', 'right');

fig_export(f, fullfile(OUT, 'fig14_method_pipeline.png'), W, H);
close(f);
fprintf('WROTE %s\n', fullfile(OUT, 'fig14_method_pipeline.png'));
end

% ------------------------------------------------------------------- local
function local_box(ax, x, y, w, h, title, sub, cid, col, C)
plot(ax, [x x+w x+w x x], [y y y+h y+h y], 'Color', col, 'LineWidth', 1.2);
text(ax, x + w/2, y + h*0.74, title, 'FontSize', 8, 'FontWeight', 'bold', ...
    'Color', C.ink, 'HorizontalAlignment', 'center', 'VerticalAlignment', 'middle');
text(ax, x + w/2, y + h*0.42, sub, 'FontSize', 6.2, ...
    'Color', C.gray, 'HorizontalAlignment', 'center', 'VerticalAlignment', 'middle');
text(ax, x + w/2, y + h*0.13, ['[' cid ']'], 'FontSize', 6.5, ...
    'Color', col, 'HorizontalAlignment', 'center', 'VerticalAlignment', 'middle');
end

function local_arrow(ax, x0, y0, x1, y1, col)
plot(ax, [x0 x1], [y0 y1], 'Color', col, 'LineWidth', 1.0);
dx = x1 - x0;  dy = y1 - y0;  L = hypot(dx, dy);
if L < 1e-6, return; end
ux = dx / L;  uy = dy / L;
ht = 0.10;  hw = 0.045;
px = x1 - ht * ux;  py = y1 - ht * uy;
nx = -uy;  ny = ux;
fill(ax, [x1 px+hw*nx px-hw*nx], [y1 py+hw*ny py-hw*ny], col, 'EdgeColor', col);
end
