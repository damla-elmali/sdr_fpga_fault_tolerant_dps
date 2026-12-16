function [iq, tasma] = usrp_kayit_al(rx, n, oturma, P)
%USRP_KAYIT_AL  n örneklik KESİNTİSİZ ham kayıt alır. İlk `oturma` saniye atılır
%   (LO oturması, DC düzeltme, ilk paketler).
%
%   Yol 1 (tercih edilen): capture(rx, N, 'Samples') -- destek paketinin kendi fonksiyonu,
%          kaydı kesintisiz (burst) alır. Taşma bilgisi vermez -> tasma = NaN.
%   Yol 2 (eski sürümler): rx() döngüsü; her çağrının 'overrun' çıkışı sayılır.
%          Taşma (overrun) = PC örnekleri yetiştiremedi -> kayıtta boşluk var demektir.
nskip = round(oturma * P.FS);
N = n + nskip;
if ismethod(rx, 'capture')
    iq = capture(rx, N, 'Samples');
    tasma = NaN;
else
    iq = complex(zeros(N, 1, 'single'));
    alinan = 0; tasma = 0; t0 = tic;
    while alinan < N
        [d, len, ovr] = rx();
        if ovr > 0, tasma = tasma + 1; end
        if len > 0
            k = min(len, N - alinan);
            iq(alinan + (1:k)) = d(1:k);
            alinan = alinan + k;
        elseif toc(t0) > 5 + 2*N/P.FS
            error('RX zaman aşımı: cihaz örnek göndermiyor (seri no / USB bağlantısı?)');
        end
    end
    if tasma > 0
        fprintf('  UYARI: %d taşma (overrun). Kayıtta boşluk olabilir; başka programları kapatın, USB3 kullanın.\n', tasma);
    end
end
iq = iq(nskip+1:end);
end
