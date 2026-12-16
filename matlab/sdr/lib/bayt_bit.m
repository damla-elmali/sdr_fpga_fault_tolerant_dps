function bits = bayt_bit(bytes)
%BAYT_BIT  Bayt dizisi -> bit dizisi (her bayt MSB önce). numpy.unpackbits ile aynı.
bytes = double(bytes(:));
bits = reshape((dec2bin(bytes, 8) - '0').', 1, []);
end
