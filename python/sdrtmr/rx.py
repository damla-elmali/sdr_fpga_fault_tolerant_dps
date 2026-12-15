"""
rx.py -- Uydu B alıcısının eşleşmiş filtreden SONRAKİ kısmı (RX-PC'de çalışır).

Girdi: eşleşmiş filtre çıkışı (FPGA'dan veya Python modelinden gelen I/Q, sps=4).
Sıra ve gerekçesi (docs/faz2/04_bpsk_alici.md):

  1. ZAMANLAMA (Oerder-Meyr, ileri beslemeli): |z[n]|^2 dizisi sembol hızında
     periyodiktir; tepe noktaları en iyi örnekleme anıdır. Bu periyodik bileşenin
     fazı, kesirli zaman kaymasını verir. |z|^2 fazdan bağımsız olduğu için CFO'dan
     ETKİLENMEZ -> CFO'dan önce yapılabilir. Kesirli konumlar kübik ara değerle alınır.
  2. KABA CFO (kare alma + FFT): BPSK sembolü ±1'dir; karesi +1. Kare alınca
     modülasyon kalkar, geriye 2*Δf frekanslı bir ton kalır. FFT tepe noktası -> Δf.
     Kapsama aralığı ±Rs/4 = ±62.5 kHz (iki USRP'nin ppm farkı bunun çok altında).
  3. ÇERÇEVE YAKALAMA: bilinen 96 sembol (önsöz + ASM) ile normalize korelasyon.
  4. İNCE FAZ/FREKANS (veri yardımlı): bilinen sembollerle modülasyon çıkarılır,
     ardışık örnek fazı farkından frekans, ortalamadan faz kestirilir. Bilinen
     sembol kullanıldığı için 180° belirsizlik de çözülür.
  5. KARAR YÖNLENDİRMELİ PLL (2. derece): yük boyunca kalan küçük faz kaymasını izler.
  6. KARAR + çerçeve ayrıştırma (rastgeleleştirmeyi kaldır, CRC).
"""
from __future__ import annotations

import numpy as np

from . import packet
from . import params as P

KNOWN = packet.SYNC_SYMBOLS
NK = len(KNOWN)
NF = packet.FRAME_BITS


def oerder_meyr(z, sps=P.SPS):
    n = np.arange(len(z))
    x1 = np.sum(np.abs(z) ** 2 * np.exp(-2j * np.pi * n / sps))
    return (-np.angle(x1) / (2 * np.pi) * sps) % sps


def interp_cubic(z, pos):
    """4 noktalı Lagrange kübik ara değer (Farrow yapısının yazılım karşılığı)."""
    i = np.floor(pos).astype(int)
    mu = pos - i
    zp = np.concatenate([[0], z, [0, 0]])
    xm1, x0, x1, x2 = zp[i], zp[i + 1], zp[i + 2], zp[i + 3]
    return (x0 + mu * (-xm1 / 3 - x0 / 2 + x1 - x2 / 6)
            + mu ** 2 * (xm1 / 2 - x0 + x1 / 2)
            + mu ** 3 * (-xm1 / 6 + x0 / 2 - x1 / 2 + x2 / 6))


def coarse_cfo(s, rs=P.RS):
    v = s ** 2
    nfft = 1 << int(np.ceil(np.log2(4 * len(v))))
    V = np.abs(np.fft.fft(v, nfft))
    k = int(np.argmax(V))
    a, b, c = V[k - 1], V[k], V[(k + 1) % nfft]
    d = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) != 0 else 0.0
    f = (k + d) / nfft
    if f >= 0.5:
        f -= 1.0
    return f / 2 * rs          # Hz


def pll_gains(bn_t=0.005, zeta=0.707):
    th = bn_t / (zeta + 1 / (4 * zeta))
    den = 1 + 2 * zeta * th + th ** 2
    return 4 * zeta * th / den, 4 * th ** 2 / den


def demod_frame(s, k0):
    """Bilinen sembollerle faz/frekans kestir, PLL ile izle, karar ver."""
    seg = s[k0:k0 + NF]
    u = seg[:NK] * KNOWN
    # Kalan frekans: u[i+L] * conj(u[i]) fazı = L * w. L büyük -> gürültü etkisi az.
    # (Kaba CFO bloğun tamamından kestirildiği için kalan kayma küçüktür: |Δf| < Rs/(2L).)
    lag = NK // 2
    w = np.angle(np.sum(u[lag:] * np.conj(u[:-lag]))) / lag   # rad/sembol
    i = np.arange(NF)
    a = np.sum(u * np.exp(-1j * w * i[:NK]))
    amp = np.abs(a) / NK
    r = seg * np.exp(-1j * (np.angle(a) + w * i)) / amp
    k1, k2 = pll_gains()
    th, om = 0.0, 0.0
    y = np.empty(NF, dtype=complex)
    for n in range(NF):
        y[n] = r[n] * np.exp(-1j * th)
        d = KNOWN[n] if n < NK else (1.0 if y[n].real >= 0 else -1.0)
        e = y[n].imag * d
        om += k2 * e
        th += om + k1 * e
    bits = (y.real < 0).astype(np.uint8)
    info = packet.parse_body(bits[NK:])
    info.update(k0=int(k0), bits=bits, soft=y, cfo_fine_hz=w / (2 * np.pi) * P.RS,
                asm_errors=int(np.sum(bits[P.PREAMBLE_LEN:NK] != packet.ASM_BITS)))
    return info


def find_frames(s, thr=0.5):
    if len(s) < NF:
        return [], np.zeros(0)
    corr = np.abs(np.correlate(s, KNOWN, mode="valid"))
    en = np.sqrt(np.convolve(np.abs(s) ** 2, np.ones(NK), mode="valid") * NK) + 1e-12
    metric = corr / en
    starts, k = [], 0
    last = len(s) - NF
    while k <= last:
        if metric[k] > thr:
            w_end = min(k + NF // 2, last + 1)
            kk = k + int(np.argmax(metric[k:w_end]))
            starts.append(kk)
            k = kk + NF
        else:
            k += 1
    return starts, metric


def receive(i_mf, q_mf, sps=P.SPS):
    """Eşleşmiş filtre çıkışından çerçeveleri çöz. Döndürür: (frames, diag)."""
    z = np.asarray(i_mf, dtype=float) + 1j * np.asarray(q_mf, dtype=float)
    tau = oerder_meyr(z, sps)
    pos = np.arange(tau, len(z) - 3, sps)
    s = interp_cubic(z, pos)
    cfo = coarse_cfo(s)
    s = s * np.exp(-2j * np.pi * cfo / P.RS * np.arange(len(s)))
    starts, metric = find_frames(s)
    frames = [demod_frame(s, k0) for k0 in starts]
    return frames, {"tau": tau, "cfo_hz": cfo, "symbols": s, "metric": metric}


def score(frames, tx_frames_bits):
    """Çözülen çerçeveleri gönderilenlerle eşleştir (en küçük Hamming uzaklığı).

    Döndürür: bit hataları, toplam bit, CRC geçen, kaçırılan çerçeve sayısı.
    """
    tx = np.array([f[NK:] for f in tx_frames_bits])
    used, bit_err, crc_ok = set(), 0, 0
    for fr in frames:
        d = np.sum(tx != fr["bits"][NK:], axis=1)
        j = int(np.argmin(d))
        used.add(j)
        bit_err += int(d[j])
        crc_ok += int(fr["crc_ok"])
    missed = len(tx_frames_bits) - len(used)
    return {"bit_errors": bit_err, "bits": len(frames) * (NF - NK), "crc_ok": crc_ok,
            "frames_rx": len(frames), "frames_tx": len(tx_frames_bits), "missed": missed}


def receive_long(i_mf, q_mf, chunk=32768, sps=P.SPS):
    """Uzun kayıtlar için receive(): kaydı örtüşmeli parçalara böler.

    Neden?  İki ayrı USRP'nin saat farkı (SCO, ~1-4 ppm) yüzünden örnekleme anı kayar:
    4 ppm'de 1 saniyede 4 örnek = 1 sembol! receive() tüm girdi için TEK bir zamanlama
    kestirimi (tau) yaptığından uzun kayıtta yanılır. 32768 örneklik parçada kayma
    4 ppm x 32768 = 0.13 örnek, ihmal edilebilir. Her parçada tau ve kaba CFO yeniden kestirilir.

    Örtüşme > bir çerçeve uzunluğu olduğundan her çerçeve en az bir parçanın içinde tam olarak
    bulunur; parçanın "kendi" bölgesinde (ilk `step` örnek) başlayan çerçeveler alınır, böylece
    hiçbir çerçeve iki kez sayılmaz.
    Döndürür: (frames, diag)  diag = {"chunks": [(başlangıç, tau, cfo_hz), ...]}
              her çerçevede ek olarak "sample" = kayıttaki başlangıç örneği.
    """
    n = len(i_mf)
    ovl = (NF + NK) * sps + 64
    step = chunk - ovl
    frames, chunks = [], []
    lo = 0
    while lo < n:
        hi = min(n, lo + chunk)
        fr, d = receive(i_mf[lo:hi], q_mf[lo:hi], sps)
        chunks.append((lo, float(d["tau"]), float(d["cfo_hz"])))
        for f in fr:
            p = d["tau"] + f["k0"] * sps
            if p < step or hi == n:
                f["sample"] = lo + p
                # Parça sınırında, önsözünün başı önceki parçada kalan bir çerçeve iki kez (biri
                # kaymış) bulunabilir: aynı yerdeki iki adaydan ASM'si daha az hatalı olanı tut.
                if frames and f["sample"] - frames[-1]["sample"] < NF * sps // 2:
                    if f["asm_errors"] < frames[-1]["asm_errors"]:
                        frames[-1] = f
                    continue
                frames.append(f)
        if hi == n:
            break
        lo += step
    return frames, {"chunks": chunks}
