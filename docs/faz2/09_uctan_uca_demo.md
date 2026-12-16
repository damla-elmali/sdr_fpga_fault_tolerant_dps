# 09 · Uçtan uca demo: sensör → SDR → FPGA (TMR) → alıcı → sensör

**Koşul 5:** "Önce minimum çalışan sistemi tamamla; ardından gelişmiş deneylere geç."
Bu belge **minimum çalışan sistemi** tanımlar ve nasıl gösterileceğini anlatır.
**Betik:** `python/08_uctan_uca_demo.py`

## 1. Minimum çalışan sistem nedir?

Aşağıdaki zincirin her halkası çalışıyor ve bir öncekine bit-doğru bağlanıyor:

1. Sentetik sensör verisi (doz hızı, sıcaklık, manyetik alan) paketlenir. Sıra no ve CRC eklenir.
2. BPSK + RRC ile modüle edilir. Kanaldan (benzetim veya gerçek USRP kaydı) geçer.
3. Ham I/Q int16'ya ölçeklenir ve 65 536 kelimelik bloklar hâlinde FPGA'ya gönderilir.
4. FPGA'da **her blok için**: (isteğe bağlı) katsayı onarımı → yeni Poisson hata çizelgesi → üç FIR çekirdeği + oylayıcı. Çıkış: V (TMR), A, B, C.
5. Aynı veri bir kez de hatasız geçirilir: "temiz" referans.
6. Alıcı V'yi, A'yı ve temiz çıkışı ayrı ayrı çözer: paketler → CRC → sensör eğrileri.
7. Karşılaştırma iki düzeyde yapılır: **kelime düzeyi** (FPGA çıkışı temizden farklı mı?) ve **paket düzeyi** (CRC, BER).

İlk sorunuzdaki hedefin karşılığı budur: "Gönderilen veri radyasyon etkisiyle bozuluyor, FPGA işliyor, girdi ve çıktıyı karşılaştırarak hatanın düzeltilip düzeltilmediğini görüyoruz." A yolu "korumasız uydu"yu, V yolu "TMR'li uydu"yu gösterir. İkisi **aynı radyasyona** maruz kalır (aynı çizelge), bu yüzden karşılaştırma adildir.

## 2. Çalıştırma

```bash
cd python
python 08_uctan_uca_demo.py                                  # sentetik kanal + sahte kart (her yerde)
python 08_uctan_uca_demo.py --onarim yok                     # onarımsız
python 08_uctan_uca_demo.py --lam 2e-8                       # daha yoğun radyasyon
python 08_uctan_uca_demo.py --fpga tcp:192.168.2.99          # gerçek PYNQ-Z1 (+ model ile birebir kontrol)
python 08_uctan_uca_demo.py --kayit ../kayitlar/adim2_<...>  # gerçek SDR kaydı (MATLAB uydu_b_alici.m)
```
Seçenekler: `--ebn0 --cfo --sco --paket` (sentetik kanal), `--lam` (SEU olasılığı / bit / kelime), `--onarim blok|yok`, `--etiket`.

Çıktılar: `results/09_demo/<etiket>/` → `ozet.csv`, `ozet.json`, `sensor.png`, `blok_hatalari.png`. Etiket varsayılanı `lam<λ>_onarim-<blok|yok>`.

## 3. Sonuçlar (sahte kart, 300 paket, Eb/N0 10 dB, CFO 6 kHz, SCO 2 ppm)

Temiz yol her durumda 299/300 paket (1 paket kanal gürültüsünden; BER 6·10⁻⁶).

| Senaryo | Ateşlenen SEU (A/B/C) | Yol | Hatalı kelime | \|Δ\| ≥ 256 | CRC doğru | BER |
|---|---|---|---|---|---|---|
| **λ = 5·10⁻⁹, onarım her blok** | 23/22/23 | A (korumasız) | 176 691 | 66 652 | 288/300 | 1.0e-3 |
| | | **V (TMR)** | 15 842 | **127** | **299/300** | **6.1e-6** (= temiz) |
| λ = 2·10⁻⁸, onarım her blok | 89/93/77 | A | 415 016 | 214 117 | 268/300 | 1.1e-2 |
| | | V | 165 958 | 15 289 | 298/300 | 1.2e-5 |
| λ = 5·10⁻⁹, **onarım yok** | 23/22/23 | A | 1 695 776 | 1 007 445 | 176/300 | 1.4e-2 |
| | | V | 1 636 256 | 479 713 | 275/300 | 6.3e-3 |
| λ = 2·10⁻⁸, onarım yok | 89/93/77 | A | 1 696 905 | 1 531 681 | 32/300 | 1.7e-1 |
| | | V | 1 680 520 | 1 337 577 | 37/300 | 4.6e-2 |

**Okuma:**
1. **Ana sonuç:** Onarımlı TMR, korumasız sistemin kaybettiği 11 paketi kurtarıyor ve BER'i temiz sisteme eşitliyor (λ = 5·10⁻⁹).
2. **"Hatalı kelime" ≠ "bozuk veri":** V'de 15 842 kelime temizden farklı, ama yalnız 127'si büyük (|Δ| ≥ 256 LSB). Kalanlar 1–birkaç LSB'lik farklardır: iki modül farklı bitlerde bozulduğunda bitsel oylayıcının düzeltemediği küçük artıklar. BPSK kararı bunlardan etkilenmez.
3. **Onarım olmadan TMR çöker:** Süreğen katsayı hataları bloklar boyunca birikir. Birkaç blok sonra üç modülün en az ikisi kalıcı olarak hatalıdır ve oylayıcı yanılır. Bu, gerçek uydularda **scrubbing**'in neden zorunlu olduğunun deneysel gösterimidir.
4. **λ büyüdükçe TMR'nin avantajı azalır:** Aynı blokta iki modülde hata olasılığı ~λ²'yle artar (03 bölüm 6, 10).

Grafikler:
- `sensor.png`: üstte gönderilen doz hızı ve sıcaklık eğrisi (mavi) ve TMR yolundan alınan kayıtlar (aqua). Altta paket şeridi: A ve V için her paket "|" alındı veya "x" kayıp/CRC hatalı.
- `blok_hatalari.png`: blok başına (32.8 ms) hatalı kelime, A ve V yan yana (log ölçek).

## 4. Gerçek donanımla demo (jüri günü akışı)

1. **Kart:** `sudo python3 pynq_server.py` (07).
2. **Bağlantı testi:** `python 06_baglanti_testi.py --fpga tcp:192.168.2.99` → 7/7 GEÇTİ.
3. **SDR kaydı (Adım 2, iki ayrı USRP, antenli):** Uydu A'nın PC'sinde MATLAB'da `uydu_a_verici('Seri','<A>','Kazanc',75)`, Uydu B'nin PC'sinde `uydu_b_alici('Adim',2,'Seri','<B>','Kazanc',45,'Sure',3)` (08).
4. **Kaydın analizi:** `python sdr/analiz.py ../kayitlar/adim2_<...> --fpga tcp:192.168.2.99` → spektrum, takımyıldız, CFO, SCO (MATLAB'da aynı analiz: `sdr_analiz('adim2_<...>')`).
5. **Demo:** `python 08_uctan_uca_demo.py --kayit ../kayitlar/adim2_<...> --fpga tcp:192.168.2.99`
   Ekranda "Donanım == bit-doğru model: EVET" satırı, kartın sonucunun modelle her kelimede aynı olduğunu kanıtlar. Sonra A/V tablosu ve `sensor.png`.
6. İsteğe bağlı canlı karşılaştırma: aynı komutu `--onarim yok` ile tekrar çalıştırın ve farkı gösterin.

> Gerçek kayıtta verici 16 paketlik bir deseni tekrarlar. Sensör grafiği bu yüzden 16 paketlik (128 kayıtlık) bir parçayı gösterir. Uzun bir yörünge eğrisi için sentetik kaynağı kullanın.

## 5. Doğrulama
- Kartta: "Donanım == bit-doğru model: EVET" (aynı çizelgeler yerel modele de verilir; çıkışlar ve sayaçlar karşılaştırılır).
- Temiz yol BER'i 04'teki eğriye uyar (10 dB'de teori 3.9·10⁻⁶).
- Ateşlenen olay sayısı beklenenle uyumlu: λ·2640·kelime ≈ 5·10⁻⁹ × 2640 × 1.71·10⁶ ≈ 22.6 / modül (ölçülen 23/22/23).

## 6. Jüri soruları
- **"Hata düzeltildi mi, nasıl anlıyorsunuz?"** Aynı radyasyon altında korumasız yol 12 paket kaybediyor, TMR yolu kanal gürültüsünün kaybettirdiği 1 paket dışında kayıpsız. Kelime düzeyinde büyük hatalar 66 652'den 127'ye iniyor.
- **"TMR neden bazen yanılıyor?"** Bir onarım aralığında iki modül birden bozulursa. Olasılığı λ² ile ölçeklenir. Onarım aralığı kısaldıkça azalır.
- **"Radyasyonu gerçekten mi uyguladınız?"** Hayır, hızlandırılmış bir fault-injection deneyidir. Literatürdeki ışınlama öncesi yazılım/donanım tabanlı hata enjeksiyonu yöntemidir (Faz 1, 04).
