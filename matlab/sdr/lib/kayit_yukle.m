function [iq, meta, taban] = kayit_yukle(yol)
%KAYIT_YUKLE  kayitlar/<ad>.npy + .json çiftini okur (MATLAB'da veya Python'da üretilmiş olabilir).
%   yol: uzantılı/uzantısız, tam yol veya yalnız ad ('sentetik_adim1').
[d, ad, uz] = fileparts(yol);
if ~any(strcmp(uz, {'.npy', '.json'})), ad = [ad, uz]; end
taban = fullfile(d, ad);
if ~exist([taban, '.npy'], 'file')
    taban = fullfile(proje_kok(), 'kayitlar', ad);
end
if ~exist([taban, '.npy'], 'file'), error('kayıt bulunamadı: %s', yol); end
iq = npy_oku([taban, '.npy']);
meta = json_oku([taban, '.json']);
end
