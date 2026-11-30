function ax = fig_panel(f, x, w, b, h)
%FIG_PANEL 手工建坐标轴 —— 替代 tiledlayout / nexttile（Octave 无此二者）
%
%   x, w, b, h 均为归一化 figure 坐标（0-1）。
%   好处：版面完全确定，不依赖布局引擎版本差异，MATLAB 与 Octave 出图一致。
ax = axes('Parent', f, 'Position', [x b w h]);
end
