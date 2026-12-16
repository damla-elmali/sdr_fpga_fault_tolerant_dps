function r = ccsds_rastgele(n)
%CCSDS_RASTGELE  CCSDS sözde-rastgele dizisi, h(x) = x^8+x^7+x^5+x^3+1.
%   r = ccsds_rastgele(n) -> 1 x n bit (0/1). İlk baytlar FF 48 0E C0 9A ...
%   Neden?  Sensör verisi uzun süre sabit kalsa bile sembol geçişleri olsun diye
%   (zamanlama kestiricisi geçişlere ihtiyaç duyar). python/sdrtmr/packet.py ile aynı.
reg = ones(1, 8);
r = zeros(1, n);
for i = 1:n
    r(i) = reg(1);
    fb = xor(xor(reg(1), reg(4)), xor(reg(6), reg(8)));
    reg = [reg(2:8), fb];
end
end
