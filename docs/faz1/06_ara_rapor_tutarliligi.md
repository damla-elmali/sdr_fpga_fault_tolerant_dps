# 06 — Önerilen Mimarinin Ara Raporla Tutarlılığı

> **Bu dosya ne için?** "Mimariyi değiştirdiniz mi?" sorusuna cevap. Önerilen mimarinin ara
> rapordaki hangi ifadelerle örtüştüğünü, nerede yeni bir şey eklendiğini ve sonuç raporunda
> hangi bölümlerin neden değişmesi gerektiğini gösterir.
>
> **Önce:** [05_onerilen_mimari.md](05_onerilen_mimari.md)

---

## 1. Ara raporda zaten tanımlı olanlar (değişmiyor)

| Özellik | Ara rapordaki ifade (sayfa) | Önerideki karşılığı |
|---|---|---|
| SDR → PC → FPGA veri yolu | "SDR ile FPGA arasında doğrudan bir bağlantı bulunmamaktadır ... bilgisayar üzerinden FPGA kartına aktarılarak bloklar hâlinde işlenecektir" (s. 4) | Aynen |
| Gerçek zaman hedeflenmez | "projede gerçek zamanlı işlem hedeflenmemektedir" (s. 4) | Aynen (blok işleme) |
| FIR + TMR, 3 bağımsız modül + bit düzeyinde oylayıcı | s. 3, s. 8, Şekil 2.0.2 | Aynen |
| Uyuşmazlık tespiti | Şekil 2.0.2 "hatalı modül bilgisi" | Aynen + sayaçlar + onarım |
| Hata hedefleri: gecikme hattı, ara işlem yazmaçları, çıkış yazmacı, katsayılar | Şekil 3.3 | Aynen |
| Tek modüle tek bit hata | s. 4, s. 9 | Aynen (D2, D3) |
| TMR yalnızca FIR bloğuna | "TMR yalnızca FIR filtre bloğuna uygulanacak" (s. 4) | Aynen (blok düzeyi kısmi TMR) |
| Sentezde modül bağımsızlığı | s. 5, risk tablosu İP4 | Aynen + yöntem (KEEP_HIERARCHY/DONT_TOUCH, hiyerarşik rapor) |
| RF hatası ≠ FPGA hatası | s. 4, s. 7, s. 11 | Aynen + **ölçülebilir hâle getirildi** (iki ayrı kontrol) |
| Bit düzeyinde yazılım modeli, analitik hata ifadeleri | Özet (s. 1) | Aynen + ifadeler türetildi (04 §4) |
| VHDL, hazır FIR IP yok | s. 7 | Aynen |
| Python ile kontrol ve kayıt (PS'te) | s. 4, s. 7 | Aynen (PYNQ) |
| Kaynak, Fmax, gecikme karşılaştırması | s. 5, s. 10 | Aynen |
| M = maskelenen / toplam × 100 | s. 10–11 | Aynen |
| Ethernet (IEEE 802.3), AXI, USB standartları | s. 11 | Aynen |
| Fiziksel radyasyon testi yok | s. 4 | Aynen |

## 2. Ara raporda boş bırakılan ve önerinin **doldurduğu** noktalar

| Boşluk | Ara rapordaki ifade | Önerideki değer |
|---|---|---|
| Modülasyon | "deney düzeneğinin kurulumu sırasında belirlenecektir" (s. 4, s. 7) | BPSK, RRC α=0,35 |
| Örnekleme/merkez frekansı | aynı | 1 MS/s; 2,45 GHz veya 433,92 MHz (K6) |
| FPGA'ya giden veri | "sayısal taban bant örneklerine dönüştürülerek ... FPGA üzerinde işlenmeye hazır" (s. 7) | Ham IQ, int16 — ifadeyle **birebir** uyumlu |
| FIR'ın görevi | "Haberleşme sistemlerinde gürültünün azaltılması ve sinyalin işlenmesi" (s. 8); "SDR uygulamalarında ... komşu kanal girişiminin bastırılması" (s. 4) | RRC eşleşmiş filtre (gürültü bastırma + ISI'sız darbe) — ifadelerin somut hâli |
| Test verisi | İP1 başarı ölçütü: "sensör ve sistem durumu verilerini temsil eden sayısal test dizileri" (s. 13) | Sensör telemetrisi = taşınan yük |
| Uydu senaryosu | Bütçe: "Uydu düğümleri arasındaki RF veri aktarımı" (s. 15) | Uydudan uyduya ISL |
| FIR parametreleri | "kelime uzunluğu ... belirlenecektir" (s. 7) | 33 tap, Q1.15, 38 bit akümülatör |
| Kart | "FPGA tabanlı bir geliştirme kartı" | PYNQ-Z1 (XC7Z020) |

## 3. Kapsamdan **sapmalar** (açıkça)

| # | Sapma | Tür | Gerekçe | Süreye etkisi |
|---|---|---|---|---|
| S1 | Sonuç değerlendirmesine **sistem düzeyi ölçüt** (BER/PER) eklenmesi | Ekleme | SDR'ye gerçek rol verir; ara rapordaki [10] atfının ("SEU'ların hepsi başarımı aynı bozmaz") doğrudan sınanması | Küçük: demodülatör zaten SDR testleri için yazılacak |
| S2 | Bağımsız rastgele (Poisson) enjeksiyon | Ekleme | a) seçeneğinin fiziksel olarak doğru hâli; λ–hata oranı eğrisi | Küçük: aynı donanım, farklı çizelge |
| S3 | **Sınır deneyleri** (ortak giriş, iki kopya aynı bit, oylayıcı) — bahar | Ekleme | Ara rapor bunları "koruma kapsamı dışı" ilan etmiş; önerimiz onları **korumaya** değil **göstermeye** alıyor. Kapsam iddiası değişmiyor. | Bahar dönemi, opsiyonel |
| S4 | Katsayı SEU'sunda **onarım** (yeniden yükleme) | Ekleme | Süreğen hata birikmesini çözmek; uyuşmazlık tespitinin amacını tamamlar | Küçük |
| S5 | "Kalıcı" yerine "süreğen" terimi | Düzeltme | Kısıtlarla çelişkiyi giderir (01 §3.5) | Yok |
| S6 | Hata çizelgesi tabanlı enjeksiyon | Uygulama ayrıntısı | Dört katmanlı bit-exact doğrulama için tekrarlanabilirlik | Yok (kolaylaştırır) |

**Değişmeyen şey:** Projenin amacı, korunan blok, hata modeli, kapsam sınırları ve katkı iddiası.
Hiçbir şey "daha etkileyici görünsün" diye değiştirilmedi; görüntü işleme, gerçek zaman, yapılandırma
belleği enjeksiyonu gibi genişletmeler **bilinçli olarak önerilmedi**.

## 4. Sonuç raporunda değişmesi gereken bölümler

Sonuç raporu şablonu bölümleri: Bölüm 1 Giriş/Literatür, Bölüm 2 İş paketlerinin gerçekleştirilmesi,
Bölüm 3 Bütçe, Bölüm 4 Tasarım bilgileri (A gerçekçi kısıtlar, B standartlar, C modern tasarım yöntemleri),
Bölüm 5 Sonuçlar ve öneriler.

| Şablon bölümü | Ne değişmeli | Neden |
|---|---|---|
| Özet / Abstract | Modülasyon (BPSK), FIR'ın görevi (eşleşmiş filtre), kart adı, ana sayısal sonuçlar | Ara raporda boştu |
| 1. Giriş – Literatür | Kaynak numaralarını düzeltin; FIR'a özgü hata toleransı ve haberleşme alıcısında SEU için **gerçek** kaynak ekleyin | 01 §3.3 |
| 1.1.1 Amaç | Hedeflerdeki tekrarı silin; "kalıcı" → "süreğen" | 01 §3.5, §3.9 |
| 2. İş paketleri | Başarı ölçütleri tablosunu doğru satırlara taşıyın; her İP için "yapıldı / kanıt" | 01 §3.1 |
| 2. (Yöntem içeriği) | Senaryo, sistem diyagramı (bölünme noktası doğru çizilmiş), parametre tablosu, analitik hata ifadeleri, hata çizelgesi yöntemi, deney kampanyası D1–D7 | 02, 04, 05 |
| 3. Bütçe | 30–40 dB SMA zayıflatıcı satırı ekleyin (RF kabloları kaleminin altında) | 05 §8 güvenlik |
| 4A. Gerçekçi kısıtlar | RX −15 dBm sınırı, ISM/SRD bandı ve güç, PC'nin ara birim olması, hata modelinin sınırları | 05 |
| 4B. Standartlar | AXI4/AXI4-Stream (ARM AMBA), IEEE 802.3, USB 2.0/3.0, CRC-16-CCITT (ITU-T V.41), IEEE 1076 (VHDL), gerekiyorsa ITU-R/BTK frekans düzenlemeleri | Şablon "neden kullanıldığını açıklayın" istiyor |
| 4C. Modern tasarım yöntemleri | Vivado (sentez, zamanlama, hiyerarşik kaynak raporu), GHDL/xsim (RTL doğrulama), Python/numpy (bit-true model), GNU Radio/UHD, Git | Şablon "problemi bu araçla nasıl çözdünüz" istiyor |
| 5. Sonuçlar ve öneriler | Bahar planı: sınır deneyleri + tamamlayıcı yöntem | 04 §3 |
