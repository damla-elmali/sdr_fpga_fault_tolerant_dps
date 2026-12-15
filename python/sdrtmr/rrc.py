"""
rrc.py -- Kök yükseltilmiş kosinüs (Root-Raised-Cosine, RRC) filtre tasarımı ve
sabit noktaya (Q1.15) dönüştürme.

Neden RRC?  Vericide RRC ile darbe şekillendirilen sinyal, alıcıda yine RRC ile
(eşleşmiş filtre) süzüldüğünde toplam yanıt yükseltilmiş kosinüs (RC) olur.
RC bir Nyquist darbesidir: sembol anlarında komşu sembollerin katkısı sıfırdır
(ISI = 0). Aynı zamanda alıcı filtresi vericideki darbeye "eşleşmiş" olduğu için
karar anındaki SNR en büyük olur (eşleşmiş filtre teoremi).

Ayrıntılı açıklama: docs/faz2/01_parametre_secimi.md
"""
import numpy as np


def rrc_taps(alpha: float, sps: int, span: int) -> np.ndarray:
    """Birim enerjili (sum h^2 = 1) RRC katsayıları, uzunluk span*sps+1.

    t sembol süresi cinsinden zaman. Formülün iki tekil noktası (t=0 ve
    t = ±1/(4*alpha)) için limit değerleri ayrıca yazılır.
    """
    n = np.arange(-span * sps // 2, span * sps // 2 + 1)
    t = n / sps
    h = np.zeros_like(t, dtype=float)
    for i, ti in enumerate(t):
        if np.isclose(ti, 0.0):
            h[i] = 1.0 + alpha * (4.0 / np.pi - 1.0)
        elif alpha > 0 and np.isclose(abs(ti), 1.0 / (4.0 * alpha)):
            h[i] = (alpha / np.sqrt(2.0)) * (
                (1 + 2 / np.pi) * np.sin(np.pi / (4 * alpha))
                + (1 - 2 / np.pi) * np.cos(np.pi / (4 * alpha)))
        else:
            num = np.sin(np.pi * ti * (1 - alpha)) + 4 * alpha * ti * np.cos(np.pi * ti * (1 + alpha))
            den = np.pi * ti * (1 - (4 * alpha * ti) ** 2)
            h[i] = num / den
    return h / np.sqrt(np.sum(h ** 2))


def quantize_l1(h: np.ndarray, bits: int = 16) -> np.ndarray:
    """Katsayıları işaretli `bits` bitlik tamsayıya çevirir (Q1.(bits-1)).

    Ölçekleme kuralı: sum|c| <= 2^(bits-1)  ("L1 normalizasyonu").
    Sonuç: |x| <= 2^15 olan HER giriş için |sum c*x| <= 2^30 olur, yani
    15 bit sağa kaydırınca çıkış 16 bite sığar -> normal çalışmada taşma
    (overflow) İMKÂNSIZ. Böylece çıkıştaki her anormallik, hata enjeksiyonundan
    kaynaklanır; analitik hata modeli de doyma (saturation) etkisi olmadan
    geçerli kalır. Bedeli: filtre kazancı < 1 (çıkış seviyesi düşer), ama BPSK
    kararı işarete baktığı için kazanç önemsizdir; SNR değişmez.
    """
    full = 2 ** (bits - 1)
    scale = full / np.sum(np.abs(h))
    c = np.round(h * scale).astype(np.int64)
    # Yuvarlama yüzünden toplam birkaç LSB taşabilir: en büyük katsayılardan kırp.
    while np.sum(np.abs(c)) > full:
        k = int(np.argmax(np.abs(c)))
        c[k] -= int(np.sign(c[k]))
    assert np.all(np.abs(c) < full)
    return c


def quantize_peak(h: np.ndarray, bits: int = 16) -> np.ndarray:
    """Alternatif (kullanılmıyor, karşılaştırma için): en büyük katsayı tam ölçek."""
    full = 2 ** (bits - 1) - 1
    return np.round(h / np.max(np.abs(h)) * full).astype(np.int64)
