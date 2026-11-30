function fig_colormap(ax, map)
%FIG_COLORMAP 给某个坐标轴设色标 —— MATLAB 与 GNU Octave 通用的写法
%
%   ★ 坑：colormap(ax, map) 这种"句柄在前"的形式在 Octave 里**静默无效**
%     （不报错，但 figure 的 colormap 仍是默认的 viridis）。
%     必须先 axes(ax) 把它设为当前轴，再 colormap(map)。
%
%   ★ 代价：Octave 的 colormap 是**图级**而非轴级（MATLAB R2014b+ 是轴级）。
%     因此同一张 figure 里两个面板要不同色标时（如 fig6 的发散 + 二值），
%     二值那个面板必须改用 truecolor image，不能靠 caxis 区分。
axes(ax);
colormap(map);
end
