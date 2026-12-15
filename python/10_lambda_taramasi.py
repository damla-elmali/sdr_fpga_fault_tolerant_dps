"""
10_lambda_taramasi.py -- GELİŞMİŞ DENEY: SEU oranı (λ) taraması, TMR ve katsayı onarımının etkisi.

Çalıştır:  cd python && python 10_lambda_taramasi.py            (~2 dk, sahte kart; --fpga tcp:IP ile kartta)
Üretir:    results/10_lambda/tarama.csv, kelime_hatasi.png, per.png
Açıklama:  docs/faz2/10_gelismis_deneyler.md

Soru: Radyasyon yoğunluğu arttıkça korumasız ve TMR'li sistem nasıl bozulur? Katsayı onarımı
(scrubbing: her 32.8 ms'lik blok öncesi katsayıların yeniden yüklenmesi) ne kazandırır?

Beklenen (teori): küçük λ'da
   korumasız hata olasılığı  ~ k1 * λ        (tek bir modülde tek hata yeter)        -> log-log eğim 1
   TMR hata olasılığı        ~ k2 * λ^2      (aynı onarım aralığında İKİ modülde hata) -> log-log eğim 2
Onarım yoksa süreğen katsayı hataları birikir: TMR ancak ilk iki modül bozulana kadar korur.
"""
import argparse
import csv
import os

import numpy as np

from sdrtmr import params as P
from sdrtmr import tx, channel, rx, faults as FL
from sdrtmr.link import open_fpga
from sdrtmr.plotting import plt, outdir, save, ORANGE, AQUA, TEXT2

ap = argparse.ArgumentParser()
ap.add_argument("--fpga", default="mock")
ap.add_argument("--paket", type=int, default=100)
a = ap.parse_args()
OUT = outdir("10_lambda")
LAMS = np.logspace(-9.5, -7, 6)
MIN_EVENTS, MAX_REP = 12, 40         # düşük λ'da istatistik için tekrar sayısı (aşağıya bakın)
rng0 = np.random.default_rng(3)

frames, _, _ = tx.make_sensor_frames(a.paket, seed=3)
wf, _ = tx.build_burst_waveform(frames)
i16, q16 = channel.apply(wf, ebn0_db=10, cfo_hz=6000, sco_ppm=2, n_symbols=len(frames) * len(frames[0]),
                         rng=rng0)
x = np.empty(2 * len(i16), dtype=np.int16)
x[0::2], x[1::2] = i16, q16
OVL, step = 2 * (P.N_TAPS - 1), P.BLOCK_SAMPLES - 2 * (P.N_TAPS - 1)
fpga = open_fpga(a.fpga)


def run(lam, repair, rng, inj=True):
    outs, s = [], 0
    fpga.coef_reset()
    while s < len(x):
        lo = max(0, s - OVL)
        seg = x[lo:s + step]
        if repair:
            fpga.coef_reset()
        sch, _ = FL.poisson_schedule(len(seg), lam, rng)
        fpga.load_schedule(FL.validate(sch) if inj else {})
        o, _ = fpga.run(seg, inj=inj)
        outs.append(o[s - lo:])
        s += step
    return np.concatenate(outs)[:len(x)]


clean = run(0, True, rng0, inj=False)[:, 0].astype(np.int64)
fr0, _ = rx.receive_long(clean[0::2].astype(float), clean[1::2].astype(float))
per_clean = 1 - rx.score(fr0, frames)["crc_ok"] / len(frames)
print(f"Hatasız FPGA çıkışında PER = {per_clean:.3f} (kanal gürültüsünden)")
rows = []
for lam in LAMS:
    for repair in (True, False):
        # Korumasız yolun hatasına en çok SÜREĞEN, YÜKSEK bitli (b >= 11) katsayı hataları katkı yapar
        # (blok sonuna kadar her çıkışı bozarlar). Bunlar bütün olayların yalnız ~%6'sıdır; istatistik
        # için bir modülde bu türden en az MIN_EVENTS olay görülecek kadar tekrar yapılır.
        ev = lam * P.N_TAPS * 5 * len(x)
        nrep = int(np.clip(np.ceil(MIN_EVENTS / ev), 1, MAX_REP))
        acc = {"A": [0.0, 0.0], "V": [0.0, 0.0]}
        for rep in range(nrep):
            o = run(lam, repair, np.random.default_rng(int(lam * 1e12) * 100 + 2 * rep + repair))
            for col, path in ((1, "A"), (0, "V")):
                y = o[:, col].astype(np.int64)
                big = float(np.mean(np.abs(y - clean) >= 256))
                per = per_clean
                if big > 0:                          # büyük hata yoksa alıcı sonucu temizle aynıdır
                    fr, _ = rx.receive_long(y[0::2].astype(float), y[1::2].astype(float))
                    per = 1 - rx.score(fr, frames)["crc_ok"] / len(frames)
                acc[path][0] += big / nrep
                acc[path][1] += per / nrep
        for path in ("A", "V"):
            rows.append({"lam": lam, "onarim": "blok" if repair else "yok", "yol": path, "tekrar": nrep,
                         "buyuk_kelime_hatasi_orani": acc[path][0], "per": acc[path][1]})
            print(f"  λ={lam:.1e} onarım={'blok' if repair else 'yok':4s} {path} ({nrep} tekrar): "
                  f"|Δ|>=256 oranı {acc[path][0]:.2e}, PER {acc[path][1]:.3f}", flush=True)
fpga.close()

with open(os.path.join(OUT, "tarama.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print("  yazıldı: results/10_lambda/tarama.csv")

STY = {("A", "blok"): (ORANGE, "-", "o", "korumasız, onarımlı"),
       ("A", "yok"): (ORANGE, "--", "s", "korumasız, onarımsız"),
       ("V", "blok"): (AQUA, "-", "o", "TMR, onarımlı"),
       ("V", "yok"): (AQUA, "--", "s", "TMR, onarımsız")}
per_floor = 1.0 / len(frames)
for key, fname, ylab in (("buyuk_kelime_hatasi_orani", "kelime_hatasi.png", "|Δ| ≥ 256 LSB olan kelime oranı"),
                         ("per", "per.png", "PER (alıcıda)")):
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    for (path, rep), (col, ls, mk, lab) in STY.items():
        r = [z for z in rows if z["yol"] == path and z["onarim"] == rep]
        xs = [z["lam"] for z in r]
        ys = [max(z[key], 1e-7 if key != "per" else per_floor / 2) for z in r]
        ax.loglog(xs, ys, ls=ls, marker=mk, ms=5, color=col, label=lab)
    if key != "per":
        lx = np.array([3e-10, 1e-8])
        ax.loglog(lx, 3e-2 * (lx / 1e-8), color=TEXT2, lw=0.8, ls=":")
        ax.loglog(lx, 3e-3 * (lx / 1e-8) ** 2, color=TEXT2, lw=0.8, ls=":")
        ax.text(lx[0], 3e-2 * lx[0] / 1e-8 * 1.3, "eğim 1 (∝λ)", fontsize=8, color=TEXT2)
        ax.text(1e-9, 3e-3 * 1e-2 * 1.3, "eğim 2 (∝λ²)", fontsize=8, color=TEXT2)
        ax.axhline(1e-7, color=TEXT2, lw=0.8, ls=":")
        ax.text(LAMS[-1], 1.2e-7, "ölçülen 0 (taban) ", fontsize=8, color=TEXT2, ha="right")
    else:
        ax.axhline(per_floor / 2, color=TEXT2, lw=0.8, ls=":")
        ax.text(LAMS[0], per_floor / 2 * 1.15, " ölçüm tabanı (0 kayıp)", fontsize=8, color=TEXT2)
    ax.set_xlabel("λ  [SEU olasılığı / bit / örnek, hızlandırılmış]")
    ax.set_ylabel(ylab)
    ax.legend(fontsize=8)
    ax.set_title("λ taraması: TMR ve katsayı onarımı")
    save(fig, os.path.join(OUT, fname))
