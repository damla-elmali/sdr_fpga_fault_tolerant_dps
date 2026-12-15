# 06 · Kaynak tahmini (LUT, FF, DSP, BRAM) ve Vivado ile doğrulama

**Koşul 2 (ikinci yarısı):** "DSP, LUT, FF ve BRAM tahminlerini yap; Vivado sonuçlarıyla doğrula."

**Dosyalar:** `python/07_kaynak_tahmini.py` (Yosys ön tahmini), `hdl/vivado/ooc_synth.tcl` + `ooc_wrappers.vhd` (Vivado ölçümü), `python/07b_vivado_rapor_oku.py` (raporları tabloya çevirir), `hdl/vivado/build_overlay.tcl` (PYNQ overlay).

> **Durum:** Yosys tahmini çalıştırıldı ve aşağıda. Vivado betikleri yazıldı ama bu ortamda Vivado olmadığı için **çalıştırılmadı**. Sizin bilgisayarınızda bir komutla çalışır (bölüm 4). Sonuç raporuna Vivado sayıları girmeli.

## 1. Elle (kâğıt-kalem) tahmin: önce beklentiyi kur

| Kaynak | Tek FIR (enjeksiyonsuz) | Gerekçe |
|---|---|---|
| DSP48E1 | 33 | 33 çarpım × 1 DSP (16×16 ≤ 25×18) |
| FF | ~1270 | gecikme 65×16 = 1040 + çarpım 33×32 = 1056 (bir kısmı DSP'nin iç PREG'ine gömülür) + ağaç (17+9+5+3+2+1)×~36 ≈ 1330 + çıkış 16 + katsayı 33×16 = 528 |
| LUT | ~600 | ağaç toplayıcıları (37×~36 bit ≈ 1300 bit, CARRY4 başına 4 bit) + yuvarlama/doyma |
| BRAM | 0 | gecikme hattı kaydırmalı; çizelge LUTRAM |

TMR beklentisi: DSP ×3 = 99, LUT/FF ≈ ×3 + oylayıcı (16 LUT) + bayraklar.

## 2. Yosys ön tahmini (`07_kaynak_tahmini.py`)

```bash
sudo apt install ghdl yosys        # bir kez
cd python && python 07_kaynak_tahmini.py      # ~8 dk
```
Yöntem: `ghdl --synth --out=verilog` → Verilog → `yosys synth_xilinx -family xc7` → hücre sayıları. GHDL 16×16 işaretli çarpımı 32×32'ye genişletiyor. Yosys bunu 3 DSP'ye bölüyordu. Betik çarpımı 16×16'ya geri yazar (matematiksel olarak aynı). Böylece Vivado'nun davranışına (1 DSP / çarpım) uyar.

Sonuç (`results/07_kaynak/tahmin.csv`, `tahmin.png`):

| Tasarım | LUT | FF | DSP | BRAM | XC7Z020'nin %'si (LUT / DSP) |
|---|---|---|---|---|---|
| Tek FIR, enjeksiyonsuz | 661 | 1266 | 33 | 0 | 1.2 / 15 |
| Tek FIR, enjeksiyonlu | 3931 | 3986 | 33 | 0 | 7.4 / 15 |
| TMR, enjeksiyonsuz | 2064 | 3798 | 99 | 0 | 3.9 / 45 |
| TMR, enjeksiyonlu | 13374 | 11958 | 99 | 0 | 25 / 45 |
| **Üst modül (AXI + TMR + enjeksiyon + çizelge)** | **20843** | **12432** | **99** | **0** | **39 / 45** |
| XC7Z020 toplam | 53200 | 106400 | 220 | 140 | |

**Okuma:**
- **Saf TMR maliyeti** (enjeksiyonsuz): LUT ×3.12, FF ×3.00, DSP ×3. Teoriyle uyumlu (oylayıcı ve bayraklar küçük ek).
- **Enjeksiyon altyapısı pahalı:** Her hedef yazmaçta "bu çevrimde bu indeks mi?" karşılaştırıcısı ve XOR maskesi var. Tek FIR'de LUT'u 6 katına çıkarıyor. Bu ölçüm altyapısıdır, korunan devrenin parçası değildir. Raporda TMR maliyetini **enjeksiyonsuz** sayılarla verin.
- **Çizelge belleği:** İlk sürümde FF'e sentezlenmişti (48 474 FF). LUTRAM'e taşınınca 12 432 FF. LUT artışı ~7.5k (3 × 256 × 54 bit LUTRAM + adres mantığı).
- **Sığıyor mu?** Evet. LUT %39, DSP %45. DMA (~2–3k LUT), interconnect ve PS için geniş pay kalır.

## 3. Yosys neden "kesin" değil?
Yosys ve Vivado farklı eşleme yapar: SRL (kaydırmalı yazmaçların LUT'a gömülmesi), DSP'nin iç yazmaçlarının kullanımı, sabit katsayılı çarpımın LUT'a indirgenmesi vb. %10–30 fark normaldir. Özellikle **gecikme hattı** Vivado'da SRL32'ye gömülebilir. Ama enjeksiyonlu tasarımda her yazmaç ayrı erişildiği için gömülemez. Bu yüzden FF'ler büyük ölçüde korunur.

## 4. Vivado ile doğrulama (sizin bilgisayarınızda)

**Gereksinim:** Vivado (PYNQ imajınızla uyumlu sürüm; PYNQ 3.0.x → Vivado 2022.1, Faz 1 K11).

```bash
# depo kökünden
vivado -mode batch -source hdl/vivado/ooc_synth.tcl      # ~10-20 dk
cd python && python 07b_vivado_rapor_oku.py
```
`ooc_synth.tcl` dört tasarımı **ayrı ayrı** (out-of-context) sentezler, yerleştirir ve yönlendirir:

| Ad | Üst varlık | Ne ölçer |
|---|---|---|
| `tmrsiz` | `w_fir_single` (G_TMR = false, G_INJ = false) | tek FIR |
| `tmr` | `w_fir_tmr` (G_TMR = true, G_INJ = false) | **saf TMR maliyeti** |
| `tmr_enj` | `w_fir_tmr_inj` | TMR + enjeksiyon |
| `ust_modul` | `fir_tmr_axi` | PYNQ'ya giden üst modül |

Çıktı: `hdl/vivado/out/ooc/<ad>/util.rpt`, `util_hier.rpt`, `timing.rpt`. `07b` bunları `results/07_kaynak/vivado.csv`'ye çevirir ve oranları yazar (tmr/tmrsiz).

**Kontrol listesi (Vivado sonrası):**
1. `util_hier.rpt`'de üç ayrı `u_core` hiyerarşisi var mı? (DONT_TOUCH çalışıyor mu)
2. DSP = 33 / 99 / 99 / 99 mu?
3. `timing.rpt`'de WNS > 0 mı (100 MHz)? Fmax ≈ 1 / (10 ns − WNS).
4. Yosys ile fark %30'dan büyükse nedenini (SRL, DSP iç yazmaçları) not edin.

## 5. PYNQ overlay üretimi

```bash
vivado -mode batch -source hdl/vivado/build_overlay.tcl   # ~15-30 dk
```
Blok tasarım: Zynq PS7 (HP0 + GP0, FCLK 100 MHz) + AXI DMA (SG yok, MM2S 32 bit, S2MM 64 bit) + `fir_tmr_axi` (modül referansı). Çıktı: `pynq/overlay/fir_tmr.bit` ve `fir_tmr.hwh`. Bu iki dosya karta kopyalanır (07).
PYNQ-Z1 board dosyaları Vivado'da kurulu değilse betik yalnızca parça numarasıyla devam eder. O durumda PS DDR/MIO ayarlarını PYNQ-Z1 preset'inden (`PYNQ/boards/Pynq-Z1/base`) içe aktarın.

> Bu iki Tcl betiği Vivado'da henüz denenmedi (ortamımızda Vivado yok). İlk çalıştırmada IP sürüm numarası (ör. `axi_dma:7.1`) veya otomatik bağlantı adımları sürüme göre küçük düzeltme isteyebilir. Hata çıkarsa log'u bize iletin.

## 6. Jüri soruları
- **"TMR'nin maliyeti nedir?"** ~3× LUT/FF/DSP (Vivado tablosu). Bizim tasarımda DSP %15 → %45.
- **"Neden enjeksiyonlu tasarım bu kadar büyük?"** Her durum bitine bir ateşleme yolu var: 2640 bit × 3 modül. Bu ölçüm altyapısıdır, uçuş tasarımında yoktur.
- **"BRAM kullanmıyorsunuz, neden?"** Gecikme hattının her yazmacına ayrı ayrı hata enjekte edebilmek için FF'de tutuldu. Çizelge 256 girişlik küçük bir bellek. LUTRAM daha uygun (BRAM 512+ derinlikte verimli).
- **"100 MHz yeterli mi?"** İhtiyaç 2 M kelime/s. 100 MHz'te kapasitenin %2'si. Zamanlama payı büyük.
