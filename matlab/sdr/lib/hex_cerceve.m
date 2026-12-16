function cerceveler = hex_cerceve(c)
%HEX_CERCEVE  cerceve_hex'in tersi: hex metin listesi -> n x 640 uint8 bit dizisi.
if ischar(c), c = cellstr(c); end
cerceveler = zeros(numel(c), 4*numel(c{1}), 'uint8');
for i = 1:numel(c)
    b = hex2dec(reshape(c{i}, 2, []).').';
    cerceveler(i, :) = uint8(bayt_bit(b));
end
end
