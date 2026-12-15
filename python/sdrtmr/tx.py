"""
tx.py -- Uydu A vericisi: bitler -> BPSK sembolleri -> RRC darbe şekillendirme -> taban bant.

Verici kayan noktalı (float) çalışır, çünkü bilgisayarda (TX-PC) çalışıyor ve
korumaya çalıştığımız blok DEĞİL. SDR'ye giden örnekler complex64 ([-1, 1)) olur;
UHD bunları DAC için sc16'ya çevirir.
"""
from __future__ import annotations

import numpy as np

from . import params as P
from . import packet, rrc, sensor


def pulse_shape(symbols, sps=P.SPS, alpha=P.ALPHA, span=P.SPAN):
    """Sıfır ekleyerek yukarı örnekle, RRC ile süz. Çıkış gecikmesi: span*sps/2 örnek."""
    h = rrc.rrc_taps(alpha, sps, span)
    up = np.zeros(len(symbols) * sps, dtype=complex)
    up[::sps] = symbols
    return np.convolve(up, h)


def build_burst_waveform(frames_bits, gap=P.GAP_SAMPLES, amplitude=0.7):
    """Birden fazla çerçeveyi aralarında boşluk bırakarak tek dalga biçimine dizer.

    Döndürür: (waveform complex128, starts)  starts[i] = i. çerçevenin ilk sembolünün
    örnek indeksi (RRC gecikmesi dahil) -- simülasyonda 'gerçek değer' (genie) olarak.
    """
    pieces, starts, pos = [], [], 0
    delay = P.SPAN * P.SPS // 2
    for bits in frames_bits:
        w = pulse_shape(packet.bits_to_symbols(bits).astype(complex))
        starts.append(pos + delay)
        pieces.append(w)
        pieces.append(np.zeros(gap, dtype=complex))
        pos += len(w) + gap
    wf = np.concatenate(pieces)
    wf *= amplitude / np.max(np.abs(wf))
    return wf, np.array(starts)


def make_sensor_frames(n_packets, seed=0, seq0=0):
    """Sensör verisi üret, paketle. Döndürür: (frames_bits listesi, sensör dizisi, payloads)."""
    data = sensor.generate(n_packets, seed)
    payloads = sensor.to_payloads(data)
    frames = [packet.build_frame(seq0 + i, p) for i, p in enumerate(payloads)]
    return frames, data, payloads
