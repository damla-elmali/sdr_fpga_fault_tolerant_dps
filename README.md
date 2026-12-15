# FPGA Tabanlı Hata Toleranslı Uydu Veri İşleme Sistemi

YTÜ Elektronik ve Haberleşme Mühendisliği — Tasarım Projesi / Bitirme Çalışması
**Ekip:** Damla Elmalı, İlker Dirik
**Donanım:** PYNQ-Z1 (Xilinx Zynq XC7Z020), 2 × NI USRP-2900 (Ettus B200 sınıfı) SDR

SDR ile kablosuz alınan sayısal örnekleri FPGA'da işleyen bir FIR filtreyi Üçlü Modüler Yedeklilik
(TMR) ile korumak ve SEU benzeri bit değişimlerine karşı maskeleme başarısını kontrollü hata
enjeksiyonu ile ölçmek.

---

## Şu anki durum: **Faz 1 — Denetim ve mimari önerisi (onay bekliyor)**

Bu depoda şu an **yalnızca belgeler** var. Mimari sizin onayınız olmadan kesinleşmeyecek ve kod
yazılmayacak. Onaydan sonra Faz 2'de kodlar, testbench'ler, SDR betikleri ve üretilmiş sonuçlar
eklenecek ve bu README adım adım çalıştırma rehberine dönüşecek.

## Okuma sırası

Belgeleri **bu sırayla** okuyun. Her biri bir öncekine dayanıyor.

| Sıra | Dosya | Ne öğreneceksiniz | Süre |
|---|---|---|---|
| 1 | [docs/faz1/01_ara_rapor_degerlendirmesi.md](docs/faz1/01_ara_rapor_degerlendirmesi.md) | Ara raporda neyi iyi yaptınız, neyi düzeltmelisiniz, Aralık'a kadar ne taahhüt ettiniz | 15 dk |
| 2 | [docs/faz1/02_senaryo_karsilastirmasi.md](docs/faz1/02_senaryo_karsilastirmasi.md) | 4 görev senaryosu + 3 veri türü karşılaştırması, PYNQ-Z1 açısından değerlendirme | 20 dk |
| 3 | [docs/faz1/03_bpsk_ve_fir_ayrimi.md](docs/faz1/03_bpsk_ve_fir_ayrimi.md) | BPSK neden uygun; eşleşmiş filtre ile sensör denoise FIR'ı neden aynı şey değil | 15 dk |
| 4 | [docs/faz1/04_tmr_ve_hata_enjeksiyonu.md](docs/faz1/04_tmr_ve_hata_enjeksiyonu.md) | TMR'nin tam anlamı, a)/b) seçeneklerinizin değerlendirmesi, **analitik hata modeli** | 25 dk |
| 5 | [docs/faz1/05_onerilen_mimari.md](docs/faz1/05_onerilen_mimari.md) | **Önerilen tek mimari**, 10 maddelik cevap, demo akışı, SDR test adımları | 20 dk |
| 6 | [docs/faz1/06_ara_rapor_tutarliligi.md](docs/faz1/06_ara_rapor_tutarliligi.md) | Önerinin ara raporla örtüşmesi, sapmalar, sonuç raporunda değişecek bölümler | 10 dk |
| 7 | [docs/faz1/07_juri_sunumu_rehberi.md](docs/faz1/07_juri_sunumu_rehberi.md) | Sunum akışı, kullanılacak cümleler, olası jüri soruları ve cevapları | 15 dk |
| 8 | [docs/faz1/08_karar_listesi.md](docs/faz1/08_karar_listesi.md) | **Sizin vermeniz gereken kararlar** (K1–K19) | 10 dk |
| 9 | [docs/faz1/09_faz2_yol_haritasi.md](docs/faz1/09_faz2_yol_haritasi.md) | Onaydan sonra yazılacak kodlar, klasör yapısı, Aralık için kesin liste | 5 dk |

## Referans belgeler

| Dosya | Açıklama |
|---|---|
| [docs/referans/K4T8_Tasarim_Projesi_Ara_Raporu.pdf](docs/referans/K4T8_Tasarim_Projesi_Ara_Raporu.pdf) | Ara rapor (13/11/2026) |
| [docs/referans/ytu-ehm-tasarim-projesi-sonuc-raporu-sablonu.docx](docs/referans/ytu-ehm-tasarim-projesi-sonuc-raporu-sablonu.docx) | Sonuç raporu şablonu |

## Üretilmiş dosyalar (grafik, CSV)

Henüz yok. Faz 2'de `results/` klasörü ve her dosyanın hangi komutla üretildiğini gösteren tablo
buraya eklenecek.
