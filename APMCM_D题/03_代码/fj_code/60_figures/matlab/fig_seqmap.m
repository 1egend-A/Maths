function cmap = fig_seqmap(C, m)
%FIG_SEQMAP 单色顺序色标：白 -> canon blue（m 行）
%   顺序量（计数、响应面高度）用顺序色标，不用发散色标。
%   第一行是纯白，因此"计数为 0"的格子自然落成白底，等价于留白。
w    = [1 1 1];
c1   = C.blue;
cmap = [linspace(w(1), c1(1), m)', ...
        linspace(w(2), c1(2), m)', ...
        linspace(w(3), c1(3), m)'];
end
