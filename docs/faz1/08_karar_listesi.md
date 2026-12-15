# 08 — Vermeniz Gereken Kararlar

> **Bu dosya ne için?** Faz 2'ye (kod) geçmeden önce **sizin** onaylamanız gereken teknik noktalar.
> Her kararda bir **önerilen varsayılan** var. "Hepsi önerildiği gibi" demeniz yeterli; değiştirmek
> istediğiniz maddeyi numarasıyla yazın (ör. "K6: 433 MHz, K8: manyetometre").
>
> ⛔ Bu kararlar verilmeden kod yazılmayacak (sizin isteğiniz).

---

## A. Mimariyi belirleyen kararlar (en önemli)

| No | Karar | Seçenekler | **Öneri** | Neden |
|---|---|---|---|---|
| **K1** | FPGA'daki FIR'ın görevi | (a) BPSK RRC eşleşmiş filtre, IQ üzerinde · (b) Sensör denoise, demodüle edilmiş veri üzerinde | **(a)** | SDR'ye gerçek rol, ara raporla birebir uyum, sistem düzeyi ölçüt (03) |
| **K2** | Görev senaryosu | S1 ISL · S2 röle · S3 downlink · S4 uplink | **S1 ISL** | FPGA uzayda, ara rapor "uydu düğümleri" ile uyumlu (02) |
| **K3** | Modülasyon | BPSK · DBPSK · QPSK | **BPSK** (senkron sözcüğüyle faz belirsizliği çözümü) | Zaten başladınız; teorik BER karşılaştırması kolay (03) |
| **K4** | I ve Q işleme | (a) tek çekirdek, iki geçiş · (b) iki çekirdek paralel · (c) simetrik katlama | **(a)** başlangıç; kaynak raporlarından sonra (b)/(c) seçenek | En basit, DSP %45; deney açısından kayıpsız |
| **K5** | Hata enjeksiyonu yöntemi | (a) Sizin "rastgele tek kol" · (a') bağımsız Poisson (her bit, her kopya) · donanımda LFSR vs PC'de üretilen hata çizelgesi | **(a') + hata çizelgesi**; tek kol taraması D3 olarak korunur; b) bahara | Fiziksel olarak doğru, tekrarlanabilir, dört katman bit-exact (04) |

## B. Parametre kararları

| No | Karar | **Öneri** | Not |
|---|---|---|---|
| K6 | Merkez frekansı | Lab antenleri 2,4 GHz ise **2,45 GHz**, değilse **433,92 MHz** | Hangi antenleriniz var? (VERT2450 / VERT900 vb.) |
| K7 | Örnekleme hızı / sps / sembol hızı | **1 MS/s / 4 / 250 kbaud** | BPSK deneylerinizde kullandığınız değerler farklıysa söyleyin; uyarlarız |
| K8 | Sensör yükü içeriği | **Radyasyon doz hızı (+sıcaklık, manyetometre)**, Güney Atlantik Anomalisi sıçramalarıyla sentetik | Hikâyeyi "radyasyon" temasına bağlar; gerçek veri seti isterseniz söyleyin |
| K9 | İsteğe bağlı görüntü yükü (sadece taşınan veri olarak, FPGA'da 2B işlem yok) | **Bahar, isteğe bağlı** | Sunumda görsel etki için |
| K10 | Veri/katsayı genişliği, tap sayısı | **16/16 bit, 33 tap, 38 bit akümülatör** | Parametrik yazılacak; sonra değiştirilebilir |

## C. Altyapı kararları (bilgi vermeniz gereken)

| No | Soru | Neden lazım |
|---|---|---|
| K11 | PYNQ-Z1'deki **PYNQ imaj sürümü** ve bilgisayarlarınızdaki **Vivado sürümü**? | Overlay'in (bitstream + hwh) PYNQ sürümüyle uyumu; ör. PYNQ v3.0.x ile Vivado 2022.1 kullanılır |
| K12 | BPSK deneylerinde **GNU Radio mu, MATLAB mı, Python/UHD mi** kullandınız? Dosyaları repoya koyabilir misiniz? | Mevcut çalışmanızın üstüne inşa edelim, baştan yazmayalım |
| K13 | TX ve RX bilgisayarları **Windows mu Linux mu**? UHD kurulu mu? | Kurulum talimatlarını ona göre yazacağız |
| K14 | Laboratuvarda **SMA zayıflatıcı (30–40 dB)** var mı? | Kablolu testler (adım 1 ve 3) için **zorunlu** |
| K15 | Aralık sunumunun **tarihi**? | Faz 2 planının sıkıştırılması |
| K16 | VHDL simülatörü: Vivado xsim yeterli mi, ayrıca açık kaynak **GHDL** ile otomatik test ister misiniz? | Öneri: ikisi de; GHDL ile testler her bilgisayarda/CI'da çalışır |

## D. Sunum/rapor kararları

| No | Karar | **Öneri** |
|---|---|---|
| K17 | Sınır deneyleri (ortak mod, iki kopya) sonuç raporunda "kapsam dışı" mı kalsın, "gösterilen sınırlar" mı olsun? | **"Gösterilen sınırlar"** (bahar), koruma iddiası değişmeden |
| K18 | Tamamlayıcı yöntem (bahar) | **Uyuşmazlık tabanlı onarım** (en ucuz) + istenirse giriş tamponunda **SEC-DED** |
| K19 | Bu belgelerin dili | Türkçe (teknik terimlerin İngilizcesi parantez içinde) |
