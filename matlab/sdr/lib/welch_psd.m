function [f, pxx] = welch_psd(x, fs, nseg)
%WELCH_PSD  İki yanlı Welch güç yoğunluğu (Hann penceresi, %50 örtüşme), frekans ekseni ortalanmış.
%   Signal Processing Toolbox (pwelch) gerektirmesin diye burada yazıldı.
x = double(x(:));
if nargin < 3, nseg = 4096; end
nseg = min(nseg, numel(x));
w = 0.5 - 0.5*cos(2*pi*(0:nseg-1).'/nseg);
adim = nseg/2;
nb = floor((numel(x) - nseg)/adim) + 1;
pxx = zeros(nseg, 1);
for b = 0:nb-1
    seg = x(b*adim + (1:nseg));
    pxx = pxx + abs(fft(seg .* w)).^2;
end
pxx = fftshift(pxx / (nb * fs * sum(w.^2)));
f = ((0:nseg-1).' - floor(nseg/2)) * fs / nseg;
end
