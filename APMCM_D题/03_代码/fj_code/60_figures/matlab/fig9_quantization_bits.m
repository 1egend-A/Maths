function fig9_quantization_bits()
%FIG9_QUANTIZATION_BITS 量化位数 vs argmin 保序（官方 SDK 的真机口径；左 Q2 / 右 Q3 两个子图并列）
%
%   数据源（全部现读 spqc_preflight_v1.json，本脚本不重算任何指标）：
%     fig9_q2_ng.csv / fig9_q3_ng.csv  列 = [bits, eps/delta2, flipped]
%     fig9_q2_g.csv  / fig9_q3_g.csv   同上（块内 gauge 平移后）
%     fig9_scalars.csv = [b_q2_ng, b_q2_g, b_q3_ng, b_q3_g,
%                         delta2_q2, delta2_q3, A_q2_ng, A_q2_g, A_q3_ng, A_q3_g,
%                         min_ratio_at_flip]
%   口径：eps(b) = scale(b)/2（官方缩放步长的一半），delta2 = 全精度下可行域内
%         最优与次优的能量差。b* 用**持续位数**（从 b 起至 16 位全部保序），
%         不是首达位数 —— 实测保序对位数不单调，底部的红方块就是"孤岛失稳"。
%
%   为什么保留 delta2 与 delta2/2 两条判据线：
%     教科书判据是 eps < delta2/2。图上红方块出现在两条线**下方**（低至 0.0385），
%     说明逐系数判据不足 —— 能量误差是 O(n) 项求和，不是单个系数的舍入。
%
%   渲染：MATLAB 与 GNU Octave 通用。不用 yyaxis / yline。

here = fileparts(mfilename('fullpath'));
[FD, OUT] = fig_paths(here);
C = fig_common();

S = struct();
S(1).f = 'fig9_q2_ng.csv';  S(1).nm = 'Q_2 (n=104)';  S(1).col = C.blue;   S(1).b = 1;
S(2).f = 'fig9_q3_ng.csv';  S(2).nm = 'Q_3 (n=315)';  S(2).col = C.orange; S(2).b = 3;
S(3).f = 'fig9_q2_g.csv';   S(3).nm = 'Q_2 (n=104)';  S(3).col = C.blue;   S(3).b = 2;
S(4).f = 'fig9_q3_g.csv';   S(4).nm = 'Q_3 (n=315)';  S(4).col = C.orange; S(4).b = 4;
sc = dlmread(fullfile(FD, 'fig9_scalars.csv'));
bst = [sc(1) sc(3) sc(2) sc(4)];      % 与 S 同序：q2_ng,q3_ng,q2_g,q3_g

W = 9.4;  H = 3.5;
f = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', 'Position', [1 1 W H]);
b = 0.185;  h = 0.70;  w = 0.355;  XS = [0.075 0.545];
titles = {'(a) Raw coefficients (no gauge)', '(b) After block-wise gauge shift'};
YL = [1e-4 1e2];
XMAX = 16.8;   % 留白，使 b*=16 的竖线不压在右边框上（否则会被误读成绿色坐标轴）

for p = 1:2
    ax = fig_panel(f, XS(p), w, b, h);
    hold(ax, 'on');
    set(ax, 'YScale', 'log');
    ylim(ax, YL);
    xlim(ax, [6, XMAX]);

    % 两条判据线：eps/delta2 = 1（精度与次优间隙同阶）与 0.5（教科书保守规则）
    plot(ax, [6 XMAX], [1 1], ':', 'Color', C.gray, 'LineWidth', 1.2);
    plot(ax, [6 XMAX], [0.5 0.5], '--', 'Color', C.gray, 'LineWidth', 0.9);
    % 标签必须写成"ε = ..."而不是裸的 δ₂：纵轴已经是 ε/δ₂，
    % 在 1.0 处标 "δ₂" 会让读者以为纵轴是 ε（原图的瑕疵，2026-11-26 修）。
    text(ax, XMAX - 0.25, 1.55, '\epsilon = \delta_2', 'Color', C.gray, 'FontSize', 7, ...
        'HorizontalAlignment', 'right');
    text(ax, XMAX - 0.25, 0.36, '\epsilon = \delta_2/2', 'Color', C.gray, 'FontSize', 7, ...
        'HorizontalAlignment', 'right');

    idx = (2 * p - 1):(2 * p);
    hLine = [];  lbl = {};  hFlip = [];  bstY = nan(1, 2);
    for j = 1:2
        k = idx(j);
        d = dlmread(fullfile(FD, S(k).f));
        hl = plot(ax, d(:, 1), d(:, 2), 'o-', 'Color', S(k).col, 'LineWidth', 1.6, ...
            'MarkerFaceColor', S(k).col, 'MarkerSize', 5.5);
        hLine(end + 1) = hl;                                          %#ok<AGROW>
        lbl{end + 1} = sprintf('%s, b^*=%d', S(k).nm, bst(k));        %#ok<AGROW>
        % 翻转位：红空心方块打在曲线原位（不是底部色带，避免"翻转发生在哪个位数"被读错）
        fl = d(d(:, 3) > 0.5, :);
        bstY(j) = d(d(:, 1) == bst(k), 2);
        if ~isempty(fl)
            hf = plot(ax, fl(:, 1), fl(:, 2), 's', 'Color', C.red, ...
                'MarkerSize', 8, 'LineWidth', 1.2, 'MarkerFaceColor', 'none');
            if isempty(hFlip), hFlip = hf; end
        end
    end

    % 持续位数竖线（v3 口径：gauge 下 Q2=11、Q3=8；no_gauge 下 16/15）
    for u = unique(bst(idx))
        plot(ax, [u u], YL, '--', 'Color', C.green, 'LineWidth', 1.0);
        % 标注放竖线左侧并右对齐：b*=16 时放右侧会被坐标框裁掉
        text(ax, u - 0.15, 42, 'b^*', 'Color', C.green, 'FontSize', 7, ...
            'HorizontalAlignment', 'right');
    end

    xlabel(ax, 'fractional bits b');
    ylabel(ax, '\epsilon(b) / \delta_2  (log scale)');
    title(ax, titles{p});
    if isempty(hFlip), hFlip = hLine(1); end
    % legend 必须在所有 plot 之后：Octave 的 autoupdate 回调会把后续线塞进图例
    % 并因 y 向量长度不一致报错（1x2 vs 1x1）。
    lg = legend(ax, [hLine hFlip], [lbl, {'argmin flipped'}]);
    try, set(lg, 'Location', 'southwest', 'FontSize', 9, 'Box', 'off'); catch, end
    fig_style(ax, C);
    fig_clean(ax);
    for j = 1:2
        if ~isnan(bstY(j))
            plot(ax, [6 bst(idx(j))], [bstY(j) bstY(j)], '--', ...
                 'Color', C.gray, 'LineWidth', 0.6, 'HandleVisibility', 'off');
        end
    end
end
fig_export(f, fullfile(OUT, 'fig9_quantization_bits.png'), W, H);
close(f);
fprintf('WROTE %s (b*_q2 no-gauge=%d gauge=%d | b*_q3 no-gauge=%d gauge=%d)\n', ...
    fullfile(OUT, 'fig9_quantization_bits.png'), sc(1), sc(2), sc(3), sc(4));
end
