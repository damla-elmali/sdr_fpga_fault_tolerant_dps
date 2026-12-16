function a = ayar_oku(a, args)
%AYAR_OKU  'Ad', değer çiftlerini varsayılan ayar yapısının üzerine yazar (büyük/küçük harf duyarsız).
%   a = ayar_oku(struct('Kazanc', 40, 'Seri', ''), varargin)
if mod(numel(args), 2) ~= 0, error('Ayarlar ''Ad'', değer çiftleri halinde verilmeli.'); end
adlar = fieldnames(a);
for k = 1:2:numel(args)
    j = find(strcmpi(adlar, args{k}), 1);
    if isempty(j)
        error('Bilinmeyen ayar: %s. Geçerli ayarlar: %s', args{k}, strjoin(adlar.', ', '));
    end
    a.(adlar{j}) = args{k+1};
end
end
