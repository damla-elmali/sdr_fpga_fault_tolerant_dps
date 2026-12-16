function c = renk(ad)
%RENK  Projenin grafik renkleri (python/sdrtmr/plotting.py ile aynı anlam):
%   mavi = referans/gönderilen, turuncu = korumasız, aqua = TMR'li, gri = yardımcı çizgi.
switch ad
    case 'mavi',    h = '257de0';
    case 'turuncu', h = 'f47230';
    case 'aqua',    h = '00b894';
    case 'sari',    h = 'f2a600';
    case 'gri',     h = '666666';
    otherwise,      h = '191919';
end
c = hex2dec({h(1:2), h(3:4), h(5:6)}).' / 255;
end
