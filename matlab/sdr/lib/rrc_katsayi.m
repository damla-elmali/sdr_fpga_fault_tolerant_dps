function h = rrc_katsayi(alpha, sps, span)
%RRC_KATSAYI  Birim enerjili (sum h^2 = 1) kök yükseltilmiş kosinüs katsayıları.
%   h = rrc_katsayi(0.35, 4, 8) -> 33 x 1. python/sdrtmr/rrc.py ile aynı formül.
%   (Signal Processing Toolbox'taki rcosdesign(alpha, span, sps, 'sqrt') ile de aynıdır;
%   burada araç kutusu gerektirmesin diye açıkça yazıldı.)
%   t = 0 ve |t| = 1/(4 alpha) noktalarında formül 0/0 olur, limit değerleri kullanılır.
n = (-span*sps/2 : span*sps/2).';
t = n / sps;
h = zeros(size(t));
for i = 1:numel(t)
    ti = t(i);
    if abs(ti) < 1e-9
        h(i) = 1 + alpha*(4/pi - 1);
    elseif alpha > 0 && abs(abs(ti) - 1/(4*alpha)) < 1e-9
        h(i) = (alpha/sqrt(2)) * ((1 + 2/pi)*sin(pi/(4*alpha)) + (1 - 2/pi)*cos(pi/(4*alpha)));
    else
        h(i) = (sin(pi*ti*(1 - alpha)) + 4*alpha*ti*cos(pi*ti*(1 + alpha))) / ...
               (pi*ti*(1 - (4*alpha*ti)^2));
    end
end
h = h / sqrt(sum(h.^2));
end
