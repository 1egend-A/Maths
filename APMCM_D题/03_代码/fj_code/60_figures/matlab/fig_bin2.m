function N = fig_bin2(x, y, edges)
%FIG_BIN2 二维计数（替代 histcounts2，Octave 无此函数）
%
%   等价于 histcounts2(x, y, edges, edges)，返回 (numel(edges)-1) 方阵，
%   行 = y 分箱、列 = x 分箱（即 imagesc 需要的方向）。
%
%   注意 MATLAB 的 histcounts2 返回的是 (x 分箱 × y 分箱)，用的时候要转置；
%   本函数已经直接给成 (row=y, col=x)，调用方不要再转。
nB = numel(edges) - 1;
[~, ix] = histc(x, edges);
[~, iy] = histc(y, edges);
ix = ix(:);  iy = iy(:);
ok = ix >= 1 & ix <= nB & iy >= 1 & iy <= nB;
N  = accumarray([iy(ok) ix(ok)], 1, [nB nB]);
end
