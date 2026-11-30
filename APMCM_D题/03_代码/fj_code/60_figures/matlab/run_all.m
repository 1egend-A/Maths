function run_all()
%RUN_ALL 顺序生成论文全部 14 张图 —— MATLAB 与 GNU Octave 通用
%
%   用法（Octave，免费，无需授权）—— 2026-11-26 起 Octave 已迁到 D:/数模/tools/octave-11.3.0
%     "D:/oct/octave-launch.exe" --no-gui --quiet --eval "run_all" -q --path "<本目录>"
%   ★ D:/oct 是指向 D:/数模/tools/octave-11.3.0 的目录联接，必须经它调用：
%     Octave 11.3.0 在含中文的安装路径下会让 ft_text_renderer 崩（任何 plot 都失败），
%     而 D:/数模 本身含中文，直接跑真实路径出不了图。输出路径含中文则没问题。
%     所以调用点一律写 D:/oct/...，不要写 D:/数模/tools/octave-11.3.0/...
%
%   用法（MATLAB 有授权后）：
%     matlab -batch "run_all" -sd "<本目录>"
%
%   前置：先跑 Python 侧的数据导出
%     "D:/数模/.venvs/mmenv/Scripts/python.exe" -X utf8 code/60_figures/export_figdata.py
%
%   产出：outputs/figures/matlab/*.png（300 dpi）
%
%   设计：计算在 Python，绘图在本目录（14 个 fig*.m + 10 个 fig_*.m helper）；两者只通过
%         data/processed/figdata/*.csv 耦合，保证"同一份数据只算一次"。
%         全部跑完才判失败：单张出错不中断，最后一次性报告哪几张挂了。

here = fileparts(mfilename('fullpath'));
addpath(here);
[FD, OUT] = fig_paths(here);
if ~exist(FD, 'dir')
    error('缺少绘图数据目录 %s —— 请先运行 code/60_figures/export_figdata.py', FD);
end

if exist('OCTAVE_VERSION', 'builtin')
    eng = ['GNU Octave ' version()];
else
    eng = ['MATLAB ' version()];
end
fprintf('engine = %s\nout    = %s\n', eng, OUT);

scripts = { ...
    'fig1_data_overview', ...
    'fig2_surrogate_fit', ...
    'fig3_budget_curve', ...
    'fig4_active_learning', ...
    'fig5_leave_pair_out', ...
    'fig6_qubo_structure', ...
    'fig7_p2_landscape', ...
    'fig8_rank_performance', ...
    'fig9_quantization_bits', ...
    'fig10_bootstrap_coverage', ...
    'fig11_p3_per_family', ...
    'fig12_tail_spearman', ...
    'fig13_lambda_sweep', ...
    'fig14_method_pipeline'};

t0 = tic;
fail = {};
for k = 1:numel(scripts)
    fprintf('\n=== [%d/%d] %s ===\n', k, numel(scripts), scripts{k});
    try
        feval(scripts{k});
    catch err
        fprintf(2, '\n*** FAILED %s\n  %s\n', scripts{k}, err.message);
        if numel(err.stack) > 0
            fprintf(2, '  at %s line %d\n', err.stack(1).name, err.stack(1).line);
        end
        fail{end+1} = scripts{k}; %#ok<AGROW>
    end
    try, close all; catch, end
end

fprintf('\n---------------- summary ----------------\n');
for k = 1:numel(scripts)
    p = fullfile(OUT, [scripts{k} '.png']);
    d = dir(p);
    if ~isempty(d)
        fprintf('  OK   %-22s %8.1f kB\n', scripts{k}, d.bytes / 1024);
    else
        fprintf('  MISS %-22s\n', scripts{k});
    end
end
fprintf('elapsed %.1f s\n', toc(t0));

if ~isempty(fail)
    error('run_all: %d/%d 张图失败 -> %s', numel(fail), numel(scripts), strjoin(fail, '; '));
end
fprintf('ALL %d OK\n', numel(scripts));
end
