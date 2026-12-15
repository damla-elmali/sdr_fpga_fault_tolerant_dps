# 01 — Ara Raporun Teknik Değerlendirmesi

> **Bu dosya ne için?** K4T8 Tasarım Projesi Ara Raporu'nu (13/11/2026) bir hakem gözüyle okuyup
> neyi iyi yaptığınızı, neyin eksik ya da hatalı olduğunu ve sonuç raporunda neyi düzeltmeniz
> gerektiğini tek yerde toplar. Kaynak dosya: [`docs/referans/K4T8_Tasarim_Projesi_Ara_Raporu.pdf`](../referans/K4T8_Tasarim_Projesi_Ara_Raporu.pdf)
>
> **Ne zaman okunmalı?** İlk sırada. Diğer bütün belgeler (senaryo, mimari, jüri) bu değerlendirmeye dayanıyor.

---

## 1. Genel hüküm (kısa)

Ara rapor, bir lisans bitirme projesi için **olgun ve dürüst** bir rapor. En güçlü yanı, projenin
neyi iddia etmediğini açıkça yazması: "TMR ve hata enjeksiyonu yeni yöntem olarak önerilmiyor",
"fiziksel radyasyon testi yok", "RF kaynaklı hatalar TMR ile düzeltilemez", "iki modülde eşzamanlı
hata kapsam dışı". Jüri karşısında bu tür sınır çizmek çok değerlidir; çünkü en tehlikeli soru
"bu gerçekten uzayda çalışır mı?" sorusudur ve rapor bu soruya baştan dürüst cevap veriyor.

Zayıf yanı: **sistem düzeyinde iki kritik karar boş bırakılmış** (modülasyon ve FPGA'ya giden verinin
türü), rapordaki **tablolar ve kaynak numaraları kaymış**, ve özette vaat edilen asıl katkı
("analitik hata ifadeleri ile öngörü") yöntem bölümünde hiç geliştirilmemiş. Bunlar düzeltilebilir
şeyler; ama düzeltilmezse jüri "ne yaptığınızı siz de tam bilmiyorsunuz" izlenimi edinebilir.

| Alan | Not | Kısa gerekçe |
|---|---|---|
| Problem tanımı ve motivasyon | **Güçlü** | SEU, SRAM-FPGA, TMR maliyeti doğru ve kaynaklı anlatılmış |
| Kapsam/sınırlar | **Çok güçlü** | Hata modelinin geçerlilik alanı açıkça sınırlandırılmış |
| Teknik derinlik (FIR/TMR) | Orta | Doğru ama genel; sayısal parametre (tap sayısı, bit genişliği) yok |
| Sistem mimarisi (SDR tarafı) | **Zayıf** | Modülasyon, veri biçimi, FPGA'ya ne gittiği belirsiz |
| Özgün katkı | Orta → Güçlü olabilir | "Analitik hata ifadesi" vaadi çok iyi bir katkı ama metinde yok |
| Biçim/tutarlılık | **Zayıf** | Kaymış başarı ölçütleri tablosu, yanlış kaynak numaraları, şekil numaraları |
| Yönetim (İP, risk) | İyi | B planları mantıklı; risk tablosu gerçekçi |

---

## 2. Neyi doğru yapmışsınız (koruyun)

1. **Hata modelinin sınırını çizmeniz.** "Model; yapılandırma belleği hatalarını, SET'leri, çoklu bit
   hatalarını ve kalıcı arızaları kapsamamaktadır" cümlesi (s. 4) raporun en profesyonel cümlesi.
   Sonuç raporunda da aynen koruyun.
2. **RF hatası ile FPGA içi hatanın ayrılması.** "RF aktarımından kaynaklanan veri bozulmaları üç
   modüle ortak giriş hatası niteliğinde olduğundan TMR ile giderilemez" (s. 4, s. 11). Bu, sistemin
   doğru düşünüldüğünü gösterir. Önerdiğimiz mimari bu ayrımı ölçülebilir hâle getiriyor
   (bkz. [05](05_onerilen_mimari.md)).
3. **Sentez aracının özdeş modülleri birleştirmesi riski** (s. 5, risk tablosu İP4). Birçok öğrenci
   projesi burada yanılır: VHDL'de üç kopya yazarsınız, Vivado "bunlar aynı" deyip tek kopyaya indirir,
   TMR'niz kâğıt üstünde kalır. Bu riski önceden görmeniz çok iyi.
4. **FIR'ın iç durum elemanları ve hatanın sonraki çıkışlara etkisi** (s. 9). Doğru sezgi: FIR'da bir
   gecikme hattı yazmacındaki bit değişimi, o örnek hattan çıkana kadar (en fazla N örnek) çıkışı etkiler.
   Bu sezgi, aşağıda önereceğimiz analitik katkının temelidir.
5. **Şekil 3.3'te katsayı yazmaçlarının da hata hedefi olarak gösterilmesi.** Bu, metinde hiç
   işlenmemiş ama çok değerli: katsayı yazmacındaki SEU **kalıcı** (yeniden yüklenene kadar süren)
   hata sınıfını verir. "Geçici ve kalıcı" ifadesinin doğru yorumu budur (bkz. §3.5).
6. **Uyuşmazlık tespiti (Şekil 2.0.2).** Oylayıcıya ek olarak "hangi modül hatalı" bilgisini üretmek,
   hem deney kaydı hem de ileride "onarma/yeniden senkronizasyon" için gereklidir. İyi bir tasarım kararı.
7. **Başarı ölçütü M = N_maskelenen / N_toplam × 100.** Basit, ölçülebilir, tekrarlanabilir.
8. **B planı: donanımda enjeksiyon olmazsa RTL simülasyonu.** Gerçekçi bir güvenlik ağı.

---

## 3. Sorunlar ve düzeltme önerileri

Önem sırası: 🔴 jüri fark ederse ciddi soru gelir · 🟠 düzeltilmeli · 🟡 biçimsel

### 3.1 🔴 Başarı Ölçütleri Tablosu kaymış (s. 13)

Tablodaki "Başarı Ölçütü" sütunu, İP satırlarıyla **bir satır kaymış**. Örnek:

| İP | Tabloda yazan hedef | Tabloda yazan ölçüt | Olması gereken ölçüt |
|---|---|---|---|
| 2 | Sistem mimarisi ve donanım seçimi | "FIR VHDL ile gerçekleştirilmesi ve FPGA'da doğrulanması" | Mimarinin, arayüzlerin ve parametrelerin belgelenmesi |
| 3 | SDR altyapısı ve RF aktarımı | "Üç FIR modülünün eşzamanlı çalışması ve oylayıcı" | İki SDR ile RF üzerinden veri aktarımı (şu an İP6'da yazılı) |
| 4 | FIR ve TMR tasarımı | "Kontrollü bit değişimleri" | Üç FIR + oylayıcı (şu an İP3'te yazılı) |
| 6 | Entegrasyon ve deneyler | "İki NI USRP-2900 ... RF aktarımı" | SDR→PC→FPGA zincirinin uçtan uca çalışması (şu an İP7'de yazılı) |

**Neden önemli:** Tablo literal okunursa Aralık sonuna kadar (İP2–İP3 dönemi) "FIR'ın FPGA'da
doğrulanması" ve "üç modül + oylayıcı" bitmiş olmalı. Bu, Gantt şemasının söylediğinden **daha
fazlasını** taahhüt ediyor. Önerimiz: Aralık demosunda bu literal okumayı da karşılayacak kadar iş
çıkarmak (bkz. [09_faz2_yol_haritasi.md](09_faz2_yol_haritasi.md)) **ve** sonuç raporunda tabloyu düzeltmek.

### 3.2 🔴 Modülasyon ve FPGA'ya giden veri tanımsız

Rapor "modülasyon, örnekleme frekansı, merkez frekansı ve bağlantı biçimi deney düzeneğinin
kurulumu sırasında belirlenecektir" diyor (s. 4 ve s. 7). Ara rapor için kabul edilebilir; sonuç
raporu için değil. Daha önemlisi: rapor "FPGA'ya SDR'den alınan sayısal örnekler gidecek" diyor
ama bu örneklerin **ham taban bant IQ örnekleri mi**, yoksa **demodüle edilmiş kullanıcı verisi mi**
olduğu yazmıyor. Bu iki seçenek FIR'ın ne iş yaptığını tamamen değiştirir (bkz. [03](03_bpsk_ve_fir_ayrimi.md)).
Bu belgenin ana önerisi bu boşluğu doldurmaktır.

### 3.3 🔴 Kaynak numaraları metinle uyuşmuyor

Metinde verilen atıf numaraları, kaynakçadaki sıralamayla uyuşmuyor. Kaynakçayı açan bir jüri
üyesi bunu birkaç dakikada fark eder:

| Metindeki iddia (sayfa) | Verilen no | Kaynakçada o no | Doğru olası kaynak |
|---|---|---|---|
| "Geleneksel TMR aynı anda yalnızca tek bir hataya karşı koruma sağlar" (s. 4) | [1] | ESA LEO web sayfası | [10] Lyons & Vanderkulk veya [6] |
| "SRAM-FPGA'lar SEU'dan etkilenir" (s. 4, Özgün Değer) | [1] | ESA LEO web sayfası | [2] Quinn |
| "FIR filtreler SDR'de örnekleme hızı dönüşümü, komşu kanal bastırma" | [7] | Hoque (TMR bölümleme) | Bir DSP/SDR kitabı; [12] Oppenheim kısmen |
| "FIR filtreler hata enjeksiyonu çalışmalarında örnek devre" | [8] | Aguiar (oylayıcı mimarisi) | **Kaynakçada yok** — eklenmeli |
| "FIR'a özgü koruma teknikleri önerilmiştir" | [9] | Goldsmith (sabit noktalı FIR) | **Kaynakçada yok** — eklenmeli |
| "Haberleşme alıcılarında SEU'ların hepsi başarımı aynı bozmaz" | [10] | Lyons 1962 (TMR) | **Kaynakçada yok** — eklenmeli |
| "Sabit noktalı FIR gösterimi" (s. 7, s. 8) | [8] | Aguiar (oylayıcı) | [9] Goldsmith |
| "Oylayıcı mimarisi seçimi" (s. 8) | [7], [9] | Hoque, Goldsmith | [8] Aguiar |
| "Üretici teknik referans dokümanları" (s. 7) | [T1] | **Kaynakçada [T1] yok** | Xilinx UG585 (Zynq-7000 TRM) |

**Tahminimiz:** Özgün Değer bölümü başka bir kaynak listesiyle yazılmış, sonra liste değişmiş.
Sonuç raporunda Word'ün "Alıntı Ekle" özelliğini kullanın (şablon da bunu istiyor) ki numaralar
otomatik güncellensin. Özellikle FIR'a özgü hata toleransı (ör. Reviriego ve arkadaşlarının
FIR filtrelerde yumuşak hata koruması üzerine çalışmaları) ve haberleşme alıcısında SEU etkisi
konularında **gerçek** kaynaklar bulup eklemeniz gerekiyor; bunları ben uyduramam, sizin literatür
taramanızda doğrulamanız lazım.

### 3.4 🟠 SDR cihaz adı tutarsız

- Metin (s. 7, s. 13 risk tablosu): **USRP B200**
- Başarı ölçütleri (s. 13): **İki NI USRP-2900**

İkisi aynı donanım ailesindendir (NI USRP-2900, Ettus B200 sınıfı tek kanallı AD936x tabanlı cihazın
NI sürümüdür ve UHD ile çalışır; `uhd_find_devices` çıktısında B200 olarak görünmesi beklenir — kendi
cihazınızda doğrulayın). Rapor tek bir ad kullanmalı: **"NI USRP-2900 (Ettus USRP B200 eşdeğeri)"**.
NI'nin teknik özelliklerine göre: 70 MHz–6 GHz, 12 bit ADC/DAC, **maksimum RX giriş gücü −15 dBm**.
Bu sonuncusu kablolu testlerde **zayıflatıcı zorunluluğu** demektir (bkz. [05 §8](05_onerilen_mimari.md)).

### 3.5 🟠 "Geçici ve kalıcı hata" çelişkisi

- Hedefler (s. 5): "...SEU benzeri **geçici ve kalıcı** hata etkilerini modellemek."
- Kısıtlar (s. 4): "Bu model ... **kalıcı arızaları** kapsamamaktadır."

İkisi farklı şeyleri kastediyor ama okuyan çelişki görür. Doğru terminoloji:

| Terim | Anlamı | Bu projede |
|---|---|---|
| **Geçici (transient) etki** | Durum bir çevrim/örnek sonra kendiliğinden düzelir | Çıkış yazmacına SEU |
| **Kendiliğinden temizlenen (self-flushing) SEU** | Durum bozulur, yeni veriyle üzerine yazılınca düzelir | Gecikme hattına SEU (≤ N örnek sürer) |
| **Süreğen (persistent) SEU** | Durum bozulur ve yeniden yazılana kadar kalır | Katsayı yazmacına SEU (yeniden yüklemeye kadar) |
| **Kalıcı arıza (permanent fault / hard error)** | Donanım fiziksel olarak hasarlı (stuck-at) | **Kapsam dışı** |

Sonuç raporunda "kalıcı" yerine **"süreğen"** (persistent) kullanın; "kalıcı arıza" ifadesini sadece
kapsam dışı fiziksel hasar için bırakın.

### 3.6 🟠 Vaat edilen "analitik hata ifadeleri" metinde yok

Özet: "Çalışmanın katkısı; ... hataların çıkışa etkisini bit düzeyinde eşdeğer bir yazılım modeli ve
**analitik hata ifadeleriyle öngörmek** ...". Bu, projeyi "TMR yaptık, çalıştı" seviyesinden
"hatanın etkisini önceden hesaplayıp ölçümle doğruladık" seviyesine çıkaran **asıl katkı**. Ama yöntem
bölümünde tek bir analitik ifade yok. Bu ifadeler aslında kısa ve şık:

Doğrudan biçim FIR'da, gecikme hattının k. yazmacında, n₀ anında, b. bitte SEU olursa
(B bitlik ikiye tümleyen gösterim, β: bitin eski değeri):

```
Δ = (1 − 2β) · 2^b            (b < B−1, sıradan bit)
Δ = −(1 − 2β) · 2^(B−1)       (b = B−1, işaret biti)

e[n₀ + m] = Δ · h[k + m] ,   0 ≤ m ≤ N−1−k
e[n]      = 0            ,   diğer bütün n
```

Yani: **hatanın çıkıştaki izi, filtre katsayılarının k. katsayıdan sonraki kısmının Δ ile
ölçeklenmiş kopyasıdır** ve tam olarak N−k örnek sürer. Hata enerjisi Δ²·Σ_{j≥k} h[j]².
Katsayı yazmacı h[j]'de SEU ise e[n] = Δ_h · x[n−j] olur ve **yeniden yüklenene kadar sürer**.
Çıkış yazmacında SEU ise tek örneklik e[n₀] = Δ olur.

Bunun ayrıntılı türetimi ve deneyle nasıl doğrulanacağı [04](04_tmr_ve_hata_enjeksiyonu.md)'te.
Sonuç raporunda bu ifadeler **Yöntem** bölümüne girmeli; bunu koyduğunuzda raporun katkı iddiası
somutlaşır.

### 3.7 🟠 Somut sayısal parametre yok

Tap sayısı (N), veri/katsayı bit genişliği, akümülatör genişliği, saat frekansı, örnekleme hızı,
blok boyu, aktarım arayüzü (AXI DMA mı, AXI-Lite mı?) yok. "Taşma davranışı açık biçimde
tanımlanacaktır" deniyor ama tanımlanmamış. Önerdiğimiz başlangıç değerleri [05](05_onerilen_mimari.md)'te.

### 3.8 🟠 Kart adı yok

Rapor "PS ve PL'yi bir arada bulunduran FPGA tabanlı bir geliştirme kartı" diyor ama PYNQ-Z1 /
XC7Z020 hiç geçmiyor. Kaynak bütçesi (LUT/FF/DSP/BRAM) bilinmeden "TMR maliyeti" tartışılamaz.
XC7Z020: ~53.200 LUT, ~106.400 FF, **220 DSP48E1**, 140 BRAM36 (630 KB), PS: çift çekirdek Cortex-A9,
512 MB DDR3, Gigabit Ethernet (Digilent PYNQ-Z1 Reference Manual).

### 3.9 🟡 Diğer biçimsel sorunlar

- **Hedeflerde tekrar:** 5. ve 6. maddeler aynı ("FIR filtre modüllerinde kontrollü hata enjeksiyonu
  ... SEU benzeri ..."). Birini silin.
- **Şekil numaraları:** "Şekil 2.1", "Şekil 2.0.2", "Şekil 3.3" — tutarsız. Şablon "Şekil Bölüm.Sıra"
  istiyor.
- **Bölüm numaraları:** 1.1, 1.2, 2, sonra yalnızca "2.7". Diğer alt başlıklar numarasız.
- **Bağımlı değişkenler** listesinde DSP yok ama hedeflerde "LUT, FF, BRAM ve DSP" var. FIR'ın
  çarpıcıları DSP48'e gideceği için **en önemli maliyet kalemi DSP'dir**; listeye ekleyin.
  Buna karşılık BRAM büyük olasılıkla 0 çıkacak (gecikme hattı FF'de/SRL'de olur).
- **e[n] formülünde** (s. 10) dizgi kalıntıları var ("𝑦" ve "[" fazladan karakterler).
- **Gantt'ta** İP3 (SDR) Kasım–Ocak, ama başarı ölçütü tablosunda SDR işi İP6'da görünüyor
  (bkz. §3.1).
- **"Uydu düğümleri arasındaki RF veri aktarımı"** ifadesi sadece Bütçe bölümünde geçiyor. Bu aslında
  senaryonuzun (uydu–uydu bağlantısı) tek açık ipucu; senaryoyu Yöntem bölümüne taşıyın.
- **Şekil 2.1'de** giriş verisi FPGA'ya girmeden önce üçe bölünüyor gibi çizilmiş. Gerçekte bölünme
  FPGA içinde, giriş yazmacından sonra olacak. Bu fark önemli: bölünme noktasından önceki her eleman
  **ortak mod (common-mode)** noktasıdır ve TMR onu korumaz. Şekli bu noktayı gösterecek biçimde
  güncelleyin.

---

## 4. Aralık sonuna kadar taahhüt ettikleriniz (Gantt'a göre)

Gantt şemasına göre "Tasarım Projesi" dönemi Ekim–Aralık:

| İP | Dönem | Aralık sonunda beklenen durum | Kanıt olarak gösterilecek |
|---|---|---|---|
| İP1 Literatür + gereksinim | Eki–Kas | **Tamam** | Python/MATLAB referans FIR modeli, test dizileri, referans çıktılar |
| İP2 Mimari + donanım seçimi | Kas–Ara | **Tamam** | Kesinleşmiş mimari belge, blok diyagram, parametreler (bu belgeler) |
| İP3 SDR + RF aktarımı | Kas–Ara–(Oca) | **Büyük ölçüde** | SDR adım 1–4 testleri, spektrum/konstelasyon/BER çıktıları |
| İP4 FIR + TMR tasarımı | Ara–(Oca–Şub) | **Başlamış** | Tek FIR VHDL + testbench, TMR sarmalayıcı + oylayıcı, simülasyonda bit-exact eşleşme |
| İP5, İP6, İP7 | Oca–May | Başlamamış olabilir | — (yalnızca PC→FPGA veri yolu denemesi "erken entegrasyon" olarak bonus) |

Kaymış başarı ölçütleri tablosunun literal okuması (§3.1) nedeniyle, **tek FIR'ın kart üzerinde
çalıştığını gösteren basit bir PC→PYNQ→PC deneyi** Aralık demosuna eklenirse jüriden gelebilecek
"tabloda bunu yazmıştınız" sorusu kapanır. Bu, sizin de istediğiniz "PC–SDR–FPGA bağlantısını iyi
göstermek" hedefiyle örtüşüyor.

---

## 5. "Aslında ne yapsak daha iyi olurdu?" — kısa özet

Uzun cevap [05](05_onerilen_mimari.md) ve [07](07_juri_sunumu_rehberi.md)'de. Kısa cevap:

1. **Fikir iyi ve kapsamı doğru.** Görüntü işleme, uydu görüntüsü, gerçek zamanlı işleme gibi
   genişletmelere **gerek yok**. Bunlar projeyi büyütür ama katkıyı artırmaz.
2. **Eksik olan halka:** SDR'nin projede "dekor" olmaktan çıkması. Şu anki rapor okununca "SDR'yi
   kaldırsanız ve FPGA'ya bir CSV dosyası verseniz ne değişir?" sorusu akla geliyor. Önerimiz:
   FIR'ı **BPSK alıcısının eşleşmiş filtresi** yapmak. O zaman FPGA'nın çıkışı doğrudan Uydu B'nin
   **veriyi doğru çözüp çözemediğini** belirler; SEU'nun etkisi bit hatası/paket kaybı olarak
   ölçülür, TMR'nin değeri sistem düzeyinde görünür.
3. **Asıl katkıyı öne çıkarın:** "Hangi yazmaçta, hangi bitte, ne zaman oluşan SEU, çıkışta ne
   kadar ve ne kadar süreyle hata üretir?" sorusunun **analitik → Python modeli → RTL simülasyonu →
   kart** dört katmanda aynı sonucu verdiğini göstermek. Bu, lisans düzeyinde nadir görülen bir
   doğrulama zinciridir.
4. **TMR'nin sınırlarını deneyle gösterin** (iki modülde eşzamanlı hata, ortak giriş hatası) ama
   bunu "proje başarısızlığı" değil "neden ek yöntemlere ihtiyaç var" bölümü olarak sunun.
