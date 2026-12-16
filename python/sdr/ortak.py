"""
ortak.py -- SDR kayıtlarının Python tarafındaki ortak parçaları.

USRP'leri artık MATLAB sürer (matlab/sdr/: uydu_a_verici.m, uydu_b_alici.m; iki AYRI USRP-2900).
Python tarafı kayıtları OKUR ve işler: analiz.py (eşleşmiş filtre gerçek FPGA'da veya bit-doğru
modelde), 08_uctan_uca_demo.py (TMR + hata enjeksiyonu), sentetik_kayit.py (donanımsız kayıt).

İçerik:
  * kayıt dosya biçimi : <ad>.npy (complex64 ham I/Q, 1.0 = ADC tam ölçeği) + <ad>.json (ayarlar)
                         MATLAB (matlab/sdr/lib/npy_yaz.m, kayit_kaydet.m) aynı biçimi yazar.
  * TX referansı       : tx_reference(meta) -> kayıttaki vericinin gönderdiği çerçeve bitleri.
                         .json'da "tx_cerceveler_hex" varsa oradan (MATLAB vericisi), yoksa
                         tx_seed / tx_n_frames ile Python'un sensör üretecinden.
  * tx_waveform()      : Python vericisinin dalgası (sentetik kayıtlar ve testler için).
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sdrtmr import params as P, tx, packet  # noqa: E402
from sdrtmr.plotting import ROOT  # noqa: E402

KAYIT_DIR = os.path.join(ROOT, "kayitlar")          # ham kayıtlar (git'e eklenmez, büyük)


# ------------------------------------------------------------------ dalga biçimi
def tx_waveform(n_frames=16, seed=2026, amplitude=0.7):
    """Python vericisinin tekrar edeceği dalga: n_frames sensör çerçevesi + boşluklar.

    Döndürür: (complex64 dalga, çerçeve bitleri listesi)
    """
    frames, _, _ = tx.make_sensor_frames(n_frames, seed=seed)
    wf, _ = tx.build_burst_waveform(frames, amplitude=amplitude)
    return wf.astype(np.complex64), frames


def frames_to_hex(frames):
    """Çerçeve bitleri -> hex metin listesi (her çerçeve 640 bit = 160 karakter)."""
    return [packet.bits_to_bytes(f).hex() for f in frames]


def hex_to_frames(hex_list):
    return [np.unpackbits(np.frombuffer(bytes.fromhex(h), dtype=np.uint8)) for h in hex_list]


def tx_reference(meta, amplitude=0.7):
    """Kaydın vericisinin gönderdiği şey: (dalga, çerçeve bitleri, sensör verisi, yükler).

    MATLAB vericisinin sensör gürültüsü numpy'ninkinden farklıdır (taşınabilir üreteç,
    matlab/sdr/lib/tasinabilir_randn.m). Bu yüzden MATLAB'ın aldığı kayıtlarda gönderilen
    çerçeveler .json'a "tx_cerceveler_hex" olarak yazılır ve burada oradan okunur.
    """
    if "tx_cerceveler_hex" in meta:
        frames = hex_to_frames(meta["tx_cerceveler_hex"])
        wf, _ = tx.build_burst_waveform(frames, amplitude=amplitude)
        payloads = [packet.parse_body(f[len(packet.SYNC_BITS):])["payload"] for f in frames]
        data = np.concatenate([np.frombuffer(p, dtype=">i2").reshape(-1, 4) for p in payloads])
        return wf.astype(np.complex64), frames, data, payloads
    frames, data, payloads = tx.make_sensor_frames(meta.get("tx_n_frames", 16), seed=meta.get("tx_seed", 2026))
    wf, _ = tx.build_burst_waveform(frames, amplitude=amplitude)
    return wf.astype(np.complex64), frames, data, payloads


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
