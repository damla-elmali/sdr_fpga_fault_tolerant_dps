function x = npy_oku(dosya)
%NPY_OKU  NumPy .npy dosyasını okur (1-B, little-endian: <c8, <c16, <f4, <f8, <i2).
%   Python'un sentetik_kayit.py'si veya başka bir araçla üretilen kayıtları MATLAB'da açmak için.
f = fopen(dosya, 'r', 'ieee-le');
if f < 0, error('npy_oku: %s açılamadı', dosya); end
sihir = fread(f, 6, 'uint8=>double').';
if ~isequal(sihir, [147, double('NUMPY')]), fclose(f); error('npy_oku: %s .npy değil', dosya); end
surum = fread(f, 2, 'uint8=>double');
if surum(1) == 1
    n = fread(f, 1, 'uint16=>double');
else
    n = fread(f, 1, 'uint32=>double');
end
hdr = fread(f, n, 'char=>char').';
d = regexp(hdr, '''descr''\s*:\s*''([^'']+)''', 'tokens', 'once');
s = regexp(hdr, '''shape''\s*:\s*\((\d+)', 'tokens', 'once');
if ~isempty(strfind(hdr, '''fortran_order'': True')), fclose(f); error('npy_oku: fortran_order desteklenmiyor'); end
N = str2double(s{1});
switch d{1}
    case '<c8',  v = fread(f, 2*N, 'float32=>double'); x = complex(v(1:2:end), v(2:2:end));
    case '<c16', v = fread(f, 2*N, 'float64=>double'); x = complex(v(1:2:end), v(2:2:end));
    case '<f4',  x = fread(f, N, 'float32=>double');
    case '<f8',  x = fread(f, N, 'float64=>double');
    case '<i2',  x = fread(f, N, 'int16=>double');
    otherwise, fclose(f); error('npy_oku: desteklenmeyen tür %s', d{1});
end
fclose(f);
end
