function [frames, d] = alici_blok(imf, qmf, P)
%ALICI_BLOK  Eşleşmiş filtre çıkışının bir parçasından çerçeveleri çözer (rx.py receive()).
%   Sıra: zamanlama (Oerder-Meyr) -> kübik ara değer -> kaba CFO (kare+FFT) -> çerçeve yakalama
%         -> her çerçeve için ince faz/frekans + PLL + karar + CRC.
z = double(imf(:)) + 1j*double(qmf(:));
tau = oerder_meyr(z, P.SPS);
nsym = ceil((numel(z) - 3 - tau) / P.SPS);
pos = tau + P.SPS*(0:nsym-1).';
s = kubik_ara(z, pos);
cfo = kaba_cfo(s, P.RS);
s = s .* exp(-2j*pi*cfo/P.RS*(0:numel(s)-1).');
[baslar, metrik] = cerceve_bul(s, P);
frames = [];
for k0 = baslar
    f = cerceve_demod(s, k0, P);
    if isempty(frames), frames = f; else, frames(end+1) = f; end %#ok<AGROW>
end
d.tau = tau; d.cfo_hz = cfo; d.symbols = s; d.metric = metrik;
end
