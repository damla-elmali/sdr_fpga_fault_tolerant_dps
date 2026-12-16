function [wf, cerceveler, veri] = tx_dalga(n_cerceve, tohum, P)
%TX_DALGA  Uydu A vericisinin sürekli tekrarlayacağı taban bant dalgası.
%
%   [wf, cerceveler, veri] = tx_dalga(16, 2026, sdr_param())
%     wf         : N x 1 complex single, tepe genliği 0.7 (USRP'ye doğrudan verilir)
%     cerceveler : n_cerceve x 640 uint8 (gönderilen bitler; alıcı BER için kullanır)
%     veri       : gönderilen sensör verisi (n_cerceve*8 x 4)
%
%   Zincir: sensör -> paket (önsöz+ASM+sıra+yük+CRC, rastgeleleştirme) -> BPSK (0->+1, 1->-1)
%           -> sıfır ekleyerek 4 kat yukarı örnekleme -> RRC darbe şekillendirme
%           -> her çerçeveden sonra 256 sıfır örnek boşluk.
%   python/sdrtmr/tx.py build_burst_waveform() ile aynı yapı ve uzunluk:
%   çerçeve başına 640*4 + 33 - 1 + 256 = 2848 örnek; 16 çerçeve = 45568 örnek = 45.6 ms.
[veri, yukler] = sensor_uret(n_cerceve, tohum);
cerceveler = zeros(n_cerceve, P.NF, 'uint8');
for i = 1:n_cerceve
    cerceveler(i, :) = cerceve_olustur(i - 1, yukler(i, :), P);
end
wf = dalga_cerceveden(cerceveler, P);
end
