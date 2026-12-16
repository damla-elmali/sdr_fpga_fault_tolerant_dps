function npy_yaz(dosya, x)
%NPY_YAZ  Karmaşık bir vektörü NumPy .npy (sürüm 1.0, '<c8' = complex64) olarak yazar.
%
%   npy_yaz('kayitlar/adim1.npy', iq)
%
%   .npy biçimi (https://numpy.org/doc/stable/reference/generated/numpy.lib.format.html):
%     6 bayt  : \x93NUMPY
%     2 bayt  : sürüm 1, 0
%     2 bayt  : başlık uzunluğu (uint16, little-endian)
%     başlık  : "{'descr': '<c8', 'fortran_order': False, 'shape': (N,), }" + boşluk + '\n'
%               (toplam ön ek 64'ün katı olacak şekilde doldurulur)
%     veri    : I0 Q0 I1 Q1 ... float32 little-endian
%   Python: np.load('kayitlar/adim1.npy') -> complex64 dizi. Böylece MATLAB'da alınan kayıt
%   Python alıcısı, PC<->PYNQ bağlantısı ve FPGA hattı tarafından değişiklik yapmadan okunur.
x = x(:);
hdr = sprintf('{''descr'': ''<c8'', ''fortran_order'': False, ''shape'': (%d,), }', numel(x));
toplam = 10 + numel(hdr) + 1;
hdr = [hdr, repmat(' ', 1, mod(64 - mod(toplam, 64), 64)), char(10)];
f = fopen(dosya, 'w', 'ieee-le');
if f < 0, error('npy_yaz: %s açılamadı', dosya); end
fwrite(f, [147, double('NUMPY'), 1, 0], 'uint8');
fwrite(f, numel(hdr), 'uint16');
fwrite(f, hdr, 'char');
v = [real(double(x)).'; imag(double(x)).'];
fwrite(f, v(:), 'float32');
fclose(f);
end
