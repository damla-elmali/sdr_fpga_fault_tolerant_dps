# FPGA Tabanlı Hata Toleranslı Uydu Veri İşleme Sistemi

YTÜ Elektronik ve Haberleşme Mühendisliği, Tasarım Projesi / Bitirme Çalışması
**Ekip:** Damla Elmalı, İlker Dirik
**Donanım:** PYNQ-Z1 (Xilinx Zynq XC7Z020), 2 × NI USRP-2900 (Ettus B200 sınıfı) SDR: biri Uydu A (verici), biri Uydu B (alıcı), her biri kendi anteniyle

**Senaryo (uydular arası bağlantı, ISL):** Uydu A sensör telemetrisini BPSK ile gönderir. Uydu B'nin alıcısında eşleşmiş filtre (33 katsayılı RRC FIR) PYNQ-Z1'in FPGA'sında çalışır ve **Üçlü Modüler Yedeklilik (TMR)** ile korunur. Radyasyonun yol açtığı bit bozulmaları (SEU), FPGA yazmaçlarına zamanı ve yeri belli hata enjeksiyonuyla taklit edilir. Korumasız (A) ve TMR'li (V) çıkışlar aynı alıcıdan geçirilip karşılaştırılır.

---

## Durum

| Faz | İçerik | Durum |
|---|---|---|
| Faz 1 | Denetim, senaryo seçimi, mimari önerisi (`docs/faz1/`) | ✅ onaylandı |
| Faz 2 | Minimum çalışan sistem: Python modeli, BPSK zinciri, VHDL + testbench'ler, PC↔PYNQ bağlantısı, SDR betikleri, uçtan uca demo | ✅ kartsız doğrulandı |
| Faz 2 | SDR betikleri MATLAB'a taşındı (iki ayrı USRP, `matlab/sdr/`), Python ile ortak kayıt biçimi | ✅ Octave'da doğrulandı, USRP'de denenmedi |
| Faz 2 | Gelişmiş deney: λ taraması (TMR + onarım) | ✅ |
| Sırada | Vivado sentez raporu ve overlay (sizin bilgisayarınızda), gerçek USRP kayıtları, kartta demo, D3/D5/D7/D8 | ⏳ |

**Bu ortamda doğrulananlar:** GHDL ile 4 testbench (0 fark), 2640 tekil hatada analitik formül = model, VHDL = model, BER teoriye ~0.1–0.3 dB yakın, sentetik SDR kayıtlarında CFO/SCO/Eb/N0 doğru kestiriliyor (MATLAB alıcısı Python alıcısıyla bit bit aynı, GNU Octave'da), sahte kartla uçtan uca demo.
**Henüz doğrulanmayanlar (donanım gerektirir):** Vivado kaynak/zamanlama raporu, bitstream, PYNQ kartında çalışma, gerçek USRP kayıtları (MATLAB USRP betikleri gerçek MATLAB + cihazla henüz çalıştırılmadı). Betikler hazır, adımlar aşağıda.

---

## 0. Kurulum (bir kez)

```bash
git clone https://github.com/damla-elmali/sdr_fpga_fault_tolerant_dps.git
cd sdr_fpga_fault_tolerant_dps
python3 -m pip install -r requirements.txt     # numpy, scipy, matplotlib
sudo apt install ghdl yosys                    # VHDL simülasyonu ve kaynak ön tahmini (Linux / WSL)
```
USRP'ler **MATLAB** ile sürülür: MATLAB R2021a+, Communications Toolbox ve "Communications Toolbox Support Package for USRP Radio" (bkz. [08](docs/faz2/08_sdr_testleri.md)). MATLAB yoksa donanımsız kısımlar GNU Octave 7+ ile de çalışır. Vivado yalnızca bitstream ve kaynak raporu için gerekir.
Bütün Python betikleri `python/` klasöründen çalıştırılır: `cd python`.

## 1. Adım adım: önce oku, sonra çalıştır

Her adımda **önce belgeyi açın** (neden, nasıl, beklenen sonuç), **sonra komutu çalıştırın**, **sonra çıktıyı belgedeki beklenenle karşılaştırın**.

| # | Önce oku | Sonra çalıştır | Ne görmelisiniz | Süre |
|---|---|---|---|---|
| 0 | [00 Kod haritası](docs/faz2/00_kod_haritasi.md) | – | hangi dosya ne iş yapar | 10 dk |
| 1 | [01 Parametre seçimi](docs/faz2/01_parametre_secimi.md) | `python 01_parametre_calismasi.py` | span/sps/bit tabloları, `results/01_parametreler/` | 1 dk |
| 2 | (aynı) | `python 02_katsayi_uret.py` | `data/rrc_katsayilari.csv`, `hdl/src/fir_pkg.vhd` | 1 sn |
| 3 | [02 FIR-TMR mimarisi](docs/faz2/02_fir_tmr_mimarisi.md) | – (VHDL'i okuyun: `hdl/src/fir_core.vhd`) | boru hattı, I/Q aralama, oylayıcı | 20 dk |
| 4 | [05 VHDL ve testbench](docs/faz2/05_vhdl_ve_testbench.md) | `python 05_hdl_test_vektorleri.py` ardından `cd .. && bash hdl/scripts/run_sim.sh` | `TÜM TESTBENCH'LER BAŞARILI` | 1 dk |
| 5 | [03 Hata modeli matematiği](docs/faz2/03_hata_modeli_matematigi.md) | `python 03_bittrue_model_dogrulama.py` | `2640'i birebir eşleşti`, `GHDL: 0 fark`, iki grafik | 10 sn |
| 6 | [04 BPSK alıcı](docs/faz2/04_bpsk_alici.md) | `python 04_bpsk_zinciri_simulasyon.py` | BER eğrisi teoriye oturur | 30 sn |
| 7 | [06 Kaynak ve Vivado](docs/faz2/06_kaynak_ve_vivado.md) | `python 07_kaynak_tahmini.py` (Yosys) / Vivado: `vivado -mode batch -source hdl/vivado/ooc_synth.tcl` sonra `python 07b_vivado_rapor_oku.py` | TMR 99 DSP (%45), üst modül ~%39 LUT | 8 dk / 20 dk |
| 8 | [07 PC↔PYNQ bağlantısı](docs/faz2/07_pc_pynq_baglantisi.md) | `python 06_baglanti_testi.py` (kartsız) veya `--fpga tcp:192.168.2.99` | `7/7 GEÇTİ`, `SONUC: BASARILI` | 5 sn |
| 9 | [08 SDR testleri](docs/faz2/08_sdr_testleri.md) | kartsız: MATLAB'da `cd matlab/sdr` + `sdr_oz_test` (veya Python: `python sdr/sentetik_kayit.py` + `python sdr/analiz.py "../kayitlar/sentetik_*.npy"`). İki USRP ile: `uydu_a_verici` (Uydu A PC'si), `uydu_b_alici` (Uydu B PC'si), `sdr_analiz` | `ÖZ-SINAMA GEÇTİ`, kestirilen CFO/SCO/Eb/N0 = seçilen değerler | 25 sn |
| 10 | [09 Uçtan uca demo](docs/faz2/09_uctan_uca_demo.md) | `python 08_uctan_uca_demo.py` (+ `--onarim yok`, `--fpga tcp:…`, `--kayit …`) | V yolu temizle aynı BER, A yolu paket kaybediyor | 10 sn |
| 11 | [10 Gelişmiş deneyler](docs/faz2/10_gelismis_deneyler.md) | `python 10_lambda_taramasi.py` | onarımlı TMR ∝ λ², onarımsız TMR çöküyor | 1.5 dk |

**Hepsini sırayla tek seferde (kartsız):**
```bash
cd python
python 01_parametre_calismasi.py && python 02_katsayi_uret.py && python 05_hdl_test_vektorleri.py \
 && (cd .. && bash hdl/scripts/run_sim.sh) && python 03_bittrue_model_dogrulama.py \
 && python 04_bpsk_zinciri_simulasyon.py && python 06_baglanti_testi.py \
 && python sdr/sentetik_kayit.py && python sdr/analiz.py "../kayitlar/sentetik_adim*.npy" \
 && python 08_uctan_uca_demo.py && python 08_uctan_uca_demo.py --onarim yok && python 10_lambda_taramasi.py
```

## 2. Kartla ve SDR'lerle (donanım günü)

1. **Bitstream:** `vivado -mode batch -source hdl/vivado/build_overlay.tcl` → `pynq/overlay/fir_tmr.bit/.hwh` ([06](docs/faz2/06_kaynak_ve_vivado.md) bölüm 5).
2. **Kart:** `pynq/` klasörünü karta kopyalayın, `sudo python3 fir_tmr_driver.py` (kendi kendini test), sonra `sudo python3 pynq_server.py` ([07](docs/faz2/07_pc_pynq_baglantisi.md)).
3. **Bağlantı:** `python 06_baglanti_testi.py --fpga tcp:192.168.2.99` → 7/7.
4. **SDR adım 1–3 (MATLAB, iki ayrı USRP)** ve analiz ([08](docs/faz2/08_sdr_testleri.md)):
   ```matlab
   >> cd matlab/sdr
   >> sdr_kurulum_kontrol                                                   % her iki PC'de
   >> uydu_a_verici('Seri', '<A>', 'Kazanc', 40)                            % Uydu A PC'si
   >> uydu_b_alici('Adim', 1, 'Seri', '<B>', 'Kazanc', 20, 'Sure', 3)       % Uydu B PC'si
   >> sdr_analiz('adim1_<tarih_saat>')
   ```
   Adım 1: kablo + ≥30 dB zayıflatıcı. Adım 2: her USRP'de bir anten, 1–3 m. Adım 3: TX kazancı düşürülerek BER taraması.
5. **Demo:** `python 08_uctan_uca_demo.py --kayit ../kayitlar/adim2_<...> --fpga tcp:192.168.2.99` ([09](docs/faz2/09_uctan_uca_demo.md)). MATLAB'ın yazdığı kayıt doğrudan kullanılır.

## 3. Üretilen dosyalar (elle düzenlemeyin)

Aşağıdaki her dosya bir betiğin çıktısıdır. Betiği yeniden çalıştırınca üzerine yazılır. Elle yazılmış dosyalar (`docs/`, `python/`, `matlab/`, `hdl/src` (fir_pkg hariç), `hdl/tb`, `hdl/scripts`, `hdl/vivado`, `pynq/`) bu tabloda yoktur.

| Dosya / klasör | Üreten komut (`python/` içinden) | İçerik | Belge |
|---|---|---|---|
| `results/01_parametreler/A_isi_mer_dsp.csv/.png` | `01_parametre_calismasi.py` | α, sps, span → ISI-MER, söndürme bandı, DSP | 01 |
| `results/01_parametreler/B_katsayi_bitleri.csv`, `B_frekans_yaniti.png` | `01_parametre_calismasi.py` | katsayı bit genişliği etkisi | 01 |
| `results/01_parametreler/D_cfo_kaybi.png`, `CDE_ozet.csv` | `01_parametre_calismasi.py` | CFO kaybı, sabit nokta MER, ara değer MER | 01 |
| `data/rrc_katsayilari.csv`, `hdl/src/fir_pkg.vhd` | `02_katsayi_uret.py` | Q1.15 katsayılar, VHDL paketi | 01 |
| `data/tb/{hatasiz,tekil,poisson,axi}/` | `05_hdl_test_vektorleri.py` | testbench girdi + beklenen çıktı | 05 |
| `data/tb/d2_rtl/` | `03_bittrue_model_dogrulama.py` | seçilmiş hatalar için testbench vektörleri | 03 |
| `data/tb/*/actual_tmr.txt` | `bash hdl/scripts/run_sim.sh` | VHDL'in ürettiği çıktı (git'e eklenmez) | 05 |
| `results/03_hata_modeli/tum_tekil_hatalar.csv`, `tur_ozeti.csv` | `03_bittrue_model_dogrulama.py` | 2640 tekil hata: analitik = model, çıkış etkisi | 03 |
| `results/03_hata_modeli/etki_haritasi.png`, `analitik_model_rtl.png` | `03_bittrue_model_dogrulama.py` | yazmaç türüne göre etki; analitik = model = VHDL | 03 |
| `results/04_bpsk/ber_per.csv`, `ber.png`, `per.png` | `04_bpsk_zinciri_simulasyon.py` | BER/PER eğrileri | 04 |
| `results/06_baglanti/ozet.csv`, `aktarim_hizi.csv/.png` | `06_baglanti_testi.py` | bağlantı testleri T1–T7 | 07 |
| `results/07_kaynak/tahmin.csv/.png` | `07_kaynak_tahmini.py` | Yosys kaynak tahmini | 06 |
| `results/07_kaynak/vivado.csv` | `07b_vivado_rapor_oku.py` (Vivado'dan sonra) | Vivado kaynak ve zamanlama | 06 |
| `hdl/vivado/out/` | `ooc_synth.tcl`, `build_overlay.tcl` | Vivado raporları ve proje (git'e eklenmez) | 06 |
| `pynq/overlay/fir_tmr.bit/.hwh` | `build_overlay.tcl` | PYNQ overlay | 06, 07 |
| `kayitlar/*.npy/.json` | MATLAB `uydu_b_alici.m`, `sentetik_kayit.m`; Python `sdr/sentetik_kayit.py` | ham SDR kayıtları (git'e eklenmez) | 08 |
| `kayitlar/verici_<tarih>.json` | MATLAB `uydu_a_verici.m` | vericinin iz kaydı: ayarlar + gönderilen çerçeveler | 08 |
| `results/08_sdr/<kayıt>/` + `results/08_sdr/ozet.csv` | `sdr/analiz.py` | spektrum, takımyıldız, göz, senkron; kayıt başına ölçümler (MF: model veya gerçek FPGA) | 08 |
| `results/08_sdr_matlab/<kayıt>/`, `ozet.csv`, `ber_olcum.png` | MATLAB `sdr_analiz.m` | aynı ölçümler MATLAB'da + ölçülen BER – Eb/N0 grafiği | 08 |
| `results/09_demo/<etiket>/` | `08_uctan_uca_demo.py` | uçtan uca demo: ozet.csv/json, sensor.png, blok_hatalari.png | 09 |
| `results/10_lambda/` | `10_lambda_taramasi.py` | λ taraması | 10 |

Grafiklerde renk anlamları her yerde aynıdır: **mavi** = gönderilen / teori / referans, **turuncu** = korumasız (A), **aqua** = TMR (V), **sarı** = ek seri.

## 4. Faz 1 belgeleri (mimarinin gerekçesi)

| Dosya | İçerik |
|---|---|
| [docs/faz1/01_ara_rapor_degerlendirmesi.md](docs/faz1/01_ara_rapor_degerlendirmesi.md) | Ara raporun değerlendirmesi |
| [docs/faz1/02_senaryo_karsilastirmasi.md](docs/faz1/02_senaryo_karsilastirmasi.md) | 4 senaryo + 3 veri türü |
| [docs/faz1/03_bpsk_ve_fir_ayrimi.md](docs/faz1/03_bpsk_ve_fir_ayrimi.md) | BPSK ve FIR'ın rolleri |
| [docs/faz1/04_tmr_ve_hata_enjeksiyonu.md](docs/faz1/04_tmr_ve_hata_enjeksiyonu.md) | TMR ve hata enjeksiyonu kavramları |
| [docs/faz1/05_onerilen_mimari.md](docs/faz1/05_onerilen_mimari.md) | Onaylanan mimari |
| [docs/faz1/06_ara_rapor_tutarliligi.md](docs/faz1/06_ara_rapor_tutarliligi.md) | Ara raporla tutarlılık |
| [docs/faz1/07_juri_sunumu_rehberi.md](docs/faz1/07_juri_sunumu_rehberi.md) | Jüri sunumu rehberi |
| [docs/faz1/08_karar_listesi.md](docs/faz1/08_karar_listesi.md) | Kararlar K1–K19 |
| [docs/faz1/09_faz2_yol_haritasi.md](docs/faz1/09_faz2_yol_haritasi.md) | Faz 2 yol haritası |

Referanslar: [ara rapor](docs/referans/K4T8_Tasarim_Projesi_Ara_Raporu.pdf), [sonuç raporu şablonu](docs/referans/ytu-ehm-tasarim-projesi-sonuc-raporu-sablonu.docx).
