"""
08_uctan_uca_demo.py -- UÇTAN UCA DEMO: sensör -> BPSK TX -> kanal/SDR -> FPGA (TMR + hata enjeksiyonu)
-> BPSK RX -> sensör verisi. Korumasız (A) ve TMR'li (V) yollar aynı anda karşılaştırılır.

Çalıştır:
  cd python
  python 08_uctan_uca_demo.py                                   # sentetik kanal, sahte kart (her yerde çalışır)
  python 08_uctan_uca_demo.py --fpga tcp:192.168.2.99           # gerçek PYNQ-Z1
  python 08_uctan_uca_demo.py --kayit ../kayitlar/adim4_...     # gerçek SDR kaydı (adim3_4_rx.py ile alınmış)
  python 08_uctan_uca_demo.py --lam 5e-8 --onarim yok           # daha yoğun radyasyon, katsayı onarımı kapalı
Üretir:  results/09_demo/<etiket>/ozet.csv, sensor.png, blok_hatalari.png, ozet.json
Açıklama: docs/faz2/09_uctan_uca_demo.md

Akış:
  1. Kaynak: (a) sentetik: 300 farklı sensör paketi (bir yörünge) -> RRC BPSK -> kanal (Eb/N0, CFO, SCO)
             (b) --kayit: gerçek USRP kaydı (verici 16 paketlik deseni tekrarlar)
  2. int16 I/Q'ya ölçekleme, 65536 kelimelik bloklar (64 kelime örtüşmeli)
  3. FPGA'da HER BLOK İÇİN: (isteğe bağlı) katsayı onarımı -> yeni Poisson hata çizelgesi -> işleme
     Çıkış: V (oylayıcı = TMR'li sistem), A (tek modül = korumasız sistem), B, C
  4. Ayrıca hatasız bir geçiş (inj kapalı): "temiz" referans çıkış
  5. Alıcı V, A ve temiz çıkış üzerinde ayrı ayrı çalışır -> paketler -> CRC -> sensör verisi
  6. Karşılaştırma: kelime düzeyinde (FPGA çıkışı temizden farklı mı?) ve paket düzeyinde (CRC, BER)
  Gerçek kartta (--fpga tcp:...) aynı çizelgeler yerel bit-doğru modele de verilir ve sonuçların
  birebir aynı olduğu kontrol edilir.

λ (--lam) hızlandırılmış SEU olasılığıdır: BİT başına, ÖRNEK başına. Modül başına blok başına
beklenen olay = λ x 2640 bit x 65536 kelime ~ λ x 1.73e8  (λ = 5e-9 -> ~0.9 olay/blok/modül).
TMR'nin yanıldığı durum: AYNI blok içinde İKİ modülde birden etkin hata (özellikle süreğen katsayı
hatası). Bu yüzden onarım aralığı (blok) ile λ'nın çarpımı küçük olmalıdır; λ'yı 2e-8'e çıkarıp deneyin.
Gerçek yörüngedeki oran bundan ~10^10 kat küçüktür; amaç kısa sürede istatistik toplamaktır.
"""
import argparse
import csv
import json
import os
import sys

import numpy as np

from sdrtmr import params as P
from sdrtmr import tx, channel, rx, sensor, faults as FL
from sdrtmr.link import open_fpga, ModelBackend
from sdrtmr.plotting import plt, outdir, save, BLUE, ORANGE, AQUA, TEXT2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "sdr"))

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--fpga", default="mock")
ap.add_argument("--kayit", default=None, help="gerçek SDR kaydı (yoksa sentetik kanal)")
ap.add_argument("--ebn0", type=float, default=10.0, help="sentetik kanal Eb/N0 [dB]")
ap.add_argument("--cfo", type=float, default=6000.0)
ap.add_argument("--sco", type=float, default=2.0)
ap.add_argument("--paket", type=int, default=300, help="sentetik kaynakta paket sayısı")
ap.add_argument("--lam", type=float, default=5e-9, help="SEU olasılığı / bit / örnek")
ap.add_argument("--onarim", choices=["blok", "yok"], default="blok",
                help="blok: her bloktan önce katsayıları yeniden yükle (scrubbing); yok: hiç onarma")
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--etiket", default=None)
a = ap.parse_args()

rng = np.random.default_rng(a.seed)

# 1) Kaynak -------------------------------------------------------------------------------------
if a.kayit:
    from ortak import load_capture, tx_waveform
    from analiz import to_int16
    iq, meta, base = load_capture(a.kayit)
    i16, q16 = to_int16(iq)
    _, tx_frames = tx_waveform(meta.get("tx_n_frames", 16), meta.get("tx_seed", 2026))
    _, tx_data, tx_payloads = tx.make_sensor_frames(meta.get("tx_n_frames", 16), seed=meta.get("tx_seed", 2026))
    src = f"kayıt {os.path.basename(base)}"
else:
    tx_frames, tx_data, tx_payloads = tx.make_sensor_frames(a.paket, seed=a.seed)
    wf, _ = tx.build_burst_waveform(tx_frames)
    i16, q16 = channel.apply(wf, ebn0_db=a.ebn0, cfo_hz=a.cfo, phase=1.1, delay_samples=0.6, sco_ppm=a.sco,
                             n_symbols=len(tx_frames) * len(tx_frames[0]), rng=rng)
    src = f"sentetik: {a.paket} paket, Eb/N0 {a.ebn0} dB, CFO {a.cfo:.0f} Hz, SCO {a.sco} ppm"
tag = a.etiket or f"lam{a.lam:.0e}_onarim-{a.onarim}".replace("+", "")
OUT = outdir(os.path.join("09_demo", tag))
print(f"Kaynak: {src}\nFPGA: {a.fpga}, λ = {a.lam:g}, onarım: {a.onarim}")

x = np.empty(2 * len(i16), dtype=np.int16)
x[0::2], x[1::2] = i16, q16

# 2-4) FPGA -------------------------------------------------------------------------------------
fpga = open_fpga(a.fpga)
check = ModelBackend() if not a.fpga.startswith("mock") else None
OVL, BLK = 2 * (P.N_TAPS - 1), P.BLOCK_SAMPLES
step = BLK - OVL


def blocks():
    s = 0
    while s < len(x):
        lo = max(0, s - OVL)
        yield s, lo, x[lo:s + step]
        s += step


def run_all(dev, scheds, inj):
    outs, cnts = [], []
    dev.coef_reset()
    for (s, lo, seg), sch in zip(blocks(), scheds):
        if inj and a.onarim == "blok":
            dev.coef_reset()
        dev.load_schedule(sch)
        o, c = dev.run(seg, inj=inj)
        outs.append(o[s - lo:])
        cnts.append(c)
    return np.concatenate(outs, axis=0)[:len(x)], cnts


scheds = []
for s, lo, seg in blocks():
    sch, _ = FL.poisson_schedule(len(seg), a.lam, rng)
    scheds.append(FL.validate(sch))
empty = [{} for _ in scheds]
clean, _ = run_all(fpga, empty, inj=False)
faulty, cnts = run_all(fpga, scheds, inj=True)
fpga.coef_reset()
if check is not None:
    c_clean, _ = run_all(check, empty, inj=False)
    c_faulty, c_cnts = run_all(check, scheds, inj=True)
    same = np.array_equal(c_clean, clean) and np.array_equal(c_faulty, faulty) and c_cnts == cnts
    print(f"Donanım == bit-doğru model: {'EVET' if same else 'HAYIR !!!'}")
fpga.close()

# 5) Alıcı ---------------------------------------------------------------------------------------
paths = {"temiz (hatasız FPGA)": clean[:, 0], "A (korumasız)": faulty[:, 1], "V (TMR)": faulty[:, 0]}
rx_res, rows = {}, []
for name, y in paths.items():
    fr, _ = rx.receive_long(y[0::2].astype(float), y[1::2].astype(float))
    sc = rx.score(fr, tx_frames)
    rx_res[name] = fr
    d = np.abs(y.astype(np.int64) - clean[:, 0].astype(np.int64))
    rows.append({"yol": name, "hatali_kelime": int(np.sum(d > 0)),
                 "buyuk_hatali_kelime": int(np.sum(d >= 256)), "kelime": len(y),
                 "cerceve_bulunan": sc["frames_rx"], "crc_dogru": sc["crc_ok"],
                 "cerceve_beklenen": len(tx_frames) if not a.kayit else sc["frames_rx"],
                 "bit_hatasi": sc["bit_errors"], "bit": sc["bits"],
                 "ber": sc["bit_errors"] / max(sc["bits"], 1)})
fired = np.sum([c["fired"] for c in cnts], axis=0)
mm = np.sum([c["mm"] for c in cnts], axis=0)
triple = int(np.sum([c["triple"] for c in cnts]))
print(f"Ateşlenen hata (A, B, C): {fired.tolist()},  uyuşmazlık sayaçları: {mm.tolist()},  üçlü fark: {triple}")
print(f"{'yol':22s} {'hatalı kelime':>14s} {'|Δ|>=256':>9s} {'CRC doğru':>10s} {'BER':>10s}")
for r in rows:
    print(f"{r['yol']:22s} {r['hatali_kelime']:>14d} {r['buyuk_hatali_kelime']:>9d} "
          f"{r['crc_dogru']:>5d}/{r['cerceve_beklenen']:<4d} {r['ber']:>10.2e}")

with open(os.path.join(OUT, "ozet.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
with open(os.path.join(OUT, "ozet.json"), "w", encoding="utf-8") as fh:
    json.dump({"kaynak": src, "fpga": a.fpga, "lam": a.lam, "onarim": a.onarim, "bloklar": len(cnts),
               "atesl_hata": fired.tolist(), "mm": mm.tolist(), "uclu_fark": triple, "yollar": rows},
              fh, indent=2, ensure_ascii=False)
print("  yazıldı:", os.path.relpath(os.path.join(OUT, "ozet.csv"), os.path.dirname(OUT)))

# 6) Grafikler -----------------------------------------------------------------------------------
# 6a) Sensör verisi: gönderilen eğri + TMR yolundan alınan (CRC doğru) kayıtlar; altta paket durumu
recs = sensor.RECORDS_PER_PACKET
n_pk = len(tx_payloads)
got = {}
for name in ("A (korumasız)", "V (TMR)"):
    got[name] = {}
    for f in rx_res[name]:
        if f["crc_ok"]:
            got[name][f["seq"] % n_pk] = sensor.from_payload(f["payload"])
fig, axs = plt.subplots(3, 1, figsize=(10, 6.6), sharex=True, gridspec_kw={"height_ratios": [3, 3, 1.3]})
for ax, fi, lab in ((axs[0], 0, "doz hızı [µGy/h x10]"), (axs[1], 1, "sıcaklık [0.01 °C]")):
    ax.plot(np.arange(n_pk * recs) / recs, np.asarray(tx_data, dtype=np.int64)[:n_pk * recs, fi], color=BLUE,
            lw=1.2, label="gönderilen")
    g = got["V (TMR)"]
    xs = [s_ + k / recs for s_ in sorted(g) for k in range(recs)]
    ys = [g[s_][k, fi] for s_ in sorted(g) for k in range(recs)]
    ax.plot(xs, ys, ".", ms=2.5, color=AQUA, label="alınan, V (TMR), CRC doğru")
    ax.set_ylabel(lab)
axs[0].legend(fontsize=8, loc="upper left")
for row, (name, col) in enumerate((("A (korumasız)", ORANGE), ("V (TMR)", AQUA))):
    ok = np.array([k in got[name] for k in range(n_pk)])
    axs[2].plot(np.where(ok)[0], np.full(ok.sum(), row), "|", ms=7, color=col)
    axs[2].plot(np.where(~ok)[0], np.full((~ok).sum(), row), "x", ms=6, color="#ec4647")
    axs[2].text(n_pk + 2, row, f"{ok.sum()}/{n_pk}", va="center", fontsize=8, color=TEXT2)
axs[2].set_yticks([0, 1], ["A", "V"])
axs[2].set_ylim(-0.6, 1.6)
axs[2].grid(False)
axs[2].set_xlabel("paket numarası   (alt şerit: | alındı, x kayıp/CRC hatalı)")
fig.suptitle(f"Uçtan uca sensör verisi, λ = {a.lam:g}, onarım: {a.onarim}  "
             f"({'gerçek kart' if check else 'bit-doğru model'})")
save(fig, os.path.join(OUT, "sensor.png"))

# 6b) Blok bazında hatalı kelime: A ve V
nb = len(cnts)
wa, wv = [], []
for (s, lo, seg) in blocks():
    e = min(len(x), s + step)
    wa.append(int(np.sum(faulty[s:e, 1] != clean[s:e, 0])))
    wv.append(int(np.sum(faulty[s:e, 0] != clean[s:e, 0])))
fig, ax = plt.subplots(figsize=(8, 3.6))
b = np.arange(nb)
ax.bar(b - 0.2, np.maximum(wa, 0.8), width=0.38, color=ORANGE, label="A (korumasız)")
ax.bar(b + 0.2, np.maximum(wv, 0.8), width=0.38, color=AQUA, label="V (TMR)")
ax.set_yscale("log")
ax.set_ylim(0.7, max(10, 2 * max(wa + wv)))
ax.set_xlabel("blok (65536 kelime = 32768 I/Q örneği = 32.8 ms)")
ax.set_ylabel("hatalı çıkış kelimesi")
ax.set_title(f"Blok başına hatalı kelime (0 değerler 0.8'de gösterildi); ateşlenen hata A/B/C = {fired.tolist()}",
             fontsize=9)
ax.legend(fontsize=8)
save(fig, os.path.join(OUT, "blok_hatalari.png"))
