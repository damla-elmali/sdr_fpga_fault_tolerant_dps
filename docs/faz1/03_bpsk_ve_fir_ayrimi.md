# 03 — BPSK'nin Değerlendirilmesi ve İki Farklı FIR Kullanımının Ayrımı

> **Bu dosya ne için?** (1) Mevcut SDR altyapınızla BPSK'nin uygun olup olmadığını,
> (2) "eşleşmiş filtre FIR" ile "sensör gürültü arındırma FIR"ının **neden aynı şey olmadığını**
> açıklar. Jüride "Bu FIR ne iş yapıyor?" sorusunun cevabı bu dosyadadır.
>
> **Önce:** [02_senaryo_karsilastirmasi.md](02_senaryo_karsilastirmasi.md) · **Sonra:** [04_tmr_ve_hata_enjeksiyonu.md](04_tmr_ve_hata_enjeksiyonu.md)

---

## 1. BPSK mevcut altyapı için uygun mu?

**Evet, bu proje için en doğru seçim.** Gerekçeler:

| Gerekçe | Açıklama |
|---|---|
| En basit doğrusal modülasyon | Sembol başına 1 bit, iki faz (0°/180°). Takımın zaten başladığı deneylerle uyumlu. |
| Gürültüye en dayanıklı doğrusal modülasyonlardan | AWGN'de BER = Q(√(2Eb/N0)). Teorik eğri bilindiği için **ölçülen BER'i teoriyle karşılaştırmak** kolay — iyi bir İP3 analizi. |
| FIR'a doğal yer açar | Darbe şekillendirme (TX, RRC) + eşleşmiş filtre (RX, RRC). Eşleşmiş filtre tam da FPGA'ya koyacağımız blok. |
| Sabit noktalı hata etkisi okunaklı | Karar yalnızca işaret ile verildiği için, eşleşmiş filtre çıkışındaki küçük hatalar karar tarafından **doğal olarak maskelenir**; büyük hatalar (yüksek anlamlı bit) sembolü çevirir. "Hangi bit kritik?" analizi çok net çıkar. |
| GNU Radio/UHD desteği | Hazır bloklar var; ama alıcıyı Python'da kendimiz yazacağımız için her adımı açıklayabileceksiniz. |

**Dikkat edilmesi gerekenler (iki ayrı USRP ile):**

1. **Taşıyıcı frekans kayması (CFO):** İki ayrı cihazın osilatörleri birkaç ppm farklıdır.
   2,4 GHz'de 2–2,5 ppm → kHz mertebesinde kayma. 250 kbaud sembol hızında bu, sembol hızının
   yalnızca birkaç yüzdesidir; eşleşmiş filtreyi CFO düzeltmesinden **önce** uygulamak kabul
   edilebilir (GNU Radio'daki standart sıra da budur). Faz/frekans düzeltmesi FPGA'dan sonra PC'de
   yapılır.
2. **Faz belirsizliği (180°):** BPSK alıcısı sembolleri ters çözebilir. Çözüm: bilinen bir senkron
   sözcüğüyle (sync word) belirsizliği çözmek (veya diferansiyel kodlama, DBPSK). Öneri: senkron
   sözcüğü.
3. **Zamanlama (sembol saati):** Paket başındaki bilinen önsöz (preamble) ile korelasyon yaparak
   en iyi örnekleme anı bulunur.
4. **Tek SDR geri döngüde** (adım 1–2) CFO yoktur (aynı osilatör); bu, alıcıyı önce CFO'suz test
   etmek için çok değerlidir. Test adımlarının sırası bu yüzden doğru düşünülmüş.

**Alternatifler neden değil?** QPSK: iki kat hız ama I/Q'nun ikisi de veri taşır, analiz biraz
daha karmaşıktır; hız ihtiyacımız yok. FSK/GFSK: eşleşmiş filtre yerine frekans ayırıcı kullanılır,
FIR'ın rolü zayıflar. OFDM: kapsam dışı.

---

## 2. İki FIR kullanımı — aynı yapı, farklı iş

Donanımda ikisi de aynı formülü hesaplar: **y[n] = Σ h[k] · x[n−k]**. Bu yüzden ikisini aynı
sanmak kolay. Ama bir filtreyi tanımlayan şey çarp-topla yapısı değil, **hangi sinyale, hangi
amaçla, hangi katsayılarla** uygulandığıdır.

### 2.1 Eşleşmiş filtre (BPSK alıcı zincirinde)

- **Girdi:** SDR'den gelen karmaşık taban bant örnekleri (I, Q), aşırı örneklenmiş (sembol başına 4 örnek),
  gürültülü, CFO'lu, sıfır ortalamalı, sembol hızında değişen.
- **Amaç:** Karar anında **SNR'yi en büyük yapmak** (eşleşmiş filtre teoremi) ve vericideki RRC
  ile birlikte toplam yanıtı yükseltilmiş kosinüse (Nyquist darbesine) çevirerek **ISI'yı sıfırlamak**.
- **Katsayılar:** Vericideki darbe şekline göre **belirlenir**, serbest tasarım değildir:
  h[n] = p[−n] (RRC simetrik olduğu için h = p). Parametreler: roll-off α (ör. 0,35), sps = 4,
  açıklık (span) = 8 sembol → 33 tap.
- **Çıkışın kullanımı:** Sembol anlarında örneklenip **işaretine göre karar** verilir.
- **Başarım ölçütü:** BER, paket hata oranı, EVM, göz diyagramı açıklığı.
- **SEU'nun etkisi:** Çıkışa eklenen hata e[n], ancak karar anında sinyali eşiğin öbür tarafına
  itecek kadar büyükse bit hatası yapar. **Küçük hatalar karar ile maskelenir** → doğal (mantıksal)
  maskeleme vardır. Bu, TMR'nin sağladığı maskelemeden ayrı ölçülmesi gereken bir etkidir.

### 2.2 Sensör gürültü arındırma FIR'ı

- **Girdi:** Demodüle edilip paketten çıkarılmış ölçüm dizisi (ör. manyetometre, sıcaklık),
  reel, yavaş değişen, sıfır ortalamalı olmayabilir (DC içerir), kendi örnekleme hızında (Hz–kHz).
- **Amaç:** Ölçümün sinyal bandı dışındaki gürültüyü bastırmak; gerekirse seyreltme (decimation)
  öncesi örtüşme (aliasing) önleme.
- **Katsayılar:** **Serbest tasarım:** geçirme bandı/söndürme bandı şartnamesinden pencere yöntemi,
  Parks-McClellan vb. ile; DC kazancı 1 olacak şekilde normalize.
- **Çıkışın kullanımı:** Doğrudan bilimsel veri olarak saklanır/kullanılır. **Karar yoktur.**
- **Başarım ölçütü:** RMSE, SNR iyileşmesi, en büyük mutlak hata, faz gecikmesi.
- **SEU'nun etkisi:** Her hata, büyüklüğü ne olursa olsun **doğrudan veriye** geçer. Maskeleme
  yalnızca TMR'den gelir.

### 2.3 Yan yana karşılaştırma

| Özellik | Eşleşmiş filtre (BPSK RX) | Sensör denoise FIR |
|---|---|---|
| İşlediği katman | Fiziksel katman (dalga biçimi) | Uygulama katmanı (ölçüm) |
| Girdi | Karmaşık IQ, aşırı örneklenmiş | Reel ölçüm dizisi |
| Katsayıların kaynağı | Verici darbe şekli tarafından **dikte edilir** (RRC) | Gürültü/sinyal bandına göre **serbest tasarlanır** |
| Çıkışın tüketicisi | Karar birimi (işaret) | İnsan/bilimsel analiz |
| Doğal maskeleme | **Var** (karar eşiği) | Yok |
| Başarım ölçütü | BER, PER, EVM | RMSE, SNR |
| SDR ile bağı | **Doğrudan** (SDR çıktısını işler) | Dolaylı (SDR sadece taşıyıcı) |
| FPGA'nın doğal yeri | Alıcı uydu (B) | Üreten uydu (A), göndermeden önce |
| Örnek hızı | ~1 MS/s | Hz–kHz |
| FPGA kaynağı (TMR'li) | 3×33 çarpıcı (simetriyle 3×17) | 3×N (N tasarıma bağlı) |
| TMR'ye uygunluk | Yüksek; TMR'nin faydası **sistem düzeyinde** (BER) görünür; doğal maskeleme ile TMR maskelemesini ayırmak ilginç bir analiz | Yüksek; her hata önemli olduğundan TMR'nin faydası **daha keskin**, ama sadece örnek düzeyinde görünür |

### 2.4 TMR açısından ince ama önemli fark

Eşleşmiş filtrede jüri şunu sorabilir: *"Küçük hataları karar zaten maskeliyorsa TMR'ye neden
gerek var?"* Cevap: (1) Yüksek anlamlı bitlerdeki ve katsayı yazmaçlarındaki SEU'lar karar
tarafından maskelenmez; özellikle **katsayı SEU'su süreğendir** ve yeniden yüklenene kadar bütün
paketleri bozar. (2) Biz **hangi bitlerin kritik olduğunu ölçerek** "her yazmacı korumak yerine
yalnızca kritik bitleri/yazmaçları korumak yeterli mi?" sorusuna veri sağlıyoruz. Bu tam olarak
ara raporda kaynak gösterdiğiniz **kısmi TMR (partial TMR)** literatürünün sorusudur.

---

## 3. Öneri

**FPGA'daki FIR = BPSK alıcısının RRC eşleşmiş filtresi.** Gerekçe: ara raporun "SDR'den alınan
sayısal örnekleri işleyen FIR" ifadesine birebir uyar, SDR'ye gerçek bir rol verir ve TMR'nin
faydasını hem örnek düzeyinde (bit-exact) hem sistem düzeyinde (BER/PER) ölçmeyi sağlar.

Sensör denoise FIR'ı **alternatif B** olarak açık bırakıyoruz (karar K1). Eğer onu seçerseniz
mimari daha basit olur ama SDR, FPGA deneyinden kopar ve jüride "SDR'nin rolü ne?" sorusuna
zayıf kalırsınız.

> **Not:** Aynı VHDL FIR çekirdeği **parametrik** yazılacağı için (katsayılar yüklenebilir), eşleşmiş
> filtre için yazılan donanım, istenirse sensör denoise katsayılarıyla da çalıştırılabilir. Bu bir
> "ikisi aynı şey" iddiası değil, **donanımın yeniden kullanılabilirliği** iddiasıdır. Sunumda bu
> ayrımı böyle ifade edin.
