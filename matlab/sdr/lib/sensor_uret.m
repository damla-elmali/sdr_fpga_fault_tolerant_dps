function [veri, yukler] = sensor_uret(n_paket, tohum)
%SENSOR_URET  Uydu A'nın görev yükü: SENTETİK uzay havası telemetrisi.
%
%   [veri, yukler] = sensor_uret(n_paket, tohum)
%     veri   : (n_paket*8) x 4 tamsayı dizisi [doz hızı, sıcaklık, Bx, By] (int16 aralığında)
%     yukler : n_paket x 64 bayt (her satır bir paketin yükü, big-endian int16)
%
%   Eğri biçimleri python/sdrtmr/sensor.py ile aynıdır (bir yörünge, SAA geçişinde doz
%   sıçraması, güneş/gölge sıcaklık salınımı, manyetik alan). Yalnızca gürültü üreteci
%   farklıdır (tasinabilir_randn): bu yüzden MATLAB vericisinin yük baytları Python
%   vericisininkinden farklıdır. Bu sorun değildir; MATLAB alıcısı gönderilen çerçeveleri
%   kayıt dosyasına (.json, "tx_cerceveler_hex") yazar ve Python araçları oradan okur.
n  = n_paket * 8;                       % paket başına 8 kayıt
ph = 2*pi*(0:n-1).' / n;                % bir yörünge
g  = tasinabilir_randn(4*n, tohum);
saa  = exp(-((ph - 4.0) / 0.25).^2);    % Güney Atlantik Anomalisi
doz  = 50 + 2000*saa + 8*g(1:n);
sic  = 1500 + 1200*tanh(3*sin(ph)) + 15*g(n+1:2*n);
bx   = 25000*cos(ph) + 150*g(2*n+1:3*n);
by   = 12000*sin(2*ph) + 150*g(3*n+1:4*n);
veri = min(max(round([doz, sic, bx, by]), -32768), 32767);

% int16 -> big-endian baytlar, kayıt kayıt (satır öncelikli)
u  = mod(veri, 65536);                  % ikiye tümleyen
hi = floor(u / 256);
lo = mod(u, 256);
b  = zeros(n, 8);
b(:, 1:2:end) = hi;
b(:, 2:2:end) = lo;
yukler = reshape(b.', 64, n_paket).';   % her paket 8 kayıt x 8 bayt = 64 bayt
end
