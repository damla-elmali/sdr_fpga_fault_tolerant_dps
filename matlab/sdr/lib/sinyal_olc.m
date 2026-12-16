function m = sinyal_olc(iq, P, tx_cerceveler)
%SINYAL_OLC  Ham kayıtta vericinin BPSK sinyali var mı? Kazançtan bağımsız ölçüt.
%
%   m = sinyal_olc(iq, P)                 % hızlı: seviye + x^2 tonu
%   m = sinyal_olc(iq, P, tx_cerceveler)  % ayrıca çerçeve çöz, CRC say (kesin kanıt)
%
%   Neden?  "Tepe 0.00" tek başına bir şey kanıtlamaz: kayıt tamamen sıfır mı (akış yok),
%   yalnız gürültü mü, yoksa sinyal ADC tam ölçeğinin 50 dB altında mı? Üçünü ayırır.
%
%     m.sifir    : true = bütün örnekler tam 0 (cihaz örnek göndermedi)
%     m.tepe     : max|x|, 1.0 = ADC tam ölçeği
%     m.rms_dbfs : ortalama güç [dBFS] (DC çıkarılmış)
%     m.ton_db   : x^2'nin spektrumundaki en yüksek tepe / medyan [dB].
%                  BPSK'da x = s(t)e^{j(2*pi*df*t+faz)}, s gerçel -> x^2 = s^2 e^{j(4*pi*df*t+2faz)}:
%                  modülasyon kalkar, 2*df'de keskin bir ton kalır. Yalnız gürültüde ~3-5 dB,
%                  BPSK varken > 15 dB. Bu, RX kazancından bağımsızdır.
%     m.cfo_hz   : tonun yeri / 2  -> kaba CFO [Hz] (iki B200 için beklenen |CFO| < ~10 kHz)
%     m.var      : sinyal var kararı (ton_db > 12 ve kayıt sıfır değil)
%     m.cerceve, m.crc : (3. argüman verildiyse) bulunan çerçeve ve CRC'si doğru çerçeve sayısı
x = double(iq(:));
m.sifir = ~any(x);
m.tepe = max(abs(x));
x = x - mean(x);                                   % alıcının kendi DC'si (0 Hz) çıksın
m.rms_dbfs = 10*log10(mean(abs(x).^2) + 1e-30);
m.ton_db = 0; m.cfo_hz = NaN; m.cerceve = NaN; m.crc = NaN;
if m.sifir || numel(x) < 16384
    m.var = false;
    return;
end
[f, pv] = welch_psd(x.^2, P.FS, 8192);             % 122 Hz çözünürlük
bant = abs(f) < 60e3;                              % 2*CFO <= 60 kHz (|CFO| <= 30 kHz = 12 ppm)
pb = pv(bant); fb = f(bant);
[tp, k] = max(pb);
m.ton_db = 10*log10(tp / median(pv));
m.cfo_hz = fb(k) / 2;
m.var = m.ton_db > 12;
if nargin >= 3 && ~isempty(tx_cerceveler)
    [i16, q16] = iq_int16(iq);
    [I, Q] = esles_filtre_q15(i16, q16, P);
    fr = alici_parcali(I, Q, P);
    m.cerceve = numel(fr);
    if isempty(fr), m.crc = 0; else, m.crc = sum([fr.crc_ok]); end
end
end
