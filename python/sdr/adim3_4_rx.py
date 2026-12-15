"""
adim3_4_rx.py -- SDR Adım 3 ve 4'ün ALICI tarafı (Uydu B'nin RF ön ucu). Kayıt alıp dosyaya yazar.

Önce verici çalışıyor olmalı (adim3_4_tx.py). Sonra RX-PC'de:
  python sdr/adim3_4_rx.py --adim 3 --args "serial=<B>" --rx-gain 20 --sure 3
  python sdr/adim3_4_rx.py --adim 4 --args "serial=<B>" --rx-gain 45 --sure 3
Sonra:
  python sdr/analiz.py kayitlar/adim3_<tarih>
  python sdr/analiz.py kayitlar/adim3_<tarih> --fpga tcp:192.168.2.99   (eşleşmiş filtre gerçek FPGA'da)

Beklenen (adım 1-2'den farkı): iki cihazın osilatörleri farklı -> CFO birkaç kHz (2.45 GHz'te 1 ppm =
2.45 kHz), SCO birkaç ppm. Alıcının bunları düzelttiği analiz.py çıktısında görülür.
"""
import argparse
import time

from ortak import DEFAULT_ARGS, open_usrp, setup_rx, rx_capture, save_capture, P

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--adim", type=int, choices=[3, 4], required=True)
ap.add_argument("--args", default=DEFAULT_ARGS)
ap.add_argument("--fc", type=float, default=P.FC_DEFAULT)
ap.add_argument("--rx-gain", type=float, default=20)
ap.add_argument("--sure", type=float, default=3.0)
ap.add_argument("--n-frames", type=int, default=16, help="vericideki ile aynı olmalı")
ap.add_argument("--seed", type=int, default=2026, help="vericideki ile aynı olmalı")
ap.add_argument("--mesafe", default="", help="not: anten mesafesi / zayıflatıcı (json'a yazılır)")
ap.add_argument("--ad", default=None)
a = ap.parse_args()

usrp = open_usrp(a.args)
rxs = setup_rx(usrp, a.fc, a.rx_gain)
iq, ovf = rx_capture(rxs, int(a.sure * P.FS))
name = a.ad or time.strftime(f"adim{a.adim}_%Y%m%d_%H%M%S")
save_capture(name, iq, {"adim": a.adim, "kaynak": "usrp", "cihaz": a.args, "fs": P.FS, "fc": a.fc,
                        "rx_gain": a.rx_gain, "tx_seed": a.seed, "tx_n_frames": a.n_frames,
                        "overflow": ovf, "baglanti": "kablolu+30dB" if a.adim == 3 else "kablosuz",
                        "not": a.mesafe})
print(f"Sonraki: python sdr/analiz.py kayitlar/{name}")
