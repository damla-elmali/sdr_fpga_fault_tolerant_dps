function [frames, parcalar] = alici_parcali(imf, qmf, P, parca)
%ALICI_PARCALI  Uzun kayıtlar için alıcı: örtüşmeli parçalar (python rx.receive_long ile aynı).
%
%   Neden parça?  İki ayrı USRP'nin saat farkı (SCO, ~1-4 ppm) örnekleme anını kaydırır:
%   4 ppm'de 1 saniyede 4 örnek = 1 sembol! 32768 örneklik parçada kayma 0.13 örnek,
%   ihmal edilebilir. Her parçada zamanlama (tau) ve kaba CFO yeniden kestirilir.
%   parcalar: [başlangıç(0 tabanlı), tau, kaba_cfo_hz] satırları. Her çerçevede .sample =
%   kayıttaki 0 tabanlı kesirli başlangıç örneği.
if nargin < 4, parca = 32768; end
n = numel(imf);
ovl = (P.NF + P.NK)*P.SPS + 64;
adim = parca - ovl;
frames = [];
parcalar = zeros(0, 3);
lo = 0;
while lo < n
    hi = min(n, lo + parca);
    [fr, d] = alici_blok(imf(lo+1:hi), qmf(lo+1:hi), P);
    parcalar(end+1, :) = [lo, d.tau, d.cfo_hz]; %#ok<AGROW>
    for f = fr
        p = d.tau + f.k0*P.SPS;
        if p < adim || hi == n
            f.sample = lo + p;
            if ~isempty(frames) && f.sample - frames(end).sample < P.NF*P.SPS/2
                % parça sınırında aynı çerçeve iki kez bulunduysa ASM'si az hatalı olanı tut
                if f.asm_errors < frames(end).asm_errors, frames(end) = f; end
                continue;
            end
            if isempty(frames), frames = f; else, frames(end+1) = f; end %#ok<AGROW>
        end
    end
    if hi == n, break; end
    lo = lo + adim;
end
end
