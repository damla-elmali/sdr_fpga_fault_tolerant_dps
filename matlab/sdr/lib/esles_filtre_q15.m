function [iy, qy] = esles_filtre_q15(i16, q16, P)
%ESLES_FILTRE_Q15  FPGA'daki RRC eşleşmiş filtrenin BİT-DOĞRU MATLAB karşılığı (hatasız durum).
%
%   [iy, qy] = esles_filtre_q15(i16, q16, P)
%
%   Donanım (hdl/src/fir_core.vhd, python/sdrtmr/fixed_fir.py):
%     y[n] = doyur( floor( (sum_k c[k] x[n-k] + 2^14) / 2^15 ) ),  c = rrc_q15(rrc), 33 katsayı
%   I ve Q ayrı ayrı süzülür. Tüm ara toplamlar |s| <= 2^30 < 2^53 olduğundan double
%   aritmetiği TAM SONUÇ verir (yuvarlama hatası yok); çıkış FPGA ile kelimesi kelimesine aynıdır
%   (yalnızca FPGA akışının sabit gecikmesi farklıdır, alıcı için önemsiz).
%   Gerçek FPGA'da süzmek için kaydı Python'da açın: python sdr/analiz.py <kayıt> --fpga tcp:IP
c = rrc_q15(rrc_katsayi(P.ALPHA, P.SPS, P.SPAN));
lo = -2^(P.W_OUT-1); hi = 2^(P.W_OUT-1) - 1;
iy = min(max(floor((filter(c, 1, double(i16(:))) + 2^(P.SHIFT-1)) / 2^P.SHIFT), lo), hi);
qy = min(max(floor((filter(c, 1, double(q16(:))) + 2^(P.SHIFT-1)) / 2^P.SHIFT), lo), hi);
end
