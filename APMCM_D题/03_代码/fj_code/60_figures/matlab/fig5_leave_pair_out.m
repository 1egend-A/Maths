function fig5_leave_pair_out()
%FIG5_LEAVE_PAIR_OUT 留对恢复：被留出的近靶 (A,B) 对的排名 ECDF
%
%   数据源：figdata/fig5_{no2,o3,fo2}.csv（每个近靶对在池内的名次）
%   语义：把某个 (A,B) 对整体移出训练集，看模型能否把它排回前列。
%         横轴 = 名次（log），纵轴 = 累计比例；曲线越靠左上越好。
%
%   渲染：MATLAB 与 Octave 通用。无 xline：用 plot + text 手画闸门线。

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

fams = {'no2', 'o3', 'fo2'};
tags = {'NO_2', 'O_3', 'FO_2'};
cols = {C.blue, C.orange, C.green};

W = 5.6;  H = 3.7;
f  = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);
ax = fig_panel(f, 0.145, 0.815, 0.160, 0.750);
hold(ax, 'on');

hs   = zeros(1, 3);
nUse = 0;
ns   = zeros(1, 3);
allR = [];
ysMat = nan(3, 2);
for q = 1:3
    p = fullfile(FD, ['fig5_' fams{q} '.csv']);
    if ~exist(p, 'file'), continue; end
    r = dlmread(p);  r = sort(r(:));
    n = numel(r);
    if n == 0, continue; end
    ns(q)  = n;
    nUse   = nUse + 1;
    hs(nUse) = stairs(ax, r, (1:n) / n, 'Color', cols{q}, 'LineWidth', 1.8);
    kks0 = [10 50];
    for jj = 1:2
        kk = kks0(jj);
        yv = sum(r <= kk) / n;
        plot(ax, kk, yv, 'o', 'Color', cols{q}, ...
            'MarkerFaceColor', cols{q}, 'MarkerSize', 4.5);
        ysMat(q, jj) = yv;
    end
    allR = [allR; r]; %#ok<AGROW>
end

set(ax, 'XScale', 'log');
xlim(ax, [max(1, min(allR) * 0.80), max(allR) * 1.25]);
ylim(ax, [0 1.05]);
for kk = [10 50]
    plot(ax, [kk kk], [0 1.05], ':', 'Color', C.gray, 'LineWidth', 1.1);
    text(ax, kk, 1.02, sprintf('hit@%d', kk), 'Color', C.gray, 'FontSize', 7, ...
        'HorizontalAlignment', 'center', 'VerticalAlignment', 'top');
end

xlabel(ax, 'rank of held-out near-target pair (log)');
ylabel(ax, 'fraction recovered');
title(ax, 'Leave-pair-out recovery (pool = 2,704)');

lb = cell(1, nUse);
for k = 1:nUse
    lb{k} = sprintf('%s (n=%d)', tags{k}, ns(k));
end
lg = legend(ax, hs(1:nUse), lb{:});
try, set(lg, 'Location', 'southeast', 'FontSize', 9); catch, end
try, set(lg, 'Box', 'off'); catch, end
fig_style(ax, C);
fig_clean(ax);
xl = xlim(ax);  kks0 = [10 50];
for q = 1:3
    for jj = 1:2
        if ~isnan(ysMat(q, jj))
            plot(ax, [xl(1) kks0(jj)], [ysMat(q, jj) ysMat(q, jj)], '--', ...
                 'Color', C.gray, 'LineWidth', 0.5, 'HandleVisibility', 'off');
        end
    end
end

fig_export(f, fullfile(OUT, 'fig5_leave_pair_out.png'), W, H);
close(f);
fprintf('WROTE %s\n', fullfile(OUT, 'fig5_leave_pair_out.png'));
end
