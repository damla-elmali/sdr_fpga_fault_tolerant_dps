function [wf, cerceveler] = tx_referans(meta, P)
%TX_REFERANS  Bir kaydın vericisinin gönderdiği çerçeveleri (BER için "doğru cevap") bulur.
%   1) .json'da "tx_cerceveler_hex" varsa (MATLAB vericisi / alıcısı yazar): doğrudan onlar.
%   2) Yoksa (Python sentetik_kayit.py ile üretilmiş kayıt): Python'un sensör üreteci
%      MATLAB'da birebir üretilemez (numpy rastgele sayıları). Bu durumda Python alıcısını
%      kullanın ya da kaydı Python'da yeniden üretin; burada hata verilir.
if isfield(meta, 'tx_cerceveler_hex')
    cerceveler = hex_cerceve(meta.tx_cerceveler_hex);
    wf = dalga_cerceveden(cerceveler, P);
else
    error(['Bu kayıtta "tx_cerceveler_hex" yok (Python ile üretilmiş olabilir). ', ...
           'Python ile üretilen kayıtlar için: python sdr/analiz.py <kayıt>. ', ...
           'Ya da python/sdr/sentetik_kayit.py ile yeniden üretin (yeni sürüm hex alanını yazar).']);
end
end
