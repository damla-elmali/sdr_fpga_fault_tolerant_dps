# 07 · PC ↔ PYNQ-Z1 bağlantısı: TCP sunucusu, DMA sürücüsü, sahte kart

**Dosyalar:** `pynq/link_protocol.py`, `pynq/fir_tmr_driver.py`, `pynq/pynq_server.py`, `python/sdrtmr/link.py`, test: `python/06_baglanti_testi.py`.

## 1. Neden bu yapı?

```
 RX-PC (Python)                               PYNQ-Z1
 ┌──────────────────────────┐   Ethernet    ┌──────────────────────────────────────┐
 │ 08_uctan_uca_demo.py     │   TCP 5555    │ PS (ARM, Linux): pynq_server.py       │
 │   open_fpga("tcp:IP") ───┼──────────────►│   FirTmrHardware (fir_tmr_driver.py)  │
 │   .load_schedule(...)    │  JSON + int16 │     AXI-Lite: yazmaçlar, çizelge      │
 │   .run(x, inj=True)  ◄───┼───────────────┤     AXI DMA: DDR ↔ PL akışı           │
 └──────────────────────────┘ (n,4) int16   │ PL: fir_tmr_axi (TMR FIR)             │
                                            └──────────────────────────────────────┘
```

- **Ağır iş PC'de:** SDR kaydı, alıcı algoritmaları, grafikler. Kartta yalnızca "bu bloğu FPGA'dan geçir" işi var.
- **Tek arayüz:** Bütün PC betikleri `open_fpga(...)` ile aynı nesneyi alır. `"mock"` → bit-doğru Python modeli (`ModelBackend`), `"tcp:IP"` → gerçek kart. Kart gelmeden bütün yazılım yazılıp test edildi. Kart gelince aynı komutlar `--fpga tcp:…` ile çalışır.
- **Sahte sunucu:** `pynq_server.py --mock` PC'de çalışır, aynı protokolü kullanır. Böylece TCP katmanı da kartsız sınanır.

## 2. Protokol (`link_protocol.py`, iki tarafta aynı dosya)

Her mesaj: `[4 bayt başlık uzunluğu, big-endian] [JSON başlık] [ikili yük, başlıktaki nbytes kadar]`.

| Komut | Başlık | Yük | Cevap |
|---|---|---|---|
| `info` | – | – | `{"info": {n_taps, n_ch, tmr, inj, version, backend}}` |
| `echo` | – | rastgele bayt | aynı bayt (bağlantı testi) |
| `load_schedule` | `{"schedule": {"A": [[t0, hedef, indeks, bit], …], …}}` | – | ok |
| `set_coefs` | `{"coefs": […33…], "mask": 7}` | – | ok |
| `coef_reset` | – | – | ok (onarım) |
| `run` | `{"inj": true}` | int16 LE, I/Q aralanmış | `{"counters": {...}}` + int16 (n, 4) = V, A, B, C |

**Donanım anlambilimi** (model de birebir taklit eder):
- Her `run` başında CLEAR: boru hattı, örnek sayacı, çizelge işaretçileri, sayaçlar sıfırlanır. Çizelgedeki **t0 her bloğun başına görelidir** ve yüklü çizelge her `run`'da yeniden ateşlenir.
- Katsayılar CLEAR ile **sıfırlanmaz**: süreğen katsayı hatası `coef_reset` gelene kadar sonraki bloklarda da sürer (gerçek SEU davranışı).
- Akışın sonuna 10 sıfır eklenir, çıkışın ilk 9 kelimesi atılır: out[n] ↔ x[n].
- Uzun kayıtlar 65 536 kelimelik bloklara, **64 kelime örtüşmeli** bölünür (overlap-save). Her bloğun ilk 64 çıkışı atılır. Böylece blok sınırları sonucu değiştirmez (T7).

## 3. Kurulum (bir kez)

**Kart:**
1. PYNQ-Z1'e PYNQ imajını yazın (SD kart), kartı PC'ye doğrudan Ethernet kablosuyla bağlayın. Kartın varsayılan IP'si **192.168.2.99**.
2. PC'nin Ethernet arayüzüne sabit IP verin: 192.168.2.1 / 255.255.255.0.
3. `hdl/vivado/build_overlay.tcl` ile üretilen `fir_tmr.bit` ve `fir_tmr.hwh`'ı `pynq/overlay/` altına koyun (06, bölüm 5).
4. `pynq/` klasörünü karta kopyalayın:
   ```bash
   scp -r pynq xilinx@192.168.2.99:/home/xilinx/sdrtmr     # parola: xilinx
   ```
   (Alternatif: tarayıcıda http://192.168.2.99:9090, Jupyter'den yükleyin.)

**Kartta sunucuyu başlatın** (SSH veya Jupyter terminali):
```bash
cd /home/xilinx/sdrtmr
sudo python3 fir_tmr_driver.py     # önce kendi kendini test: INFO ve dürtü yanıtı
sudo python3 pynq_server.py        # 0.0.0.0:5555 dinler
```
Beklenen: `INFO: {'n_taps': 33, 'n_ch': 2, 'tmr': True, 'inj': True, ...}` ve dürtü yanıtında 33 katsayı (11, 73, 53, −53, …).

## 4. Bağlantı testi (`06_baglanti_testi.py`)

```bash
cd python
python 06_baglanti_testi.py                          # kartsız: sahte sunucu kendiliğinden başlar
python 06_baglanti_testi.py --fpga tcp:192.168.2.99  # gerçek kart
```

| Test | Ne yapar | Geçme ölçütü |
|---|---|---|
| T1 bilgi | INFO okur | 33 tap, 2 kanal, TMR ve enjeksiyon var |
| T2 yankı | 1 kB…4 MB rastgele veri gidip gelir | SHA-256 aynı. Hız grafiği `aktarim_hizi.png` |
| T3 dürtü | I'ya dürtü | I çıkışı = katsayılar, Q = 0 (kanallar karışmıyor, gecikme 9) |
| T4 bit-doğru | gerçekçi BPSK bloğu, hatasız | 4 çıkışın hepsi modelle **bit bit** aynı, sayaçlar aynı |
| T5 enjeksiyon | bilinen tekil çizelge | V, A, B, C ve 8 sayaç modelle aynı |
| T6 süreğenlik | aynı blok, enjeksiyon kapalı; sonra `coef_reset` | katsayı hatası sürer; onarımdan sonra mm = [0, 0, 0] |
| T7 bloklama | 150 paketlik kayıt, 14 blok | parçalı işleme = tek parça işleme; uçtan uca hız |

Kartsız çalıştırmanın sonucu (`results/06_baglanti/ozet.csv`): **7/7 GEÇTİ**. Yerel yankı hızı ~700 MB/s (aynı makine). Gerçek kartta beklenen: Gigabit Ethernet ~50–100 MB/s. Gerçek zaman eşiği 1 MS/s × 4 B × 2 yön = 8 MB/s.

**T5'teki "A = 20 228, V = 18 960 hatalı kelime" neden büyük?** Tekil çizelgede A'ya 2600'de, B'ye 3200'de **katsayı** hatası verilir. 3200'den sonra iki modül birden süreğen hatalıdır ve oylayıcı yanılır. Bu, testin bilerek gösterdiği **TMR sınırıdır** (03 bölüm 6). T6, onarımın bunu temizlediğini gösterir.

## 5. Sorun giderme
| Belirti | Olası neden |
|---|---|
| `ConnectionRefusedError` | sunucu çalışmıyor, IP yanlış, PC'nin IP'si 192.168.2.x değil |
| `Overlay` hatası | .bit/.hwh adları farklı veya PYNQ sürümü ile Vivado sürümü uyumsuz (Faz 1 K11) |
| DMA `wait()` takılıyor | blok tasarımda tlast bağlı değil; `build_overlay.tcl`'deki AXIS bağlantılarını kontrol edin |
| T4'te fark var | `fir_pkg.vhd` ile `params.py` uyumsuz (02'yi yeniden çalıştırıp bitstream'i yeniden üretin) |

## 6. Jüri soruları
- **"FPGA'ya veri nasıl gidiyor?"** PC → TCP → ARM'deki Python → DDR tamponu → AXI DMA → PL (AXI-Stream) → DMA → DDR → TCP → PC.
- **"Gerçek zamanlı mı?"** Demo kayıt tabanlıdır (önce kayıt, sonra işleme). 1 MS/s gerçek zamanlı akış için gereken 8 MB/s, Gigabit Ethernet ve DMA kapasitesinin altında. Ama Python sunucusunun gecikmesi garanti edilmez. Gerçek zaman, gelecek çalışma olarak tartışılabilir.
- **"Kartın doğru çalıştığını nasıl biliyorsunuz?"** T4–T6: kartın çıkışı, VHDL'in ve analitik modelin doğrulandığı Python modeliyle her kelimede aynı.
