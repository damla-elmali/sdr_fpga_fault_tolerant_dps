function crc = crc16_ccitt(bytes)
%CRC16_CCITT  CRC-16-CCITT (poly 0x1021, başlangıç 0xFFFF).
%   crc = crc16_ccitt(bytes)  bytes: 0..255 değerli vektör. Döndürür 0..65535.
%   CRC hatayı DÜZELTMEZ, yalnızca TESPİT eder (çerçeve doğru mu?).
crc = 65535;
for k = 1:numel(bytes)
    crc = bitxor(crc, bitshift(double(bytes(k)), 8));
    for j = 1:8
        if bitand(crc, 32768)
            crc = bitxor(bitand(bitshift(crc, 1), 65535), 4129);   % 4129 = 0x1021
        else
            crc = bitand(bitshift(crc, 1), 65535);
        end
    end
end
end
