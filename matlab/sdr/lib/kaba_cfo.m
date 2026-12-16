function f_hz = kaba_cfo(s, rs)
%KABA_CFO  Kare alma + FFT ile kaba taşıyıcı frekans kayması kestirimi [Hz].
%   BPSK sembolü +-1'dir; karesi +1. Kare alınca modülasyon kalkar, geriye 2*df frekanslı
%   bir ton kalır. FFT tepe noktası (parabolik ince ayarla) -> df. Kapsam +-Rs/4 = +-62.5 kHz.
v = s(:).^2;
nfft = 2^ceil(log2(4*numel(v)));
V = abs(fft(v, nfft));
[~, k] = max(V);
k = k - 1;                                 % 0 tabanlı
a = V(mod(k-1, nfft) + 1); b = V(k + 1); c = V(mod(k+1, nfft) + 1);
den = a - 2*b + c;
if den ~= 0, d = 0.5*(a - c)/den; else, d = 0; end
f = (k + d) / nfft;
if f >= 0.5, f = f - 1; end
f_hz = f/2 * rs;
end
