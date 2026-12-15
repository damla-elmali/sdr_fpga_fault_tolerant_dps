"""
ortak.py -- SDR deney betiklerinin ortak parçaları (USRP-2900 / UHD Python API).

İçerik:
  * kayıt dosya biçimi  : <ad>.npy (complex64 ham I/Q) + <ad>.json (bütün ayarlar ve TX tohumu)
  * TX dalga biçimi      : tx_waveform(n_frames, seed) -> sürekli tekrar edilecek çerçeve dizisi
  * USRP açma/ayar       : open_usrp(), setup_tx(), setup_rx()
  * TX döngüsü / RX kayıt: tx_loop(), rx_capture()

USRP-2900 hakkında bilinmesi gerekenler (B200 ailesi, UHD sürücüsü):
  * 1 TX + 1 RX kanalı. TX yalnızca "TX/RX" portundan çıkar; RX "RX2" (veya "TX/RX") portundan alınır.
    Tek cihazla döngü (Adım 1-2): TX/RX portu -> [zayıflatıcı] -> RX2 portu.
  * RX girişine en fazla -15 dBm verilebilir. KABLOLU testte MUTLAKA >= 30 dB zayıflatıcı kullanın.
  * Örnekleme hızı 1 MS/s için ana saat 16 MHz seçilir ("master_clock_rate=16e6"): 16 MHz / 16 = 1 MHz,
    ondalama (decimation) tam sayı ve CIC süzgeçleri iyi çalışır.
  * İki ayrı cihazın 40 MHz referans osilatörleri farklıdır (~±2 ppm): bu, alıcıda CFO (2.45 GHz'te
    ~±10 kHz) ve SCO (saat kayması) olarak görünür. Alıcımız ikisini de düzeltir (docs/faz2/04_bpsk_alici.md).
"""
import json
import os
import sys
import threading
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sdrtmr import params as P, tx  # noqa: E402
from sdrtmr.plotting import ROOT  # noqa: E402

KAYIT_DIR = os.path.join(ROOT, "kayitlar")          # ham kayıtlar (git'e eklenmez, büyük)
DEFAULT_ARGS = "type=b200,master_clock_rate=16e6"


# ------------------------------------------------------------------ dalga biçimi
def tx_waveform(n_frames=16, seed=2026, amplitude=0.7):
    """TX'in sürekli tekrar edeceği dalga: n_frames sensör çerçevesi + boşluklar.

    Alıcı tarafı aynı tohumla aynı çerçeveleri yeniden üretip bit bit karşılaştırır (BER).
    Döndürür: (complex64 dalga, çerçeve bitleri listesi)
    """
    frames, _, _ = tx.make_sensor_frames(n_frames, seed=seed)
    wf, _ = tx.build_burst_waveform(frames, amplitude=amplitude)
    return wf.astype(np.complex64), frames


# ------------------------------------------------------------------ dosya biçimi
def save_capture(name, iq, meta):
    os.makedirs(KAYIT_DIR, exist_ok=True)
    base = os.path.join(KAYIT_DIR, name)
    np.save(base + ".npy", np.asarray(iq, dtype=np.complex64))
    meta = dict(meta)
    meta.setdefault("tarih", time.strftime("%Y-%m-%d %H:%M:%S"))
    meta["n_samples"] = int(len(iq))
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    print(f"  kayıt: kayitlar/{name}.npy ({len(iq)} örnek, {len(iq) / meta['fs']:.2f} s) + .json")
    return base


def load_capture(path):
    base = path[:-4] if path.endswith((".npy", ".json")) else path
    if not os.path.exists(base + ".npy"):
        base = os.path.join(KAYIT_DIR, os.path.basename(base))
    iq = np.load(base + ".npy")
    with open(base + ".json", encoding="utf-8") as f:
        meta = json.load(f)
    return iq, meta, base


# ------------------------------------------------------------------ USRP
def open_usrp(args=DEFAULT_ARGS):
    import uhd  # UHD Python API (PC'de kurulu olmalı: docs/faz2/08_sdr_testleri.md)
    usrp = uhd.usrp.MultiUSRP(args)
    print("  cihaz:", usrp.get_pp_string().splitlines()[0] if usrp.get_pp_string() else args)
    return usrp


def setup_tx(usrp, fc, gain, fs=P.FS, antenna="TX/RX"):
    import uhd
    usrp.set_tx_rate(fs, 0)
    usrp.set_tx_freq(uhd.types.TuneRequest(fc), 0)
    usrp.set_tx_gain(gain, 0)
    usrp.set_tx_antenna(antenna, 0)
    print(f"  TX: {usrp.get_tx_rate(0) / 1e6:.3f} MS/s, {usrp.get_tx_freq(0) / 1e9:.6f} GHz, "
          f"kazanç {usrp.get_tx_gain(0):.1f} dB, port {antenna}")
    st = uhd.usrp.StreamArgs("fc32", "sc16")
    st.channels = [0]
    return usrp.get_tx_stream(st)


def setup_rx(usrp, fc, gain, fs=P.FS, antenna="RX2"):
    import uhd
    usrp.set_rx_rate(fs, 0)
    usrp.set_rx_freq(uhd.types.TuneRequest(fc), 0)
    usrp.set_rx_gain(gain, 0)
    usrp.set_rx_antenna(antenna, 0)
    usrp.set_rx_dc_offset(True, 0)       # LO sızıntısından kaynaklanan DC bileşeni otomatik kaldır
    print(f"  RX: {usrp.get_rx_rate(0) / 1e6:.3f} MS/s, {usrp.get_rx_freq(0) / 1e9:.6f} GHz, "
          f"kazanç {usrp.get_rx_gain(0):.1f} dB, port {antenna}")
    st = uhd.usrp.StreamArgs("fc32", "sc16")
    st.channels = [0]
    return usrp.get_rx_stream(st)


def tx_loop(streamer, wf, stop_event, report_every=5.0):
    """wf'yi stop_event set edilene kadar kesintisiz tekrar gönder (ayrı iş parçacığında çalıştırılır)."""
    import uhd
    md = uhd.types.TXMetadata()
    md.start_of_burst, md.end_of_burst = True, False
    spb = streamer.get_max_num_samps()
    buf = np.ascontiguousarray(wf.reshape(1, -1))
    sent, t_last = 0, time.time()
    while not stop_event.is_set():
        pos = 0
        while pos < buf.shape[1] and not stop_event.is_set():
            n = streamer.send(buf[:, pos:pos + spb], md)
            md.start_of_burst = False
            pos += n
            sent += n
        if time.time() - t_last > report_every:
            print(f"  TX: {sent / 1e6:.1f} M örnek gönderildi", flush=True)
            t_last = time.time()
    md.end_of_burst = True
    streamer.send(np.zeros((1, 1), dtype=np.complex64), md)


def rx_capture(streamer, n_samples, settle=0.3, fs=P.FS):
    """n_samples ham örnek kaydet. İlk `settle` saniye atılır (AGC/DC düzeltme/LO oturması)."""
    import uhd
    n_skip = int(settle * fs)
    total = n_samples + n_skip
    cmd = uhd.types.StreamCMD(uhd.types.StreamMode.num_done)
    cmd.num_samps = total
    cmd.stream_now = True
    streamer.issue_stream_cmd(cmd)
    out = np.empty(total, dtype=np.complex64)
    md = uhd.types.RXMetadata()
    spb = streamer.get_max_num_samps()
    buf = np.zeros((1, spb), dtype=np.complex64)
    got, overflows = 0, 0
    while got < total:
        n = streamer.recv(buf, md, 3.0)
        if md.error_code == uhd.types.RXMetadataErrorCode.overflow:
            overflows += 1           # 'O' : PC örnekleri yeterince hızlı alamadı -> kayıtta boşluk olur
            continue
        if md.error_code == uhd.types.RXMetadataErrorCode.timeout:
            raise RuntimeError("RX zaman aşımı: cihaz örnek göndermiyor")
        if md.error_code != uhd.types.RXMetadataErrorCode.none:
            raise RuntimeError(f"RX hata: {md.strerror()}")
        k = min(n, total - got)
        out[got:got + k] = buf[0, :k]
        got += k
    if overflows:
        print(f"  UYARI: {overflows} taşma (overflow). Kayıtta boşluk olabilir; başka programları kapatın.")
    return out[n_skip:], overflows


def run_tx_in_thread(streamer, wf):
    stop = threading.Event()
    th = threading.Thread(target=tx_loop, args=(streamer, wf, stop), daemon=True)
    th.start()
    return stop, th
