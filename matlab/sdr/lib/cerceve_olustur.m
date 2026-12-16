function bits = cerceve_olustur(sira, yuk, P)
%CERCEVE_OLUSTUR  Bir BPSK çerçevesi (640 bit) oluşturur. python/sdrtmr/packet.py ile aynı.
%
%   | önsöz 64 | ASM 32 | ------- rastgeleleştirilmiş 544 bit ------- |
%                       | sıra no 16 | yük 512 (64 bayt) | CRC-16 16 |
%
%   bits = cerceve_olustur(sira, yuk, P)   yuk: 64 bayt, P = sdr_param()
assert(numel(yuk) == P.PAYLOAD_BYTES);
hdr  = [floor(mod(sira, 65536) / 256), mod(sira, 256)];
crc  = crc16_ccitt([hdr, yuk(:).']);
govde = bayt_bit([hdr, yuk(:).', floor(crc / 256), mod(crc, 256)]);
bits = [P.SYNC_BITS, xor(govde, P.RAND)];
bits = uint8(bits);
end
