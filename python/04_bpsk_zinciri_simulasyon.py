"""
04_bpsk_zinciri_simulasyon.py -- Verici -> kanal -> eşleşmiş filtre -> alıcı zincirinin BER/PER eğrileri.

Çalıştır:  cd python && python 04_bpsk_zinciri_simulasyon.py          (~1-2 dk)
Üretir:    results/04_bpsk/ber_per.csv, ber.png, per.png
Açıklama:  docs/faz2/04_bpsk_alici.md

Ne gösterir?  Alıcının teoriye ne kadar yakın olduğunu ve her bozulmanın (sabit nokta FPGA süzgeci,
CFO, saat kayması, kesirli gecikme) ne kadar kayıp getirdiğini. Üç eğri:
  (1) kayan nokta eşleşmiş filtre, bozulmasız kanal        -> alıcı algoritmalarının kaybı
  (2) bit-doğru FPGA süzgeci (Q1.15), bozulmasız kanal     -> sabit nokta kaybı (beklenen ~0)
  (3) bit-doğru FPGA süzgeci + CFO 7 kHz + SCO 3 ppm + 1.37 örnek gecikme  -> gerçekçi iki-USRP durumu
Teori: BER = Q(sqrt(2 Eb/N0)) = 0.5 erfc(sqrt(Eb/N0)).
"""
import csv
import os

import numpy as np
from scipy.special import erfc

from sdrtmr import params as P
from sdrtmr import rrc, fixed_fir as F, tx, channel, rx
from sdrtmr.plotting import plt, outdir, save, BLUE, ORANGE, AQUA, YELLOW

OUT = outdir("04_bpsk")
C = rrc.quantize_l1(rrc.rrc_taps(P.ALPHA, P.SPS, P.SPAN), P.W_COEF)
H = rrc.rrc_taps(P.ALPHA, P.SPS, P.SPAN)
EBN0 = np.arange(0, 9)
CASES = [("float", "kayan nokta MF, ideal kanal", dict(cfo_hz=0, sco_ppm=0, delay_samples=0.0), YELLOW),
         ("fixed", "FPGA MF (Q1.15), ideal kanal", dict(cfo_hz=0, sco_ppm=0, delay_samples=0.0), AQUA),
         ("fixed_imp", "FPGA MF + CFO 7 kHz + SCO 3 ppm + gecikme", dict(cfo_hz=7000, sco_ppm=3,
                                                                         delay_samples=1.37), ORANGE)]
BLOCK = 40            # her denemede gönderilen çerçeve
MAX_FRAMES = 400
MIN_ERR = 200


def mf(i, q, kind):
    if kind == "float":
        z = np.convolve(i + 1j * q, H)
        return z.real, z.imag
    o = F.filter_iq(i, q, C, tmr=False)["V"]
    return o[0].astype(float), o[1].astype(float)


rows = []
for key, label, imp, _ in CASES:
    for e in EBN0:
        rng = np.random.default_rng(1000 + int(e))
        err = bits = crc = sent = found = 0
        seed = 0
        while sent < MAX_FRAMES and (err < MIN_ERR or sent < 2 * BLOCK):
            frames, _, _ = tx.make_sensor_frames(BLOCK, seed=seed, seq0=seed * BLOCK)
            wf, _ = tx.build_burst_waveform(frames)
            n_sym = BLOCK * len(frames[0])
            i, q = channel.apply(wf, ebn0_db=float(e), phase=rng.uniform(0, 2 * np.pi), n_symbols=n_sym,
                                 rng=rng, **imp)
            I, Q = mf(i, q, "float" if key == "float" else "fixed")
            fr, _ = rx.receive_long(I, Q)
            sc = rx.score(fr, frames)
            # kaçırılan çerçevenin bitleri de hatalı sayılır (yarısı): adil BER
            err += sc["bit_errors"] + sc["missed"] * (len(frames[0]) - rx.NK) // 2
            bits += (sc["frames_tx"]) * (len(frames[0]) - rx.NK)
            crc += sc["crc_ok"]
            found += sc["frames_rx"]
            sent += BLOCK
            seed += 1
        ber = err / bits
        th = 0.5 * erfc(np.sqrt(10 ** (e / 10)))
        rows.append({"durum": key, "ebn0_db": int(e), "ber": ber, "ber_teori": th, "bit": bits, "hata": err,
                     "per": 1 - crc / sent, "cerceve": sent, "bulunan": found})
        print(f"  {key:9s} Eb/N0 {e} dB: BER {ber:.2e} (teori {th:.2e}), PER {1 - crc / sent:.3f}, "
              f"bulunan {found}/{sent}")

with open(os.path.join(OUT, "ber_per.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print("  yazıldı: results/04_bpsk/ber_per.csv")

eb = np.linspace(0, 9, 100)
fig, ax = plt.subplots(figsize=(6.4, 4.4))
ax.semilogy(eb, 0.5 * erfc(np.sqrt(10 ** (eb / 10))), color=BLUE, label="teori: Q(√(2Eb/N0))")
for key, label, _, col in CASES:
    r = [x for x in rows if x["durum"] == key and x["hata"] > 0]
    ax.semilogy([x["ebn0_db"] for x in r], [x["ber"] for x in r], "o-", ms=5, color=col, label=label)
ax.set_xlabel("Eb/N0 [dB]")
ax.set_ylabel("BER")
ax.set_ylim(1e-5, 0.2)
ax.legend(fontsize=8)
ax.set_title("BPSK alıcısı: bit hata oranı")
save(fig, os.path.join(OUT, "ber.png"))

fig, ax = plt.subplots(figsize=(6.4, 4.0))
pth = 1 - (1 - 0.5 * erfc(np.sqrt(10 ** (eb / 10)))) ** (P.HEADER_BITS + 8 * P.PAYLOAD_BYTES + P.CRC_BITS)
ax.semilogy(eb, pth, color=BLUE, label="teori: 1-(1-BER)^544")
for key, label, _, col in CASES:
    r = [x for x in rows if x["durum"] == key and x["per"] > 0]
    ax.semilogy([x["ebn0_db"] for x in r], [x["per"] for x in r], "o-", ms=5, color=col, label=label)
ax.set_xlabel("Eb/N0 [dB]")
ax.set_ylabel("PER (CRC hatalı veya kayıp çerçeve)")
ax.set_ylim(1e-3, 1.1)
ax.legend(fontsize=8)
ax.set_title("BPSK alıcısı: çerçeve hata oranı (64 B yük)")
save(fig, os.path.join(OUT, "per.png"))
