function c = cerceve_hex(cerceveler)
%CERCEVE_HEX  Çerçeve bitleri (n x 640) -> hex metin listesi (her çerçeve 160 karakter).
%   Kayıt .json dosyasına "tx_cerceveler_hex" olarak yazılır. Python tarafı
%   np.unpackbits(np.frombuffer(bytes.fromhex(h), np.uint8)) ile geri okur.
c = cell(size(cerceveler, 1), 1);
for i = 1:size(cerceveler, 1)
    c{i} = lower(reshape(dec2hex(bit_bayt(cerceveler(i, :)), 2).', 1, []));
end
end
