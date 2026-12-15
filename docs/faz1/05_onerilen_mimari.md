# 05 — Önerilen Mimari (ONAY BEKLİYOR)

> **Durum:** Bu bir **öneridir**. Siz onaylayana kadar kesinleşmiş sayılmaz ve buna göre kod
> yazılmayacak. Açık noktalar [08_karar_listesi.md](08_karar_listesi.md)'de.
>
> **Önce:** [02](02_senaryo_karsilastirmasi.md), [03](03_bpsk_ve_fir_ayrimi.md), [04](04_tmr_ve_hata_enjeksiyonu.md)
> **Sonra:** [06_ara_rapor_tutarliligi.md](06_ara_rapor_tutarliligi.md)

---

## 1. Tek cümlelik özet

> **Uydu A'nın gönderdiği sensör telemetrisini BPSK ile alan Uydu B'nin, SRAM-FPGA'da çalışan
> RRC eşleşmiş filtresini TMR ile koruyor; SEU benzeri hataların hangi yazmaçta, hangi bitte ne kadar
> zarar verdiğini analitik olarak öngörüp Python, RTL ve PYNQ-Z1 üzerinde bit-exact doğruluyor;
> korumanın etkisini hem örnek düzeyinde hem de çözülen paketlerde, maliyetini ise LUT/FF/DSP/Fmax
> olarak raporluyoruz.**

---

## 2. İstenen 10 maddeye net cevaplar

| # | Konu | Öneri |
|---|---|---|
| 1 | **Görev senaryosu** | LEO'da uydudan uyduya görev verisi aktarımı (ISL). Uydu A yer istasyonunu görmediği bir anda ölçümlerini Uydu B'ye gönderir; B saklar ve kendi yer temasında indirir. |
| 2 | **Uydu A ve B'nin görevi** | **A:** Görev yükü uydusu. Sensör ölçer, paketler, BPSK ile modüle eder, gönderir. **B:** Veri işleme uydusu. Alır, SRAM-FPGA'daki sayısal alıcı ön ucunda (eşleşmiş filtre) işler, çözer, doğrular (CRC), saklar. |
| 3 | **Gönderilen veri türü** | Sensör telemetri paketleri: ör. radyasyon doz hızı + sıcaklık + 3 eksen manyetometre zaman serisi (int16). Paket: önsöz + senkron sözcüğü + başlık + yük + CRC-16. (İçerik K8'de kararınıza bağlı.) |
| 4 | **Modülasyon** | **BPSK**, RRC darbe şekillendirme (α = 0,35), sembol başına 4 örnek (sps = 4). |
| 5 | **SDR alıcısından elde edilen veri biçimi** | Karmaşık taban bant IQ, 1 MS/s (→ 250 kbaud), UHD'den `sc16` (int16 I + int16 Q) olarak dosyaya/akışa. Sabit kazanç; gerekirse PC'de belgelenmiş tek bir ölçekleme. |
| 6 | **FPGA'ya aktarılacak veri** | Ham IQ blokları (ör. 65.536 örneklik), int16, **demodülasyondan önce**. PC → Ethernet (TCP) → PYNQ PS → AXI DMA → PL. |
| 7 | **FIR'ın görevi ve işlem aşaması** | **RRC eşleşmiş filtre**, alıcı zincirinin **ilk sayısal bloğu** (SDR'den hemen sonra, senkronizasyon ve karardan önce). 33 tap, Q1.15 katsayı, 16 bit veri, 38 bit akümülatör, yuvarlama + doyma ile 16 bit çıkış. I ve Q aynı çekirdekle işlenir (K4). |
| 8 | **TMR'nin uygulanacağı blok** | Yalnızca **FIR çekirdeği** (her kopya kendi giriş yazmacı, gecikme hattı, katsayı yazmaçları, akümülatörü ve çıkış yazmacıyla) ×3 + bit başına çoğunluk oylayıcı + uyuşmazlık dedektörü (hangi kopya farklı, sayaçlar). Blok düzeyi, kısmi TMR. |
| 9 | **Hata enjeksiyon noktaları** | Bu dönem: gecikme hattı yazmaçları, çıkış yazmacı, katsayı yazmaçları. Ocak: akümülatör/boru hattı. Bahar (sınır deneyleri): ortak giriş yazmacı, oylayıcı, iki kopya aynı bit. Hepsi **hata çizelgesi** ile (04 §5). |
| 10 | **Uçtan uca demo akışı** | Aşağıda §4. |

---

## 3. Blok diyagram

```
 ┌──────────── UYDU A (TX bilgisayarı + SDR#1) ────────────┐
 │ sensor_sim.py → paketleyici (CRC) → BPSK + RRC (sps=4)  │
 │      → UHD TX (sc16, 1 MS/s) → NI USRP-2900 #1 ── TX ───┼──┐
 └─────────────────────────────────────────────────────────┘  │  hava (anten)
                                                              │  veya kablo + ≥30 dB zayıflatıcı
 ┌──────────── UYDU B (RX bilgisayarı + SDR#2 + PYNQ-Z1) ──┐  │
 │ NI USRP-2900 #2 ── RX ◄───────────────────────────────── ┼──┘
 │      → UHD RX (sc16) → iq_capture.npy (ham IQ, kayıt)   │
 │      → TCP/Ethernet ────────────────┐                   │
 │                                     ▼                   │
 │   ┌──────────────── PYNQ-Z1 (XC7Z020) ─────────────────┐│
 │   │ PS (ARM, Python/PYNQ): TCP sunucu, DMA sürücüsü,   ││
 │   │   hata çizelgesi yükleme, katsayı yükleme, sayaçlar ││
 │   │        │ AXI DMA (MM2S)            ▲ AXI DMA (S2MM) ││
 │   │        ▼                            │                ││
 │   │ PL ┌──────────── fir_tmr_top ──────────────────┐    ││
 │   │    │  ┌► giriş_A → FIR_A ─┐                     │    ││
 │   │    │ ─┼► giriş_B → FIR_B ─┼─► OYLAYICI ─► y_v   │    ││
 │   │    │  └► giriş_C → FIR_C ─┘   UYUŞMAZLIK ─► bayrak/sayaç││
 │   │    │        ▲ hata çizelgesi (BRAM) + örnek sayacı │    ││
 │   │    └──────────────── AXI-Lite kontrol ────────────┘    ││
 │   └─────────────────────────────────────────────────────┘│
 │      ◄─ TCP ─ [y_v | y_A | y_B | y_C | bayraklar]         │
 │ rx_demod.py: CFO/faz düzeltme → zamanlama → karar →       │
 │   senkron sözcüğü → paket → CRC → sensör verisi           │
 │ compare.py: (1) FPGA vs Python bit-exact                  │
 │             (2) çözülen veri vs gönderilen veri (BER/PER) │
 │ dashboard: konstelasyon, göz, sensör grafiği, sayaçlar    │
 └───────────────────────────────────────────────────────────┘
```

**Neden PC arada?** Ara raporda belirtildiği gibi SDR ile FPGA arasında doğrudan bağlantı yok.
Gerçek uydu donanımında RF çip ile FPGA aynı karttadır (ör. Ettus E310: Zynq + AD9361). Burada
RX-PC, o doğrudan sayısal arayüzün **laboratuvar yerine geçenidir** ve aynı zamanda deneyi
kaydeden, karşılaştıran "yer destek ekipmanı" rolündedir. Bunu sunumda açıkça söyleyin; zayıflık
değil, bilinçli bir deney tasarımı kararıdır (RF etkisini FPGA etkisinden ayırmayı sağlar).

---

## 4. Laboratuvar demonstrasyonunun uçtan uca akışı

| Adım | Nerede | Ne olur | Ekranda gösterilen |
|---|---|---|---|
| 1 | TX-PC | Sensör verisi üretilir (ör. radyasyon doz hızı, Güney Atlantik Anomalisi sıçramalarıyla) | Gönderilen sensör grafiği |
| 2 | TX-PC | Paketleme + CRC + BPSK + RRC | TX spektrumu, TX konstelasyonu |
| 3 | SDR#1 → SDR#2 | RF iletim (kablo veya anten) | — |
| 4 | RX-PC | IQ kaydı | RX spektrumu, ham konstelasyon (dönen, CFO'lu) |
| 5 | RX-PC → PYNQ | IQ blokları Ethernet'ten gönderilir | Aktarım hızı, blok sayısı |
| 6 | PYNQ | FIR_TMR işler; seçilen hata senaryosu (hatasız / tekil / Poisson λ) uygulanır | Uyuşmazlık sayaçları (A/B/C) |
| 7 | PYNQ → RX-PC | Sonuçlar döner | — |
| 8 | RX-PC | **Kontrol 1:** FPGA çıkışı vs Python bit-exact referans | "Hatasız: 0 fark ✓"; "Hatalı: A'da N fark, oylayıcıda 0 ✓" |
| 9 | RX-PC | Demodülasyon (TMR'li çıkış ve korumasız A çıkışı **ayrı ayrı**) | Eşleşmiş filtre sonrası konstelasyon, göz diyagramı |
| 10 | RX-PC | **Kontrol 2:** çözülen veri vs gönderilen veri | Üç eğri: gönderilen / korumasız (bozuk paketler) / TMR'li (temiz); BER ve PER |

Kullanıcının istediği "sisteme gireni çıkanla karşılaştırma" adım 8 ve 10'dur.

> **Kavramsal uyarı (önemli):** "Uydu verisi radyasyon kaynaklı hataları simüle eden bir veri olsun,
> FPGA hatalı olanları düzeltsin" fikri iki farklı şeyi karıştırabilir. TMR, **RF'te bozulmuş
> veriyi düzeltmez** (ara raporunuz da bunu doğru yazıyor). TMR, **FPGA'nın kendi içinde**
> radyasyonla oluşan hesaplama hatalarının çıkışa yansımasını engeller. Bu yüzden demo'da "radyasyon"
> verinin içinde değil, **FPGA'nın yazmaçlarında** simüle edilir. Gönderilen sensör verisinin
> *konusu* radyasyon ölçümü olabilir (hikâyeyi güzel bağlar), ama hatalar FPGA'da enjekte edilir.

---

## 5. Sayısal parametreler (başlangıç önerisi)

| Parametre | Değer | Gerekçe |
|---|---|---|
| Merkez frekansı | 2,45 GHz (ISM) veya 433,92 MHz (SRD) | Lab antenlerine göre (K6). Düşük güç, kısa mesafe. |
| Örnekleme hızı | 1 MS/s | USB ve PC için rahat; FPGA için önemsiz |
| sps | 4 | Tap sayısını (DSP) makul tutar |
| Sembol hızı | 250 kbaud (= 250 kbit/s BPSK) | CFO'ya oranla yeterince yüksek (birkaç %) |
| RRC roll-off α | 0,35 | Yaygın değer |
| Span | 8 sembol → N = 33 tap | Yeterli söndürme / makul kaynak |
| Veri | 16 bit işaretli (Q1.15) | USRP 12 bit ADC + sc16 biçimi |
| Katsayı | 16 bit işaretli (Q1.15) | Standart |
| Akümülatör | 38 bit (16+16+⌈log₂33⌉) | Taşma imkânsız |
| Çıkış | 16 bit, yuvarlama + doyma | Bit-exact model ile aynı kural |
| PL saati | 100 MHz | Zamanlamayı rahat karşılar |
| Blok boyu | 65.536 örnek | DMA için uygun, ~65 ms veri |
| Paket | 64 bit önsöz + 32 bit senkron + 16 bit başlık + 64 B yük + CRC-16 | Basit, ölçülebilir |

## 6. Kaynak tahmini (XC7Z020)

| Blok | DSP | LUT (yakl.) | FF (yakl.) | BRAM |
|---|---|---|---|---|
| Tek FIR (33 tap, simetrisiz) | 33 | ~1–2 k | ~1,5 k | 0 |
| TMR (×3) + oylayıcı + uyuşmazlık | 99 (%45) | ~4–6 k (%10) | ~5 k (%5) | 0 |
| Hata çizelgesi + kontrol | 0 | ~0,5 k | ~0,5 k | 1 |
| AXI DMA + interconnect | 0 | ~3–4 k | ~4–5 k | 2–4 |
| **Toplam** | **~99 / 220** | **~10 k / 53 k** | **~11 k / 106 k** | **~5 / 140** |

Rahat sığıyor. Simetri kullanılırsa DSP 51'e iner; I ve Q paralel işlenirse 198'e çıkar (sığar ama
sınırda). **Bu tahminler sentez sonrası raporlarla değiştirilecek**; kesin sayılar sonuç raporunun
ana sonuçlarından biridir.

## 7. PC–SDR–FPGA bağlantısının gösterilmesi

Üç ayrı bağlantının her biri ayrı ayrı test edilip **sonra** birleştirilir:

| Bağlantı | Test | Başarı kanıtı |
|---|---|---|
| PC ↔ SDR (USB, UHD) | `uhd_find_devices`, `uhd_usrp_probe`, ton gönder/al | Cihaz bilgisi, spektrumda ton |
| PC ↔ PYNQ (Ethernet) | Kayıtlı dosyayı gönder → PYNQ'da DMA **geri döngü** (PL'de doğrudan geçiş) → geri al | Gönderilen ve alınan dosyanın SHA-256 özeti aynı; aktarım hızı (MB/s) |
| PYNQ PS ↔ PL (AXI DMA) | Aynı test, PL'de FIR | FPGA çıkışı = Python referansı (bit-exact) |
| Uçtan uca | SDR → PC → PYNQ → PC | Çözülen paketler = gönderilen paketler |

PYNQ'nun varsayılan statik IP'si ile PC arasında doğrudan kablo kullanılabilir; Jupyter arayüzü
etkileşimli gösterim için, TCP sunucusu otomatik deney için kullanılır.

## 8. SDR test adımları (sizin 1–4 sıranız) ve analizleri

| Adım | Düzenek | Neyi doğrular | Analizler |
|---|---|---|---|
| 1 | Tek SDR, TX → **30–40 dB zayıflatıcı** → RX kablo | Verici/alıcı zinciri, CFO yok | Spektrum, konstelasyon, göz, EVM, BER (TX kazancına göre) |
| 2 | Tek SDR, TX/RX ve RX2 portlarına anten | Kablosuz kanal, aynı osilatör | Aynı + SNR'nin mesafeyle değişimi |
| 3 | İki SDR, kablo + zayıflatıcı | **CFO ve zamanlama senkronizasyonu** | CFO tahmini (Hz), senkronizasyon öncesi/sonrası konstelasyon, BER |
| 4 | İki SDR, anten | Gerçek ISL benzetimi | BER vs (tahmini) Eb/N0, **teorik Q(√(2Eb/N0)) eğrisi ile karşılaştırma**, PER |

> ⚠️ **Donanım güvenliği:** USRP-2900'ün maksimum RX giriş gücü **−15 dBm**'dir (NI teknik
> özellikleri). TX'i kabloyla doğrudan RX'e bağlamak alıcıya kalıcı hasar verebilir. Kablolu
> testlerde **en az 30 dB** zayıflatıcı kullanın ve TX kazancını düşük başlatın. Anten testlerinde
> düşük güç ve ISM/SRD bandı kullanın (ara rapordaki mevzuat riski ile uyumlu).

## 9. Bu mimarinin gerekçesi (özet)

| Kriter | Neden bu mimari |
|---|---|
| **Teknik doğruluk** | Eşleşmiş filtre gerçek alıcılarda FPGA'da çalışan, gerçekten SEU riski taşıyan bir bloktur. FIR'ın ileri beslemeli yapısı blok düzeyi TMR'yi teknik olarak savunulabilir kılar. RF ve FPGA hataları ayrı ölçülür. |
| **Mevcut altyapı** | İki USRP-2900, PYNQ-Z1, BPSK deneyleri zaten başlamış. Yeni donanım gerekmiyor (zayıflatıcı ve kablolar bütçede var). |
| **Uygulanabilirlik** | Tek, küçük, parametrik bir VHDL FIR çekirdeği; PYNQ'nun hazır DMA altyapısı; Python'da yazılacak açıklanabilir bir alıcı. |
| **Ölçülebilir sonuçlar** | Bit-exact karşılaştırma, analitik hata eğrileri, kritiklik ısı haritası, λ–hata oranı log-log eğrisi, BER/PER, LUT/FF/DSP/Fmax. |
| **Süre (2 öğrenci, Mayıs'a kadar)** | Aralık: SDR testleri + tek FIR + TMR simülasyonu + PC↔PYNQ yolu. Ocak–Şubat: kart üzerinde TMR + enjeksiyon. Mart–Nisan: uçtan uca deneyler. Mayıs: sınır deneyleri + rapor. Kritik yolda risk düşük; B planları var. |
| **Ara rapora sadakat** | Hiçbir ana iddia değişmiyor; sadece boş bırakılan modülasyon ve veri türü dolduruluyor (bkz. [06](06_ara_rapor_tutarliligi.md)). |

## 10. Riskler ve B planları (ara rapora ek)

| Risk | B planı |
|---|---|
| İki SDR arasında CFO senkronizasyonu zorlaşır | Adım 1–2 (tek SDR) verileriyle FPGA deneyleri sürdürülür; iki SDR için ortak 10 MHz referans veya önsözle kaba CFO düzeltmesi PC'de FPGA'dan önce yapılır |
| PYNQ DMA/overlay kurulumu gecikir | FIR'a AXI-Lite ile örnek örnek veri gönderen yavaş ama basit yol; RTL simülasyonu ile deneyler sürer |
| DSP yetmez (I/Q paralel istenirse) | Simetrik katlama veya I/Q iki geçiş |
| Hata enjeksiyonu DSP içindeki yazmaçlara ulaşamaz | Hedef yazmaçları FF olarak tutmak (04 §5.2 notu) |
