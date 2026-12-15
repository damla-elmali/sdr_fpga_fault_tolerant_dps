# 08 · SDR testleri: Adım 1–4 ve kayıt analizi

**Dosyalar:** `python/sdr/ortak.py`, `adim1_2_tek_sdr.py`, `adim3_4_tx.py`, `adim3_4_rx.py`, `analiz.py`, `sentetik_kayit.py`.

## 1. Neden dört adım?

Her adım bir öncekine **tek bir** yeni bozulma ekler. Bir sorun çıkarsa nereden geldiği bellidir.

| Adım | Düzen | Yeni olan | Beklenen |
|---|---|---|---|
| 1 | Tek USRP, TX/RX → **30 dB zayıflatıcı** → RX2 | RF zinciri, kazanç ayarı | CFO ≈ 0, SCO ≈ 0, yüksek SNR, BER = 0 |
| 2 | Tek USRP, iki antenle | kablosuz kanal (çok yol, girişim) | CFO ≈ 0, SNR düşer |
| 3 | İki USRP, kablo + 30 dB zayıflatıcı | **farklı osilatörler** | CFO birkaç kHz, SCO birkaç ppm, alıcı düzeltmeli |
| 4 | İki USRP, antenle (1–3 m) | gerçek senaryo: hepsi birden | 3'teki CFO/SCO + düşük SNR |

> ⚠ USRP-2900'ün RX girişi en fazla **−15 dBm**. Kablolu testlerde (1 ve 3) ≥ 30 dB zayıflatıcı **zorunlu**. Doğrudan kablo, alıcının ön ucunu yakabilir.

## 2. Kurulum
- **UHD + Python API:** Linux'ta `sudo apt install libuhd-dev uhd-host python3-uhd`, ardından `sudo uhd_images_downloader`. Windows'ta NI-USRP sürücüsü veya radioconda (`conda install -c conda-forge uhd`). Kontrol: `uhd_find_devices` iki cihazı seri numarasıyla listelemeli.
- **Cihaz argümanı:** `--args "type=b200,master_clock_rate=16e6,serial=XXXX"`. 16 MHz ana saat 1 MS/s'yi tam sayı ondalamayla (÷16) verir.
- **Frekans:** varsayılan 2.45 GHz (`--fc` ile değiştirilir). Wi-Fi yoğunsa analizdeki spektrumda görürsünüz, boş bir frekans seçin (ör. `--fc 2.48e9`).

## 3. Komutlar

**Adım 1 ve 2** (tek bilgisayar, tek cihaz; TX ayrı bir iş parçacığında sürekli gönderir):
```bash
cd python
python sdr/adim1_2_tek_sdr.py --adim 1 --tx-gain 40 --rx-gain 20 --sure 2
python sdr/analiz.py kayitlar/adim1_<tarih_saat>
python sdr/adim1_2_tek_sdr.py --adim 2 --tx-gain 70 --rx-gain 40 --sure 2
python sdr/analiz.py kayitlar/adim2_<tarih_saat>
```
**Adım 3 ve 4** (iki bilgisayar veya bir bilgisayara iki cihaz):
```bash
# TX tarafı (Uydu A), Ctrl+C'ye kadar gönderir
python sdr/adim3_4_tx.py --args "serial=<A>" --tx-gain 40      # adım 3 (adım 4: --tx-gain 75)
# RX tarafı (Uydu B)
python sdr/adim3_4_rx.py --adim 3 --args "serial=<B>" --rx-gain 20 --sure 3
python sdr/analiz.py kayitlar/adim3_<tarih_saat>
python sdr/analiz.py kayitlar/adim3_<tarih_saat> --fpga tcp:192.168.2.99   # MF gerçek FPGA'da
```
**Kazanç ayarı:** `analiz.py` "tepe" değerini yazar. 0.1–0.5 arası iyidir. 0.9'un üstü ADC doyması demektir. 0.02'nin altı ise SNR'yi boşa harcar.

**Verici ne gönderiyor?** 16 sensör paketlik bir dalga (tohum 2026) sürekli tekrarlanır: 45 ms periyot, ~350 çerçeve/s, faydalı hız ~180 kbit/s. Alıcı aynı tohumla aynı bitleri yeniden üretir ve bit bit karşılaştırır. **`--seed` ve `--n-frames` iki tarafta aynı olmalı** (varsayılanlar aynı).

## 4. Kayıt biçimi
`kayitlar/<ad>.npy` (complex64, 1.0 = ADC tam ölçeği) + `kayitlar/<ad>.json`: fs, fc, kazançlar, TX tohumu, çerçeve sayısı, taşma sayısı, bağlantı türü, tarih. Kayıtlar büyük olduğu için (1 s = 8 MB) git'e eklenmez. Raporda kullanacağınız kayıtları ayrıca saklayın.

## 5. Analiz (`analiz.py`) ne ölçer?

| Çıktı | Yöntem |
|---|---|
| `spektrum.png` | Welch PSD. Kesikli çizgiler ±(1+α)Rs/2 = ±168.75 kHz. ±125 kHz civarındaki iki tepe, önsözdeki 1010… deseninin tonlarıdır (CFO kadar kaymış). |
| `takimyildiz.png` | Karar öncesi yumuşak semboller (±1 etrafında iki bulut) |
| `goz.png` | Bir çerçevenin MF çıkışı (CFO ve faz giderilmiş), 2 sembollük izler |
| `senkron.png` | Parça başına kaba CFO ve zamanlama τ. τ'nun eğimi = SCO |
| `ozet.json`, `results/08_sdr/ozet.csv` | CFO [Hz, ppm], SCO [ppm], Eb/N0 kestirimi, BER, PER, bulunan/CRC doğru çerçeve |

**Eb/N0 kestirimi:** CRC'si doğru çerçevelerde Eb/N0 ≈ 1 / E|y − d|² (y: normalize yumuşak sembol, d: doğru sembol). Üst sınır ~35 dB'dir (RRC kesme ISI'ı). Daha yüksek SNR ölçülemez, ama zaten gerekmez.

## 6. Kartsız doğrulama: sentetik kayıtlar

```bash
python sdr/sentetik_kayit.py                       # kayitlar/sentetik_adim1..4
python sdr/analiz.py "../kayitlar/sentetik_adim*.npy"
```
Burada kanalı biz seçtik. Analiz **bilinen değerleri geri bulmalı**:

| Kayıt | Gerçek (Eb/N0, CFO, SCO) | Kestirilen | Çerçeve / CRC doğru | BER |
|---|---|---|---|---|
| sentetik_adim1 | 25 dB, 30 Hz, 0 | 24.2 dB, 30 Hz, 0.00 ppm | 350 / 350 | 0 |
| sentetik_adim2 | 14 dB, 30 Hz, 0 | 13.9 dB, 29 Hz, 0.00 ppm | 351 / 351 | 0 |
| sentetik_adim3 | 22 dB, 4900 Hz, 2 ppm | 21.6 dB, 4901 Hz, 2.00 ppm | 350 / 350 | 0 |
| sentetik_adim4 | 9 dB, −7350 Hz, −3 ppm | 8.9 dB, −7352 Hz, −3.00 ppm | 350 / 344 | 3.2e-5 (teori 4.1e-5) |

Adım 1'deki 24.2 dB (25 yerine): yüksek SNR'de kestirimi ISI ve PLL fazı sınırlar. Adım 4'te PER %2, BER ile tutarlı (544 × 4·10⁻⁵ ≈ %2).

## 7. Gerçek kayıtlarda neye dikkat?
- **Taşma (overflow, "O"):** PC örnekleri yetiştiremedi. Kayıtta boşluk olur. Başka programları kapatın, USB3 port kullanın.
- **DC tepe:** LO sızıntısı. `set_rx_dc_offset(True)` açık. Kalan DC, analizde ortalama çıkarılarak giderilir.
- **Çok yol (adım 2, 4):** Takımyıldız bulutları genişler, Eb/N0 düşer. Antenleri görüş hattında tutun, metal yüzeylerden uzak.
- **Beklenen CFO:** 2.45 GHz'te 1 ppm = 2.45 kHz. Adım 3–4'te ±2–10 kHz normaldir. ±62.5 kHz'i aşarsa kaba CFO kestiricisi kapsam dışına çıkar.

## 8. Jüri soruları
- **"Adım 1'de CFO neden sıfır değil?"** TX ve RX aynı 40 MHz referansı kullanır ama ayrı LO sentezleyicileri vardır. Ayar çözünürlüğü kadar (Hz mertebesi) fark kalabilir.
- **"SCO'yu nasıl ölçtünüz?"** Kayıt 32 768 örneklik parçalara bölünür. Her parçada zamanlama fazı τ kestirilir. τ'nun zamana göre eğimi örnekleme saati farkıdır.
- **"Kablolu testte neden zayıflatıcı?"** USRP TX çıkışı ~+10 dBm'e kadar çıkar, RX girişi en fazla −15 dBm kabul eder.
