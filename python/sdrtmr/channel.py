"""
channel.py -- SDR donanımı olmadan deney yapabilmek için RF kanal + alıcı SDR benzetimi.

Gerçek iki-SDR bağlantısında karşılaşılan bozulmaları sırayla uygular:
    1. Zaman kayması (kesirli örnek) ve örnekleme saati farkı (SCO, ppm)
    2. Taşıyıcı frekans kayması (CFO, Hz) ve rastgele başlangıç fazı
    3. Toplamsal beyaz Gauss gürültüsü (AWGN), Eb/N0 ile tanımlı
    4. Alıcı ADC'sinin sc16 çıkışı: int16'ya ölçekle ve yuvarla (AGC yok, sabit kazanç)

Eb/N0 tanımı (BPSK, Eb = Es): Es = sembol başına ortalama enerji (çerçeve
örneklerinden ölçülür), karmaşık örnek başına gürültü varyansı N0 = Es / (Eb/N0).
Birim enerjili eşleşmiş filtre sonrası karar SNR'si 2Eb/N0 olur ve
BER = Q(sqrt(2 Eb/N0)) teorik eğrisi geçerlidir.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import resample_poly

from . import params as P


def time_warp(x, delay_samples=0.0, sco_ppm=0.0, up=16):
    """y[n] = x((n - delay) * (1 + sco)) -- yüksek oranlı yukarı örnekleme + doğrusal ara değer."""
    if delay_samples == 0 and sco_ppm == 0:
        return x
    xu = resample_poly(x, up, 1)
    n = np.arange(len(x))
    tpos = (n - delay_samples) * (1.0 + sco_ppm * 1e-6) * up
    re = np.interp(tpos, np.arange(len(xu)), xu.real, left=0, right=0)
    im = np.interp(tpos, np.arange(len(xu)), xu.imag, left=0, right=0)
    return re + 1j * im


def apply(wf, ebn0_db=None, cfo_hz=0.0, phase=0.0, delay_samples=0.0, sco_ppm=0.0,
          n_symbols=None, fs=P.FS, rng=None, rms_dbfs=-14.0):
    """Kanalı uygula ve sc16 benzeri (I, Q) int16 dizileri döndür."""
    rng = rng or np.random.default_rng()
    y = time_warp(np.asarray(wf, dtype=complex), delay_samples, sco_ppm)
    n = np.arange(len(y))
    y = y * np.exp(1j * (2 * np.pi * cfo_hz * n / fs + phase))
    if ebn0_db is not None:
        ns = n_symbols if n_symbols else len(wf) / P.SPS
        es = np.sum(np.abs(wf) ** 2) / ns
        n0 = es / 10 ** (ebn0_db / 10)
        y = y + np.sqrt(n0 / 2) * (rng.standard_normal(len(y)) + 1j * rng.standard_normal(len(y)))
    return to_sc16(y, rms_dbfs)


def to_sc16(y, rms_dbfs=-14.0):
    """Sabit kazançla int16'ya. rms_dbfs: sinyal+gürültü RMS'i tam ölçeğe göre (tepe payı)."""
    rms = np.sqrt(np.mean(np.abs(y[np.abs(y) > 0]) ** 2))
    g = (2 ** 15) * 10 ** (rms_dbfs / 20) / rms
    i = np.clip(np.round(y.real * g), -32768, 32767).astype(np.int64)
    q = np.clip(np.round(y.imag * g), -32768, 32767).astype(np.int64)
    return i, q
