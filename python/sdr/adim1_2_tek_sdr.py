"""
adim1_2_tek_sdr.py -- SDR Adım 1 (tek cihaz, KABLOLU) ve Adım 2 (tek cihaz, KABLOSUZ).

Aynı USRP hem gönderir (TX/RX portu) hem alır (RX2 portu). TX ayrı bir iş parçacığında dalgayı
kesintisiz tekrarlar, ana iş parçacığı belirtilen süre kadar kayıt alır.

Bağlantı:
  Adım 1:  TX/RX --[SMA kablo]--[30 dB zayıflatıcı]--[SMA kablo]--> RX2
  Adım 2:  TX/RX ve RX2 portlarına anten (VERT2450), antenler ~1 m arayla

Çalıştır (PC'de, UHD kurulu ve USRP bağlı):
  python sdr/adim1_2_tek_sdr.py --adim 1 --tx-gain 40 --rx-gain 20 --sure 2
  python sdr/adim1_2_tek_sdr.py --adim 2 --tx-gain 70 --rx-gain 40 --sure 2
Sonra:
  python sdr/analiz.py kayitlar/adim1_<tarih>     (spektrum, takımyıldız, göz, CFO, SNR, BER)

Beklenen: aynı cihazda TX ve RX aynı referans saati kullanır -> CFO ~ 0 Hz, SCO ~ 0 ppm.
Bu, Adım 3-4'te (iki cihaz) ölçülecek CFO/SCO için "sıfır noktası"dır.
Kazanç ayarı: analiz.py "tepe genliği" raporlar. 0.1-0.5 arası iyidir; > 0.9 doyma (kırpılma) demektir.
"""
import argparse
import time

from ortak import (DEFAULT_ARGS, open_usrp, setup_tx, setup_rx, tx_waveform, run_tx_in_thread,
                   rx_capture, save_capture, P)

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--adim", type=int, choices=[1, 2], required=True)
ap.add_argument("--args", default=DEFAULT_ARGS, help="UHD cihaz argümanı (ör. serial=31XXXXX)")
ap.add_argument("--fc", type=float, default=P.FC_DEFAULT)
ap.add_argument("--tx-gain", type=float, default=40)
ap.add_argument("--rx-gain", type=float, default=20)
ap.add_argument("--sure", type=float, default=2.0, help="kayıt süresi [s]")
ap.add_argument("--n-frames", type=int, default=16)
ap.add_argument("--seed", type=int, default=2026)
ap.add_argument("--ad", default=None, help="kayıt adı (varsayılan adim<N>_<tarih>)")
a = ap.parse_args()

if a.adim == 1:
    print("ADIM 1 -- KABLOLU. TX/RX -> >=30 dB zayıflatıcı -> RX2 bağlı mı? (RX girişi en fazla -15 dBm!)")
wf, frames = tx_waveform(a.n_frames, a.seed)
usrp = open_usrp(a.args)
txs = setup_tx(usrp, a.fc, a.tx_gain)
rxs = setup_rx(usrp, a.fc, a.rx_gain)
stop, th = run_tx_in_thread(txs, wf)
time.sleep(0.2)                                    # TX akışı başlasın
iq, ovf = rx_capture(rxs, int(a.sure * P.FS))
stop.set()
th.join(timeout=2)

name = a.ad or time.strftime(f"adim{a.adim}_%Y%m%d_%H%M%S")
save_capture(name, iq, {"adim": a.adim, "kaynak": "usrp", "cihaz": a.args, "fs": P.FS, "fc": a.fc,
                        "tx_gain": a.tx_gain, "rx_gain": a.rx_gain, "tx_seed": a.seed,
                        "tx_n_frames": a.n_frames, "overflow": ovf,
                        "baglanti": "kablolu+30dB" if a.adim == 1 else "kablosuz"})
print(f"Sonraki: python sdr/analiz.py kayitlar/{name}")
