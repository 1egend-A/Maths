function c = fig_lines(path)
%FIG_LINES 按行读文本文件，返回 cellstr（去掉空行与行尾 \r）
%
%   替代 readlines + string（Octave 两者都没有）。
%   fileread / strsplit 在 MATLAB 与 Octave 中都存在。
raw = fileread(path);
parts = strsplit(raw, sprintf('\n'));
c = cell(1, numel(parts));
n = 0;
for k = 1:numel(parts)
    s = strtrim(parts{k});
    if ~isempty(s)
        n = n + 1;
        c{n} = s;
    end
end
c = c(1:n);
c = c(:);
end
