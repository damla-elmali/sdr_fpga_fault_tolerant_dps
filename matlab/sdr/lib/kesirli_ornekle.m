function y = kesirli_ornekle(x, gecikme, sco_ppm)
%KESIRLI_ORNEKLE  y[n] = x((n - gecikme) * (1 + sco)) : kesirli gecikme + örnekleme saati farkı.
%   Pencereli sinc (Hann, +-16 örnek) ara değeri. Bant sınırlı RRC sinyali için hata < -60 dB.
%   Python karşılığı python/sdrtmr/channel.py time_warp() (orada 16x yukarı örnekleme kullanılır).
x = x(:);
N = numel(x);
if gecikme == 0 && sco_ppm == 0, y = x; return; end
t = ((0:N-1).' - gecikme) * (1 + sco_ppm*1e-6);
t0 = floor(t);
y = zeros(N, 1);
M = 16;
for m = -M+1:M
    idx = t0 + m;
    d = t - idx;                                   % |d| < M
    w = sinc_(d) .* (0.5 + 0.5*cos(pi*d/M));
    ok = idx >= 0 & idx < N;
    y(ok) = y(ok) + w(ok) .* x(idx(ok) + 1);
end
end

function s = sinc_(d)
s = ones(size(d));
k = d ~= 0;
s(k) = sin(pi*d(k)) ./ (pi*d(k));
end
