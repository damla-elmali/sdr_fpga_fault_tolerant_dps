"""
analiz.py -- Bir SDR kaydını (gerçek veya sentetik) uçtan uca çözer ve ölçer.

Zincir:  ham I/Q (complex64) -> int16'ya ölçekle -> EŞLEŞMİŞ FİLTRE (FPGA veya bit-doğru model)
         -> zamanlama + CFO + çerçeve yakalama + PLL (python/sdrtmr/rx.py) -> bitler, CRC
         -> gönderilen bitlerle karşılaştırma (.json'daki "tx_cerceveler_hex" veya TX tohumu)

Kayıtlar MATLAB ile alınır (matlab/sdr/uydu_b_alici.m, iki ayrı USRP). Aynı analizin MATLAB sürümü
matlab/sdr/sdr_analiz.m'dir; bu Python sürümünün farkı eşleşmiş filtreyi GERÇEK FPGA'da
(PYNQ-Z1, --fpga tcp:IP) çalıştırabilmesidir.

Çalıştır:
  python sdr/analiz.py ../kayitlar/sentetik_adim2                  # eşleşmiş filtre: bit-doğru model
  python sdr/analiz.py ../kayitlar/adim1_20270110_141500 --fpga tcp:192.168.2.99   # gerçek FPGA
  python sdr/analiz.py kayitlar/*.npy                              # birden çok kayıt -> ortak tablo
Üretir:  results/08_sdr/<kayıt>/{spektrum,takimyildiz,goz,senkron}.png, ozet.json
         results/08_sdr/ozet.csv   (her kayıt bir satır; aynı ad tekrar çözülürse satır güncellenir)

Ölçülenler ve nasıl:
  tepe genliği  : max|x| (1.0 = ADC tam ölçeği). > 0.9 ise doyma -> RX kazancını düşürün.
  CFO [Hz]      : kare alma + FFT (kaba, parça başına) + bilinen sembollerle ince düzeltme.
                  ppm = CFO / fc. İki ayrı USRP'nin osilatör farkı (birkaç ppm).
  SCO [ppm]     : parça başına zamanlama kestiriminin (tau) zamana göre eğimi.
  Eb/N0 [dB]    : CRC'si doğru çerçevelerde karar sonrası hata vektörü: Eb/N0 ~ 1 / E|y - d|^2.
                  (Üst sınır ~ 35 dB: RRC kesme ISI'ı ve sabit nokta, bkz. 01_parametre_calismasi.)
  BER, PER      : bit hatası / toplam bit (bulunan çerçevelerde);
                  PER = 1 - (CRC doğru çerçeve) / (kayıt süresinde gönderilmiş olması gereken çerçeve).
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
from scipy import signal
from scipy.special import erfc

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ortak import load_capture, tx_reference, P  # noqa: E402
from sdrtmr import rx, packet  # noqa: E402
from sdrtmr.link import open_fpga, filter_iq_blocks  # noqa: E402
from sdrtmr.plotting import outdir, save, plt, BLUE, ORANGE, AQUA, TEXT2, ROOT  # noqa: E402


def to_int16(iq, rms_dbfs=-14.0):
    """Ham kaydı FPGA girişine (int16 I/Q) ölçekle. Sabit kazanç: RMS -> -14 dBFS (tepe payı ~ 10 dB)."""
    iq = iq - np.mean(iq)                                   # kalan DC'yi kaldır
    g = 2 ** 15 * 10 ** (rms_dbfs / 20) / np.sqrt(np.mean(np.abs(iq) ** 2))
    i = np.clip(np.round(iq.real * g), -32768, 32767).astype(np.int16)
    q = np.clip(np.round(iq.imag * g), -32768, 32767).astype(np.int16)
    return i, q


def analyse(path, fpga, fpga_name):
    iq, meta, base = load_capture(path)
    name = os.path.basename(base)
    od = outdir(os.path.join("08_sdr", name))
    fs, fc = meta["fs"], meta["fc"]
    print(f"\n== {name}  (adım {meta.get('adim')}, {meta.get('kaynak')}, {len(iq) / fs:.2f} s)")

    peak = float(np.max(np.abs(iq)))
    if peak > 0.9:
        print("  UYARI: tepe genliği %.2f -> ADC doyuyor olabilir, RX kazancını düşürün" % peak)

    # 1) Spektrum (ham kayıt) ------------------------------------------------------------
    f, pxx = signal.welch(iq, fs=fs, nperseg=4096, return_onesided=False, detrend=False)
    f, pxx = np.fft.fftshift(f), np.fft.fftshift(pxx)
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.plot(f / 1e3, 10 * np.log10(pxx / pxx.max()), color=BLUE, lw=1.2)
    bw = (1 + P.ALPHA) * P.RS / 2
    for s in (-bw, bw):
        ax.axvline(s / 1e3, color=TEXT2, lw=0.8, ls="--")
    ax.text(bw / 1e3, -5, "  ±(1+α)Rs/2", color=TEXT2, fontsize=8)
    ax.set_xlabel("Frekans (taban bant) [kHz]")
    ax.set_ylabel("Güç yoğunluğu [dB, tepeye göre]")
    ax.set_ylim(-70, 3)
    ax.set_title(f"{name}: ham kayıt spektrumu")
    save(fig, os.path.join(od, "spektrum.png"))

    # 2) Eşleşmiş filtre (FPGA veya model) ------------------------------------------------
    i16, q16 = to_int16(iq)
    mf, _ = filter_iq_blocks(fpga, i16, q16, inj=False)
    I, Q = mf["V"]

    # 3) Alıcı ------------------------------------------------------------------------------
    frames, diag = rx.receive_long(I, Q)
    wf, tx_frames, _, _ = tx_reference(meta)      # .json'daki hex (MATLAB) veya tohum (Python)
    period = len(wf) / fs
    expected = len(iq) / fs / period * len(tx_frames)
    res = {"kayit": name, "adim": meta.get("adim"), "kaynak": meta.get("kaynak"), "fpga": fpga_name,
           "sure_s": len(iq) / fs, "tepe": peak, "cerceve_beklenen": int(expected)}
    if not frames:
        print("  ÇERÇEVE BULUNAMADI. Spektrumda sinyal var mı? Kazançları / frekansı kontrol edin.")
        res.update(cerceve_bulunan=0, crc_dogru=0, ber=None, per=1.0)
        return res, od
    sc = rx.score(frames, tx_frames)
    good = [fr for fr in frames if fr["crc_ok"]]

    # CFO: parça başına kaba + çerçeve başına ince
    ch = np.array(diag["chunks"])
    cfo = float(np.median(ch[:, 2]) + np.median([fr["cfo_fine_hz"] for fr in frames]))
    # SCO: tau'nun (mod sps) zaman içindeki eğimi. İşaret kuralı channel.py ile aynı:
    # sco_ppm > 0  <=>  RX örnekleme periyodu TX'inkinden uzun (RX saati yavaş); sembol tepeleri
    # her örnekte biraz daha ERKEN gelir, yani tau zamanla azalır.
    tau = np.unwrap(ch[:, 1] * 2 * np.pi / P.SPS) * P.SPS / (2 * np.pi)
    sco = float(-np.polyfit(ch[:, 0], tau, 1)[0] * 1e6) if len(ch) > 2 else 0.0
    # Eb/N0: CRC doğru çerçevelerin yük kısmında karar hatası
    if good:
        y = np.concatenate([fr["soft"][rx.NK:] for fr in good])
        d = 1.0 - 2.0 * np.concatenate([fr["bits"][rx.NK:] for fr in good])
        ebn0 = float(10 * np.log10(1.0 / np.mean(np.abs(y - d) ** 2)))
    else:
        ebn0 = float("nan")
    ber = sc["bit_errors"] / max(sc["bits"], 1)
    ber_th = 0.5 * erfc(np.sqrt(10 ** (ebn0 / 10))) if np.isfinite(ebn0) else float("nan")
    res.update(cerceve_bulunan=len(frames), crc_dogru=len(good), bit_hatasi=sc["bit_errors"],
               bit=sc["bits"], ber=ber, ber_teorik_kestirilen_ebn0=float(ber_th),
               per=float(max(0.0, 1 - len(good) / max(expected, 1))),
               cfo_hz=cfo, cfo_ppm=cfo / fc * 1e6, sco_ppm=sco, ebn0_db=ebn0,
               asm_hatasi_ort=float(np.mean([fr["asm_errors"] for fr in frames])))
    if "gercek" in meta:
        res["gercek"] = meta["gercek"]
    print("  çerçeve: %d bulundu / ~%d gönderildi, CRC doğru %d;  BER %.2e (teori @%.1f dB: %.2e)"
          % (len(frames), expected, len(good), ber, ebn0, ber_th))
    print("  CFO %.0f Hz (%.2f ppm), SCO %.2f ppm, Eb/N0 ~ %.1f dB, tepe %.2f"
          % (cfo, cfo / fc * 1e6, sco, ebn0, peak))
    if "gercek" in meta:
        print("  (sentetik kayıt, gerçek değerler: %s)" % meta["gercek"])

    # 4) Takımyıldız ---------------------------------------------------------------------------
    ys = np.concatenate([fr["soft"] for fr in frames])[:20000]
    fig, ax = plt.subplots(figsize=(4.2, 4.2))
    ax.plot(ys.real, ys.imag, ".", ms=2, alpha=0.3, color=BLUE)
    ax.set_xlim(-2, 2)
    ax.set_ylim(-2, 2)
    ax.set_aspect("equal")
    ax.set_xlabel("I (karar sonrası, normalize)")
    ax.set_ylabel("Q")
    ax.set_title(f"Takımyıldız, Eb/N0 ~ {ebn0:.1f} dB")
    save(fig, os.path.join(od, "takimyildiz.png"))

    # 5) Göz diyagramı: ilk iyi çerçevenin MF çıkışı, CFO ve fazı giderilmiş ---------------------
    fr = (good or frames)[0]
    z = I.astype(float) + 1j * Q.astype(float)
    n = np.arange(packet.FRAME_BITS * P.SPS)
    seg = rx.interp_cubic(z, fr["sample"] + n)                  # çerçeve, kesirli başlangıçtan itibaren
    seg = seg * np.exp(-2j * np.pi * np.median(ch[:, 2]) / fs * n)   # kaba CFO'yu kaldır
    k = np.arange(rx.NK) * P.SPS
    u = seg[k] * rx.KNOWN                                       # bilinen sembollerle modülasyonu kaldır
    lag = rx.NK // 2
    w = np.angle(np.sum(u[lag:] * np.conj(u[:-lag]))) / (lag * P.SPS)   # kalan frekans [rad/örnek]
    a = np.sum(u * np.exp(-1j * w * k))
    seg = seg * np.exp(-1j * (np.angle(a) + w * n)) / (np.abs(a) / rx.NK)
    up = 8
    r = signal.resample_poly(seg.real, up, 1)
    L = 2 * P.SPS * up
    fig, ax = plt.subplots(figsize=(5.5, 3.6))
    for j in range(rx.NK, packet.FRAME_BITS - 3, 1):
        st = (j * P.SPS - P.SPS // 2) * up
        if st + L <= len(r):
            ax.plot(np.arange(L) / (P.SPS * up) - 0.5, r[st:st + L], color=BLUE, lw=0.5, alpha=0.25)
    ax.axvline(0, color=TEXT2, lw=0.8, ls="--")
    ax.axvline(1, color=TEXT2, lw=0.8, ls="--")
    ax.set_xlabel("Zaman [sembol]  (kesikli çizgi = karar anı)")
    ax.set_ylabel("Eşleşmiş filtre çıkışı (I)")
    ax.set_title(f"Göz diyagramı (bir çerçeve), Eb/N0 ~ {ebn0:.1f} dB")
    save(fig, os.path.join(od, "goz.png"))

    # 6) Senkronizasyon izleri ---------------------------------------------------------------
    fig, axs = plt.subplots(2, 1, figsize=(7, 4.4), sharex=True)
    t = ch[:, 0] / fs
    axs[0].plot(t, ch[:, 2] / 1e3, "o-", ms=3, color=ORANGE)
    axs[0].set_ylabel("Kaba CFO [kHz]")
    axs[0].ticklabel_format(axis="y", useOffset=False)
    axs[0].set_title(f"Parça başına kestirimler: CFO {cfo:.0f} Hz, SCO {sco:.2f} ppm")
    axs[1].plot(t, tau, "o-", ms=3, color=AQUA)
    axs[1].set_ylabel("Zamanlama τ [örnek]")
    axs[1].set_xlabel("Kayıt zamanı [s]")
    save(fig, os.path.join(od, "senkron.png"))

    with open(os.path.join(od, "ozet.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2, ensure_ascii=False)
    return res, od


def update_table(rows):
    path = os.path.join(ROOT, "results", "08_sdr", "ozet.csv")
    cols = ["kayit", "adim", "kaynak", "fpga", "sure_s", "tepe", "cerceve_beklenen", "cerceve_bulunan",
            "crc_dogru", "per", "bit_hatasi", "bit", "ber", "ebn0_db", "cfo_hz", "cfo_ppm", "sco_ppm"]
    old = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            hdr = fh.readline().strip().split(",")
            for line in fh:
                v = line.strip().split(",")
                old[v[0]] = dict(zip(hdr, v))
    for r in rows:
        old[r["kayit"]] = {c: ("" if r.get(c) is None else
                               ("%.4g" % r[c] if isinstance(r.get(c), float) else str(r[c]))) for c in cols}
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(",".join(cols) + "\n")
        for k in sorted(old):
            fh.write(",".join(old[k].get(c, "") for c in cols) + "\n")
    print("  yazıldı:", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kayit", nargs="+", help="kayıt yolu (uzantısız veya .npy)")
    ap.add_argument("--fpga", default="mock", help="mock | tcp:IP  (eşleşmiş filtre nerede çalışsın)")
    a = ap.parse_args()
    paths = []
    for p in a.kayit:
        paths += sorted(glob.glob(p)) if any(ch in p for ch in "*?") else [p]
    fpga = open_fpga(a.fpga)
    rows = [analyse(p, fpga, a.fpga)[0] for p in paths]
    fpga.close()
    update_table(rows)
