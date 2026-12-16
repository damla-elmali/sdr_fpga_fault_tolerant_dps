function wf = dalga_cerceveden(cerceveler, P)
%DALGA_CERCEVEDEN  Çerçeve bitlerinden (satır başına bir çerçeve) TX dalgasını kurar.
h = rrc_katsayi(P.ALPHA, P.SPS, P.SPAN);
L = P.NF*P.SPS + P.N_TAPS - 1 + P.GAP_SAMPLES;
wf = zeros(size(cerceveler, 1) * L, 1);
for i = 1:size(cerceveler, 1)
    up = zeros(P.NF*P.SPS, 1);
    up(1:P.SPS:end) = 1 - 2*double(cerceveler(i, :));
    w = conv(up, h);
    wf((i-1)*L + (1:numel(w))) = w;
end
wf = single(complex(wf * P.AMPLITUDE / max(abs(wf))));
end
