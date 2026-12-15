"""
01_parametre_calismasi.py -- sps, filtre açıklığı (span), roll-off (α), katsayı bit
genişliği ve sembol hızının BİRLİKTE değerlendirilmesi.

Çalıştır:   cd python && python 01_parametre_calismasi.py
Çıktılar:   results/01_parametreler/  (PNG + CSV)
Açıklama:   docs/faz2/01_parametre_secimi.md

Her alt çalışma bir tasarım sorusunu cevaplar:
  A) ISI-MER tablosu      : span ve sps arttıkça kesme kaynaklı ISI ne kadar azalır, DSP ne kadar artar?
  B) Katsayı bit genişliği: kaç bit katsayı yeter? (MER ve söndürme bandı)
  C) Uçtan uca sabit nokta: 16 bit veri + 16 bit katsayı + yuvarlama toplamda ne kaybettirir?
  D) CFO toleransı        : eşleşmiş filtre CFO düzeltmesinden ÖNCE olduğu için sembol hızı ne olmalı?
  E) Ara değer (zamanlama): sps=2 ile sps=4 arasında kübik ara değer hatası farkı
"""
import csv
import os

import numpy as np

from sdrtmr import params as P
from sdrtmr import rrc, fixed_fir as F, channel, tx, packet
from sdrtmr.plotting import plt, outdir, save, BLUE, ORANGE, AQUA, YELLOW, TEXT2

OUT = outdir("01_parametreler")
rng = np.random.default_rng(1)
NSYM = 3000
SYMS = rng.choice([-1.0, 1.0], NSYM)


def mer_db(y, a):
    """Modulation Error Ratio: karar örneklerinde sinyal gücü / hata gücü."""
    A = np.mean(y * a)
    e = y - A * a
    return 10 * np.log10(A ** 2 / np.mean(e ** 2))


def chain_decisions(sps, alpha, span, h_rx=None):
    h_tx = rrc.rrc_taps(alpha, sps, span)
    h_rx = h_tx if h_rx is None else h_rx
    up = np.zeros(NSYM * sps)
    up[::sps] = SYMS
    y = np.convolve(np.convolve(up, h_tx), h_rx)
    d = (len(h_tx) - 1) // 2 + (len(h_rx) - 1) // 2
    yk = y[d::sps][:NSYM]
    g = slice(2 * span, NSYM - 2 * span)       # kenar etkilerini at
    return yk[g], SYMS[g]


# ------------------------------------------------------------ A) ISI-MER ve DSP tablosu
print("A) ISI-MER (gürültüsüz, TX ve RX aynı span) ve TMR'li DSP sayısı")
rows = []
for alpha in (0.25, 0.35, 0.5):
    for sps in (2, 4, 8):
        for span in (4, 6, 8, 10, 12):
            y, a = chain_decisions(sps, alpha, span)
            n = span * sps + 1
            hh = rrc.rrc_taps(alpha, sps, span)
            H = np.abs(np.fft.fft(hh, 8192))[:4096]
            ff = np.arange(4096) / 8192
            stop = 20 * np.log10(np.max(H[ff > 1.25 * (1 + alpha) / (2 * sps)]) / H[0])
            rows.append(dict(alpha=alpha, sps=sps, span=span, N=n, mer_db=round(mer_db(y, a), 1),
                             stopband_db=round(stop, 1),
                             dsp_tmr=3 * n, dsp_pct=round(100 * 3 * n / 220, 1)))
with open(os.path.join(OUT, "A_isi_mer_dsp.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
print("  yazıldı: results/01_parametreler/A_isi_mer_dsp.csv")

fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
for color, sps in zip((BLUE, ORANGE, AQUA), (2, 4, 8)):
    r = [x for x in rows if x["sps"] == sps and x["alpha"] == P.ALPHA]
    ax[0].plot([x["span"] for x in r], [x["mer_db"] for x in r], "o-", color=color, label=f"sps={sps}")
    ax[1].plot([x["span"] for x in r], [x["dsp_tmr"] for x in r], "o-", color=color, label=f"sps={sps}")
ax[0].set(xlabel="span [sembol]", ylabel="ISI kaynaklı MER [dB]", title=f"Kesme kaynaklı ISI (α={P.ALPHA})")
ax[1].axhline(220, color=TEXT2, ls="--", lw=1)
ax[1].text(4, 225, "XC7Z020: 220 DSP", color=TEXT2, fontsize=9)
ax[1].set(xlabel="span [sembol]", ylabel="DSP (TMR, 3 kopya)", title="DSP maliyeti (I/Q aralanmış çekirdek)")
for a_ in ax:
    a_.legend()
save(fig, os.path.join(OUT, "A_isi_mer_dsp.png"))

# ------------------------------------------------------------ B) Katsayı bit genişliği
print("B) Katsayı bit genişliği (α=%.2f, sps=%d, span=%d)" % (P.ALPHA, P.SPS, P.SPAN))
h = rrc.rrc_taps(P.ALPHA, P.SPS, P.SPAN)
brows = []
nfft = 8192
f = np.arange(nfft // 2) / nfft            # devir/örnek
edge = (1 + P.ALPHA) / (2 * P.SPS)
for bits in (8, 10, 12, 14, 16, 18):
    cq = rrc.quantize_l1(h, bits).astype(float)
    y, a = chain_decisions(P.SPS, P.ALPHA, P.SPAN, h_rx=cq / np.sum(np.abs(cq)))
    H = np.abs(np.fft.fft(cq, nfft))[: nfft // 2]
    Hdb = 20 * np.log10(H / H[0] + 1e-12)
    stop = np.max(Hdb[f > 1.25 * edge])
    brows.append(dict(bits=bits, mer_db=round(mer_db(y, a), 1), stopband_db=round(stop, 1),
                      max_coef=int(np.max(np.abs(cq)))))
    print("   %2d bit: MER %.1f dB, söndürme bandı en büyük %.1f dB" % (bits, brows[-1]["mer_db"], stop))
with open(os.path.join(OUT, "B_katsayi_bitleri.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=brows[0].keys())
    w.writeheader()
    w.writerows(brows)

fig, ax = plt.subplots(figsize=(7, 3.6))
for color, bits in zip((ORANGE, YELLOW, AQUA), (8, 12, 16)):
    cq = rrc.quantize_l1(h, bits).astype(float)
    H = np.abs(np.fft.fft(cq, nfft))[: nfft // 2]
    ax.plot(f * P.FS / 1e3, 20 * np.log10(H / H[0] + 1e-12), color=color, label=f"{bits} bit")
Hf = np.abs(np.fft.fft(h, nfft))[: nfft // 2]
ax.plot(f * P.FS / 1e3, 20 * np.log10(Hf / Hf[0]), color=BLUE, lw=1, ls="--", label="kayan nokta")
ax.axvline(edge * P.FS / 1e3, color=TEXT2, lw=1, ls=":")
ax.text(edge * P.FS / 1e3 + 5, -10, "(1+α)Rs/2", color=TEXT2, fontsize=9)
ax.set(xlabel="frekans [kHz]", ylabel="|H| [dB]", ylim=(-90, 5), xlim=(0, 500),
       title="RRC eşleşmiş filtre frekans yanıtı (33 tap)")
ax.legend()
save(fig, os.path.join(OUT, "B_frekans_yaniti.png"))

# ------------------------------------------------------------ C) Uçtan uca sabit nokta
print("C) Uçtan uca sabit nokta (16 bit giriş @ -14 dBFS rms, 16 bit katsayı, yuvarlama)")
c16 = rrc.quantize_l1(h, P.W_COEF)
frames, _, _ = tx.make_sensor_frames(8, seed=2)
wf, starts = tx.build_burst_waveform(frames)
i, q = channel.apply(wf, ebn0_db=None, rms_dbfs=-14.0)
out = F.filter_iq(i, q, c16)
zf = np.convolve(wf, h)            # kayan nokta referans
zx = out["V"][0] + 1j * out["V"][1]
mer_fx, mer_fl = [], []
for s in starts:
    k = s + (P.N_TAPS - 1) // 2 + np.arange(packet.FRAME_BITS) * P.SPS
    a = packet.bits_to_symbols(frames[len(mer_fx)])
    mer_fx.append(mer_db(np.real(zx[k] * np.exp(-1j * 0)), a))
    mer_fl.append(mer_db(np.real(zf[k]), a))
peak = int(np.max(np.abs(np.concatenate(out["V"]))))
print("   MER kayan nokta: %.1f dB, sabit nokta: %.1f dB, çıkış tepe değeri %d / 32767 (%.1f dBFS)"
      % (np.mean(mer_fl), np.mean(mer_fx), peak, 20 * np.log10(peak / 32767)))

# ------------------------------------------------------------ D) CFO toleransı
print("D) Eşleşmiş filtrenin CFO kaybı (filtre CFO düzeltmesinden önce)")
fig, ax = plt.subplots(figsize=(7, 3.6))
dfs = np.linspace(0, 30e3, 61)
drow = []
for color, rs in zip((ORANGE, YELLOW, AQUA, BLUE), (62.5e3, 125e3, 250e3, 500e3)):
    fs = rs * P.SPS
    hh = rrc.rrc_taps(P.ALPHA, P.SPS, P.SPAN)
    n = np.arange(len(hh)) - (len(hh) - 1) / 2
    loss = [-20 * np.log10(np.abs(np.sum(hh ** 2 * np.exp(2j * np.pi * df * n / fs)))) for df in dfs]
    ax.plot(dfs / 1e3, loss, color=color, label=f"Rs = {rs / 1e3:g} kbaud")
    drow.append((rs, loss[np.argmin(np.abs(dfs - 12e3))]))
ax.axvspan(0, 12.25, color="#f2f2f2", zorder=0)
ax.text(0.5, 2.6, "beklenen |CFO| ≤ ~12 kHz\n(2×2.5 ppm @ 2.45 GHz)", color=TEXT2, fontsize=9)
ax.set(xlabel="CFO [kHz]", ylabel="tepe genlik kaybı [dB]", title="CFO'nun eşleşmiş filtre çıkışına etkisi",
       ylim=(0, 3.2))
ax.legend(loc="upper right")
save(fig, os.path.join(OUT, "D_cfo_kaybi.png"))
for rs, l12 in drow:
    print("   Rs=%6.1f kbaud: 12 kHz CFO'da kayıp %.2f dB" % (rs / 1e3, l12))

# ------------------------------------------------------------ E) Ara değer hatası
print("E) Kübik ara değerin zamanlama hatası (sps'e göre)")
erow = []
for sps in (2, 4, 8):
    os_ = 32
    hf = rrc.rrc_taps(P.ALPHA, sps * os_, P.SPAN)
    up = np.zeros(NSYM * sps * os_)
    up[:: sps * os_] = SYMS
    z = np.convolve(np.convolve(up, hf), hf)
    z /= np.max(np.abs(z))
    d0 = len(hf) - 1
    mers = []
    for mu in np.linspace(0.05, 0.95, 10):
        off = int(round(mu * os_))
        zs = z[off::os_]                    # sps hızında örneklenmiş, kesirli kaymalı
        from sdrtmr.rx import interp_cubic
        pos = (d0 - off) / os_ + np.arange(NSYM) * sps
        yk = np.real(interp_cubic(zs.astype(complex), pos))
        g = slice(2 * P.SPAN, NSYM - 2 * P.SPAN)
        mers.append(mer_db(yk[g], SYMS[g]))
    erow.append((sps, np.min(mers)))
    print("   sps=%d: en kötü MER %.1f dB" % (sps, np.min(mers)))

with open(os.path.join(OUT, "CDE_ozet.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["olcum", "deger"])
    w.writerow(["MER_kayan_nokta_dB", round(np.mean(mer_fl), 2)])
    w.writerow(["MER_sabit_nokta_dB", round(np.mean(mer_fx), 2)])
    w.writerow(["cikis_tepe_dBFS", round(20 * np.log10(peak / 32767), 2)])
    for rs, l12 in drow:
        w.writerow([f"CFO12kHz_kayip_dB_Rs{int(rs)}", round(l12, 3)])
    for sps, m in erow:
        w.writerow([f"kubik_aradeger_MER_dB_sps{sps}", round(m, 2)])
print("  yazıldı: results/01_parametreler/CDE_ozet.csv")
