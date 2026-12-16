function uydu_a_verici(varargin)
%UYDU_A_VERICI  Uydu A: sensör paketlerini BPSK ile SÜREKLİ gönderir (ayrı USRP, ayrı anten).
%
%   Düzen (her adımda iki AYRI USRP-2900 vardır; tek cihazda iki anten KULLANILMAZ):
%     Adım 1 (kablolu) : USRP-A TX/RX --[SMA]--[>=30 dB zayıflatıcı]--[SMA]--> USRP-B RX2
%     Adım 2 (anten)   : USRP-A TX/RX portunda anten ....... USRP-B RX2 portunda anten (1-3 m)
%     Adım 3 (zayıf)   : Adım 2 düzeni, TX kazancı adım adım düşürülür (BER-Eb/N0 ölçümü)
%
%   Kullanım (Uydu A'nın bağlı olduğu PC'de, MATLAB'da):
%     >> cd matlab/sdr
%     >> uydu_a_verici('Seri', '31XXXXX', 'Kazanc', 40)          % adım 1 (kablo + zayıflatıcı)
%     >> uydu_a_verici('Seri', '31XXXXX', 'Kazanc', 75)          % adım 2 (antenler)
%     >> uydu_a_verici('Seri', '31XXXXX', 'Kazanc', 75, 'Sure', 60)   % 60 s sonra kendisi durur
%   Durdurmak: Enter (arka plan gönderiminde) veya Ctrl+C (döngü modunda).
%
%   Ayarlar (varsayılan):
%     Seri      ''        USRP seri numarası (sdr_kurulum_kontrol ile öğrenin). Boşsa ilk cihaz.
%     Kazanc    40        TX kazancı [dB], 0..89.8
%     Fc        2.45e9    merkez frekansı [Hz] (alıcıyla AYNI olmalı)
%     NCerceve  16        tekrarlanan desendeki çerçeve sayısı (alıcıyla AYNI olmalı)
%     Tohum     2026      sensör verisi tohumu (alıcıyla AYNI olmalı)
%     Sure      Inf       gönderim süresi [s]
%     Platform  'B200'    NI USRP-2900 = B200
%     Dongu     false     true: transmitRepeat yerine ön planda tx(wf) döngüsü (eski MATLAB'lar)
%
%   Ne gönderiliyor?  16 sensör paketlik bir dalga (45.6 ms) kesintisiz tekrarlanır:
%   ~351 çerçeve/s, faydalı hız ~180 kbit/s. Alıcı aynı tohumla aynı bitleri üretip BER hesaplar.
%   Ayrıca kayitlar/verici_<tarih>.json'a gönderilen çerçeveler ve ayarlar yazılır (iz kaydı).
addpath(fullfile(fileparts(mfilename('fullpath')), 'lib'));
P = sdr_param();
a = ayar_oku(struct('Seri', '', 'Kazanc', 40, 'Fc', P.FC, 'NCerceve', 16, 'Tohum', 2026, ...
                    'Sure', Inf, 'Platform', 'B200', 'Dongu', false), varargin);

[wf, cerceveler] = tx_dalga(a.NCerceve, a.Tohum, P);
periyot = numel(wf) / P.FS;
fprintf('Dalga: %d çerçeve, %d örnek, periyot %.1f ms (%.0f çerçeve/s, faydalı hız %.1f kbit/s)\n', ...
        a.NCerceve, numel(wf), periyot*1e3, a.NCerceve/periyot, a.NCerceve*P.PAYLOAD_BYTES*8/periyot/1e3);

% İz kaydı: alıcı tarafı ayrı PC'de olsa bile hangi bitlerin gönderildiği belgelensin
kd = fullfile(proje_kok(), 'kayitlar');
if ~exist(kd, 'dir'), mkdir(kd); end
iz = struct('rol', 'uydu_a_verici', 'uretici', 'matlab', 'cihaz', a.Seri, 'platform', a.Platform, ...
            'fs', P.FS, 'fc', a.Fc, 'tx_gain', a.Kazanc, 'tx_seed', a.Tohum, ...
            'tx_n_frames', a.NCerceve, 'tarih', datestr(now, 'yyyy-mm-dd HH:MM:SS'));
iz.tx_cerceveler_hex = cerceve_hex(cerceveler);
json_yaz(fullfile(kd, ['verici_', datestr(now, 'yyyymmdd_HHMMSS'), '.json']), iz);

tx = usrp_verici_ac(a.Seri, a.Fc, a.Kazanc, a.Platform, P);
temizle = onCleanup(@() verici_kapat(tx)); %#ok<NASGU>   % Ctrl+C'de bile cihazı serbest bırak

if ismethod(tx, 'transmitRepeat') && ~a.Dongu
    % Arka planda kesintisiz tekrar: PC'nin yükünden bağımsız, boşluksuz gönderim.
    transmitRepeat(tx, wf);
    if isinf(a.Sure)
        input('Gönderiliyor (arka planda). Durdurmak için Enter''a basın... ', 's');
    else
        fprintf('Gönderiliyor (arka planda), %.0f s...\n', a.Sure);
        pause(a.Sure);
    end
    stopTransmission(tx);
else
    % Ön plan döngüsü: her çağrı bir periyot gönderir. underrun = PC yetişemedi (boşluk oldu).
    fprintf('Gönderiliyor (döngü). Durdurmak için Ctrl+C.\n');
    t0 = tic; t_rap = 0; n = 0; eksik = 0;
    while toc(t0) < a.Sure
        eksik = eksik + double(tx(wf));
        n = n + 1;
        if toc(t0) - t_rap > 5
            t_rap = toc(t0);
            fprintf('  %.0f s: %d periyot gönderildi, %d underrun\n', t_rap, n, eksik);
        end
    end
end
fprintf('Durduruldu.\n');
end

function verici_kapat(tx)
try
    if ismethod(tx, 'isTransmitting') && isTransmitting(tx), stopTransmission(tx); end
catch
end
release(tx);
end
