function info = cerceve_coz(govde_bit, P)
%CERCEVE_COZ  Gövde bitlerinden (544) rastgeleleştirmeyi kaldırır, alanları ayırır, CRC'yi denetler.
%   info.seq, info.payload (64 bayt), info.crc_ok
ham = xor(double(govde_bit(:).'), P.RAND);
b = bit_bayt(ham);
info.seq = b(1)*256 + b(2);
info.payload = b(3:2+P.PAYLOAD_BYTES);
crc = b(end-1)*256 + b(end);
info.crc_ok = (crc16_ccitt(b(1:2+P.PAYLOAD_BYTES)) == crc);
end
