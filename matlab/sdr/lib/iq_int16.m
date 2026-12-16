function [i16, q16] = iq_int16(iq, rms_dbfs)
%IQ_INT16  Ham kaydı FPGA girişine (int16 I/Q) ölçekler. python/sdr/analiz.py to_int16() ile aynı.
%   Ortalama (kalan DC, LO sızıntısı) çıkarılır; sabit kazançla RMS = -14 dBFS yapılır
%   (tepe payı ~10 dB, gürültü tepeleri kırpılmaz).
if nargin < 2, rms_dbfs = -14; end
iq = double(iq(:));
iq = iq - mean(iq);
g = 2^15 * 10^(rms_dbfs/20) / sqrt(mean(abs(iq).^2));
i16 = min(max(round(real(iq) * g), -32768), 32767);
q16 = min(max(round(imag(iq) * g), -32768), 32767);
end
