function c = fig_tint(base, w, white)
%FIG_TINT 把 canon 色号按权重预混到白色，得到**不透明**的浅色调
%
%   c = fig_tint(base, w)  返回 w*base + (1-w)*white，8 bit 量化后 /255
%   c = fig_tint(base, w, white)
%
%   用途：四分位带、置信带这类需要"淡"的填充。
%   不用 FaceAlpha 的原因：alpha<1 会让落盘像素偏离 canon 色号，
%   门禁（palette_guard）会把未登记的半透明色判为违规。
%   预混后的等效色号登记在 state/团队/图件色板_v1.json，由
%   code/60_figures/registry_tints.py 机器生成，不手抄。
if nargin < 3 || isempty(white), white = [1 1 1]; end
c8 = round(w * base * 255 + (1 - w) * white * 255);
c8 = min(max(c8, 0), 255);
c  = c8 / 255;
end
