function taban = kayit_kaydet(ad, iq, meta)
%KAYIT_KAYDET  Bir I/Q kaydını projenin ortak kayıt biçiminde yazar.
%
%   kayit_kaydet('adim1_20270110_141500', iq, meta)
%   ->  kayitlar/<ad>.npy   ham I/Q, complex64, 1.0 = ADC tam ölçeği
%       kayitlar/<ad>.json  bütün ayarlar (fs, fc, kazanç, TX tohumu, gönderilen çerçeveler, ...)
%
%   Bu biçim python/sdr/ortak.py save_capture() ile aynıdır: Python'daki analiz.py,
%   08_uctan_uca_demo.py ve PYNQ'ya giden FPGA hattı bu dosyaları doğrudan okur.
kd = fullfile(proje_kok(), 'kayitlar');
if ~exist(kd, 'dir'), mkdir(kd); end
taban = fullfile(kd, ad);
npy_yaz([taban, '.npy'], single(iq));
if ~isfield(meta, 'tarih'), meta.tarih = datestr(now, 'yyyy-mm-dd HH:MM:SS'); end
meta.n_samples = numel(iq);
json_yaz([taban, '.json'], meta);
fprintf('  kayıt: kayitlar/%s.npy (%d örnek, %.2f s) + .json\n', ad, numel(iq), numel(iq)/meta.fs);
end
