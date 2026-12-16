function rx = usrp_alici_ac(seri, fc, kazanc, platform, P, parca)
%USRP_ALICI_AC  Uydu B'nin USRP'sini alıcı olarak hazırlar (comm.SDRuReceiver).
%
%     MasterClockRate = 16 MHz, DecimationFactor = 16  ->  1 MS/s
%     OutputDataType  = 'single'  ->  [-1, 1] ölçekli complex64 (Python kaydıyla aynı birim)
%     Gain            = 0..76 dB. Tepe genliği 0.1-0.5 olacak şekilde ayarlayın.
%     Anten portu     : varsayılan RX2 (değiştirmeyin; verici diğer cihazda).
%   UYARI: RX girişi en fazla -15 dBm. Kablolu testte >= 30 dB zayıflatıcı ZORUNLU.
if nargin < 6, parca = 4000; end
if exist('comm.SDRuReceiver', 'class') ~= 8 && isempty(which('comm.SDRuReceiver'))
    error(['comm.SDRuReceiver bulunamadı. MATLAB Add-On Explorer''dan ', ...
           '"Communications Toolbox Support Package for USRP Radio" kurun.']);
end
seri = usrp_seri_bul(seri, platform);
rx = comm.SDRuReceiver('Platform', platform, 'SerialNum', seri, ...
    'CenterFrequency', fc, 'Gain', kazanc, ...
    'MasterClockRate', P.MASTER_CLOCK, 'DecimationFactor', P.ORAN, ...
    'TransportDataType', 'int16', 'OutputDataType', 'single', ...
    'SamplesPerFrame', parca);
fprintf('  RX: %s seri %s, %.6f GHz, %.3f MS/s, kazanç %.1f dB\n', platform, seri, fc/1e9, ...
        P.MASTER_CLOCK/P.ORAN/1e6, kazanc);
end
