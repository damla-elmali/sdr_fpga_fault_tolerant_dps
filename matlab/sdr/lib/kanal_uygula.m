function [i16, q16] = kanal_uygula(x, ebn0_db, cfo_hz, faz, gecikme, sco_ppm, n_sembol, P)
%KANAL_UYGULA  İki ayrı SDR arasındaki RF kanalın benzetimi (python/sdrtmr/channel.py apply()).
%   Sırayla: 1) kesirli gecikme + SCO (iki cihazın örnekleme saatleri farklı)
%            2) CFO + rastgele başlangıç fazı (iki cihazın yerel osilatörleri farklı)
%            3) AWGN, Eb/N0 ile tanımlı (BPSK: Eb = Es = sinyalli örneklerden ölçülen sembol enerjisi)
%            4) alıcı ADC'si: sabit kazançla int16'ya (RMS -14 dBFS), yuvarlama ve doyma
y = kesirli_ornekle(double(x), gecikme, sco_ppm);
n = (0:numel(y)-1).';
y = y .* exp(1j*(2*pi*cfo_hz*n/P.FS + faz));
es = sum(abs(double(x)).^2) / n_sembol;
n0 = es / 10^(ebn0_db/10);
y = y + sqrt(n0/2) * (randn(size(y)) + 1j*randn(size(y)));
rms = sqrt(mean(abs(y(abs(y) > 0)).^2));
g = 2^15 * 10^(-14/20) / rms;
i16 = min(max(round(real(y)*g), -32768), 32767);
q16 = min(max(round(imag(y)*g), -32768), 32767);
end
