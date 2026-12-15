# 09 — Faz 2 Yol Haritası (Onaydan Sonra Yapılacaklar)

> **Bu dosya ne için?** Onay verdikten sonra hangi kodların, hangi sırayla, hangi klasörde
> yazılacağını ve Aralık sunumuna kadar **kesin yetişmesi gerekenleri** gösterir. Burada henüz kod
> yok; sadece plan.
>
> **Önce:** [08_karar_listesi.md](08_karar_listesi.md)

---

## 1. Aralık sunumu için "kesin olmalı" listesi

Ara rapordaki Gantt'a ve kaymış başarı ölçütleri tablosunun literal okumasına göre (01 §3.1, §4):

| # | Teslim | İP | Kanıt |
|---|---|---|---|
| A1 | Python bit-true FIR referans modeli + test dizileri + referans çıktılar | İP1 | `results/` altında CSV + grafik |
| A2 | Kesinleşmiş mimari belge (bu Faz 1 belgelerinin onaylı hâli) | İP2 | `docs/` |
| A3 | SDR adım 1–4 betikleri ve analizleri (spektrum, konstelasyon, göz, BER) | İP3 | `results/sdr_adim*/` |
| A4 | Tek FIR VHDL + testbench, Python ile bit-exact | İP4 | Simülasyon log'u + karşılaştırma CSV |
| A5 | TMR sarmalayıcı (3 kopya + oylayıcı + uyuşmazlık) VHDL + testbench, tek kopyaya hata → maskeleme | İP4 | Simülasyon dalga biçimi + CSV |
| A6 | PC ↔ PYNQ kayıtlı veri aktarım denemesi (geri döngü, SHA-256 eşleşmesi) | erken İP6 | Terminal çıktısı + hız ölçümü |
| A7 (hedef) | Tek FIR (veya TMR) kart üzerinde, PC'den gelen veriyle | İP4/İP6 | FPGA çıkışı = Python |

A1–A6 zorunlu, A7 güçlü bir artı.

## 2. Planlanan klasör yapısı

```
sdr_fpga_fault_tolerant_dps/
├── README.md                  ← ANA REHBER: adım adım "şu md'yi aç, şu kodu çalıştır"
├── docs/
│   ├── faz1/                  ← bu belgeler (mimari kararlar)
│   ├── faz2/                  ← her kod klasörünün "neden ve nasıl" açıklamaları
│   └── referans/              ← ara rapor, sonuç raporu şablonu
├── python/
│   ├── model/                 ← bit-true FIR, TMR ve hata modeli (referans)
│   ├── comms/                 ← BPSK TX/RX, paketleyici, CRC, senkronizasyon
│   ├── sdr/                   ← UHD ile adım 1–4 betikleri
│   ├── link/                  ← PC ↔ PYNQ TCP istemcisi
│   └── analysis/              ← grafik ve CSV üreten betikler
├── pynq/                      ← kartta çalışan Python (TCP sunucu, DMA, overlay sürücüsü) + notebook
├── hdl/
│   ├── src/                   ← fir_core.vhd, majority_voter.vhd, fir_tmr.vhd, fault_injector.vhd, AXI sarmalayıcılar
│   ├── tb/                    ← testbench'ler (dosyadan vektör okuyan, karşılaştıran)
│   └── vivado/                ← blok tasarım TCL betiği, kısıtlar, build betiği
├── data/                      ← örnek IQ kayıtları, hata çizelgeleri (küçük örnekler)
└── results/                   ← ÜRETİLEN çıktılar (grafik, CSV) — her birinin hangi betikten geldiği README'de
```

**Kural:** `results/` altındaki her dosyanın hangi betik ve hangi komutla üretildiği ana README'deki
tabloda yazacak; üretilen dosyalar ile elle yazılan dosyalar asla karışmayacak.

## 3. Sıra (bağımlılık sırasına göre)

| Hafta | İş | Çıktı |
|---|---|---|
| 1 | `python/model`: bit-true FIR + RRC katsayı üretimi + hata modeli; analitik vs model grafiği | A1, D2'nin Python kısmı |
| 1 | `python/comms`: BPSK TX/RX (önce tamamen simülasyonda, AWGN + CFO) | BER vs Eb/N0 simülasyon eğrisi |
| 1–2 | `python/sdr`: adım 1–4 betikleri (sizin donanımınızda çalıştırılacak) | A3 |
| 2 | `hdl/src` + `hdl/tb`: fir_core, voter, fir_tmr, fault_injector + testbench (GHDL'de otomatik) | A4, A5 |
| 2 | `python/link` + `pynq/`: TCP + DMA geri döngü | A6 |
| 3 | Vivado blok tasarımı + overlay + kartta FIR | A7 |
| Ocak+ | Hata kampanyası D3–D6, uçtan uca | Bitirme dönemi |

> **Not:** Bulut ortamımda SDR ve PYNQ donanımı yok. Python modelleri, BPSK simülasyonu ve VHDL
> testbench'leri (GHDL ile) burada **çalıştırılıp sonuçları üretilerek** teslim edilecek.
> Donanım gerektiren betikler (UHD, PYNQ) sizin bilgisayarınızda çalıştırılacak; her biri için
> beklenen çıktı ve hata ayıklama ipuçları yazılacak. Vivado sentezi de sizin bilgisayarınızda
> yapılacak (TCL betiği ile tek komut).

## 4. Her kod dosyası için açıklama standardı

Her kod dosyasının `docs/faz2/` altında karşılığı olacak ve şu soruları cevaplayacak:

1. **Bu dosya ne yapıyor?** (bir paragraf)
2. **Neden var / neden bu şekilde?** (alternatifleri ve neden seçilmediklerini)
3. **Girdi ve çıktı** (dosya biçimi, birimler, bit genişlikleri)
4. **Nasıl çalıştırılır?** (tam komut)
5. **Beklenen çıktı** (ekran/grafik/CSV ve "doğru çalıştığını nasıl anlarım")
6. **Jüri sorarsa** (bu dosyayla ilgili olası soru ve cevap)
