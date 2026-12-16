"""
sentetik_kayit.py -- USRP olmadan, adım 1-3 kayıtlarıyla AYNI BİÇİMDE yapay kayıt üretir.
(MATLAB karşılığı: matlab/sdr/sentetik_kayit.m -> kayitlar/sentetik_m_adim1..3)

Neden?  (1) analiz.py'yi ve uçtan uca demoyu donanım gelmeden sınamak, (2) gerçek kayıtla
karşılaştırmak için "bilinen doğru" bir kayıt elde etmek: burada CFO, SCO, gecikme ve Eb/N0'ı
BİZ seçiyoruz, analiz.py'nin kestirimleri bunlara eşit çıkmalı.

Çalıştır:
  python sdr/sentetik_kayit.py                                  # 3 senaryo (adım 1-3 benzeri)
  python sdr/sentetik_kayit.py --ebn0 6 --cfo 9000 --sco 3 --ad deneme
Üretir: kayitlar/sentetik_adim<N>.npy + .json

Senaryolar (her adımda iki AYRI USRP; aynı cihaz çifti -> benzer ppm farkı):
  adım 1: kablo + 30 dB zayıflatıcı -> CFO 4.9 kHz (2.0 ppm @ 2.45 GHz), SCO 2.0 ppm, Eb/N0 22 dB
  adım 2: antenler, 1-3 m          -> CFO 5.15 kHz (2.1 ppm), SCO 2.1 ppm, Eb/N0 14 dB
  adım 3: zayıf bağlantı (düşük TX kazancı) -> CFO 5.39 kHz (2.2 ppm), SCO 2.2 ppm, Eb/N0 8 dB

Gönderilen çerçeveler .json'a "tx_cerceveler_hex" olarak da yazılır; böylece MATLAB'daki
sdr_analiz.m de bu kayıtları çözebilir (Python ve MATLAB sensör üreteçleri farklı gürültü üretir).
"""
import argparse

import numpy as np

from ortak import tx_waveform, save_capture, frames_to_hex, P
from sdrtmr import channel

SCEN = {1: dict(ebn0=22, cfo=4900, sco=2.0), 2: dict(ebn0=14, cfo=5145, sco=2.1),
        3: dict(ebn0=8, cfo=5390, sco=2.2)}


def make(name, adim, ebn0, cfo, sco, sure, n_frames, seed, rng):
    wf, frames = tx_waveform(n_frames, seed)
    reps = int(np.ceil(sure * P.FS / len(wf))) + 1
    cont = np.tile(wf, reps)                                  # TX sürekli tekrar ediyor
    off = int(rng.integers(0, len(wf)))                       # kayıt rastgele bir anda başlar
    seg = cont[off:off + int(sure * P.FS) + 64]
    n_sym = np.sum(np.abs(seg) > 0) / P.SPS                   # Es tanımı: yalnız sinyalli örnekler
    i, q = channel.apply(seg, ebn0_db=ebn0, cfo_hz=cfo, phase=rng.uniform(0, 2 * np.pi),
                         delay_samples=rng.uniform(0, 4), sco_ppm=sco, n_symbols=n_sym, rng=rng)
    iq = (i + 1j * q)[:int(sure * P.FS)] / 32768.0
    iq = iq + 0.002 * (1 + 1j)                                # küçük DC kayması (LO sızıntısı)
    save_capture(name, iq.astype(np.complex64),
                 {"adim": adim, "kaynak": "sentetik", "fs": P.FS, "fc": P.FC_DEFAULT, "tx_seed": seed,
                  "tx_n_frames": n_frames, "overflow": 0, "uretici": "python",
                  "gercek": {"ebn0_db": ebn0, "cfo_hz": cfo, "sco_ppm": sco},
                  "tx_cerceveler_hex": frames_to_hex(frames)})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ebn0", type=float)
    ap.add_argument("--cfo", type=float, default=0.0)
    ap.add_argument("--sco", type=float, default=0.0)
    ap.add_argument("--sure", type=float, default=1.0)
    ap.add_argument("--n-frames", type=int, default=16)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--ad", default="sentetik")
    a = ap.parse_args()
    rng = np.random.default_rng(7)
    if a.ebn0 is not None:
        make(a.ad, 0, a.ebn0, a.cfo, a.sco, a.sure, a.n_frames, a.seed, rng)
    else:
        for k, s in SCEN.items():
            make(f"sentetik_adim{k}", k, s["ebn0"], s["cfo"], s["sco"], a.sure, a.n_frames, a.seed, rng)
