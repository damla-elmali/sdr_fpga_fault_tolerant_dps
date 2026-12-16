function tx = usrp_verici_ac(seri, fc, kazanc, platform, P)
%USRP_VERICI_AC  Uydu A'nın USRP'sini verici olarak hazırlar (comm.SDRuTransmitter).
%
%   Gerekli: Communications Toolbox + "Communications Toolbox Support Package for USRP Radio".
%   NI USRP-2900, Ettus B200'ün NI sürümüdür; MATLAB onu Platform = 'B200' olarak görür
%   (findsdru ile kontrol edin, bkz. sdr_kurulum_kontrol.m).
%
%   Ayarlar ve nedenleri:
%     MasterClockRate     = 16 MHz, InterpolationFactor = 16  ->  1 MS/s (tam sayı oran)
%     TransportDataType   = int16  (8 bit yerine tam çözünürlük; 1 MS/s'de USB2 bile yeter)
%     Gain                = 0..89.8 dB. Kablolu testte düşük (30-50), antenle yüksek (60-80).
%   Gönderilen dalga [-1, 1] aralığında single/double olmalı; tepe 0.7 seçildi (DAC doymaz).
if exist('comm.SDRuTransmitter', 'class') ~= 8 && isempty(which('comm.SDRuTransmitter'))
    error(['comm.SDRuTransmitter bulunamadı. MATLAB Add-On Explorer''dan ', ...
           '"Communications Toolbox Support Package for USRP Radio" kurun.']);
end
seri = usrp_seri_bul(seri, platform);
tx = comm.SDRuTransmitter('Platform', platform, 'SerialNum', seri, ...
    'CenterFrequency', fc, 'Gain', kazanc, ...
    'MasterClockRate', P.MASTER_CLOCK, 'InterpolationFactor', P.ORAN, ...
    'TransportDataType', 'int16');
fprintf('  TX: %s seri %s, %.6f GHz, %.3f MS/s, kazanç %.1f dB\n', platform, seri, fc/1e9, ...
        P.MASTER_CLOCK/P.ORAN/1e6, kazanc);
end
