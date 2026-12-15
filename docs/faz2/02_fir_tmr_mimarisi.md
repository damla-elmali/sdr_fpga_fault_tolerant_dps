# 02 · FIR-TMR mimarisi: I/Q işleme, boru hattı, oylayıcı, AXI arayüzü

**Koşul 2 (ilk yarısı):** "I/Q kanallarının işlenmesini ve FIR-TMR mimarisini PYNQ-Z1 kaynaklarına göre tasarla."
**Dosyalar:** `hdl/src/fir_core.vhd`, `fir_tmr.vhd`, `majority_voter.vhd`, `sched_ram.vhd`, `fir_tmr_axi.vhd`. Modeli: `python/sdrtmr/fixed_fir.py`.

## 1. I ve Q nasıl işleniyor? Tek çekirdek, aralanmış akış

Eşleşmiş filtre gerçel katsayılıdır. I ve Q'ya **aynı** süzgeç ayrı ayrı uygulanır. İki seçenek vardı:

| Seçenek | DSP (tek) | DSP (TMR) | Saat gereksinimi |
|---|---|---|---|
| İki ayrı çekirdek (I, Q) | 66 | 198 (%90) | 1 MHz |
| **Tek çekirdek, aralanmış akış I0,Q0,I1,Q1,… (Faz 1 K4-a)** | **33** | **99 (%45)** | **2 MHz** |

Aralanmış akışta, gecikme hattı 2 × 32 + 1 = **65** yazmaç olur ve k. katsayı r[2k] yazmacını çarpar. Böylece r[2k] her zaman çarpılan örnekle **aynı kanaldan** bir örnek tutar: I çıkışı yalnızca I'ları, Q çıkışı yalnızca Q'ları toplar. Çekirdek 100 MHz'te çalışır, ama ihtiyaç 2 M kelime/s'dir. Kapasitenin %2'si kullanılır, yani zamanlama sorunu yoktur.

> Jüri için tek cümle: "Aralanmış akış sayesinde bir çekirdek iki reel FIR gibi çalışıyor. TMR'de DSP'yi %90'dan %45'e indirdik."

## 2. Boru hattı ve 9 adımlık gecikme

```
 x ─► r[0] ─► r[1] ─► … ─► r[64]          (gecikme hattı, 65×16 bit)       hedef: delay
        │            │
        ▼ r[2k]·c[k]  ▼                     (33 çarpım yazmacı, 32 bit)      hedef: prod
       p[0] … p[32]                          c[k]: katsayı yazmaçları         hedef: coef (süreğen)
        │
        ▼ 6 seviyeli ağaç 33→17→9→5→3→2→1  (38 bit, enjeksiyon yok)
        │
        ▼ y = doyur((Σ + 2^14) >> 15)       (16 bit çıkış yazmacı)            hedef: out
```

Her `ce = 1` çevriminde bir adım ilerler. Çıkış akışı: `out[t] = Q( Σ_k c[k] · x[t − 9 − 2k] )`. Gecikme 9: gecikme hattı 1 + çarpım 1 + ağaç 6 + çıkış 1. PYNQ sürücüsü akışın sonuna 10 sıfır ekler ve çıkışın ilk 9 kelimesini atar. Böylece out[n], x[n]'in süzülmüş karşılığı olur.

**Neden ağaçta enjeksiyon yok?** Toplama ağacındaki her ara yazmaç bir sonraki çevrimde üzerine yazılır. Etkisi "çarpım" hedefiyle aynıdır (tek çıkış kelimesini bozar). 4 hedef türü (delay, coef, prod, out), farklı davranışların hepsini kapsar: kayan, süreğen, tek seferlik giriş tarafı ve tek seferlik çıkış tarafı. Bunun bedeli, 03'te ölçülen durum bitlerinin (2640) çekirdeğin tüm FF'leri olmamasıdır. Bunu raporda açıkça yazın.

## 3. TMR: neyi, neden, nasıl üçlüyoruz?

- **Blok düzeyinde kısmi TMR:** Yalnızca FIR çekirdeği üçlenir (A, B, C). AXI arayüzü, DMA, PS ve oylayıcı tektir. Bu, Faz 1 mimarisinde (docs/faz1/05) kararlaştırılan kapsamdır.
- **Oylayıcı:** Her çıkış bitinde `(a∧b) ∨ (a∧c) ∨ (b∧c)`. Kombinasyonel ve kaydedicisizdir. Bu yüzden kendisi SEU'ya karşı yalnızca **iletim hatası** (SET) açısından zayıftır, durum tutmaz.
- **Gözlemciler:** `mm[m] = (y_m ≠ y_v)`, yani bir modül çoğunluktan farklı mı. `triple = (A≠B) ∧ (B≠C) ∧ (A≠C)`, yani üçü de farklı mı (oylamanın güvenilmez olduğu an). AXI tarafında bunlar sayılır.
- **Bitsel oylamanın inceliği:** İki modül **farklı bitlerde** hatalıysa bitsel oylayıcı hâlâ doğru sonucu verebilir. Kelime düzeyinde oylama veremezdi. Tersine, iki modül aynı bitte hatalıysa (ör. ikisinde de süreğen katsayı hatası, aritmetik taşıma ile çok bit değişir) oylayıcı yanılır. 09 ve 10'daki "TMR'nin sınırı" bu durumdur.
- **Sentezde silinmesin diye:** `fir_tmr.vhd` üç örneğe `DONT_TOUCH` ve `KEEP_HIERARCHY` verir. Aksi hâlde Vivado üç aynı devreyi "gereksiz" bulup birleştirebilir.
- **Onarım (scrubbing):** `COEF_RST` yazmacı üç modülün katsayılarını varsayılana döndürür. Süreğen hataları temizleyen tek mekanizma budur (10'da etkisi ölçüldü).

## 4. Hata enjeksiyonu donanımda nasıl yapılıyor?

`fir_core` her hedef yazmacın **yazma yoluna** bir XOR maskesi koyar:
`r_yeni = r_normal XOR (inj_fire ∧ hedef_eşleşir ∧ indeks_eşleşir ? 2^bit : 0)`.
Yani o çevrimde yazılan değerin tek biti ters çevrilir. SEU'nun karşılığıdır: içerik bir kez bozulur, devre sonra normal sürer (gecikme hattında bozuk değer kayarak ilerler, katsayı yazmacında onarıma kadar kalır).

Ne zaman, nerede? `fir_tmr_axi` içinde her modül için 256 girişlik bir **çizelge belleği** (LUTRAM) vardır. Giriş 54 bittir: `[31:0] t0, [33:32] hedef, [46:40] indeks, [53:48] bit`. Örnek sayacı `smp_cnt` çizelgenin başındaki t0'a eşit olduğunda o modüle `inj_fire` verilir ve işaretçi ilerler. Modüller **bağımsız** çizelgelere sahiptir. Bu, fiziksel SEU'ların bağımsızlığını taklit eder ve "aynı anda iki modülde hata" senaryosunu da mümkün kılar.

`G_INJ = false` ile bütün enjeksiyon mantığı sentezde kaldırılır. Kaynak ölçümü böylece "saf TMR maliyeti"ni ayrı verir (06).

## 5. AXI arayüzü (`fir_tmr_axi.vhd`)

- **Giriş:** AXI-Stream 32 bit (alt 16 bit örnek). **Çıkış:** AXI-Stream 64 bit = `[15:0] V, [31:16] A, [47:32] B, [63:48] C`. Her giriş kelimesine bir çıkış kelimesi düşer.
- **Akış denetimi:** `ce = s_tvalid ∧ m_tready`. DMA durursa boru hattı da durur, hiçbir örnek kaybolmaz. `tb_fir_tmr_axi` rastgele boşluk ve geri basınçla bunu sınar.
- **AXI-Lite yazmaçları:**

| Adres | Ad | Açıklama |
|---|---|---|
| 0x00 | CTRL | b0 CLEAR (boru hattı, sayaçlar, çizelge işaretçileri; katsayılar **korunur**), b1 INJ_EN, b2 COEF_RST (onarım) |
| 0x04 | INFO | [7:0] N_TAPS, [15:8] N_CH, b16 TMR, b17 INJ, [31:24] sürüm |
| 0x08 | SAMPLE | işlenen kelime sayısı |
| 0x0C–0x14 | MM_A/B/C | modül çoğunluktan farklı (çevrim sayısı) |
| 0x18 | TRIPLE | üçü de farklı (çevrim sayısı) |
| 0x1C–0x24 | FIRED_A/B/C | ateşlenen hata sayısı |
| 0x28 / 0x2C | COEF_ADDR / COEF_DATA | katsayı yazma ([10:8] modül maskesi) |
| 0x30–0x3C | SCHED_SEL / ADDR / LO / HI | çizelge belleğine yazma (HI yazılınca kaydedilir) |
| 0x40–0x48 | LEN_A/B/C | çizelge uzunluğu |

## 6. PYNQ-Z1'e sığıyor mu? (özet, ayrıntı 06'da)

Yosys ön tahmini (Vivado ile doğrulanacak):

| Tasarım | LUT | FF | DSP |
|---|---|---|---|
| Tek FIR, enjeksiyonsuz | 661 | 1266 | 33 |
| TMR, enjeksiyonsuz | 2064 (×3.1) | 3798 (×3.0) | 99 |
| TMR + enjeksiyon | 13374 | 11958 | 99 |
| Üst modül (AXI + TMR + enjeksiyon + çizelge) | 20843 (%39) | 12432 (%12) | 99 (%45) |

Sığar ve DMA, interconnect ve PS için geniş pay kalır. Enjeksiyon mantığının pahalı olduğunu (her hedef yazmaçta bir karşılaştırıcı ve XOR) raporda gösterin: "Ölçüm altyapısı, korunan devreden büyük." Bu normaldir ve uçuş tasarımında `G_INJ = false` ile kaldırılır.

## 7. Doğrulama

- `bash hdl/scripts/run_sim.sh`: 4 testbench, her çevrimde Python modeliyle **bit bit** aynı (05).
- `python/03_bittrue_model_dogrulama.py`: seçilmiş hatalarda analitik = model = VHDL.
- Kartta: `06_baglanti_testi.py --fpga tcp:…` T3–T6.

## 8. Jüri soruları

- **"Oylayıcı tek, o bozulursa?"** Doğru: kısmi TMR'nin bilinen zayıf noktası. Oylayıcı durum tutmaz (SEU değil SET riski), alanı FIR'in binde biri kadardır. Uçuş tasarımında oylayıcı da üçlenir ve çıkışlar bir sonraki aşamada oylanır (tam TMR). Kapsam dışı bıraktık (Faz 1, 04 ve 05 belgeleri).
- **"Vivado üç kopyayı birleştirmez mi?"** `DONT_TOUCH` / `KEEP_HIERARCHY` ile engellendi. Vivado hiyerarşi raporunda (`util_hier.rpt`) üç ayrı `u_core` görülmelidir.
- **"Neden kelime değil bit düzeyinde oylama?"** Bitsel oylama, iki modül farklı bitlerde bozulduğunda da doğru sonuç verebilir, donanımı da en basitidir.
- **"Neden çizelge? Rastgele sayı üreteci olamaz mıydı?"** Çizelge, deneyi **tekrarlanabilir** yapar: aynı çizelge Python modeline, VHDL testbench'ine ve karta verilir, üçünün çıkışı bit bit karşılaştırılır. LFSR ile bu doğrulama yapılamazdı.
