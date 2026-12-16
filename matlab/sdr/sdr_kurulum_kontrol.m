function sdr_kurulum_kontrol()
%SDR_KURULUM_KONTROL  USRP'lerle çalışmadan ÖNCE: araç kutuları kurulu mu, cihazlar görünüyor mu?
%
%   >> cd matlab/sdr
%   >> sdr_kurulum_kontrol
%
%   Beklenen çıktı (iki NI USRP-2900 aynı PC'ye takılıysa):
%     Communications Toolbox ............ var
%     USRP destek paketi (SDRu) ......... var
%     Bulunan radyolar: 2
%       Platform B200, seri 31XXXXX, durum Success
%       Platform B200, seri 31YYYYY, durum Success
%   Seri numaralarını not edin: Uydu A (verici) ve Uydu B (alıcı) için ayrı ayrı gerekir.
%   İki ayrı PC kullanıyorsanız her PC'de yalnızca kendi cihazı görünür; bu normaldir.
addpath(fullfile(fileparts(mfilename('fullpath')), 'lib'));
fprintf('MATLAB/Octave sürümü: %s\n', version);
v = ver;
adlar = {v.Name};
fprintf('Communications Toolbox ............ %s\n', evet_hayir(any(strcmp(adlar, 'Communications Toolbox'))));
var_sdru = ~isempty(which('comm.SDRuReceiver')) || exist('comm.SDRuReceiver', 'class') == 8;
fprintf('USRP destek paketi (SDRu) ......... %s\n', evet_hayir(var_sdru));
if ~var_sdru
    fprintf(['\nKurulum: HOME > Add-Ons > Get Hardware Support Packages > ', ...
             '"Communications Toolbox Support Package for USRP Radio".\n', ...
             'Kurulum sihirbazı USB sürücüsünü ve FPGA görüntüsünü de yükler.\n', ...
             'Donanım olmadan da çalışan kısımlar: sentetik_kayit, sdr_analiz, sdr_oz_test.\n']);
    return;
end
r = findsdru;
fprintf('Bulunan radyolar: %d\n', numel(r));
for k = 1:numel(r)
    fprintf('  Platform %s, seri %s, durum %s\n', r(k).Platform, r(k).SerialNum, r(k).Status);
end
if isempty(r)
    fprintf('Hiç radyo yok: USB kablosu (USB3 tercih), cihaz LED''i, sürücü kurulumu kontrol edin.\n');
end
end

function s = evet_hayir(b)
if b, s = 'var'; else, s = 'YOK'; end
end
