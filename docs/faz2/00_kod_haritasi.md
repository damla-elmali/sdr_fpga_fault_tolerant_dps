# 00 · Kod haritası: hangi dosya ne iş yapar?

Bu belge deponun "haritası"dır. Bir dosyayı açmadan önce burada ne işe yaradığına, kimin onu çağırdığına ve hangi belgenin onu ayrıntılı anlattığına bakın.

## 1. Büyük resim

```
 Uydu A (verici)                         Uydu B (alıcı)
 ┌──────────────┐   RF 2.45 GHz   ┌────────────┐   Ethernet (TCP)   ┌──────────────────────────────┐
 │ sensör verisi│ ─► USRP-2900 ─► │ USRP-2900  │ ─► RX-PC ─────────► │ PYNQ-Z1 (XC7Z020)            │
 │ paket + CRC  │   BPSK, RRC     │ ham I/Q    │   int16 I/Q        │  PS: pynq_server.py + DMA    │
 │ RRC şekillend│   1 MS/s        │ 1 MS/s     │                    │  PL: FIR(RRC) x3 + oylayıcı  │
 └──────────────┘                 └────────────┘ ◄───────────────── │      + hata enjeksiyonu      │
                                        RX-PC: zamanlama, CFO, PLL,  └──────────────────────────────┘
                                        karar, CRC, sensör grafiği    çıkış: V (TMR), A, B, C
```

FPGA'nın görevi **alıcının eşleşmiş filtresidir** (33 katsayılı RRC FIR). Bu filtre üç kez kopyalanır (TMR), çıkışları bit bit çoğunluk oylamasından geçer. Radyasyon etkisi, FPGA'nın içindeki yazmaçlara **zamanı ve yeri belli** bit çevirmeleri (SEU) uygulanarak taklit edilir. Aynı anda hem korumasız çıkış (A) hem TMR çıkışı (V) alınır. İkisi de aynı alıcıdan geçirilip karşılaştırılır.

## 2. Klasörler

| Klasör | İçerik | Elle mi yazıldı? |
|---|---|---|
| `docs/faz1/` | Denetim, senaryo karşılaştırması, mimari önerisi, karar listesi (K1–K19) | elle |
| `docs/faz2/` | Bu belgeler: her adımın nedeni, yöntemi, komutu, beklenen çıktısı | elle |
| `python/sdrtmr/` | Ortak Python kütüphanesi (parametreler, model, verici, alıcı, bağlantı) | elle |
| `python/0X_*.py`, `python/10_*.py` | Numaralı deney/üretim betikleri (sırayla çalıştırılır) | elle |
| `matlab/sdr/` | **USRP betikleri (MATLAB, iki ayrı USRP)**: Uydu A verici, Uydu B alıcı, kayıt analizi, sentetik kayıt, öz-sınama | elle |
| `python/sdr/` | Kayıt analizi (eşleşmiş filtre gerçek FPGA'da), sentetik kayıt, ortak kayıt biçimi | elle |
| `hdl/src/` | Sentezlenen VHDL (FIR çekirdeği, TMR, AXI sarmalayıcı) | elle (yalnız `fir_pkg.vhd` **üretilir**) |
| `hdl/tb/` | VHDL testbench'leri | elle |
| `hdl/scripts/run_sim.sh` | GHDL ile bütün testbench'leri çalıştırır | elle |
| `hdl/vivado/` | Vivado Tcl betikleri (kaynak raporu, PYNQ overlay) | elle |
| `pynq/` | PYNQ-Z1 kartında çalışan sürücü ve TCP sunucusu | elle |
| `data/` | **Üretilen** girdi dosyaları: katsayılar, testbench vektörleri | üretilir |
| `results/` | **Üretilen** grafikler ve CSV'ler (her alt klasörü bir betik yazar) | üretilir |
| `kayitlar/` | SDR ham kayıtları (.npy + .json). Büyük olduğu için git'e eklenmez | üretilir |
| `build/` | GHDL derleme klasörü (git'e eklenmez) | üretilir |

> Kural: `data/`, `results/`, `kayitlar/` ve `hdl/src/fir_pkg.vhd` içindeki hiçbir dosyayı elle düzenlemeyin. Hepsi bir betiğin çıktısıdır. Hangisinin hangi betikten geldiği README'deki "Üretilen dosyalar" tablosunda yazar.

## 3. `python/sdrtmr/`: ortak kütüphane

| Dosya | Görev | Ayrıntı |
|---|---|---|
| `params.py` | **Tek doğruluk kaynağı**: FS, SPS, α, span, bit genişlikleri, gecikmeler, çerçeve biçimi, PYNQ IP'si. Başka her dosya buradan okur. | 01 |
| `rrc.py` | RRC katsayıları; L1 normalizasyonlu Q1.15 nicemleme (taşma imkânsız) | 01 |
| `fixed_fir.py` | FPGA'nın **bit-doğru, çevrim-doğru** Python modeli (`run_core`, `run_tmr`, `filter_iq`) | 02, 03 |
| `faults.py` | Hata çizelgesi (CSV), Poisson SEU üreteci, **analitik hata formülleri** | 03 |
| `packet.py` | Çerçeve: önsöz, CCSDS ASM, rastgeleleştirici, CRC-16 | 04 |
| `sensor.py` | Sentetik uzay havası telemetrisi (doz, sıcaklık, B alanı) | 09 |
| `tx.py` | Sensör → paket → BPSK sembol → RRC dalga biçimi | 04 |
| `channel.py` | Benzetim kanalı: gecikme, SCO, CFO, AWGN, int16'ya ölçekleme | 04 |
| `rx.py` | Alıcının MF sonrası kısmı: Oerder-Meyr, kübik ara değer, kaba CFO, çerçeve yakalama, ince frekans/faz, PLL, CRC | 04 |
| `link.py` | FPGA'ya tek arayüz: `open_fpga("mock")` veya `open_fpga("tcp:IP")` | 07 |
| `plotting.py` | Ortak grafik görünümü (renk anlamları sabit) | – |

## 4. Numaralı betikler (çalıştırma sırası)

| Betik | Ne üretir / ne sınar | Belge |
|---|---|---|
| `01_parametre_calismasi.py` | sps, span, α, katsayı biti, sembol hızı seçiminin sayısal gerekçesi | 01 |
| `02_katsayi_uret.py` | `data/rrc_katsayilari.csv` ve `hdl/src/fir_pkg.vhd` | 01, 02 |
| `03_bittrue_model_dogrulama.py` | Analitik = model = VHDL; yazmaç türü başına hata etkisi | 03 |
| `04_bpsk_zinciri_simulasyon.py` | BER/PER eğrileri (teori, kayan nokta, FPGA, bozulmalı kanal) | 04 |
| `05_hdl_test_vektorleri.py` | GHDL testbench'leri için girdi + beklenen çıktı | 05 |
| `06_baglanti_testi.py` | PC↔PYNQ: yankı, hız, dürtü, bit-doğruluk, enjeksiyon, süreğenlik, bloklama | 07 |
| `07_kaynak_tahmini.py` | Yosys ile LUT/FF/DSP ön tahmini | 06 |
| `07b_vivado_rapor_oku.py` | Vivado raporlarını tabloya çevirir (Vivado'dan sonra) | 06 |
| `08_uctan_uca_demo.py` | Uçtan uca demo: sensör → kanal/SDR → FPGA → RX → sensör | 09 |
| `10_lambda_taramasi.py` | Gelişmiş: λ taraması, TMR ve onarımın etkisi | 10 |
| `sdr/sentetik_kayit.py` | USRP olmadan adım 1–3 benzeri kayıtlar | 08 |
| `sdr/analiz.py` | Kayıt → spektrum, takımyıldız, göz, CFO, SCO, Eb/N0, BER, PER (`--fpga tcp:…` ile MF gerçek FPGA'da) | 08 |
| `sdr/ortak.py` | Kayıt biçimi (`.npy` + `.json`), `tx_reference()`: gönderilen çerçeveler | 08 |

**MATLAB (`matlab/sdr/`, USRP'leri süren taraf):**

| Dosya | Görev | Belge |
|---|---|---|
| `sdr_kurulum_kontrol.m` | Araç kutusu / destek paketi / `findsdru` kontrolü | 08 |
| `uydu_a_verici.m` | Uydu A: USRP-A'dan BPSK sensör paketlerini sürekli gönderir | 08 |
| `uydu_b_alici.m` | Uydu B: USRP-B'den ham I/Q kaydı (adım 1: kablo + 30 dB, 2: anten, 3: BER taraması) | 08 |
| `sdr_analiz.m` | Kayıt → bit-doğru MF → alıcı → CFO, SCO, Eb/N0, BER, grafikler | 08 |
| `sentetik_kayit.m`, `sdr_oz_test.m` | Donanımsız kayıt ve öz-sınama (GEÇTİ/KALDI) | 08 |
| `lib/` | Python kütüphanesinin MATLAB karşılıkları (parametre, çerçeve, RRC, alıcı, `.npy` okuma/yazma, USRP ayarı) | 08 |

## 5. VHDL

| Dosya | Görev |
|---|---|
| `hdl/src/fir_pkg.vhd` | **Üretilir** (02). Sabitler, hedef kodları, katsayılar. |
| `hdl/src/fir_core.vhd` | Tek FIR çekirdeği: 65'lik gecikme hattı (I/Q aralanmış), 33 çarpım, 6 seviyeli toplama ağacı, yuvarlama + doyma, hata enjeksiyon kapıları |
| `hdl/src/majority_voter.vhd` | Bit bit çoğunluk: `(a∧b) ∨ (a∧c) ∨ (b∧c)` |
| `hdl/src/fir_tmr.vhd` | 3 çekirdek + oylayıcı + uyuşmazlık bayrakları (G_TMR=false: tek çekirdek) |
| `hdl/src/sched_ram.vhd` | Modül başına 256 girişlik hata çizelgesi belleği (LUTRAM) |
| `hdl/src/fir_tmr_axi.vhd` | AXI-Stream veri yolu + AXI-Lite yazmaçlar + çizelge yürütücü + sayaçlar |
| `hdl/tb/tb_fir_tmr.vhd` | Dosyadan beslenen testbench: her çevrimde V, A, B, C = Python modeli mi? |
| `hdl/tb/tb_fir_tmr_axi.vhd` | AXI testbench: rastgele boşluklu akış + geri basınç + yazmaç erişimi |

## 6. PYNQ tarafı

| Dosya | Nerede çalışır | Görev |
|---|---|---|
| `pynq/link_protocol.py` | kart + PC | Mesaj biçimi: 4 bayt uzunluk + JSON başlık + ikili yük |
| `pynq/fir_tmr_driver.py` | kart | Overlay yükleme, AXI-Lite yazmaçları, DMA ile blok işleme |
| `pynq/pynq_server.py` | kart (veya PC'de `--mock`) | TCP sunucusu: PC'nin komutlarını sürücüye iletir |
| `pynq/overlay/fir_tmr.bit/.hwh` | kart | **Üretilir** (`build_overlay.tcl`). Henüz depoda yok: Vivado'da üretilecek |

## 7. Bir sayı nereden geliyor? (izlenebilirlik)

Örnek: "FPGA çıkışı girişten 9 kelime gecikmeli."
- Tanım: `params.py` → `STREAM_DELAY = 9` (gecikme hattı 1 + çarpım 1 + ağaç 6 + çıkış 1).
- Model: `fixed_fir.run_core`, aynı boru hattını adım adım uygular.
- VHDL: `fir_core.vhd` boru hattı. `tb_fir_tmr.vhd` her çevrimi modelle karşılaştırır.
- Kart: `fir_tmr_driver.run()` çıkışın ilk 9 kelimesini atar. `06_baglanti_testi.py` T3 (dürtü) bunu ölçer.

Aynı zincir katsayılar (`rrc.py` → `02` → `fir_pkg.vhd`) ve hata çizelgesi biçimi (`faults.encode_entry` ↔ `fir_tmr_axi.vhd` ↔ `fir_tmr_driver.encode_entry`) için de geçerlidir.
