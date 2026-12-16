function gecti = sdr_oz_test()
%SDR_OZ_TEST  Donanımsız öz-sınama: sentetik kayıt üret -> çöz -> bilinen değerleri geri buldu mu?
%
%   >> cd matlab/sdr
%   >> sdr_oz_test
%
%   USRP'ler gelmeden ÖNCE çalıştırın. Kanalı biz seçtiğimiz için (sentetik_kayit.m) analizin
%   bulması gereken CFO, SCO ve Eb/N0 bellidir. Ölçütler:
%     |CFO hatası| < 50 Hz,  |SCO hatası| < 0.2 ppm,  |Eb/N0 hatası| < 1.5 dB,
%     bulunan çerçeve >= beklenenin %95'i,  Eb/N0 >= 12 dB senaryolarda BER = 0.
%   Süre: MATLAB'da ~10 s, Octave'da ~25 s.
addpath(fullfile(fileparts(mfilename('fullpath')), 'lib'));
sentetik_kayit();
s = sdr_analiz('sentetik_m_adim*', 'Grafik', false);
gecti = true;
fprintf('\n%-18s %8s %8s %8s %10s  %s\n', 'kayıt', 'dCFO', 'dSCO', 'dEbN0', 'BER', 'sonuç');
for k = 1:numel(s)
    r = s{k}; g = r.gercek;
    ok = abs(r.cfo_hz - g.cfo_hz) < 50 && abs(r.sco_ppm - g.sco_ppm) < 0.2 && ...
         abs(r.ebn0_db - g.ebn0_db) < 1.5 && r.cerceve_bulunan >= 0.95*r.cerceve_beklenen && ...
         (g.ebn0_db < 12 || r.ber == 0);
    if ok, t = 'GEÇTİ'; else, t = 'KALDI'; end
    fprintf('%-18s %8.1f %8.3f %8.2f %10.2e  %s\n', r.kayit, r.cfo_hz - g.cfo_hz, ...
            r.sco_ppm - g.sco_ppm, r.ebn0_db - g.ebn0_db, r.ber, t);
    gecti = gecti && ok;
end
if gecti, fprintf('\nÖZ-SINAMA GEÇTİ: MATLAB alıcı zinciri doğru çalışıyor.\n');
else, fprintf('\nÖZ-SINAMA KALDI: yukarıdaki satırlara bakın.\n'); end
end
