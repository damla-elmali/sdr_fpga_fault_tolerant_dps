"""
adim3_4_tx.py -- SDR Adım 3 ve 4'ün VERİCİ tarafı (Uydu A). Ctrl+C ile durana kadar gönderir.

Bağlantı:
  Adım 3 (iki cihaz, KABLOLU):  USRP-A TX/RX --[30 dB zayıflatıcı]--> USRP-B RX2
  Adım 4 (iki cihaz, KABLOSUZ): USRP-A TX/RX anteni ....  USRP-B RX2 anteni (1-3 m)

Çalıştır (TX-PC'de):
  python sdr/adim3_4_tx.py --args "serial=<A cihazının seri no>" --tx-gain 40     # adım 3
  python sdr/adim3_4_tx.py --args "serial=<A>" --tx-gain 75                        # adım 4
Seri numarasını öğrenmek için: uhd_find_devices

Not: --seed ve --n-frames alıcıdaki analiz için gereklidir; RX tarafında AYNI değerler verilmelidir
(varsayılanlar aynıdır). Alıcı, gönderilen bitleri bu tohumdan yeniden üretip BER hesaplar.
"""
import argparse
import time

from ortak import DEFAULT_ARGS, open_usrp, setup_tx, tx_waveform, run_tx_in_thread, P

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--args", default=DEFAULT_ARGS)
ap.add_argument("--fc", type=float, default=P.FC_DEFAULT)
ap.add_argument("--tx-gain", type=float, default=40)
ap.add_argument("--n-frames", type=int, default=16)
ap.add_argument("--seed", type=int, default=2026)
a = ap.parse_args()

wf, frames = tx_waveform(a.n_frames, a.seed)
period = len(wf) / P.FS
print(f"Dalga: {a.n_frames} çerçeve, {len(wf)} örnek, periyot {period * 1e3:.1f} ms "
      f"({a.n_frames / period:.0f} çerçeve/s, faydalı hız {a.n_frames * P.PAYLOAD_BYTES * 8 / period / 1e3:.1f} kbit/s)")
usrp = open_usrp(a.args)
txs = setup_tx(usrp, a.fc, a.tx_gain)
stop, th = run_tx_in_thread(txs, wf)
print("Gönderiliyor... durdurmak için Ctrl+C")
try:
    while th.is_alive():
        time.sleep(0.5)
except KeyboardInterrupt:
    stop.set()
    th.join(timeout=2)
    print("Durduruldu.")
