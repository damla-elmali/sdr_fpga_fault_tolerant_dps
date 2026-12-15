# 02 — Görev Senaryoları ve Veri Türlerinin Karşılaştırılması

> **Bu dosya ne için?** "Uydu A ne gönderiyor, Uydu B ne yapıyor, FPGA nerede, FIR neyi
> filtreliyor?" sorularına senaryo senaryo cevap verir ve en uygun senaryoyu gerekçesiyle seçer.
>
> **Önce okunması gereken:** [01_ara_rapor_degerlendirmesi.md](01_ara_rapor_degerlendirmesi.md)
> **Sonra okunacak:** [03_bpsk_ve_fir_ayrimi.md](03_bpsk_ve_fir_ayrimi.md)

---

## 0. Bütün senaryoları değerlendirirken kullandığımız 5 ölçüt

Senaryo bir "hikâye"dir; laboratuvar donanımı her senaryoda aynıdır
(**TX-PC + SDR → hava/kablo → SDR + RX-PC → PYNQ-Z1**). Dolayısıyla senaryo seçerken
"hangisi daha havalı" değil şu sorular önemlidir:

| # | Ölçüt | Neden önemli |
|---|---|---|
| Ö1 | **FPGA radyasyon ortamında mı?** | SEU motivasyonu ancak FPGA uzaydaysa anlamlı. FPGA yer istasyonundaysa TMR'ye gerek yok. |
| Ö2 | **FIR'ın görevi doğal mı?** | FIR'ın "sırf TMR göstermek için konmuş" görünmemesi lazım. |
| Ö3 | **SDR, FPGA'nın işlediği veriyi gerçekten etkiliyor mu?** | Yoksa SDR projede dekor kalır (bkz. 01 §5). |
| Ö4 | **Sonuç ölçülebilir mi?** | Bit-exact karşılaştırma, BER, paket hatası, RMSE gibi sayılar üretilebilmeli. |
| Ö5 | **Ara raporla ve süreyle uyumlu mu?** | Kapsam sapması ve iş yükü. |

---

## 1. İngilizce listede istenen 4 görev senaryosu

### Senaryo 1 — Uydudan uyduya görev verisi aktarımı (Inter-Satellite Link, ISL)

| Soru | Cevap |
|---|---|
| Ne iletiliyor, neden? | Uydu A'nın görev yükü verisi (sensör ölçümleri, telemetri paketleri). A o anda yer istasyonunu görmüyor; B'nin yer bağlantısı, depolama kapasitesi veya işleme gücü var. |
| Alıcı uydu ne yapıyor? | B, RF sinyalini alır, **sayısal alıcı zincirinde** (filtreleme, senkronizasyon, karar) veriyi çözer, saklar veya işler. |
| FIR neden uygun? | Her sayısal alıcının girişinde kanal/eşleşmiş filtre vardır; bu bir FIR'dır. Doğal ve zorunlu bir blok. |
| FPGA nerede? | **Uydu B üzerinde**, alıcının sayısal ön ucunda (uzayda → SEU'ya açık). ✅ Ö1 |
| SDR–FPGA bağlantısı | Gerçekte: RF çip (AD936x) → LVDS → FPGA aynı kartta (ör. Ettus E310 = Zynq + AD9361). Laboratuvarda: SDR → USB → RX-PC → Ethernet → PYNQ. PC, gerçek uydudaki doğrudan sayısal arayüzün **laboratuvar yerine geçeni**dir. |
| Katkıyı nasıl destekler? | FPGA'daki SEU → alıcıda sembol/paket hatası. TMR'nin faydası **sistem düzeyinde** (paket kaybı, BER) ölçülebilir. ✅ Ö2, Ö3, Ö4 |

### Senaryo 2 — Uydudan uyduya veri aktarma (relay)

| Soru | Cevap |
|---|---|
| Ne iletiliyor, neden? | A'nın verisi, B üzerinden yere veya başka uyduya **aktarılır** (B röle). |
| Alıcı ne yapıyor? | İki tür röle var: **şeffaf (bent-pipe)** — sinyali frekans kaydırıp yükseltir, sayısal işlem yok; **rejeneratif** — demodüle eder, düzeltir, yeniden modüle eder. FPGA ancak rejeneratif rölede anlamlı. |
| FIR neden uygun? | Rejeneratif rölenin alıcı kısmında eşleşmiş filtre, verici kısmında darbe şekillendirme filtresi. |
| FPGA nerede? | B üzerinde ✅ |
| SDR–FPGA bağlantısı | Senaryo 1 ile aynı + **B'nin yeniden göndermesi için üçüncü bir RF yolu** gerekir. |
| Katkıya etkisi | Senaryo 1'in **üst kümesi**: alma kısmı aynı, ek olarak yeniden gönderme var. Yeniden gönderme kısmı TMR katkısına bir şey eklemez, iş yükünü artırır. ⚠️ Ö5 |

**Hüküm:** Anlatı olarak kullanılabilir ("B rejeneratif bir röle; biz onun alıcı ön ucunu
gerçekliyoruz"), ama yeniden gönderme kısmını yapmayın.

### Senaryo 3 — Uydudan yer istasyonuna telemetri (downlink)

| Soru | Cevap |
|---|---|
| Ne iletiliyor? | Uydunun durum telemetrisi (sıcaklık, gerilim, yönelim) yere iniyor. |
| Alıcı ne yapıyor? | Yer istasyonu çözer, arşivler. |
| FIR neden uygun? | Yer istasyonu alıcısında eşleşmiş filtre — ama… |
| FPGA nerede? | **Yerde.** Radyasyon yok → SEU motivasyonu yok → TMR gereksiz. ❌ Ö1 |
| Kurtarma yolu | FPGA'yı **uydunun verici tarafına** koymak (darbe şekillendirme FIR'ı uyduda, TX'ten önce). Laboratuvarda bu, FPGA'nın **TX-PC tarafında** olması demektir; ara rapordaki mimariyle (FPGA alıcı tarafta) çelişir. ❌ Ö5 |
| Katkıya etkisi | En zayıf senaryo. |

### Senaryo 4 — Yerden uyduya komut (uplink) ve uyduda işleme

| Soru | Cevap |
|---|---|
| Ne iletiliyor, neden? | Yer istasyonundan uyduya komut paketleri (manevra, mod değişikliği, yazılım yükleme). |
| Alıcı ne yapıyor? | Uydu komutu çözer, doğrular, uygular. |
| FIR neden uygun? | Uydunun komut alıcısında eşleşmiş filtre. ✅ |
| FPGA nerede? | Uyduda ✅ Ö1 |
| SDR–FPGA bağlantısı | Senaryo 1 ile **birebir aynı** laboratuvar düzeneği. |
| Katkıya etkisi | Güçlü bir "neden TMR" hikâyesi verir: yanlış çözülen tek bir komut görevi bitirebilir. Ama komutlar **kısa ve seyrek**; istatistiksel olarak anlamlı sayıda hata deneyi için çok sayıda paket göndermek gerekir ki bu da senaryoyu yapaylaştırır. Ayrıca gerçek komut zincirleri güçlü kodlama + kimlik doğrulama + komut doğrulama ile korunur; jüri "zaten CRC var, TMR'ye ne gerek?" diye sorabilir. |

### Dört senaryonun özet karşılaştırması

| Ölçüt | S1 ISL görev verisi | S2 Röle | S3 Telemetri downlink | S4 Komut uplink |
|---|---|---|---|---|
| Ö1 FPGA uzayda | ✅ | ✅ | ❌ (yerde) | ✅ |
| Ö2 FIR doğal | ✅ eşleşmiş filtre | ✅ | ✅ ama yerde | ✅ |
| Ö3 SDR gerçek rol | ✅ | ✅ | ⚠️ | ✅ |
| Ö4 Ölçülebilirlik | ✅ sürekli veri, çok paket | ✅ | ✅ | ⚠️ az paket |
| Ö5 Ara rapor/süre | ✅ ("uydu düğümleri arası" ifadesiyle örtüşür) | ⚠️ ek TX yolu | ❌ FPGA yer değiştirir | ✅ |
| **Sıra** | **1** | 3 | 4 | 2 |

**Seçim: Senaryo 1 (uydudan uyduya görev verisi aktarımı).** Ara raporun bütçe bölümündeki
"uydu düğümleri arasındaki RF veri aktarımı" ifadesi zaten bu senaryoyu ima ediyor. Senaryo 4,
jüri "komut" sorarsa "aynı alıcı zinciri komut uplink'inde de kullanılır" diye **genelleme**
olarak anılabilir.

---

## 2. Türkçe listede istenen 3 veri türü

> **Önemli kavramsal not:** Bu üç seçenek aynı düzlemde değil.
> "Görüntü" ve "sensör verisi" **neyin** gönderildiğidir (yük / payload, uygulama katmanı).
> "Taban bant örnekleri" ise o verinin **nasıl** taşındığıdır (fiziksel katman).
> Sensör verisi BPSK ile gönderildiğinde, alıcıda ortaya çıkan şey taban bant örnekleridir.
> Yani asıl soru "FPGA hangi katmanda çalışıyor?" sorusudur. Aşağıda her seçeneği
> "FPGA bu veriyi işliyorsa" varsayımıyla değerlendiriyoruz.

### Seçenek 1 — Uydu görüntüsü

| Soru | Cevap |
|---|---|
| A ne üretiyor? | Dünya gözlem kamerası görüntüsü. |
| Neden B'ye? | A'nın yer bağlantısı yok/kısıtlı; B'de büyük kapasiteli downlink var (gerçek hayatta veri röle uyduları, ör. EDRS). |
| B ne yapıyor? | Görüntüyü alır; FPGA'da 2B filtreleme (gürültü azaltma, keskinleştirme) veya sıkıştırma. |
| FPGA'ya ne gidiyor? | Piksel satırları (8/12 bit). |
| FIR neyi işliyor? | 2B konvolüsyon (3×3 / 5×5 çekirdek). **Bu, 1B FIR değildir**; satır tamponları (line buffer, BRAM) gerektirir. |
| TMR/SEU nerede? | Filtre çekirdeği + **satır tamponları** (BRAM). BRAM'deki SEU'lar için doğru yöntem TMR değil, **ECC**'dir — yani mimari değişir. |
| Lab gösterimi | Görsel olarak çok etkileyici (bozuk piksel görünür). Ölçüt: PSNR/SSIM. |

**Değerlendirme:** Gerçek bir mühendislik katkısı **eklemiyor**; aynı TMR deneyini daha büyük
ve farklı bir donanımla tekrar etmek anlamına geliyor. Kapsamı gereksiz genişletir
(2B filtre, satır tamponları, görüntü çerçeveleme, BRAM-ECC sorusu). 512×512×8 bit görüntü ≈ 2,1 Mbit;
250 kbit/s BPSK ile ~8,4 s/görüntü — aktarım mümkün ama asıl yük tasarım tarafında.
**Önerilmiyor.**

> **Ama:** Görüntü, yalnızca *taşınan yük* olarak (FPGA'da 2B işlem olmadan) sunumda kullanılabilir:
> "FPGA'daki SEU, çözülen görüntüde şu bozulmayı yaptı; TMR açıkken görüntü temiz." Bu, mimariye
> hiçbir şey eklemeden çok güçlü bir görsel verir. Bunu bahar dönemi için **isteğe bağlı** sunum
> zenginleştirmesi olarak öneriyoruz (karar K9, [08](08_karar_listesi.md)).

### Seçenek 2 — Bilimsel sensör verisi (zaman serisi)

| Soru | Cevap |
|---|---|
| A ne üretiyor? | Manyetometre, sıcaklık, radyasyon dozimetresi gibi görev yükü ölçümleri (zaman serisi). |
| Neden B'ye? | A yer istasyonu görmüyor (LEO'da yer teması günde birkaç kısa geçiş); B saklayıp ileride indiriyor veya birlikte ölçüm (formasyon uçuşu) yapıyor. |
| B ne yapıyor? | Ölçümleri **gürültüden arındırır / seyreltir (decimation)**, birleştirir, saklar. |
| FPGA'ya ne gidiyor? | **Demodüle edilmiş**, paketten çıkarılmış ölçüm örnekleri (ör. int16). |
| FIR neyi işliyor? | Ölçüm dizisini alçak geçiren filtre ile yumuşatır (gürültü bant genişliğini azaltır). |
| TMR/SEU nerede? | FIR'ın gecikme hattı, katsayıları, çıkışı. Bozulan örnek **doğrudan bilimsel veriye** geçer; aşağı akışta onu maskeleyecek bir karar mekanizması yoktur. |
| Lab gösterimi | Ölçüm grafiği: gönderilen vs FPGA çıkışı (hatalı/TMR'li). Ölçüt: RMSE, en büyük hata, bozulan örnek sayısı. |

**Değerlendirme:** Anlaşılır ve görsel. **Zayıf yanı:** FPGA, RF zincirinden **kopuk** kalır.
SDR'nin işi demodülasyon sonrası bitince FPGA'ya bir sayı dizisi gider; bu durumda "SDR'yi
kaldırıp bir CSV verseniz ne değişir?" sorusunun cevabı "hiçbir şey" olur (Ö3 ❌). Ayrıca
sensör gürültüsünü gidermek için FIR'ın uyduda yapılması mantıklıysa, bu işi **verinin üretildiği
A uydusunda** (göndermeden önce, bant genişliğinden tasarruf için) yapmak daha doğaldır;
o zaman FPGA alıcıda değil vericide olmalıdır.

### Seçenek 3 — Haberleşme taban bant örnekleri (IQ)

| Soru | Cevap |
|---|---|
| A ne üretiyor? | Telemetri/sensör paketlerini BPSK ile modüle edip RF'ten gönderiyor. |
| Neden B'ye? | Senaryo 1'deki gerekçeler. |
| B ne yapıyor? | SDR alıcısının çıkışındaki karmaşık taban bant örneklerini **sayısal alıcı zincirinde** işliyor: eşleşmiş filtre → senkronizasyon → karar → paket. |
| FPGA'ya ne gidiyor? | **Ham IQ örnekleri** (int16 I + int16 Q, sembol başına 4 örnek). |
| FIR neyi işliyor? | **Kök yükseltilmiş kosinüs (RRC) eşleşmiş filtre**: gürültüyü bastırır, SNR'yi karar anında en büyük yapar, semboller arası girişimi (ISI) vericideki RRC ile birlikte sıfırlar. |
| TMR/SEU nerede? | Eşleşmiş filtrenin gecikme hattı, katsayıları, akümülatörü, çıkış yazmacı. |
| Lab gösterimi | **İki katmanlı ölçüm:** (1) FPGA çıkışı vs Python bit-exact referans (örnek düzeyinde), (2) çözülen paketler vs gönderilen paketler (BER, paket hata oranı). |

**Değerlendirme:** Ara rapordaki ifadelerle en uyumlu seçenek ("SDR alıcısından elde edilen
**sayısal taban bant örnekleri** ... FPGA üzerinde işlenmeye hazır hâle getirilecektir", s. 7;
"FIR filtreler SDR uygulamalarında ... komşu kanal girişiminin bastırılması", s. 4). SDR'yi gerçek
bir role yerleştirir: FPGA'nın çıkışı, Uydu B'nin veriyi çözüp çözemediğini belirler.

### Üç veri türünün karşılaştırması

| Ölçüt | 1 Görüntü | 2 Sensör (FPGA'da denoise) | 3 Taban bant IQ (FPGA'da eşleşmiş filtre) |
|---|---|---|---|
| FIR görevi doğal mı | 2B konvolüsyon, farklı mimari | Evet, uygulama düzeyi | **Evet, haberleşme zincirinin zorunlu bloğu** |
| SDR'nin rolü | Taşıyıcı | Taşıyıcı (FPGA'dan kopuk) | **FPGA'nın girdisini doğrudan üretir** |
| Veri hızı PC→PYNQ | Orta (MB) | Çok düşük (kB) | Orta: 1 MS/s × 4 B = 4 MB/s (GbE için önemsiz) |
| PYNQ kaynakları | BRAM + DSP, en ağır | Hafif | Orta (33 tap × 3 kopya, bkz. 05) |
| Ölçülebilir sonuç | PSNR/SSIM | RMSE | **Bit-exact + BER/paket hata oranı** |
| SEU'nun etkisi | Görsel bozulma | Doğrudan veri hatası | **Bit konumuna göre değişir** (küçük hatalar karar ile maskelenir, büyükleri sembol hatası yapar) — ara rapordaki "SEU'ların hepsi başarımı aynı bozmaz" iddiasını doğrudan sınar |
| Ara raporla uyum | Düşük | Orta (İP1 ölçütü "sensör verisi" diyor) | **Yüksek** |
| Kapsam/süre riski | Yüksek | Düşük | Orta |

---

## 3. PYNQ-Z1 açısından değerlendirme

XC7Z020 kaynakları: ~53.200 LUT, ~106.400 FF, **220 DSP48E1**, 140 BRAM36. PS: 2× Cortex-A9,
512 MB DDR3, Gigabit Ethernet (Digilent PYNQ-Z1 Reference Manual).

| Konu | Görüntü | Sensör denoise | IQ eşleşmiş filtre |
|---|---|---|---|
| DSP (TMR ile, 3 kopya) | 3×(9–25) = 27–75 + tampon mantığı | 3×N (N ~ 16–64) | 3×33 = **99 / 220 (%45)**, simetri ile 3×17 = **51 (%23)** |
| BRAM | Satır tamponları: birkaç BRAM36 × 3 | 0 | 0 (gecikme hattı FF'de) |
| PS↔PL arayüzü | AXI DMA (2B çerçeve) | AXI-Lite bile yeter | **AXI DMA (akış)** |
| Gerçek zaman | Gerekmez | Gerekmez | Gerekmez (blok işleme) — PL 100 MHz'de 100 MS/s işler, ihtiyaç ~1 MS/s |
| TMR uygulaması | Karmaşık (BRAM → ECC sorusu) | Basit | Basit + I/Q iki kanal |

Not: I ve Q iki ayrı reel kanal demektir. Kaynakları korumak için tek bir reel FIR çekirdeği ile
I ve Q'yu **iki geçişte** (önce I bloğu, sonra Q bloğu) işlemek en basit yoldur; deney açısından
hiçbir şey kaybettirmez (bkz. karar K4).

---

## 4. Sonuç

- **Görev senaryosu:** Senaryo 1 — LEO'da uydudan uyduya görev verisi aktarımı (ISL).
  Uydu A: görev yükü (sensör) uydusu. Uydu B: alıcı + SRAM-FPGA tabanlı veri işleme birimi.
- **Taşınan yük (payload):** Sensör telemetrisi (Seçenek 2'nin *içeriği*).
- **FPGA'nın işlediği veri:** Taban bant IQ örnekleri (Seçenek 3'ün *işlemesi*).
- **FIR'ın görevi:** BPSK alıcısının RRC eşleşmiş filtresi.

Bu, iki seçeneği "katman" olarak birleştirir: Sensör verisi **ne** gönderildiğini, IQ işleme
**FPGA'nın neyi koruduğunu** tanımlar. Ayrıntılı mimari: [05_onerilen_mimari.md](05_onerilen_mimari.md).
Sensör denoise FIR'ı alternatif olarak **açık bir karar** bırakıyoruz (K1, [08](08_karar_listesi.md)).
