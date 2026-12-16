function sonuc = rx_seviye_tara(varargin)
%RX_SEVIYE_TARA  Uydu B: RX kazancını tarar, her kazançta kısa kayıt alıp "sinyal var mı?" ölçer.
%
%   Neden?  "Tepe 0.00" tek başına bir şey kanıtlamaz. Sinyal tam ölçeğin 50 dB altındaysa
%   tepe 0.005 olur, ekrana 0.00 yazılır ama çerçeveler yine de çözülebilir. Bu tarama her
%   kazançta seviye (RMS dBFS, tepe), x^2 tonu (BPSK var mı, kazançtan bağımsız), kaba CFO ve
%   çözülen çerçeve / CRC sayısını verir, kayıt için RX kazancı önerir.
%
%   Güvenlik: RX kazancı alıcıya GİREN gücü değiştirmez (onu TX kazancı + zayıflatıcı belirler).
%   Kazanç taramasının en kötü sonucu ADC doymasıdır (tepe ~1.0), cihaza zarar vermez.
%
%   Kullanım (Uydu B PC'si):
%     >> rx_seviye_tara('Seri', '31C957D')                % önce verici KAPALIYKEN: gürültü tabanı
%     >> rx_seviye_tara('Seri', '31C957D')                % sonra verici açıkken (PC-A'da uydu_a_verici)
%     >> rx_seviye_tara('Seri', '31C957D', 'Kazanclar', 30)   % tek kazançta tekrar (TX kazancı sınaması)
%   Teşhis, TEK USRP döngüsü (aynı cihazın TX/RX -> 30 dB -> RX2; verici bu oturumda açılır):
%     >> rx_seviye_tara('Seri', '31C956B', 'TxSeri', '31C956B', 'TxKazanc', 50)
%
%   Ayarlar (varsayılan):
%     Seri       ''          alıcı USRP seri no
%     Kazanclar  0:10:70     denenecek RX kazançları [dB] (B200: 0..76)
%     Sure       0.25        her kazançta kayıt süresi [s] (~88 çerçeve)
%     Fc, NCerceve, Tohum    vericiyle AYNI (varsayılanlar aynı)
%     TxSeri     ''          doluysa verici bu MATLAB oturumunda transmitRepeat ile açılır
%     TxKazanc   50          yalnız TxSeri doluysa kullanılır
%     Platform   'B200'
addpath(fullfile(fileparts(mfilename('fullpath')), 'lib'));
P = sdr_param();
a = ayar_oku(struct('Seri', '', 'Kazanclar', 0:10:70, 'Sure', 0.25, 'Fc', P.FC, 'NCerceve', 16, ...
                    'Tohum', 2026, 'TxSeri', '', 'TxKazanc', 50, 'Platform', 'B200'), varargin);
[wf, cerceveler] = tx_dalga(a.NCerceve, a.Tohum, P);
beklenen = a.Sure * P.FS / numel(wf) * a.NCerceve;

rx = usrp_alici_ac(a.Seri, a.Fc, a.Kazanclar(1), a.Platform, P);
temizle_rx = onCleanup(@() release(rx)); %#ok<NASGU>
if ~isempty(a.TxSeri)
    tx = usrp_verici_ac(a.TxSeri, a.Fc, a.TxKazanc, a.Platform, P);
    temizle_tx = onCleanup(@() verici_kapat(tx)); %#ok<NASGU>
    transmitRepeat(tx, wf);
    pause(0.5);
end

fprintf('\n RX kazanç |  tepe  | RMS dBFS | x^2 ton  |  kaba CFO  | çerçeve | CRC doğru | durum\n');
fprintf(' ----------+--------+----------+----------+------------+---------+-----------+------------\n');
sonuc = [];
for g = a.Kazanclar
    rx.Gain = g;                                          % Gain ayarlanabilir (tunable) özellik
    iq = usrp_kayit_al(rx, round(a.Sure * P.FS), 0.1, P); % ilk 0.1 s atılır (kazanç oturması)
    m = sinyal_olc(iq, P, cerceveler);
    if m.sifir, d = 'HEPSİ SIFIR';
    elseif m.tepe > 0.9, d = 'DOYMA';
    elseif m.crc > 0, d = 'ÇÖZÜLÜYOR';
    elseif m.var, d = 'sinyal var';
    else, d = 'sinyal yok';
    end
    if m.var, cfo = sprintf('%+7.0f Hz', m.cfo_hz); else, cfo = '       -  '; end
    fprintf('   %3.0f dB  | %6.4f |  %6.1f  | %5.1f dB | %s | %4d    | %4d      | %s\n', ...
            g, m.tepe, m.rms_dbfs, m.ton_db, cfo, m.cerceve, m.crc, d);
    m.kazanc = g;
    if isempty(sonuc), sonuc = m; else, sonuc(end+1) = m; end %#ok<AGROW>
end
fprintf(' (%.2f s kayıtta beklenen ~%.0f çerçeve)\n', a.Sure, beklenen);
try
    bilgi = info(rx);
    fprintf('\nDonanımdan okunan ayarlar (info):\n'); disp(bilgi);
catch e
    fprintf('\ninfo(rx) okunamadı: %s\n', e.message);
end

% Öneri: çözülen kazançlar içinde tepesi 0.3'e (log ölçekte) en yakın olan, 0.7'yi aşmayan
iyi = find([sonuc.crc] > 0 & [sonuc.tepe] < 0.7);
if isempty(iyi), iyi = find([sonuc.var] & [sonuc.tepe] < 0.7); end
if ~isempty(iyi)
    [~, j] = min(abs(log10([sonuc(iyi).tepe] / 0.3)));
    gk = sonuc(iyi(j)).kazanc;
    fprintf('\nÖNERİLEN RX KAZANCI: %d dB\n  uydu_b_alici(''Adim'', 1, ''Seri'', ''%s'', ''Kazanc'', %d, ''Sure'', 3)\n', ...
            gk, rx.SerialNum, gk);
elseif all([sonuc.sifir])
    fprintf('\nSONUÇ: kayıtlar tamamen sıfır -> RX akışı çalışmıyor (USB/sürücü). sdr_kurulum_kontrol çalıştırın.\n');
elseif any([sonuc.tepe] > 0.9) && ~any([sonuc.var])
    fprintf('\nSONUÇ: doyma var ama BPSK yok -> zayıflatıcıyı ve TX kazancını kontrol edin.\n');
else
    fprintf(['\nSONUÇ: hiçbir kazançta BPSK görülmedi. Sırayla: verici çalışıyor mu (PC-A ekranı)? ', ...
             'Kablo A TX/RX -> 30 dB -> B RX2 mi? Fc iki tarafta aynı mı? Tek USRP döngüsü ile teşhis edin.\n']);
end
end

function verici_kapat(tx)
try
    if isTransmitting(tx), stopTransmission(tx); end
catch
end
release(tx);
end
