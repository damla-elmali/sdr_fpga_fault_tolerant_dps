# 03 · Hata enjeksiyon modelinin matematiği ve yazmaç türüne göre etkisi

**Koşul 3:** "TMR hata enjeksiyon modelini matematiksel olarak temellendir. Farklı yazmaç türlerine enjekte edilen hataların çıkışa etkisini ayrı ayrı incele."

**Kod:** `python/sdrtmr/faults.py` (formüller, Poisson üreteci), `python/sdrtmr/fixed_fir.py` (bit-doğru model), `python/03_bittrue_model_dogrulama.py` (doğrulama ve grafikler).

## 1. Fiziksel model: SEU nedir, biz neyi taklit ediyoruz?

Yüklü bir parçacık (proton, ağır iyon) bir flip-flop'un hassas düğümüne çarptığında saklanan bit ters dönebilir: **Single Event Upset (SEU)**. Devre zarar görmez, ama içerik değişir. İçerik ancak üzerine yeni değer yazıldığında düzelir.

Modelimiz:
1. **Olay:** Bir modülün (A, B veya C) bir yazmacının bir biti, belli bir akış adımında (t0) ters döner. Donanımda bu, o adımda yazılan değere XOR maskesi uygulanarak yapılır.
2. **Bağımsızlık:** Her bit, her modül, her adım bağımsızdır (Poisson süreci).
3. **Oran λ:** Bit başına, adım başına olay olasılığı. Gerçek LEO'da SRAM tabanlı FPGA'larda ~10⁻⁷ olay/bit/gün mertebesidir, yani adım başına ~10⁻¹⁸. Biz deneyi **hızlandırırız**: λ = 10⁻⁹…10⁻⁷. Önemli olan mutlak değer değil, λ'ya göre **eğimlerdir** (bölüm 6).
4. **Kapsam:** Çekirdekteki 4 hedef türü, toplam **2640 durum biti** (modül başına):

| Hedef | Yazmaç | Genişlik | Bit | Davranış |
|---|---|---|---|---|
| `delay` | r[0..64] | 16 | 1040 | bozuk örnek hat boyunca **kayar** |
| `coef` | c[0..32] | 16 | 528 | onarıma kadar **süreğen** |
| `prod` | p[0..32] | 32 | 1056 | **tek** çıkışı bozar |
| `out` | y | 16 | 16 | **tek** çıkışı bozar, doğrudan |

## 2. Bir bit çevirmenin sayısal değeri: Δ

İkiye tümleyen W bitlik bir sayı: v = −b_{W−1}·2^{W−1} + Σ_{i<W−1} b_i·2^i. β, çevrilen bitin eski değeri olsun.

- b < W−1 (değer biti): **Δ = (1 − 2β)·2^b**. Bit 0 idiyse +2^b, 1 idiyse −2^b.
- b = W−1 (işaret biti): **Δ = −(1 − 2β)·2^{W−1}**.

Kod: `faults.delta_of_flip`. Δ **veriye bağlıdır** (β). Bu yüzden aynı bit, farklı anlarda farklı işaretli hata üretir.

## 3. Her yazmaç türü için kapalı formül

Toplama ağacının çıkışındaki (yuvarlama **öncesi**) hata e_sum[t] olsun. Çıkış: out[t] = Q(sum[t]), Q(s) = doyur((s + 2^14) >> 15). Akış gecikmesi D = 9, kanal sayısı C = 2.

### 3.1 Gecikme hattı r[j], bit b, an t0
Bozulan örnek s* = t0 − j, yani x[s*] yerine x[s*] + Δ hatta ilerler. Her adımda bir sonraki yazmaca kayar. Katsayı c[k], r[2k] okur. Bozuk örnek r[2k]'ye, j ≤ 2k ise (2k − j) adım sonra ulaşır:

> **e_sum[t0 + D + (2k − j)] = Δ · c[k],   2k ≥ j**

- Etkilenen çıkış sayısı: N − ⌈j/2⌉ (j = 0: 33 çıkış, j = 64: 1 çıkış). Hepsi **aynı kanalda** (her 2 kelimede bir).
- Büyüklük Δ·c[k]: en büyük katsayı c[16] = 6038'den geçen hata en büyüktür. j > 32 ise bozuk örnek merkez katsayıya hiç ulaşmaz. `etki_haritasi.png`'de j ≈ 33'teki kırılma budur.
- Yorum: Gecikme hattı hatası, girişe bir **dürtü gürültüsü** eklemekle eşdeğerdir. Süzgeç bunu RRC şekline sokar.

### 3.2 Katsayı c[k], bit b, an t0
Δc = flip(c[k]) − c[k]. Onarıma (COEF_RST) kadar kalır:

> **e_sum[t] = Δc · x[t − D − 2k],   t0 + D ≤ t < onarım + D**

- **Süreğen ve veriye bağlı:** Hata, girişin gecikmiş bir kopyasıyla orantılıdır. Süzgecin dürtü yanıtı c → c + Δc·δ_k olur (frekans yanıtı bozulur).
- Çıkıştaki büyüklük ≈ Δc · |x| / 2^15. x ~ 6500 (−14 dBFS) için b ≥ 11 bitleri ≥ 256 LSB hata yapar.
- TMR açısından en tehlikeli tür budur: hata kendiliğinden geçmez, ikinci bir modül bozulursa oylayıcı yanılır.

### 3.3 Çarpım p[k], bit b, an t0
Çarpım yazmacı her adım yeniden yazılır. Bozuk değer yalnız bir kez toplanır:

> **e_sum[t0 + D − 1] = Δp,   Δp = flip(p[k]) − p[k],  p[k] = x[t0 − 1 − 2k]·c[k]**

- Tek çıkış kelimesi bozulur. Çıkışta e_out ≈ Δp / 2^15: b < 14 bitleri **yuvarlamada kaybolur** (maskelenir), b = 31 (işaret) ise tam ölçek hata yapar.

### 3.4 Çıkış y, bit b, an t0
> **out[t0 + 1] = flip(out[t0 + 1])**,  yani tam olarak ±2^b LSB, tek kelime. Maskelenme yok.

## 4. Doğrulama: analitik = model = VHDL

```bash
cd python
python 03_bittrue_model_dogrulama.py
```

Beklenen ekran çıktısı:
```
Seviye 1 = Seviye 2: 2640 tekil hatanın 2640'i birebir eşleşti (0 uyuşmazlık)
  delay : 1040 bit, maskelenen %19, etkilenen kelime ort 13.0, en büyük çıkış hatası 6038 LSB
  coef  :  528 bit, maskelenen %0, etkilenen kelime ort 196.9, en büyük çıkış hatası 13266 LSB
  prod  : 1056 bit, maskelenen %46, etkilenen kelime ort 1.0, en büyük çıkış hatası 33872 LSB
  out   :   16 bit, maskelenen %0, etkilenen kelime ort 1.0, en büyük çıkış hatası 32768 LSB
Seviye 2 = Seviye 3 (GHDL): 0 fark / 1400 kelime
```

- **Seviye 1 = 2:** 2640 durum bitinin her biri için tek hata (t0 = 150, gerçekçi BPSK girişi). Formülün öngördüğü e_sum, modelin iç toplamıyla **tam sayı olarak** aynı. Çıkış da aynı.
- **Seviye 2 = 3:** Dört türden seçilmiş hatalar (ve katsayı onarımı) GHDL ile VHDL'de çalıştırılır. Çıkış her kelimede aynı. Ayrıca `run_sim.sh`'deki dört senaryo (hatasız, tekil, yoğun Poisson, AXI) de her kelimede aynıdır.
- **Seviye 3 = 4:** Kartta `06_baglanti_testi.py --fpga tcp:…` T5. Aynı çizelge, aynı çıkış ve aynı 8 sayaç.

Üretilen dosyalar (`results/03_hata_modeli/`):

| Dosya | İçerik |
|---|---|
| `tum_tekil_hatalar.csv` | 2640 satır: hedef, indeks, bit, analitik_esit, toplamdaki/çıkıştaki en büyük hata, etkilenen kelime |
| `tur_ozeti.csv` | yukarıdaki tablonun türe göre özeti |
| `etki_haritasi.png` | her tür için (indeks × bit) → log2(çıkıştaki en büyük hata). Gri = maskelendi |
| `analitik_model_rtl.png` | dört türde hata dizisi: formül (kalın mavi), model (turuncu), VHDL (aqua noktalar) üst üste |

## 5. Yazmaç türüne göre etki: ne öğreniyoruz?

| Tür | Maskelenme | Süre | Tipik büyüklük | TMR için önemi |
|---|---|---|---|---|
| delay | %19 (düşük bitler) | 1–33 kelime | Δ·c[k] / 2^15 | kısa süreli, ikinci modülle çakışma olasılığı düşük |
| coef | %0 | **onarıma kadar** | Δc·x / 2^15 | **en tehlikeli**: çakışma penceresi uzun |
| prod | %46 (b < 14 yuvarlamada kaybolur) | 1 kelime | Δp / 2^15 | nadiren zararlı |
| out | %0 | 1 kelime | 2^b | doğrudan ama tek seferlik |

**Maskelenme mekanizması:** Çıkış 15 bit sağa kaydırılarak üretildiği için toplamda 2^14'ten küçük hatalar çoğu zaman çıkışa yansımaz. Bu, **mantıksal maskeleme**nin (logical masking) somut bir örneğidir: yazmaç bitlerinin ~%30'u (delay + prod) hiç zarar veremez.

**Bit-hata vs. karar-hata:** Çıkıştaki bir kelimenin 1 LSB değişmesi BPSK kararını etkilemez. Bu yüzden uçtan uca sonuçlarda iki metrik birlikte raporlanır: "hatalı kelime" ve "|Δ| ≥ 256 LSB kelime" (yaklaşık genliğin 1/25'i), ve alıcıda BER/PER.

## 6. Poisson modeli ve TMR'nin λ'ya bağımlılığı

Modül başına durum biti B = 2640, onarım aralığı W adım (bizde bir blok, 65536 kelime). Bir modülde W içinde olay sayısı N ~ Poisson(μ), μ = λ·B·W.

- **Korumasız sistem:** Çıkışı bozan tek bir olay yeterlidir: P_A ≈ 1 − e^{−μ·f} ≈ μ·f (f: olayın etkili olma oranı, ~0.7). **λ ile doğrusal** (log-log eğim 1).
- **TMR:** Oylayıcı ancak **aynı anda iki modülde** etkin hata varken yanılır. Bir modülün belli bir anda "etkin hatalı" olma olasılığı q (ör. süreğen katsayı hatası için q ≈ μ_c · W/2 / W ∝ λ). Bağımsızlıkla:

> P_TMR ≈ 3q²(1 − q) + q³ ≈ 3q²  →  **λ² ile orantılı** (eğim 2)

- **Onarım (scrubbing) olmazsa** süreğen hatalar birikir: q zamanla 1'e gider ve TMR hiçbir şey kazandırmaz. W → ∞ limiti budur.
- Bu öngörüler `10_lambda_taramasi.py` ile ölçülür (doküman 10). Onarımlı TMR'de eğim ≈ 2, korumasızda ≈ 1, onarımsız TMR ise λ ≈ 10⁻⁸'den itibaren korumasızla aynı seviyeye çıkar.

### Poisson üretecinin ayrıntıları (`faults.poisson_schedule`)
- Her modül için N ~ Poisson(λ·B·T). Olay anları düzgün, hedef bit 2640 bit arasından düzgün seçilir. Geniş yazmaçlar (32 bitlik çarpım) bu yüzden daha sık vurulur, fiziksel olarak da öyledir.
- Aynı modülde aynı t0'ya iki olay düşerse ikincisi atılır ve sayılır (donanım bir adımda modül başına bir hata uygular). Kullandığımız λ'larda bu olasılık ihmal edilebilir.
- Çizelge 256 girişle sınırlıdır (`faults.validate`). Blok başına modül başına μ < 50 olduğu sürece sorun olmaz.

## 7. Jüri soruları

- **"Hata modeliniz gerçekçi mi?"** SEU'nun temel özelliklerini taşıyor: bağımsız, tek bit, içerik yazılınca düzelir, katsayı gibi uzun ömürlü yazmaçlarda kalır. Taşımadığı: çoklu bit bozulması (MBU), konfigürasyon belleği bozulması (SRAM FPGA'da yönlendirme değişir). Bunlar kapsam dışıdır (Faz 1, 04).
- **"Formülünüz doğru mu, nereden biliyorsunuz?"** 2640 bitin hepsinde, formül ile bit-doğru model tam sayı olarak aynı. Seçilmiş hatalarda VHDL de aynı (grafik).
- **"Neden toplama ağacına hata koymadınız?"** Ağaç yazmaçları her adım yeniden yazılır, etkisi "prod" ile aynı sınıftadır (tek kelime). Yeni bir davranış eklemez, ama 6×(17…1) karşılaştırıcı daha ekler.
- **"λ değeriniz gerçek yörüngeden çok büyük."** Evet, bilerek: hızlandırılmış test. Sonuçları mutlak hata oranı olarak değil, **eğim ve oran** (TMR / korumasız) olarak yorumluyoruz. Radyasyon testlerinde de (hızlandırıcı demeti) yapılan budur.
- **"İki modülde aynı anda hata olasılığı nedir?"** Bölüm 6: q² mertebesi. Katsayı hataları onarılmazsa q büyür. Bu yüzden onarım şart (10'daki grafik).
