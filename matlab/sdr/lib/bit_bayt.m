function bytes = bit_bayt(bits)
%BIT_BAYT  Bit dizisi -> bayt dizisi (MSB önce). numpy.packbits ile aynı (uzunluk 8'in katı).
b = reshape(double(bits(:)), 8, []).';
bytes = (b * [128; 64; 32; 16; 8; 4; 2; 1]).';
end
