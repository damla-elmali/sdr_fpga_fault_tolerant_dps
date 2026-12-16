# 08 · SDR testleri (MATLAB, iki ayrı USRP): Adım 1–3 ve kayıt analizi

**MATLAB dosyaları (`matlab/sdr/`):** `sdr_kurulum_kontrol.m`, `uydu_a_verici.m`, `uydu_b_alici.m`, `sdr_analiz.m`, `sentetik_kayit.m`, `sdr_oz_test.m` ve yardımcılar `lib/`.
**Python tarafı (`python/sdr/`):** `analiz.py` (aynı analiz, eşleşmiş filtre **gerçek FPGA'da**), `sentetik_kayit.py`, `ortak.py` (kayıt biçimi).

## 1. Düzen: neden iki ayrı SDR?

Uydu A ve Uydu B iki ayrı uydudur, bu yüzden testte de **iki ayrı NI USRP-2900** kullanılır. Her cihazın kendi anteni (ya da kablosu) vardır. Tek bir USRP'nin iki portuna anten takıp aralarını bir metre açmak bizim düzenimizde mümkün değil, ayrıca gerçek senaryoyu da temsil etmez: tek cihazda TX ve RX aynı osilatörü kullanır, yani CFO ve SCO hiç oluşmaz. İki ayrı cihaz, alıcının çözmek zorunda olduğu gerçek bozulmaları baştan getirir.

```
   Uydu A (verici)                                   Uydu B (alıcı)
   PC-A + MATLAB                                     PC-B + MATLAB  ──(.npy/.json)──►  Python analiz.py
   uydu_a_verici.m                                   uydu_b_alici.m                     └─ TCP ─► PYNQ-Z1 (TMR FIR)
        │ USB3                                            │ USB3
   ┌────┴─────┐                                      ┌────┴─────┐
   │ USRP-A   │ TX/RX ──[ kablo + ≥30 dB ]──► RX2    │ USRP-B   │      Adım 1
   │ (B200)   │ TX/RX ⟟ ...... 1–3 m ...... ⟟ RX2    │ (B200)   │      Adım 2 ve 3
   └──────────┘                                      └──────────┘
```

Her adım bir öncekine **tek bir** yeni bozulma ekler. Bir sorun çıkarsa nereden geldiği bellidir.

| Adım | Düzen | Yeni olan | Beklenen |
|---|---|---|---|
| 1 | USRP-A TX/RX → **≥30 dB zayıflatıcı** → USRP-B RX2 (SMA kablo) | RF zinciri, kazanç ayarı, **farklı osilatörler** | CFO birkaç kHz, SCO birkaç ppm, yüksek SNR, BER = 0 |
| 2 | Her USRP'de bir anten (VERT2450), 1–3 m, görüş hattı | kablosuz kanal (çok yol, Wi-Fi girişimi) | 1'deki CFO/SCO, Eb/N0 düşer, BER hâlâ ≈ 0 |
| 3 | Adım 2 düzeni, **TX kazancı adım adım düşürülür** | zayıf bağlantı: BER ölçümü | ölçülen BER noktaları teorik BPSK eğrisinin üstüne oturur |

> ⚠ USRP-2900'ün RX girişi en fazla **−15 dBm**. Adım 1'de ≥ 30 dB zayıflatıcı **zorunlu**. Zayıflatıcısız kablo alıcının ön ucunu yakabilir.

**Neden adım 3 var?** Adım 1–2'de SNR yüksektir, BER = 0 çıkar. Bu "çalışıyor" demektir ama alıcının ne kadar iyi çalıştığını göstermez. Adım 3'te TX kazancını düşürerek Eb/N0'ı 4–10 dB aralığına indirip BER'i ölçeriz. Ölçülen noktalar teoriye ne kadar yakınsa alıcı (zamanlama, CFO, PLL) o kadar az kayıp ekliyor demektir. Bu, rapor için en güçlü SDR grafiğidir (`results/08_sdr_matlab/ber_olcum.png`).

## 2. Kurulum (bir kez, her iki PC'de)

1. **MATLAB R2021a veya üstü** + **Communications Toolbox** + **Communications Toolbox Support Package for USRP Radio** (HOME → Add-Ons → Get Hardware Support Packages). Kurulum sihirbazı USB sürücüsünü ve cihazın FPGA görüntüsünü de yükler.
2. NI USRP-2900, Ettus B200'ün NI sürümüdür. MATLAB onu `Platform = 'B200'` olarak görür. Kontrol için:
   ```matlab
   >> cd matlab/sdr
   >> sdr_kurulum_kontrol
   Communications Toolbox ............ var
   USRP destek paketi (SDRu) ......... var
   Bulunan radyolar: 1
     Platform B200, seri 31XXXXX, durum Success
   ```
   İki cihazın seri numaralarını not edin. Hangisi Uydu A, hangisi Uydu B, üstlerine etiket yapıştırın.
3. **İki PC mi, tek PC mi? → İki ayrı PC.** Her USRP kendi PC'sinde, kendi MATLAB'ında. Tek PC'de iki B200 eşzamanlı çalışırken `libusb_session_impl_event_handler_task: LIBUSB_ERROR_CODE -1` görüldü. −1 = `LIBUSB_ERROR_IO`: USB aktarımı yarıda kesildi. İki B200 aynı USB denetleyicisini ve USB bus gücünü paylaşınca bu hata bilinen bir durumdur ([MathWorks, iki B210 tek PC](https://www.mathworks.com/matlabcentral/answers/2182365-transmitting-on-2-different-usrp-b210)). İki PC bu riski tamamen kaldırır ve gerçek senaryoya (iki uydu) karşılık gelir. Tek PC zorunlu kalırsa: her USRP ayrı bir USB 3.0 denetleyicisinde (Aygıt Yöneticisi → Görünüm → Bağlantıya göre aygıtlar), hub yok, mümkünse 6 V harici besleme, verici ve alıcı **iki ayrı MATLAB penceresinde**. `uydu_b_alici(..., 'TxSeri', ...)` (iki cihaz tek oturumda) ilk bağlantı testinde kullanılmaz.
4. **Ayarlar ve nedenleri** (hepsi `lib/sdr_param.m`, değerler `python/sdrtmr/params.py` ile birebir aynı):

| Ayar | Değer | Neden |
|---|---|---|
| `MasterClockRate` | 16 MHz | 16 MHz ÷ 16 = 1 MS/s. Tam sayı oran, B200'ün CIC/yarım bant süzgeçleri iyi çalışır |
| `InterpolationFactor` / `DecimationFactor` | 16 | 1 MS/s örnekleme (sps = 4, 250 kbaud) |
| `TransportDataType` | int16 | 8 bit yerine tam çözünürlük. 1 MS/s'de USB2 bile yeter |
| `OutputDataType` (RX) | single | [−1, 1] ölçekli complex64. Python kayıtlarıyla aynı birim |
| `CenterFrequency` | 2.45 GHz | ISM bandı. Wi-Fi yoğunsa spektrumda görülür, `'Fc', 2.48e9` deneyin |
| TX tepe genliği | 0.7 | DAC doymasın |

## 3. Komutlar

Her iki PC'de MATLAB'da `cd matlab/sdr` yapın. **Önce verici, sonra alıcı.**

**Adım 1 (kablo + ≥30 dB zayıflatıcı):**
```matlab
% PC-B: verici KAPALIYKEN gürültü tabanı (karşılaştırma için)
>> rx_seviye_tara('Seri', '<B seri>')
% PC-A (Uydu A): Enter'a basana kadar gönderir
>> uydu_a_verici('Seri', '<A seri>', 'Kazanc', 50)
% PC-B: kazanç taraması -> "ÖNERİLEN RX KAZANCI: G dB"
>> rx_seviye_tara('Seri', '<B seri>')
% PC-B: 3 saniyelik kayıt ve analiz
>> uydu_b_alici('Adim', 1, 'Seri', '<B seri>', 'Kazanc', G, 'Sure', 3, 'TxKazanc', 50)
>> sdr_analiz('adim1_<tarih_saat>')
```
**Güç bütçesi (tahmini, B200 belgelerine göre):** B200 TX çıkışı en yüksek kazançta (89.8 dB) yaklaşık +10 dBm'dir, kazançla yaklaşık dB'ye dB düşer. TX 50 dB → yaklaşık −30 dBm, 30 dB zayıflatıcıdan sonra RX girişinde ≈ −60…−70 dBm. RX sınırı −15 dBm. TX tam kazançta bile 30 dB zayıflatıcıyla giriş ≈ −20 dBm'dir, yani zayıflatıcı takılıyken hiçbir TX kazancı alıcıya zarar vermez. RX kazancı giriş gücünü değiştirmez, yalnızca ADC'deki seviyeyi belirler; bu yüzden `rx_seviye_tara` güvenlidir.

**Adım 2 (antenler, 1–3 m):**
```matlab
>> uydu_a_verici('Seri', '<A seri>', 'Kazanc', 75)                                    % PC-A
>> uydu_b_alici('Adim', 2, 'Seri', '<B seri>', 'Kazanc', 45, 'TxKazanc', 75, 'Not', 'antenler 2 m, görüş hattı')
>> sdr_analiz('adim2_<tarih_saat>')
```

**Adım 3 (BER taraması):** vericiyi her seferinde daha düşük kazançla yeniden başlatın, alıcıda her kayda anlamlı bir ad verin:
```matlab
% PC-A: Kazanc = 70, 60, 50, 45, 40 ... (her biri için yeniden başlat)
>> uydu_a_verici('Seri', '<A seri>', 'Kazanc', 60)
% PC-B: her TX kazancı için bir kayıt
>> uydu_b_alici('Adim', 3, 'Seri', '<B seri>', 'Kazanc', 45, 'TxKazanc', 60, 'Ad', 'adim3_txg60')
% hepsi bitince
>> sdr_analiz('adim3_*')          % tablo + results/08_sdr_matlab/ber_olcum.png
```
Hedef: kestirilen Eb/N0 4 ile 10 dB arasında 4–6 nokta. Eb/N0 çok düşerse (< 3 dB) çerçeve yakalama başarısız olur. O zaman bir önceki kazanca dönün.

**Tek PC, iki USRP, tek MATLAB oturumu:**
```matlab
>> uydu_b_alici('Adim', 1, 'Seri', '<B>', 'Kazanc', 20, 'TxSeri', '<A>', 'TxKazanc', 40)
```

**Eşleşmiş filtreyi gerçek FPGA'da çalıştırmak (Python):** MATLAB'ın yazdığı kayıt doğrudan Python'a verilir:
```bash
cd python
python sdr/analiz.py ../kayitlar/adim2_<tarih_saat> --fpga tcp:192.168.2.99
python 08_uctan_uca_demo.py --kayit ../kayitlar/adim2_<tarih_saat> --fpga tcp:192.168.2.99
```

**Kazanç ayarı:** "tepe" tek başına sinyal olup olmadığını söylemez. Sinyal tam ölçeğin 50 dB altındaysa tepe ≈ 0.005 olur, ekrana `0.00` yazılır ama çerçeveler yine çözülebilir (alıcı önce RMS'i normalize eder). Bu yüzden `uydu_b_alici` ve `rx_seviye_tara` ayrıca **x² tonunu** yazar: BPSK'nın karesi modülasyonu kaldırır, 2·CFO'da keskin bir ton kalır. Yalnız gürültüde ~2–5 dB, BPSK varken > 15 dB. Kayıt için tepe 0.1–0.5 hedeflenir. 0.9'un üstü ADC doyması demektir.

**Verici ne gönderiyor?** 16 sensör paketlik bir dalga (tohum 2026) kesintisiz tekrarlanır: 45.6 ms periyot, ~351 çerçeve/s, faydalı hız ~180 kbit/s. Alıcı aynı tohumla aynı bitleri yeniden üretir ve bit bit karşılaştırır. **`Tohum`, `NCerceve` ve `Fc` iki tarafta aynı olmalı** (varsayılanlar aynıdır). Verici ayrıca `kayitlar/verici_<tarih>.json` dosyasına gönderdiği çerçeveleri ve ayarlarını yazar (iz kaydı).

**Gönderim nasıl kesintisiz?** Destek paketi `transmitRepeat` sunuyorsa dalga cihaza bir kez verilir ve arka planda boşluksuz tekrarlanır. PC'nin yükü önemli değildir. Eski sürümlerde `uydu_a_verici` otomatik olarak ön plan döngüsüne (`tx(wf)`) geçer. Bu durumda ekrana yazılan `underrun` sayısı 0 kalmalıdır. 0 değilse gönderimde boşluk oluşmuş demektir; alıcı yine çalışır ama o anki çerçeveler kaybolur.

## 4. Dosyalar: hangisi ne yapar?

| Dosya | Ne yapar | Neden ayrı |
|---|---|---|
| `sdr_kurulum_kontrol.m` | Araç kutusu ve destek paketi kurulu mu, `findsdru` hangi cihazları görüyor | Donanım günü ilk 5 dakikada kurulum sorunlarını ayırmak |
| `uydu_a_verici.m` | Sensör → paket → BPSK → RRC dalgası, USRP-A'dan sürekli gönderim | Uydu A ayrı cihaz, ayrı PC |
| `uydu_b_alici.m` | USRP-B'den kesintisiz ham I/Q kaydı → `kayitlar/<ad>.npy + .json` | Uydu B'nin RF ön ucu. Kayıt, işleme ile ayrılır: aynı kaydı hem MATLAB'da hem gerçek FPGA'da çözebilmek için |
| `rx_seviye_tara.m` + `lib/sinyal_olc.m` | RX kazanç taraması: seviye, x² tonu, kaba CFO, çerçeve/CRC sayısı, önerilen kazanç. Tek USRP döngüsü teşhisi (`'TxSeri'`) | "Sinyal yok" ile "sinyal çok zayıf görünüyor"u ayırmak |
| `sdr_analiz.m` | Kayıt → int16 → bit-doğru eşleşmiş filtre → alıcı → BER, CFO, SCO, Eb/N0, grafikler | Python `analiz.py` ile aynı algoritma |
| `sentetik_kayit.m` | Donanımsız, aynı biçimde kayıt. CFO/SCO/Eb/N0'ı biz seçeriz | Analizin doğruluğunu bilinen cevapla sınamak |
| `sdr_oz_test.m` | `sentetik_kayit` + `sdr_analiz` + kabul ölçütleri → GEÇTİ/KALDI | Donanım gelmeden önce tek komutla kontrol |
| `lib/sdr_param.m` | Bütün parametreler (`params.py` kopyası) | İki dilin aynı dalgayı üretmesi şart |
| `lib/tx_dalga.m`, `cerceve_olustur.m`, `crc16_ccitt.m`, `ccsds_rastgele.m`, `rrc_katsayi.m` | Verici zinciri (`tx.py`, `packet.py`, `rrc.py` karşılığı) | |
| `lib/sensor_uret.m`, `tasinabilir_randn.m` | Sentetik telemetri. Gürültü, MATLAB/Octave'da aynı sonucu veren basit bir üreteçten | İki PC'de iki farklı MATLAB sürümü olsa bile verici ve alıcı aynı bitleri üretir |
| `lib/esles_filtre_q15.m`, `rrc_q15.m`, `iq_int16.m` | FPGA'daki FIR'ın bit-doğru karşılığı (hatasız) | FPGA olmadan aynı sayılar |
| `lib/alici_parcali.m`, `alici_blok.m`, `oerder_meyr.m`, `kubik_ara.m`, `kaba_cfo.m`, `cerceve_bul.m`, `cerceve_demod.m`, `pll_kazanc.m`, `skorla.m` | Alıcı (`rx.py` karşılığı), [04](04_bpsk_alici.md) | |
| `lib/usrp_verici_ac.m`, `usrp_alici_ac.m`, `usrp_kayit_al.m`, `usrp_seri_bul.m` | `comm.SDRuTransmitter` / `comm.SDRuReceiver` ayarı ve kesintisiz kayıt (`capture`, yoksa döngü + taşma sayımı) | Donanıma dokunan tek yer |
| `lib/npy_yaz.m`, `npy_oku.m`, `kayit_kaydet.m`, `kayit_yukle.m`, `json_*.m` | Kayıt dosya biçimi | Python ile ortak biçim |
| `lib/kanal_uygula.m`, `kesirli_ornekle.m` | Kanal benzetimi (SCO, CFO, AWGN, ADC) | Sentetik kayıt için |

## 5. Kayıt biçimi (MATLAB ↔ Python ortak)

`kayitlar/<ad>.npy` + `kayitlar/<ad>.json`. Kayıtlar büyüktür (1 s = 8 MB), git'e eklenmez. Raporda kullanacağınız kayıtları ayrıca saklayın.

- **`.npy`:** NumPy biçimi, sürüm 1.0, tür `<c8` (complex64, little-endian), tek boyut. 1.0 = ADC tam ölçeği. MATLAB `lib/npy_yaz.m` yazar, `lib/npy_oku.m` okur. Python'da `np.load()`. Biçim basittir: 10 baytlık ön ek + metin başlık (64'ün katına boşlukla tamamlanır) + `I0 Q0 I1 Q1 …` float32.
- **`.json`:** `adim`, `kaynak` (usrp / sentetik), `uretici` (matlab / python), `cihaz`, `platform`, `fs`, `fc`, `rx_gain`, `tx_gain`, `tx_seed`, `tx_n_frames`, `overflow`, `baglanti`, `not`, `tarih`, `n_samples` ve **`tx_cerceveler_hex`**: gönderilen 16 çerçevenin bitleri, her biri 160 hex karakter (640 bit).

**Neden `tx_cerceveler_hex`?** BER için alıcının "doğru cevabı" bilmesi gerekir. Python'un sensör üreteci numpy'nin rastgele sayılarını kullanır, MATLAB bunları birebir üretemez. Bu yüzden MATLAB vericisinin sensör gürültüsü farklıdır, dolayısıyla yük baytları Python vericisininkinden farklıdır. Çerçeve yapısı, CRC, rastgeleleştirici ve RRC ise aynıdır. Gönderilen çerçeveler `.json`'a yazıldığı için Python `analiz.py` ve `08_uctan_uca_demo.py` (`ortak.tx_reference()`) gönderileni oradan okur. Python `sentetik_kayit.py` de artık bu alanı yazar, böylece MATLAB da Python'un kayıtlarını çözebilir.

**FPGA hattı değişmedi:** Python `analiz.py` kaydı okur, int16'ya ölçekler ve 65 536 kelimelik bloklarla PYNQ'ya gönderir ([07](07_pc_pynq_baglantisi.md)). Kaydın MATLAB'da alınmış olması bu hattı etkilemez.

## 6. Analiz ne ölçer? (`sdr_analiz.m` ve `analiz.py` aynı)

| Çıktı (`results/08_sdr_matlab/<kayıt>/`) | Yöntem |
|---|---|
| `spektrum.png` | Welch PSD (Hann, 4096). Kesikli çizgiler ±(1+α)Rs/2 = ±168.75 kHz. ±125 kHz civarındaki iki tepe, önsözdeki 1010… deseninin tonlarıdır (CFO kadar kaymış). |
| `takimyildiz.png` | Karar öncesi yumuşak semboller (±1 etrafında iki bulut) |
| `goz.png` | Bir çerçevenin MF çıkışı (CFO ve faz giderilmiş), 2 sembollük izler |
| `senkron.png` | Parça başına kaba CFO ve zamanlama τ. τ'nun eğimi = SCO |
| `ozet.json`, `results/08_sdr_matlab/ozet.csv` | CFO [Hz, ppm], SCO [ppm], Eb/N0 kestirimi, BER, PER, bulunan/CRC doğru çerçeve |
| `results/08_sdr_matlab/ber_olcum.png` | CSV'deki bütün kayıtlar: ölçülen BER – kestirilen Eb/N0, teorik BPSK eğrisiyle |

Python `analiz.py` aynı grafikleri `results/08_sdr/` altına yazar (`--fpga tcp:…` ile MF gerçek FPGA'da).

**Eb/N0 kestirimi:** CRC'si doğru çerçevelerde Eb/N0 ≈ 1 / E|y − d|² (y: normalize yumuşak sembol, d: doğru sembol). Üst sınır ~35 dB'dir (RRC kesme ISI'ı). Daha yüksek SNR ölçülemez, ama zaten gerekmez.

## 7. Donanımsız doğrulama

```matlab
>> cd matlab/sdr
>> sdr_oz_test                       % sentetik_m_adim1..3 üretir, çözer, ölçütlerle karşılaştırır
```
Beklenen çıktı (bu ortamda **GNU Octave 8.4** ile çalıştırıldı, MATLAB'da sonuçlar aynı olmalıdır, rastgele gürültü farkı küçük oynamalar yapabilir):
```
kayıt                 dCFO     dSCO    dEbN0        BER  sonuç
sentetik_m_adim1        0.1   -0.003    -0.25   0.00e+00  GEÇTİ
sentetik_m_adim2        0.5    0.000     0.02   0.00e+00  GEÇTİ
sentetik_m_adim3       -2.9   -0.005     0.09   1.62e-04  GEÇTİ
ÖZ-SINAMA GEÇTİ: MATLAB alıcı zinciri doğru çalışıyor.
```

| Kayıt | Gerçek (Eb/N0, CFO, SCO) | MATLAB kestirimi | Çerçeve / CRC doğru | BER (teori @ kestirilen Eb/N0) |
|---|---|---|---|---|
| sentetik_m_adim1 | 22 dB, 4900 Hz, 2.0 ppm | 21.7 dB, 4900 Hz, 2.00 ppm | 350 / 350 | 0 |
| sentetik_m_adim2 | 14 dB, 5145 Hz, 2.1 ppm | 14.0 dB, 5145 Hz, 2.10 ppm | 350 / 350 | 0 |
| sentetik_m_adim3 | 8 dB, 5390 Hz, 2.2 ppm | 8.1 dB, 5387 Hz, 2.20 ppm | 351 / 322 | 1.6e-4 (1.7e-4) |

Adım 3'te PER %8, BER ile tutarlı: 544 × 1.6·10⁻⁴ ≈ %9.

**Adım 3'ün provası (BER taraması, donanımsız):**
```matlab
>> for e = [4 6 8 10]
>>     sentetik_kayit('EbN0', e, 'Cfo', 5390, 'Sco', 2.2, 'Sure', 2, 'Adim', 3, 'Ad', sprintf('sentetik_m_tarama_eb%02d', e));
>> end
>> sdr_analiz('sentetik_m_tarama_*')
```
| Gerçek Eb/N0 | Kestirilen | Ölçülen BER | Teori |
|---|---|---|---|
| 4 dB | 3.8 dB | 1.27e-2 | 1.40e-2 |
| 6 dB | 6.1 dB | 2.48e-3 | 2.06e-3 |
| 8 dB | 8.1 dB | 1.97e-4 | 1.73e-4 |
| 10 dB | 10.0 dB | 5.2e-6 | 3.4e-6 (2 s'de yalnızca 2 hata, istatistik zayıf) |

**MATLAB ↔ Python çapraz kontrolü (bu ortamda yapıldı):**
1. MATLAB'ın ürettiği 16 çerçeve Python'da `packet.parse_body` ile çözüldü: 16/16 CRC doğru. `packet.build_frame(seq, yük)` ile yeniden kurulan çerçeveler MATLAB'ınkilerle **bit bit aynı**.
2. MATLAB `tx_dalga` ile Python `build_burst_waveform` aynı çerçevelerden aynı dalgayı üretiyor (45 568 örnek, en büyük fark 6·10⁻¹⁷).
3. Aynı kayıtta MATLAB `iq_int16` = Python `to_int16` (0 farklı örnek). MATLAB `esles_filtre_q15` = Python FPGA modeli (`open_fpga("mock")`), I ve Q kelimesi kelimesine aynı.
4. Aynı MF çıkışında MATLAB alıcısı ile Python alıcısı 350 çerçevenin 224 000 bitinde **0 fark** üretti.
5. Python `analiz.py`, MATLAB'ın sentetik kayıtlarını, MATLAB `sdr_analiz` ise Python'un kayıtlarını çözdü. İki yön de aynı sayıları verdi (yukarıdaki tablo ile `results/08_sdr/ozet.csv` satırları `sentetik_m_*`).
6. `08_uctan_uca_demo.py --kayit ../kayitlar/sentetik_m_adim2`: MATLAB kaydıyla demo çalıştı, temiz/A/V yolları 350/350 CRC doğru.

**Bu ortamda ÇALIŞTIRILMAYANLAR (USRP ve MATLAB gerektirir):** `uydu_a_verici.m`, `uydu_b_alici.m`, `sdr_kurulum_kontrol.m` ve `lib/usrp_*.m`. Bunlar MathWorks'ün `comm.SDRuTransmitter` / `comm.SDRuReceiver` belgelerine göre yazıldı ama gerçek cihazla denenmedi. Donanım günü ilk iş `sdr_kurulum_kontrol`, sonra adım 1. Grafikler Octave'da `gnuplot` ile çizildi. MATLAB'da yazı tipleri ve Türkçe karakterler daha düzgün görünür.

## 8. Gerçek kayıtlarda neye dikkat?
- **Taşma (overrun):** PC örnekleri yetiştiremedi, kayıtta boşluk olur. `capture()` kesintisiz kayıt alır. Eski sürümlerde döngü modu taşma sayısını `.json`'a (`overflow`) yazar. Başka programları kapatın, USB3 port kullanın.
- **DC tepe:** LO sızıntısı. Analizde ortalama çıkarılarak giderilir.
- **Çok yol (adım 2–3):** Takımyıldız bulutları genişler, Eb/N0 düşer. Antenleri görüş hattında tutun, metal yüzeylerden ve masadan uzak. Antenler dik ve paralel olsun (aynı polarizasyon).
- **Beklenen CFO:** 2.45 GHz'te 1 ppm = 2.45 kHz. İki USRP arasında ±2–10 kHz normaldir. Aynı cihaz çiftinde adımdan adıma benzer kalır (sıcaklıkla biraz kayar). ±62.5 kHz'i aşarsa kaba CFO kestiricisi kapsam dışına çıkar.
- **SCO ile CFO ilişkisi:** İki cihazda hem LO hem örnekleme saati aynı 40 MHz referanstan türetilir. Bu yüzden ölçülen CFO/fc (ppm) ile SCO (ppm) yaklaşık eşit çıkmalıdır. Çıkmıyorsa bir ölçüm hatası vardır. Bu, jüriye gösterilebilecek güzel bir tutarlılık kontrolüdür.

## 9. Jüri soruları
- **"Neden iki ayrı SDR?"** Uydu A ve B iki ayrı platform. Tek cihazda TX ve RX aynı osilatörü kullanır, CFO ve SCO hiç oluşmaz, alıcının en zor kısmı sınanmaz. İki cihaz gerçek bağlantının bozulmalarını getirir.
- **"SCO'yu nasıl ölçtünüz?"** Kayıt 32 768 örneklik parçalara bölünür. Her parçada zamanlama fazı τ kestirilir. τ'nun zamana göre eğimi örnekleme saati farkıdır. CFO/fc ile aynı ppm çıkması iki ölçümü birbirine doğrulatır.
- **"Kablolu testte neden zayıflatıcı?"** USRP TX çıkışı ~+10 dBm'e kadar çıkar, RX girişi en fazla −15 dBm kabul eder.
- **"SDR kodu MATLAB'da, FPGA hattı Python'da: tutarlı mı?"** Kayıt biçimi ortak (`.npy` + `.json`). MATLAB ve Python alıcıları aynı kayıtta bit bit aynı sonucu veriyor (bölüm 7). Eşleşmiş filtre her iki tarafta da FPGA'nın bit-doğru modeliyle aynı.
