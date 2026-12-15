# 07 — Jüri Sunumu Rehberi (Sonuç Raporu ve Sonuç Sunumu İçin)

> **Bu dosya ne için?** YTÜ EHM jürisine (Tuncay Uzun, Hacı İlhan, Tansal Güçlüoğlu, Ufuk Sakarya)
> projeyi nasıl anlatacağınızı, hangi sırayla, hangi grafiklerle ve hangi sorulara hazırlıklı
> olmanız gerektiğini anlatır. Jüri üyelerinin kişisel ilgi alanları hakkında tahmin yürütmüyoruz;
> sorular konu başlıklarına göre (haberleşme, sayısal tasarım, güvenilirlik, deney tasarımı) gruplandı.
>
> **Önce:** [05](05_onerilen_mimari.md), [06](06_ara_rapor_tutarliligi.md)

---

## 1. Ana mesaj (ezberleyin)

> "Uydularda kullanılan SRAM-FPGA'larda radyasyon, yazmaçlardaki bitleri ters çevirebiliyor.
> Biz bir uydunun haberleşme alıcısındaki eşleşmiş filtreyi FPGA'da gerçekledik, TMR ile koruduk ve
> bir bitin ters dönmesinin **nerede, ne kadar, ne kadar süre** zarar verdiğini önce formülle öngördük,
> sonra Python'da, simülasyonda ve gerçek kartta **birebir aynı** sonucu ölçtük. TMR'nin hataları
> nasıl maskelediğini iki SDR arasında gerçek bir kablosuz bağlantı üzerinden, çözülen veride
> gösteriyoruz; bunun bedelini de kaynak ve frekans olarak raporluyoruz."

## 2. Hikâye akışı (10–12 dakikalık sunum için)

| Slayt | Başlık | İçerik | Süre |
|---|---|---|---|
| 1 | Problem | Uzayda SEU; SRAM-FPGA; bakım yapılamaz | 1 dk |
| 2 | Senaryo | Uydu A → Uydu B (ISL). B'nin alıcısı FPGA'da. Neden B'ye gidiyor? | 1 dk |
| 3 | Sistem | Lab karşılığı: TX-PC+SDR → RX-SDR+PC → PYNQ. "PC neden arada" cevabı | 1 dk |
| 4 | FIR neden burada? | Eşleşmiş filtre: SNR en büyük, ISI sıfır. Konstelasyon önce/sonra | 1 dk |
| 5 | TMR | Üç kopya + bit oylayıcı. Neden blok düzeyi yeterli (ileri besleme) | 1 dk |
| 6 | Hata modeli | Bit çevirme = SEU. Üç sınıf: kendiliğinden temizlenen / geçici / süreğen. Kapsam sınırları | 1 dk |
| 7 | **Katkı: analitik model** | e[n₀+m] = Δ·h[k+m]. Tek grafik: formül vs Python vs RTL vs kart (üst üste) | 1,5 dk |
| 8 | Kritiklik haritası | Yazmaç × bit ısı haritası (korumasız): hangi SEU'lar sembol çeviriyor | 1 dk |
| 9 | **TMR'nin değeri** | Log-log: çıkış hata oranı vs λ (eğim 1 vs 2); M yüzdesi | 1 dk |
| 10 | Uçtan uca demo | Gönderilen sensör verisi / korumasız / TMR'li; BER, PER | 1,5 dk |
| 11 | Maliyet | LUT/FF/DSP/Fmax, TMR'siz vs TMR'li; hiyerarşik rapor ekran görüntüsü | 0,5 dk |
| 12 | Sınırlar ve gelecek | Ortak mod, oylayıcı, yapılandırma belleği → ECC, scrubbing | 0,5 dk |

Aralık sunumunda 7–11 numaralı slaytlar henüz tam olmayacak; onların yerine **"ne yaptık, ne
gösteriyoruz, Ocak'ta ne geliyor"** koyun (bkz. [09](09_faz2_yol_haritasi.md)).

## 3. Sunumda kullanmanız gereken cümle kalıpları

- "TMR ve hata enjeksiyonu yeni yöntemler değil; **katkımız**, FIR'daki SEU etkisini analitik olarak
  öngörüp dört katmanda bit-exact doğrulamak ve korumanın sistem düzeyindeki faydasını bedeliyle
  birlikte ölçmektir." (Ara raporunuzla birebir uyumlu.)
- "RF'ten gelen hatayı TMR düzeltmez; bu yüzden **iki ayrı kontrol** yapıyoruz: FPGA çıkışı ile
  referansın bit-exact karşılaştırması ve çözülen verinin gönderilenle karşılaştırması."
- "PC, gerçek uydudaki RF çip–FPGA arayüzünün laboratuvardaki yerine geçenidir."
- "Sonuçlarımız yalnızca tanımladığımız dijital hata modeli için geçerlidir." (Bunu söylemek
  güven verir.)

**Kaçının:** "Uyduyu radyasyondan koruduk", "sistem hatasız", "gerçek uzay koşulları", "TMR her
hatayı düzeltir". Bunların hepsi yanlış veya savunulamaz.

## 4. Olası sorular ve güçlü cevaplar

### Haberleşme / SDR

| Soru | Cevap |
|---|---|
| Neden BPSK? | En basit doğrusal modülasyon, teorik BER eğrisi bilinir, ölçümle karşılaştırılabilir; hız ihtiyacımız yok. Eşleşmiş filtreye doğal yer açar. |
| Eşleşmiş filtre neden RRC? | Verici de RRC kullanıyor; iki RRC'nin çarpımı yükseltilmiş kosinüs → ISI'sız (Nyquist) darbe, aynı zamanda eşleşmiş filtre teoremiyle SNR en büyük. |
| CFO'yu nasıl çözüyorsunuz? Eşleşmiş filtre CFO'dan önce olmaz mı? | CFO sembol hızının birkaç yüzdesi; filtre öncesi bırakmak küçük kayıp yapar, standart alıcılarda da sıra böyledir. Faz/frekans düzeltmesi filtreden sonra yapılıyor. Tek SDR testlerinde CFO sıfır. |
| 180° faz belirsizliği? | Bilinen senkron sözcüğü ile çözülüyor. |
| BER ölçümünüz teoriyle uyuşuyor mu? | (İP3 sonuçlarıyla cevaplayın: ölçülen BER vs Q(√(2Eb/N0)) grafiği.) |
| Frekans kullanımı yasal mı? | Ana deneyler zayıflatıcılı kabloyla; anten deneyleri ISM/SRD bandında, düşük güçte, kısa mesafede. |
| Kablolu bağlantıda neden zayıflatıcı? | RX maksimum giriş −15 dBm; TX doğrudan bağlanırsa alıcı hasar görebilir. |

### Sayısal tasarım / FPGA

| Soru | Cevap |
|---|---|
| Vivado üç kopyayı birleştirmedi mi? | KEEP_HIERARCHY/DONT_TOUCH + ayrı enjeksiyon portları; hiyerarşik kaynak raporunda üç kopya ayrı ve eşit (ekran görüntüsü). |
| Neden FIR? | İleri beslemeli: hata en fazla N örnekte temizlenir → blok TMR yeterli, hata etkisi analitik olarak hesaplanabilir. Haberleşme alıcısının zorunlu bloğu. |
| Hata enjeksiyonu devresi tasarımı değiştirmiyor mu? | Değiştiriyor (XOR kapıları, SRL çıkarımını engelliyor). Bu yüzden kaynak karşılaştırmasını **enjeksiyon devresi olmayan** TMR'siz ve TMR'li sürümlerle ayrıca yapıyoruz. |
| DSP içindeki yazmaçlara nasıl hata enjekte ediyorsunuz? | Etmiyoruz; hedef yazmaçlar FF olarak tutuldu. Bu bir model sınırlaması ve raporda belirtildi. |
| Sabit noktalı tasarım nasıl doğrulandı? | Python bit-true model aynı yuvarlama/doyma kuralıyla; bütün test vektörlerinde 0 fark. |
| Gecikme (latency) ne kadar? TMR ekledi mi? | (Ölçümle cevaplayın; oylayıcı tipik olarak 0 veya 1 çevrim ekler.) |

### Güvenilirlik / hata modeli

| Soru | Cevap |
|---|---|
| Yapılandırma belleği hatalarını neden modellemediniz? | En büyük SEU kesiti orada, doğru; ama kullanıcı durumundan farklı bir mekanizma ve farklı çözüm (scrubbing) gerektiriyor. Kapsam dışı olduğunu ara rapordan beri belirtiyoruz; gelecek çalışma. |
| Rastgele hatanın oranı gerçekçi mi? | Değil, bilerek hızlandırılmış; ışınlama testleri de hızlandırılmıştır. Göreli sonuç (eğim 1'e karşı 2) orandan bağımsızdır. |
| İki kopya aynı anda bozulursa? | Bit başına oylama nedeniyle **aynı bitte** çakışma gerekir; bunu λ taramasında ölçtük. Ortak mod hatalar TMR'nin sınırı, bahar deneyleri. |
| Katsayı bozulursa ne olur? | Süreğen hata; TMR maskeler ama o kopya bozuk kalır; uyuşmazlık sayacı tespit eder, PS yeniden yükler (onarım). |
| Oylayıcı bozulursa? | Tek hata noktası; küçük olduğu için olasılığı düşük; üçlü oylayıcı gelecek çalışma. |
| TMR yerine ECC kullanılamaz mıydı? | ECC **saklanan veri** (bellek) için uygundur, **hesaplama** (çarp-topla) için değil. Hesaplamayı korumak için yedeklilik veya ABFT gerekir. |

### Deney tasarımı

| Soru | Cevap |
|---|---|
| Sonuçlarınız tekrarlanabilir mi? | Evet: hata çizelgesi dosyası + sabit giriş dosyası → aynı sonuç; dört katman aynı çizelgeyi kullanıyor. |
| Bağımsız/bağımlı değişkenler? | Ara rapordaki liste + λ ve hedef sınıfı. |
| İstatistik? | Poisson koşularında güven aralıkları (binom/Poisson), tekrar sayısı. |

## 5. Görsel kalite önerileri

- Her grafikte eksen adı + birim; korumasız = tek renk, TMR = başka renk, tüm sunumda aynı.
- Demo canlı yapılacaksa **kayıtlı yedek** (video veya önceden kaydedilmiş IQ dosyası) hazır olsun;
  RF ortamı jüri odasında farklı davranabilir.
- Blok diyagramda **bölünme noktası** ve **ortak mod bölgesi** renkle gösterilsin.
