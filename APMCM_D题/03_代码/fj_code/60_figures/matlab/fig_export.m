function fig_export(f, path, wIn, hIn)
%FIG_EXPORT 把图存成 300 dpi PNG —— MATLAB 与 GNU Octave 通用
%
%   替代 exportgraphics（Octave 无此函数）。print 两边都有。
%   显式设 PaperUnits/PaperPosition/PaperSize，保证落盘像素严格等于
%   wIn x hIn @ 300 dpi，不随屏幕尺寸或窗口状态变化。
%
%   用法：fig_export(f, '.../fig1.png', 9.6, 3.1)  -> 2880 x 930 px
if nargin < 3, wIn = 6; end
if nargin < 4, hIn = 4; end
set(f, 'PaperUnits', 'inches', ...
       'PaperSize',   [wIn hIn], ...
       'PaperPosition', [0 0 wIn hIn]);
print(f, '-dpng', '-r300', path);
end
