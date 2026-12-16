function c = rrc_q15(h)
%RRC_Q15  RRC katsayılarını FPGA'daki 16 bitlik tamsayılara çevirir (L1 normalizasyonu).
%   c = rrc_q15(h)  ->  sum|c| <= 2^15, böylece FIR çıkışı ASLA taşmaz.
%   python/sdrtmr/rrc.py quantize_l1() ile aynı; FPGA'daki katsayılar bunlardır.
full = 2^15;
c = round(h * full / sum(abs(h)));
while sum(abs(c)) > full
    [~, k] = max(abs(c));
    c(k) = c(k) - sign(c(k));
end
end
