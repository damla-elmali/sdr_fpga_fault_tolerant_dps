function taban = uydu_b_alici(varargin)
%UYDU_B_ALICI  Uydu B'nin RF ön ucu: AYRI bir USRP ile ham I/Q kaydı alır ve dosyaya yazar.
%
%   Önce verici çalışıyor olmalı (uydu_a_verici, diğer PC'de veya diğer MATLAB oturumunda).
%   Sonra Uydu B'nin PC'sinde:
%     >> cd matlab/sdr
%     >> uydu_b_alici('Adim', 1, 'Seri', '31YYYYY', 'Kazanc', 20, 'Sure', 3)   % kablo + 30 dB
%     >> uydu_b_alici('Adim', 2, 'Seri', '31YYYYY', 'Kazanc', 45, 'Not', 'antenler 2 m')
%     >> uydu_b_alici('Adim', 3, 'Seri', '31YYYYY', 'Kazanc', 45, 'TxKazanc', 55, 'Ad', 'adim3_txg55')
%   Tek PC'ye iki USRP takılıysa verici de buradan sürülebilir (transmitRepeat gerekir):
%     >> uydu_b_alici('Adim', 1, 'Seri', '31YYYYY', 'TxSeri', '31XXXXX', 'TxKazanc', 40)
%   Sonra:
%     >> sdr_analiz('adim1_<tarih_saat>')                                  % MATLAB analizi
%     $  python sdr/analiz.py ../kayitlar/adim1_<tarih_saat> --fpga tcp:192.168.2.99   % gerçek FPGA
%
%   Ayarlar (varsayılan):
%     Adim      1         1 = kablolu (>=30 dB zayıflatıcı), 2 = antenli, 3 = zayıf bağlantı / BER
%     Seri      ''        Uydu B USRP seri no
%     Kazanc    20        RX kazancı [dB], 0..76. Analizdeki "tepe" 0.1-0.5 olmalı.
%     Sure      3         kayıt süresi [s] (1 s = 8 MB)
%     Fc        2.45e9    vericiyle AYNI
%     NCerceve  16        vericiyle AYNI
%     Tohum     2026      vericiyle AYNI
%     Not       ''        serbest not (mesafe, zayıflatıcı, ortam) -> .json
%     Ad        ''        kayıt adı (varsayılan adim<N>_<tarih_saat>)
%     TxKazanc  NaN       vericinin kazancı (yalnızca .json'a not; TxSeri verilirse kullanılır)
%     TxSeri    ''        doluysa: aynı PC'deki ikinci USRP'yi verici olarak çalıştır
%     Platform  'B200'
%
%   Beklenen: iki ayrı cihazın 40 MHz referans osilatörleri farklıdır (~±2 ppm). Bu, kayıtta
%   CFO (2.45 GHz'te 1 ppm = 2.45 kHz) ve SCO (saat kayması, ppm) olarak görünür;
%   alıcımız ikisini de kestirip düzeltir (sdr_analiz çıktısı, docs/faz2/04_bpsk_alici.md).
addpath(fullfile(fileparts(mfilename('fullpath')), 'lib'));
P = sdr_param();
a = ayar_oku(struct('Adim', 1, 'Seri', '', 'Kazanc', 20, 'Sure', 3, 'Fc', P.FC, 'NCerceve', 16, ...
                    'Tohum', 2026, 'Not', '', 'Ad', '', 'TxKazanc', NaN, 'TxSeri', '', ...
                    'Platform', 'B200'), varargin);
baglanti = {'kablolu+30dB (iki USRP)', 'kablosuz (iki USRP, antenli)', ...
            'kablosuz-zayif (iki USRP, TX kazanci dusuk)'};
if a.Adim == 1
    fprintf(['ADIM 1 -- KABLOLU. USRP-A TX/RX -> >=30 dB zayıflatıcı -> USRP-B RX2 bağlı mı?\n', ...
             '(RX girişi en fazla -15 dBm! Zayıflatıcısız kablo alıcıyı yakabilir.)\n']);
end

[~, cerceveler] = tx_dalga(a.NCerceve, a.Tohum, P);     % BER için "doğru cevap"
rx = usrp_alici_ac(a.Seri, a.Fc, a.Kazanc, a.Platform, P);
temizle_rx = onCleanup(@() release(rx)); %#ok<NASGU>

if ~isempty(a.TxSeri)                                   % tek PC, iki USRP
    [wf, ~] = tx_dalga(a.NCerceve, a.Tohum, P);
    if isnan(a.TxKazanc), a.TxKazanc = 40; end         % kablolu test için güvenli varsayılan
    tx = usrp_verici_ac(a.TxSeri, a.Fc, a.TxKazanc, a.Platform, P);
    if ~ismethod(tx, 'transmitRepeat')
        release(tx);
        error(['Bu MATLAB sürümünde transmitRepeat yok: vericiyi AYRI bir MATLAB oturumunda ', ...
               'uydu_a_verici ile başlatın, TxSeri vermeden tekrar deneyin.']);
    end
    temizle_tx = onCleanup(@() verici_kapat(tx)); %#ok<NASGU>
    transmitRepeat(tx, wf);
    pause(0.5);                                         % gönderim otursun
end

[iq, tasma] = usrp_kayit_al(rx, round(a.Sure * P.FS), 0.3, P);
if ~isempty(a.TxSeri), verici_kapat(tx); end

ad = a.Ad;
if isempty(ad), ad = sprintf('adim%d_%s', a.Adim, datestr(now, 'yyyymmdd_HHMMSS')); end
meta = struct('adim', a.Adim, 'kaynak', 'usrp', 'uretici', 'matlab', 'cihaz', a.Seri, ...
              'platform', a.Platform, 'fs', P.FS, 'fc', a.Fc, 'rx_gain', a.Kazanc, ...
              'tx_gain', a.TxKazanc, 'tx_seed', a.Tohum, 'tx_n_frames', a.NCerceve, ...
              'overflow', tasma, 'baglanti', baglanti{a.Adim}, 'not', a.Not);
meta.tx_cerceveler_hex = cerceve_hex(cerceveler);
taban = kayit_kaydet(ad, iq, meta);
try                                                     % istenen değil, cihazın kullandığı ayarlar
    bilgi = info(rx);
    fprintf('Donanımdan okunan ayarlar (info):\n'); disp(bilgi);
catch e
    fprintf('info(rx) okunamadı: %s\n', e.message);
end
m = sinyal_olc(iq, P);
if m.sifir
    fprintf('KAYIT TAMAMEN SIFIR: cihaz örnek göndermedi (USB/sürücü). sdr_kurulum_kontrol çalıştırın.\n');
elseif m.var
    fprintf('SİNYAL VAR: x^2 tonu %.1f dB, kaba CFO %+.0f Hz, RMS %.1f dBFS, tepe %.4f\n', ...
            m.ton_db, m.cfo_hz, m.rms_dbfs, m.tepe);
else
    fprintf('SİNYAL YOK: x^2 tonu %.1f dB (<12), RMS %.1f dBFS, tepe %.4f. rx_seviye_tara ile teşhis edin.\n', ...
            m.ton_db, m.rms_dbfs, m.tepe);
end
if m.tepe > 0.9, fprintf('UYARI: tepe %.2f -> ADC doyuyor, RX kazancını 10 dB düşürün.\n', m.tepe); end
fprintf('Sonraki: sdr_analiz(''%s'')   veya   python sdr/analiz.py ../kayitlar/%s\n', ad, ad);
end

function verici_kapat(tx)
try
    if isTransmitting(tx), stopTransmission(tx); end
catch
end
release(tx);
end
