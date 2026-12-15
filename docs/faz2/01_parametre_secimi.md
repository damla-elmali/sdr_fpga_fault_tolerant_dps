# 01 · Parametre seçimi: sps, filtre uzunluğu, RRC, örnekleme, sabit nokta

**Koşul 1:** "sps, filtre uzunluğu, RRC katsayıları, örnekleme ve sabit nokta formatı gibi parametreleri birlikte değerlendirerek seç. Her kararın teknik gerekçesini belgele."

**Betikler:** `python/01_parametre_calismasi.py` (sayısal çalışma), `python/02_katsayi_uret.py` (katsayı + VHDL paketi)
**Tek doğruluk kaynağı:** `python/sdrtmr/params.py`. Bir parametreyi değiştirmek isterseniz yalnızca orayı değiştirin, sonra 02 → 05 → `run_sim.sh` zincirini yeniden çalıştırın.

## 1. Seçilen değerler

| Parametre | Değer | Kısa gerekçe |
|---|---|---|
| Örnekleme hızı `FS` | 1 MS/s | USRP-2900 ile Gigabit Ethernet/USB3 rahat taşır. 16 MHz ana saatten tam sayı ondalama (÷16). PYNQ DMA'sı için düşük yük. |
| Örnek/sembol `SPS` | 4 | sps=2'de kübik ara değer hatası MER'i 28 dB'e düşürür, sps=4'te 36 dB (tablo 3). sps=8 kazanç getirmez, DSP sayısını ikiye katlar. |
| Sembol hızı `RS` | 250 kbaud | FS/SPS. CFO kaybı 12 kHz'te 0.06 dB (tablo 4). |
| Roll-off `α` | 0.35 | DVB-S ile aynı. Sinyal bant genişliği (1+α)·Rs = 337.5 kHz, 1 MS/s içinde iki tarafta geniş koruma payı. |
| Açıklık `SPAN` | 8 sembol | N = SPAN·SPS + 1 = **33 katsayı**. Söndürme bandı −41 dB. TMR'de 99 DSP (%45). |
| Veri biçimi | Q1.15 (16 bit işaretli) | USRP'nin ADC'si 12 bit. 16 bit 4 bit tepe payı bırakır. DSP48E1'in 25×18 çarpıcısına sığar. |
| Katsayı biçimi | Q1.15, **L1 normalizasyonlu** | Σ\|c\| = 2^15 → toplama ağacında taşma matematiksel olarak imkânsız (bölüm 4). |
| Çarpım / akümülatör | 32 bit / 38 bit | 16×16 = 32 bit. 33 terim için +6 bit (2^6 = 64 > 33). |
| Çıkış | 16 bit, `(Σ + 2^14) >> 15`, doyurmalı | Yarım-yukarı yuvarlama, doyma güvenlik için (normalde hiç devreye girmez). |
| Taşıyıcı | 2.45 GHz (değiştirilebilir) | ISM bandı, USRP'nin VERT2450 antenleri. |

## 2. Neden "birlikte" değerlendirmek gerekiyor?

Parametreler birbirine bağlıdır:

- **sps ↔ DSP sayısı:** N = SPAN·SPS + 1. sps'i ikiye katlamak DSP'yi ikiye katlar. TMR'de 3× daha.
- **sps ↔ zamanlama doğruluğu:** Alıcı sembol anını kesirli olarak kestirir ve ara değer hesaplar. sps küçükse ara değer hatası büyür.
- **Sembol hızı ↔ CFO toleransı:** Eşleşmiş filtre CFO düzeltmesinden **önce** çalışır (FPGA'da). CFO, sembol süresi boyunca fazı döndürür ve MF çıkışını küçültür. Kayıp ≈ sinc²(Δf·Ts). Rs büyüdükçe kayıp küçülür.
- **α ↔ span:** α küçüldükçe RRC darbesi zamanda yavaş söner. Aynı kesme kalitesi için daha uzun span gerekir.
- **Katsayı biti ↔ söndürme bandı:** Nicemleme gürültüsü söndürme bandının tabanını belirler.
- **FS ↔ PC/PYNQ veri yolu:** 1 MS/s × 4 bayt = 4 MB/s. TCP ve DMA için çok rahat (06 testi: T7).

## 3. Sayısal çalışma (`01_parametre_calismasi.py`)

```bash
cd python
python 01_parametre_calismasi.py
```

Çıktılar `results/01_parametreler/` altına yazılır:

| Dosya | Ne gösterir |
|---|---|
| `A_isi_mer_dsp.csv/.png` | α ∈ {0.25, 0.35, 0.5}, sps ∈ {2, 4, 8}, span ∈ {4…12} için: kesme kaynaklı ISI-MER, söndürme bandı, TMR'de DSP sayısı ve yüzdesi |
| `B_katsayi_bitleri.csv`, `B_frekans_yaniti.png` | 8–18 bit katsayıda MER ve söndürme bandı |
| `D_cfo_kaybi.png` | Farklı sembol hızlarında CFO'ya bağlı MF kaybı |
| `CDE_ozet.csv` | Uçtan uca sabit nokta MER'i, CFO kaybı, kübik ara değer MER'i |

### 3.1 Span (α = 0.35, sps = 4)

| span | N | ISI-MER [dB] | Söndürme bandı [dB] | TMR DSP | % |
|---|---|---|---|---|---|
| 4 | 17 | 25.2 | −25.3 | 51 | 23 |
| 6 | 25 | 48.5 | −36.9 | 75 | 34 |
| **8** | **33** | **36.3** | **−41.0** | **99** | **45** |
| 10 | 41 | 43.2 | −41.4 | 123 | 56 |
| 12 | 49 | 50.7 | −47.3 | 147 | 67 |

**MER neden düzenli artmıyor?** RRC'yi kesmek, darbenin kuyruğunu atmaktır. Kesme noktası, kuyruğun sıfır geçişine yakın düşerse ISI küçük, tepeye yakın düşerse büyük olur. Bu yüzden MER span ile salınır. Önemli olan şudur: 25 dB'in üstündeki her değer, çalışacağımız Eb/N0 (6–20 dB) yanında ihmal edilebilir. Örneğin 10 dB'de gürültü, 36 dB'lik ISI'dan 400 kat güçlüdür.

**Neden span 6 değil de 8?**
1. Söndürme bandı 4 dB daha iyi (−41 dB). Komşu kanal ve gürültü bastırması önemli: gerçek alımda 1 MS/s'lik bantta bizim sinyalimiz dışında Wi-Fi vb. olabilir.
2. 99 DSP (%45) hâlâ geniş pay bırakır: 220 DSP'nin 121'i boşta.
3. Daha uzun filtre, hata enjeksiyonunda daha zengin davranış verir. Gecikme hattı hatası 1–33 çıkış boyunca sürer (doküman 03).
4. **Alternatif:** span 6 (25 katsayı, 75 DSP) da savunulabilir bir seçimdir. Jüri sorarsa tabloyu gösterin.

### 3.2 sps

| sps | Kübik ara değer MER (en kötü kesir) | 33 katsayı için N | Yorum |
|---|---|---|---|
| 2 | 28.2 dB | 17 | ara değer hatası belirgin |
| **4** | **36.2 dB** | **33** | ISI-MER ile aynı seviye, iyi denge |
| 8 | 36.2 dB | 65 | kazanç yok, DSP 2× |

### 3.3 Katsayı bit genişliği

| bit | MER [dB] | söndürme bandı [dB] |
|---|---|---|
| 8 | 37.2 | −26.0 |
| 10 | 37.2 | −37.4 |
| 12 | 36.0 | −41.5 |
| 14 | 36.3 | −41.3 |
| **16** | **36.3** | **−41.0** |

12 bitten sonra söndürme bandı kesmeyle sınırlanır, nicemlemeyle değil. **16 bit seçildi**, çünkü DSP48E1'de 16 ile 12 bit arasında maliyet farkı yoktur (18 bitlik giriş zaten var) ve hata enjeksiyonunda 16 bitlik yazmaç, Q1.15 veri ile aynı analitik formülü kullanır.

### 3.4 Sembol hızı ve CFO

İki USRP'nin osilatörleri ~±2 ppm farklıdır. 2.45 GHz'te bu, ±5 kHz, en kötü ±12 kHz eder.

| Rs | 12 kHz CFO'da MF kaybı |
|---|---|
| 62.5 kbaud | 0.92 dB |
| 125 kbaud | 0.25 dB |
| **250 kbaud** | **0.06 dB** |
| 500 kbaud | 0.02 dB |

250 kbaud'da kayıp ihmal edilebilir. Bu yüzden FPGA'daki MF'yi CFO düzeltmesinden önce koymak (Faz 1 kararları K1 ve K7) güvenlidir.

### 3.5 Uçtan uca sabit nokta

`CDE_ozet.csv`: kayan noktalı MF ile MER 35.17 dB, bit-doğru Q1.15 MF ile 35.19 dB. **Sabit nokta kaybı yok.** Çıkış tepe değeri −12.8 dBFS, yani doymaya 12.8 dB uzak. 04'teki BER eğrisinde de kayan nokta ile FPGA eğrileri üst üste çıkar.

## 4. L1 normalizasyonu: taşma neden imkânsız?

`rrc.quantize_l1` katsayıları Σ|c[k]| ≤ 2^15 olacak şekilde ölçekler. Her giriş |x| ≤ 2^15 olduğuna göre:

|Σ c[k]·x[n−k]| ≤ Σ |c[k]|·|x| ≤ 2^15 · 2^15 = 2^30

15 bit sağa kaydırınca |y| ≤ 2^15 olur. Yani 16 bitlik çıkış hiçbir girişte taşmaz (en kötü durumda tam 2^15'e değebilir, onu da doyurma yakalar). 38 bitlik akümülatör de bu yüzden fazlasıyla yeterli.

**Neden önemli?**
1. Normal çalışmada çıkıştaki her anormallik **yalnızca** enjekte edilen hatadan gelir. Doyma "maskeleme" yapmaz.
2. Analitik hata modeli (03) doğrusal kalır: e_out ≈ e_sum / 2^15.
3. **Bedeli:** Filtre kazancı < 1. Çıkış seviyesi biraz düşer. BPSK kararı işarete baktığı için SNR değişmez.

## 5. Katsayıların üretimi (`02_katsayi_uret.py`)

```bash
python 02_katsayi_uret.py
```
- `data/rrc_katsayilari.csv`: indeks, kayan nokta değer, Q1.15 tamsayı
- `hdl/src/fir_pkg.vhd`: VHDL sabitleri ve `C_RRC_COEFS`. **Elle düzenlemeyin.**

Katsayılar simetriktir. Merkez c[16] = 6038, Σ|c| = 32768. İlk katsayılar 11, 73, 53, −53, −140, …

## 6. Doğrulama

- `01` betiği tabloları üretir. Sayılar bu belgedekilerle aynı olmalıdır.
- `06_baglanti_testi.py` T3: I kanalına dürtü → FPGA çıkışı = katsayılar.
- `04_bpsk_zinciri_simulasyon.py`: kayan nokta ve Q1.15 BER eğrileri çakışır.

## 7. Jüri soruları

- **"Neden 33 katsayı?"** span 8 × sps 4 + 1. Bölüm 3.1'deki tabloyu gösterin: söndürme bandı, MER ve DSP dengesi. Span 6 alternatifini de söyleyin.
- **"Neden sps 4, 2 yetmez mi?"** Nyquist açısından yeter, ama zamanlama ara değeri MER'i 28 dB'e düşürür. sps 4'te 36 dB.
- **"Sabit nokta ne kadar kayıp getiriyor?"** 0 dB (35.17'ye karşı 35.19 dB). L1 normalizasyonu nedeniyle taşma yok.
- **"CFO'yu düzeltmeden MF uygulamak doğru mu?"** 250 kbaud'da 12 kHz CFO kaybı 0.06 dB. Klasik alıcılar da kaba CFO'yu MF sonrasında düzeltir (sembol hızı CFO'dan çok büyükse).
- **"α = 0.35 neden?"** DVB-S standardı. Bant genişliği 337.5 kHz, 1 MS/s içinde kolay süzülür.
