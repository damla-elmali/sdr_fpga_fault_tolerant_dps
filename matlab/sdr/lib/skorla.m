function sc = skorla(frames, tx_cerceveler, P)
%SKORLA  Çözülen çerçeveleri gönderilenlerle eşleştirir (en küçük Hamming uzaklığı) -> BER.
tx = double(tx_cerceveler(:, P.NK+1:end));
kullanilan = false(size(tx, 1), 1);
sc.bit_errors = 0; sc.crc_ok = 0;
for f = frames
    dd = sum(tx ~= repmat(double(f.bits(P.NK+1:end)), size(tx, 1), 1), 2);
    [m, j] = min(dd);
    kullanilan(j) = true;
    sc.bit_errors = sc.bit_errors + m;
    sc.crc_ok = sc.crc_ok + f.crc_ok;
end
sc.bits = numel(frames) * (P.NF - P.NK);
sc.frames_rx = numel(frames);
sc.frames_tx = size(tx, 1);
sc.missed = sum(~kullanilan);
end
