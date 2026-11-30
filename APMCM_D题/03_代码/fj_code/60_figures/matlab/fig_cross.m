function fig_cross(ax, x, y)
%FIG_CROSS 从关键节点向 x 轴、y 轴各引一条灰色虚垂线（十字定位）
C = fig_common();
xl = xlim(ax);  yl = ylim(ax);
plot(ax, [x x], [yl(1) y], '--', 'Color', C.gray, 'LineWidth', 0.6, ...
     'HandleVisibility', 'off');
plot(ax, [xl(1) x], [y y], '--', 'Color', C.gray, 'LineWidth', 0.6, ...
     'HandleVisibility', 'off');
end
