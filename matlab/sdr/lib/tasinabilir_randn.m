function z = tasinabilir_randn(n, tohum)
%TASINABILIR_RANDN  MATLAB, Octave ve Python'da AYNI sonucu veren basit Gauss üreteci.
%
%   z = tasinabilir_randn(n, tohum) -> n x 1 standart normal dizi
%
%   Neden MATLAB'ın randn'i değil?  Verici (Uydu A) ve alıcı (Uydu B) iki ayrı
%   bilgisayarda çalışır. Alıcı, gönderilen bitleri tohumdan YENİDEN üretip bit bit
%   karşılaştırır (BER). randn'in çıktısı MATLAB sürümüne / Octave'a göre değişebilir;
%   bu üreteç her yerde aynı sayıları verir.
%
%   Yöntem: 32 bitlik doğrusal eşlik üreteci (LCG, "Numerical Recipes" sabitleri)
%   s <- (1664525*s + 1013904223) mod 2^32, u = (s+0.5)/2^32, ardından Box-Muller.
%   (1664525 * 2^32 < 2^53 olduğu için double aritmetiğiyle tam sonuç verir.)
%   Kriptografik değil; yalnızca sentetik sensör gürültüsü için.
s = mod(double(tohum) * 2654435761 + 12345, 2^32);   % tohumu karıştır
u = zeros(2*n, 1);
for k = 1:2*n
    s = mod(1664525*s + 1013904223, 2^32);
    u(k) = (s + 0.5) / 2^32;
end
z = sqrt(-2*log(u(1:2:end))) .* cos(2*pi*u(2:2:end));
end
