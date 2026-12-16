function [baslar, metrik] = cerceve_bul(s, P, esik)
%CERCEVE_BUL  Bilinen 96 sembolle (önsöz + ASM) normalize korelasyon; çerçeve başlarını bulur.
%   baslar: 0 TABANLI sembol indeksleri. metrik: 0..1 (1 = mükemmel eşleşme).
if nargin < 3, esik = 0.5; end
s = s(:); K = P.KNOWN(:); NK = P.NK; NF = P.NF;
baslar = [];
if numel(s) < NF, metrik = zeros(0, 1); return; end
kor = abs(conv(s, flipud(K), 'valid'));                  % sum_k s[n+k] K[k]
en  = sqrt(conv(abs(s).^2, ones(NK, 1), 'valid') * NK) + 1e-12;
metrik = kor ./ en;
son = numel(s) - NF;                                      % 0 tabanlı son geçerli başlangıç
k = 0;
while k <= son
    j = find(metrik(k+1:son+1) > esik, 1);
    if isempty(j), break; end
    k = k + j - 1;
    w_end = min(k + floor(NF/2), son + 1);
    [~, m] = max(metrik(k+1:w_end));
    kk = k + m - 1;
    baslar(end+1) = kk; %#ok<AGROW>
    k = kk + NF;
end
end
