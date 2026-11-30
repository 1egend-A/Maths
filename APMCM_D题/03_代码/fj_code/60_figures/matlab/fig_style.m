function fig_style(ax, C)
%FIG_STYLE 统一坐标轴样式：白底、淡网格、深色文字、无外框
%
%   逐条 try/catch 设置：MATLAB 支持的属性 Octave 未必支持
%   （如 GridAlpha / Layer），一条不支持不应让整张图挂掉。
if nargin < 2 || isempty(C), C = fig_common(); end

props = { ...
    'FontName',  'Arial'; ...
    'FontSize',  9; ...
    'Color',     'w'; ...
    'Box',       'off'; ...
    'TickDir',   'out'; ...
    'LineWidth', 0.6};
for k = 1:size(props, 1)
    try, set(ax, props{k,1}, props{k,2}); catch, end
end
try, set(ax, 'XColor', C.ink); catch, end
try, set(ax, 'YColor', C.ink); catch, end
try, grid(ax, 'on'); catch, end
% 网格必须画在数据之下：否则 GridColor(0.25 alpha) 会与柱/带/面做像素混合，
% 落盘出现未登记色（实测 fig1 的 #1F5477 = 灰@0.25 叠在 #004571 上，2.86% 面积）。
% MATLAB 默认即 bottom，Octave 需显式设。
try, set(ax, 'Layer', 'bottom'); catch, end
try, set(ax, 'GridColor', C.gray); catch, end
try, set(ax, 'GridAlpha', 0.25); catch, end
try, set(get(ax, 'Title'),  'Color', C.ink, 'FontWeight', 'bold', 'FontSize', 10); catch, end
try, set(get(ax, 'XLabel'), 'Color', C.ink); catch, end
try, set(get(ax, 'YLabel'), 'Color', C.ink); catch, end
end
