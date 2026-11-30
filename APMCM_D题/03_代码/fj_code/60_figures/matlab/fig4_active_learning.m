function fig4_active_learning()
%FIG4_ACTIVE_LEARNING 主动学习 vs 随机采集（两臂，含四分位带）
%
%   数据源：figdata/fig4_random.csv / fig4_surrogate.csv 列 = [n_labels, median_best_V, q25, q75]
%           fig4_scalars.csv = [pool_min_V, seeds]
%   口径：纵轴是"目前找到的最小 true V"的中位数（越低越好），log 轴。
%   配色：四分位带用 fig_tint 预混成**不透明**浅色，不用 FaceAlpha
%         （alpha<1 会让落盘像素偏离登记色号）。

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

rnd = dlmread(fullfile(FD, 'fig4_random.csv'));
srg = dlmread(fullfile(FD, 'fig4_surrogate.csv'));
sc  = dlmread(fullfile(FD, 'fig4_scalars.csv'));
poolMin = sc(1);
seeds   = sc(2);

W = 5.8;  H = 3.6;
f  = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);
ax = fig_panel(f, 0.145, 0.810, 0.165, 0.745);
hold(ax, 'on');

arms = {rnd, srg};
cols = {C.gray, C.blue};
tint = {fig_tint(C.gray, 0.20), fig_tint(C.blue, 0.20)};
labs = {sprintf('random (seeds=%d)', seeds), sprintf('surrogate (seeds=%d)', seeds)};

h = zeros(1, 2);
for a = 1:2
    d  = arms{a};
    n_ = d(:,1);  md = d(:,2);  lo = d(:,3);  hi = d(:,4);
    fill(ax, [n_; flipud(n_)], [lo; flipud(hi)], tint{a}, 'EdgeColor', 'none');
    h(a) = plot(ax, n_, md, '-', 'Color', cols{a}, 'LineWidth', 1.8);
end

% ★ 纵轴用**线性**，不用对数。
%   两个原因：①数据只跨 0.03-0.36，一个数量级，线性完全够读；
%   ②Octave 在 log 纵轴 + 显式 YTick 下会把网格线错画成数百条竖线糊满整幅
%   （实测缺陷，非本脚本参数问题）。线性轴两边渲染一致，避开这个坑。
% 上界必须取**四列**（含 q75）的最大值，不能只按中位数算：
%   random 臂的 q75=0.36 比中位数 0.2084 高 73%，按中位数算会把灰带上沿裁掉。
% ★ 只要第 2-4 列（median/q25/q75）。写成 rnd(:) 会把第 1 列 n_labels（最大 600）
%   混进来，量程被撑到 708，曲线全压在最底部 —— 第一版就是这个错。
% ★ 两层 max：max(矩阵) 返回的是**每列**最大值（3 个元素），不是标量。
ymax = max(max([rnd(:,2:4); srg(:,2:4)])) * 1.18;
xl = xlim(ax);
plot(ax, xl, [poolMin poolMin], ':', 'Color', C.ink, 'LineWidth', 1.2);
text(ax, xl(2), poolMin, sprintf(' pool min %.4f', poolMin), ...
    'Color', C.ink, 'FontSize', 7, ...
    'HorizontalAlignment', 'right', 'VerticalAlignment', 'bottom');

xlabel(ax, 'labels acquired');
ylabel(ax, 'best true V found (median over seeds)');
title(ax, 'Active learning vs random acquisition (NO_2)');

lg = legend(ax, h, labs{1}, labs{2});
try, set(lg, 'Location', 'northeast', 'FontSize', 9); catch, end
try, set(lg, 'Box', 'off'); catch, end
fig_style(ax, C);

% 量程放到**最后**设：fig_style 里的 grid on 在 Octave 会触发一次自动量程，
% 先设 ylim 会被它覆盖（第一版就是这么被压扁的）。
ylim(ax, [poolMin * 0.55, ymax]);
set(ax, 'YTick', [0.05 0.10 0.15 0.20 0.25 0.30 0.35]);
fig_clean(ax);
yl = ylim(ax);
plot(ax, [120 120], yl, '--', 'Color', C.green, 'LineWidth', 0.9, ...
     'HandleVisibility', 'off');
text(ax, 124, yl(2) * 0.92, '120', 'Color', C.green, 'FontSize', 7, ...
     'HorizontalAlignment', 'left', 'VerticalAlignment', 'top');
fprintf('  ylim=[%.4f %.4f]  ytick 生效=%s\n', ylim(ax), mat2str(get(ax,'YTick')));

fig_export(f, fullfile(OUT, 'fig4_active_learning.png'), W, H);
close(f);
fprintf('WROTE %s\n', fullfile(OUT, 'fig4_active_learning.png'));
end
