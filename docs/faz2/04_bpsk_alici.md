# 04 · Tutarlı bir BPSK verici-alıcı zinciri: CFO, eşleşmiş filtre, zamanlama

**Koşul 4:** "Verici-alıcı zincirini, CFO düzeltmesini, eşleşmiş filtreyi ve zamanlama senkronizasyonunu tutarlı bir BPSK alıcısı olarak tasarla."

**Kod:** `python/sdrtmr/packet.py`, `sensor.py`, `tx.py`, `channel.py`, `rx.py`, deney: `python/04_bpsk_zinciri_simulasyon.py`.

## 1. Zincirin tamamı

```
VERİCİ (Uydu A)                                   ALICI (Uydu B)
sensör → paket(seq, 64 B, CRC-16)                 USRP RX → int16 I/Q (1 MS/s)
  → CCSDS rastgeleleştirici                         → [FPGA] RRC eşleşmiş filtre (TMR)
  → önsöz(64) + ASM(32) + gövde(544) = 640 bit      → zamanlama: Oerder–Meyr + kübik ara değer
  → BPSK: 0 → +1, 1 → −1                            → kaba CFO: kare alma + FFT
  → ×4 yukarı örnekleme, RRC (α 0.35, 33 tap)       → çerçeve yakalama: 96 bilinen sembolle korelasyon
  → çerçeveler arası 256 örnek boşluk               → ince frekans + faz (bilinen sembollerle)
  → USRP TX                                         → karar yönlendirmeli PLL (2. derece)
                                                    → karar → rastgeleleştirmeyi kaldır → CRC
```

**Neden bu sıra?** Her bloğun girdisi, öncekinin düzelttiği bozulmaya duyarsız olmalıdır:
1. **MF önce (FPGA):** Doğrusal ve zamanla değişmez. CFO 250 kbaud'da ihmal edilebilir kayıp verir (01, bölüm 3.4). Gürültüyü en erken bastırır.
2. **Zamanlama CFO'dan önce:** Oerder–Meyr |z|² kullanır, faza ve frekansa **duyarsızdır**.
3. **Kaba CFO zamanlamadan sonra:** Sembol hızındaki örneklerde kare alma tonu en temizdir.
4. **Çerçeve yakalama:** Normalize korelasyon |Σ s·k*| / √(Σ|s|²·N), kalan küçük CFO'ya ve genliğe duyarsızdır.
5. **İnce frekans/faz bilinen sembollerle:** BPSK'nın 180° belirsizliğini de çözer (fark kodlamaya gerek kalmaz, 3 dB'e yakın kazanç).
6. **PLL:** Çerçeve boyunca kalan küçük faz kaymasını izler.

## 2. Çerçeve biçimi (`packet.py`)

| Alan | Bit | Neden |
|---|---|---|
| Önsöz 1010… | 64 | AGC, zamanlama ve CFO kestirimine sinyal sağlar |
| ASM 0x1ACFFC1D | 32 | CCSDS senkron sözcüğü: iyi otokorelasyon, çerçeve başını kesin belirler |
| Sıra numarası | 16 | kayıp paket tespiti, sensör eğrisinde doğru yere koyma |
| Yük | 512 (64 B) | 8 kayıt × 4 alan × int16 |
| CRC-16-CCITT | 16 | ilk değer 0xFFFF, "123456789" için 0x29B1 (test edildi) |

Gövde (seq + yük + CRC) **CCSDS rastgeleleştirici** (h(x) = x⁸+x⁷+x⁵+x³+1, ilk baytlar FF 48 0E C0…) ile XOR'lanır. Uzun 0/1 dizileri zamanlama kestirimini bozmasın diye kullanılır.

## 3. Bloklar ve denklemleri (`rx.py`)

### 3.1 Zamanlama: Oerder–Meyr (ileri beslemeli)
MF çıkışı z[n] (sps = 4). |z[n]|² sembol hızında periyodiktir ve tepeleri doğru örnekleme anındadır.
X = Σ_n |z[n]|² · e^{−j2πn/sps}, **τ = −(sps / 2π) · arg(X)** (örnek cinsinden, 0…sps).
Kesirli konumlardaki değer **kübik Lagrange ara değeriyle** alınır (4 komşu örnek).

### 3.2 Kaba CFO: kare alma + FFT
BPSK sembolü s = ±1 · e^{j(2πΔf·n·Ts + φ)}. Karesi s² = e^{j(4πΔf·n·Ts + 2φ)}, yani modülasyon kalkar ve 2Δf'de bir ton kalır. FFT tepesi → Δf = f_tepe / 2. Kapsama ±Rs/4 = **±62.5 kHz**. İki USRP'nin farkı (±12 kHz) rahatça içeride.

### 3.3 Çerçeve yakalama
96 bilinen sembolle (önsöz + ASM) normalize korelasyon. Eşik 0.5 (gürültüde rastgele dizilerin korelasyonu ~0.1). Tepe bulunduktan sonra bir çerçeve boyu atlanır.

### 3.4 İnce frekans ve faz (veri yardımlı)
u[i] = s[k0 + i] · d[i] (d: bilinen semboller). Modülasyon kalkar, u[i] ≈ A·e^{j(ωi + φ)}.
- Frekans: **ω = arg( Σ u[i + L]·u*[i] ) / L**, L = 48. Büyük L, gürültünün etkisini L kat azaltır. (Başta L = 1 kullanılmıştı; 6 dB'de faz kaymaları ~1400 bit hatasına yol açıyordu. L = 48 ile BER teoriye indi.)
- Faz ve genlik: a = Σ u[i]·e^{−jωi}, φ = arg(a), A = |a|/96.

### 3.5 PLL (2. derece, karar yönlendirmeli)
Hata e = Im(y)·d (d: bilinen sembol veya karar). Döngü: ω ← ω + k₂e, θ ← θ + ω + k₁e. B_nT = 0.005, ζ = 0.707. θ = B_nT/(ζ + 1/(4ζ)), k₁ = 4ζθ/(1 + 2ζθ + θ²), k₂ = 4θ²/(1 + 2ζθ + θ²). Dar bant (B_nT = 0.005), çünkü büyük frekans hatası zaten 3.2–3.4'te giderilmiştir. PLL yalnızca kalan yavaş kaymayı izler ve gürültüyü az geçirir.

### 3.6 Uzun kayıtlar: saat kayması (SCO) ve `receive_long`
İki ayrı USRP'nin örnekleme saatleri de ~ppm farklıdır. 4 ppm'de 1 saniyede 4 örnek = **1 sembol** kayma olur. Tek bir τ kestirimi uzun kayıtta yanlış olur. `receive_long` kaydı 32768 örneklik, örtüşmeli parçalara böler. Parça başına τ ve CFO yeniden kestirilir. Örtüşme bir çerçeveden uzundur, sınırda iki kez bulunan çerçeve ASM hatası küçük olan seçilerek tekilleştirilir.
Ölçülen etki (120 çerçeve, Eb/N0 8 dB, SCO 4 ppm): tek parça 38 bit hatası, parçalı 8 (teori ~12).

## 4. Benzetim kanalı (`channel.py`)
y[n] = x((n − gecikme)·(1 + SCO)) · e^{j(2πΔf n/fs + φ)} + w[n]. Ardından sabit kazançla int16'ya (RMS −14 dBFS).
**Eb/N0 tanımı:** Es = Σ|x|² / sembol sayısı, N0 = Es / (Eb/N0) (BPSK'da Eb = Es), w karmaşık, varyansı N0 (her bileşende N0/2). Teori: **BER = Q(√(2Eb/N0)) = ½ erfc(√(Eb/N0))**.

## 5. Deney: BER ve PER eğrileri

```bash
cd python
python 04_bpsk_zinciri_simulasyon.py     # ~30 s
```
Üretir: `results/04_bpsk/ber_per.csv`, `ber.png`, `per.png`.

Üç durum, Eb/N0 = 0…8 dB, nokta başına en az 200 hata veya 400 çerçeve (217 600 bit):

| Eb/N0 | Teori | Kayan nokta MF | FPGA MF (Q1.15) | FPGA MF + CFO 7 kHz + SCO 3 ppm + gecikme |
|---|---|---|---|---|
| 4 dB | 1.25e-2 | 1.26e-2 | 1.26e-2 | 1.23e-2 |
| 6 dB | 2.39e-3 | 2.50e-3 | 2.50e-3 | 2.67e-3 |
| 8 dB | 1.91e-4 | 2.34e-4 | 2.39e-4 | 2.80e-4 |

**Yorum:**
- Alıcı teoriye **~0.1–0.3 dB** yakın. Kayıp, ince frekans/faz kestirimindeki gürültüden ve PLL'den gelir.
- Kayan nokta ile Q1.15 eğrileri çakışır: sabit nokta kaybı yok (01).
- Gerçekçi bozulmalar (iki USRP) ek ~0.2 dB getirir.
- PER, 544 bitlik çerçeve için 1 − (1 − BER)^544'e uyar. Bu yüzden 8 dB'de bile PER ~%13. Sensör grafikleri için **≥ 10 dB** çalışın (09'daki demo 10 dB kullanır).
- Kaçırılan çerçevelerin bitleri BER'e "yarısı hatalı" olarak eklenir. Bu, adil ve muhafazakâr bir hesaptır.

## 6. Doğrulama özeti
- `packet.py`: CRC kontrol değeri 0x29B1, rastgeleleştirici ilk baytları FF 48 0E C0 9A 0D 70 BC (CCSDS 131.0-B ile aynı).
- `sdr/sentetik_kayit.py` + `sdr/analiz.py`: kanalda seçtiğimiz CFO, SCO ve Eb/N0 değerleri **geri kestiriliyor** (08, bölüm 5).
- BER eğrisi teoriye oturuyor.

## 7. Jüri soruları
- **"BPSK'da 180° faz belirsizliğini nasıl çözüyorsunuz?"** Bilinen 96 sembolle faz kestirimi. Fark kodlama (DBPSK) gerekmez, ~3 dB'e yakın kazanç korunur.
- **"CFO ne kadar olabilir, ne kadarını düzeltirsiniz?"** İki cihaz ±2 ppm → 2.45 GHz'te ±10 kHz. Kaba kestirici ±62.5 kHz kapsar. Kalan, 96 sembolde L = 48 ile tahmin edilir.
- **"Zamanlama döngüsü neden ileri beslemeli?"** Paketli (burst) alımda hızlı yakalama gerekir. Oerder–Meyr bir blokta tek adımda kestirir, kilitlenme süresi yoktur. SCO'yu parçalara bölerek izliyoruz.
- **"Neden Gardner değil?"** Gardner geri beslemelidir, her burst başında oturma süresi gerekir. İkisi de geçerli. Bizim burst yapımıza ileri besleme daha uygun.
- **"Teoriden 0.3 dB uzaktasınız, neden?"** Veri yardımlı faz/frekans kestirimi sonlu (96 sembol) gözleme dayanır. Kestirim gürültüsü PLL'e kalır. Literatürde de bu mertebe "uygulama kaybı" (implementation loss) olarak kabul edilir.
