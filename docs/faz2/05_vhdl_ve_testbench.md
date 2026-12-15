# 05 · VHDL modülleri ve testbench'ler

**Dosyalar:** `hdl/src/*.vhd`, `hdl/tb/*.vhd`, `hdl/scripts/run_sim.sh`, vektör üreteci `python/05_hdl_test_vektorleri.py`.

## 1. Doğrulama felsefesi: "altın model" (golden model)

VHDL'i dalga biçimine bakarak doğrulamak hem yavaştır hem de jüriye kanıt sunmaz. Bunun yerine:

1. Python'da **bit-doğru ve çevrim-doğru** bir model yazıldı (`fixed_fir.py`). Her yazmaç, her çevrimde ne tutmalı, tam sayı olarak bilinir.
2. Model, aynı girdi ve aynı hata çizelgesi için **beklenen çıktıyı** dosyaya yazar (`05_hdl_test_vektorleri.py`).
3. VHDL testbench'i girdiyi donanıma uygular, her çevrimde çıkışı okur ve beklenenle karşılaştırır. **Tek bir bit farkı bile hatadır.**
4. Aynı model PYNQ kartındaki gerçek donanımla da karşılaştırılır (`06_baglanti_testi.py`, `08_uctan_uca_demo.py --fpga tcp:…`).

Böylece "VHDL doğru mu?" sorusu "model ile kaç fark var?" sorusuna dönüşür. Cevap sayıyla verilir: 0.

## 2. Modüller (yukarıdan aşağıya)

| Modül | Ne yapar | Önemli ayrıntı |
|---|---|---|
| `fir_tmr_axi` | DMA ↔ FIR köprüsü, yazmaçlar, çizelge yürütücü, sayaçlar | `ce = s_tvalid ∧ m_tready`: akış durursa her şey durur |
| `fir_tmr` | 3 × `fir_core` + `majority_voter` + uyuşmazlık bayrakları | `G_TMR = false` → yalnız A (TMR'siz karşılaştırma tasarımı) |
| `fir_core` | 65 gecikme + 33 çarpım + 6 seviyeli ağaç + yuvarlama/doyma + enjeksiyon | `G_INJ = false` → enjeksiyon mantığı yok |
| `majority_voter` | `(a∧b) ∨ (a∧c) ∨ (b∧c)` | kombinasyonel |
| `sched_ram` | 256 × 54 bit LUTRAM, senkron yazma, asenkron okuma | ilk sürümde çizelge FF'e çıkarılmıştı (48k FF). LUTRAM şablonuyla 12k FF'e indi |
| `fir_pkg` | **üretilir**: sabitler, hedef kodları, katsayılar | `02_katsayi_uret.py` |

Kod VHDL-93 uyumludur (Vivado'nun en eski modları dahil). GHDL'de `--std=08 -frelaxed` ile derlenir. `--std=93c` ile de uyarısız derlendiği kontrol edildi.

## 3. Testbench'ler

### 3.1 `tb_fir_tmr` (doğrudan, dosyadan beslenen)
- Girdi: `data/tb/<durum>/vectors.txt`. Her satır bir çevrimdir, 18 tam sayı:
  `x | fA tA iA bA | fB tB iB bB | fC tC iC bC | onarım | V A B C (beklenen)`.
  f: o çevrimde hata ateşle, t: hedef kodu, i: indeks, b: bit.
- Çıkışlar saat kenarından 2 ns önce örneklenir (kayıt edilmiş değerler kararlıdır).
- Çıktı: `actual_tmr.txt` (donanımın ürettiği V A B C) ve konsolda özet.

| Durum | İçerik | Neyi sınar |
|---|---|---|
| `hatasiz` | gerçekçi BPSK I/Q, 5000 kelime, hata yok | FIR, gecikme, yuvarlama, oylayıcı |
| `tekil` | her türden tek hatalar A, B, C'de ayrı anlarda + 3000 ve 3600'de onarım | her hedef türü, onarım, oylayıcının maskelemesi |
| `poisson` | üç modülde bağımsız yoğun hatalar (λ = 8·10⁻⁷, 11/14/10 olay) | çakışan hatalar, oylayıcının yanıldığı durumlar dahil |
| `d2_rtl` | 03 betiğinin seçilmiş hataları | analitik = model = VHDL grafiği |

### 3.2 `tb_fir_tmr_axi` (PYNQ'nun gördüğü üst modül)
PS'in ve DMA'nın yapacağını taklit eder:
1. AXI-Lite ile INFO okunur (beklenen `0x01030221`: sürüm 1, TMR = 1, INJ = 1, N_CH = 2, N_TAPS = 33), CLEAR yazılır.
2. Çizelgeler AXI-Lite ile belleğe yüklenir, LEN_x ve INJ_EN ayarlanır.
3. Girdi AXI-Stream ile gönderilir. Girişte **rastgele boşluklar** (tvalid = 0), çıkışta **rastgele geri basınç** (tready = 0) uygulanır (iki LFSR).
4. Her çıkış kelimesi (V, A, B, C) ve son kelimedeki tlast kontrol edilir.
5. 8 sayaç okunup beklenenle karşılaştırılır.

## 4. Çalıştırma

```bash
# depo kökünden
cd python && python 05_hdl_test_vektorleri.py && cd ..
bash hdl/scripts/run_sim.sh
```
Beklenen son satırlar:
```
== tb_fir_tmr  (data/tb/poisson)
... tb_fir_tmr [data/tb/poisson]: 5000 adim, 0 fark
... SONUC: BASARILI
== tb_fir_tmr_axi  (data/tb/axi)
... INFO = 0x01030221
... alici: 5000 kelime alindi, 0 fark
... sayac 0x0C = 4290 (beklenen 4290)
...
... SONUC: BASARILI
== TÜM TESTBENCH'LER BAŞARILI
```
Dalga biçimi görmek için: `bash hdl/scripts/run_sim.sh --wave` → `build/ghdl/tekil.ghw`, GTKWave ile açılır.
Tek klasör için: `bash hdl/scripts/run_sim.sh --only data/tb/d2_rtl`.

**Kurulum:** Linux'ta `sudo apt install ghdl` (≥ 3.0). Windows'ta WSL (Ubuntu) önerilir. Vivado xsim de kullanılabilir: aynı dosyaları ekleyip `G_DIR` jeneriğini tam yolla verin.

## 5. "Poisson" durumunda sayaçlar neden büyük?

`axi` durumunda mm_A = 4290 / 5000 çıktı. A modülünde süreğen bir katsayı hatası erken bir anda oluşmuş ve blok sonuna kadar onarılmamıştır. Bu bir hata değil, **bulgudur**: onarım olmadan süreğen hatalar birikir (03 bölüm 6, 10). Testbench'in amacı donanım = model eşitliğidir, o da sağlanır.

## 6. Hata ayıklama sırasında bulunan gerçek sorunlar (raporda "geliştirme süreci" için)
1. **Toplama ağacı döngüsü:** Genel döngü, tek sayılı seviyelerde dizinin dışına taşıyordu. Seviye 1 açıkça yazıldı, sonraki seviyeler sınırlandı.
2. **VHDL-93'te port eşlemesinde birleşik ifade** (`(others => x)`) kabul edilmiyor. Ara sinyal eklendi.
3. **Çizelgenin FF'e sentezlenmesi:** 256 × 54 × 3 = 41k FF. LUTRAM şablonuyla ayrı modül yapıldı (`sched_ram`). Yeniden simülasyon başarılı, FF 48k → 12k.
4. **Modelde katsayı onarımı hatası:** Onarım, sonraki katsayı hatalarını da siliyordu. Her hata artık [t0, sonraki onarım) aralığında geçerli. Model ve VHDL yeniden eşleşti.

## 7. Jüri soruları
- **"Testbench'iniz neyi kanıtlıyor?"** VHDL'in, matematiksel olarak doğrulanmış modelle (03) **her çevrimde bit bit** aynı olduğunu. Bu dört senaryoda, toplam 20 000 çevrim ve 4 çıkış üzerinde 0 fark.
- **"Geri basınç neden önemli?"** DMA her zaman sürekli veri vermez. Akış durduğunda boru hattı durmazsa örnekler kaybolur veya yanlış hizalanır. AXI testbench'i bunu rastgele boşluklarla sınar.
- **"Neden GHDL, neden Vivado simülatörü değil?"** İkisi de çalışır. GHDL açık kaynaklıdır ve her bilgisayarda betikle otomatik çalışır (Faz 1 K16).
