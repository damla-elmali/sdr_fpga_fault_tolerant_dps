function seri = usrp_seri_bul(seri, platform)
%USRP_SERI_BUL  Seri numarası verilmediyse findsdru ile bulunan ilk uygun cihazı seçer.
%   İki USRP aynı PC'deyse seri numarasını MUTLAKA açıkça verin; yoksa hangisinin verici,
%   hangisinin alıcı olacağı belirsiz kalır.
if ~isempty(seri), return; end
r = findsdru;
r = r(strcmp({r.Platform}, platform) & strcmp({r.Status}, 'Success'));
if isempty(r)
    error('Bağlı %s bulunamadı (findsdru). USB kablosunu ve sürücüyü kontrol edin.', platform);
end
if numel(r) > 1
    error('Birden çok USRP bağlı (%s). Hangisini kullanacağınızı ''Seri'' ile belirtin.', ...
          strjoin({r.SerialNum}, ', '));
end
seri = r(1).SerialNum;
fprintf('  Seri no verilmedi, bulunan tek cihaz kullanılıyor: %s\n', seri);
end
