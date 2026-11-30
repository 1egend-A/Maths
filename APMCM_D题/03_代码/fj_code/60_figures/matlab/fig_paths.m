function [FD, OUT] = fig_paths(here)
%FIG_PATHS 解析绘图数据目录与输出目录，兼容两种布局
%
%   布局 A（独立图件包，本包）：matlab/ 的上一级就是 figures_source_*，
%      数据在 <包根>/figdata，输出在 <包根>/outputs/figures/matlab。
%   布局 B（原始整仓）：matlab/ 往上三级是仓库根，
%      数据在 <仓库根>/data/processed/figdata，输出在 <仓库根>/outputs/figures/matlab。
%
%   优先布局 A：只要同级 figdata/ 存在，就认定这是独立包。
%   这样同一份脚本在整仓与独立包里都能直接跑，不需要改路径。
pkg  = fileparts(here);
root = fileparts(fileparts(fileparts(here)));

if exist(fullfile(pkg, 'figdata'), 'dir')
    FD  = fullfile(pkg, 'figdata');
    OUT = fullfile(pkg, 'outputs', 'figures', 'matlab');
else
    FD  = fullfile(root, 'data', 'processed', 'figdata');
    OUT = fullfile(root, 'outputs', 'figures', 'matlab');
end

if ~exist(OUT, 'dir'), mkdir(OUT); end
end
