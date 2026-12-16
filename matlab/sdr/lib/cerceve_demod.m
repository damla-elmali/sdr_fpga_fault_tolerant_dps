function fr = cerceve_demod(s, k0, P)
%CERCEVE_DEMOD  Bulunan bir çerçeveyi çözer: ince faz/frekans + karar yönlendirmeli PLL + karar.
%   s: sembol hızındaki örnekler (kaba CFO giderilmiş), k0: 0 tabanlı çerçeve başı.
%   python/sdrtmr/rx.py demod_frame() ile aynı algoritma.
NK = P.NK; NF = P.NF; K = P.KNOWN(:);
seg = s(k0 + (1:NF));
seg = seg(:);
u = seg(1:NK) .* K;                                   % bilinen sembollerle modülasyonu kaldır
lag = NK/2;
w = angle(sum(u(lag+1:end) .* conj(u(1:end-lag)))) / lag;   % kalan frekans [rad/sembol]
i = (0:NF-1).';
a = sum(u .* exp(-1j*w*i(1:NK)));
amp = abs(a) / NK;
r = seg .* exp(-1j*(angle(a) + w*i)) / amp;
[k1, k2] = pll_kazanc();
th = 0; om = 0;
y = zeros(NF, 1);
for n = 1:NF
    y(n) = r(n) * exp(-1j*th);
    if n <= NK, d = K(n); elseif real(y(n)) >= 0, d = 1; else, d = -1; end
    e = imag(y(n)) * d;
    om = om + k2*e;
    th = th + om + k1*e;
end
bits = uint8(real(y) < 0).';
info = cerceve_coz(bits(NK+1:end), P);
fr.k0 = k0;
fr.sample = NaN;
fr.bits = bits;
fr.soft = y.';
fr.crc_ok = info.crc_ok;
fr.seq = info.seq;
fr.payload = info.payload;
fr.cfo_fine_hz = w/(2*pi) * P.RS;
fr.asm_errors = sum(bits(P.PREAMBLE_LEN+1:NK) ~= P.ASM_BITS);
end
