"""
sensor.py -- Uydu A'nın görev yükü: SENTETİK sensör telemetrisi.

Senaryo: Uydu A, LEO'da bir uzay havası (space weather) uydusu. Her paket 8 kayıt
taşır; her kayıt 4 adet int16 ölçümdür:
    doz hızı   [µGy/h x 10]   Güney Atlantik Anomalisi (SAA) geçişinde sıçrar
    sıcaklık   [0.01 °C]       yörünge boyunca güneş/gölge ile salınır
    Bx, By     [nT]            yörüngeye bağlı manyetik alan bileşenleri
Bu veri gerçek değildir; yalnızca "anlamlı, sürekli, grafiği çizilebilir" bir yük
olsun diye üretilir. Gönderilen ve alınan eğriler üst üste çizildiğinde paket
hataları gözle görülür.
"""
import numpy as np

from . import params as P

RECORDS_PER_PACKET = P.PAYLOAD_BYTES // 8      # 8 kayıt x 4 alan x 2 bayt = 64 bayt
FIELDS = ("doz_hizi", "sicaklik", "Bx", "By")


def generate(n_packets: int, seed: int = 0) -> np.ndarray:
    """(n_packets*8, 4) int16 dizisi. Yaklaşık bir yörünge 'zamanı sıkıştırılmış' olarak."""
    rng = np.random.default_rng(seed)
    n = n_packets * RECORDS_PER_PACKET
    ph = np.linspace(0, 2 * np.pi, n, endpoint=False)          # bir yörünge
    saa = np.exp(-((ph - 4.0) / 0.25) ** 2)                     # SAA geçişi
    dose = 50 + 2000 * saa + rng.normal(0, 8, n)
    temp = 1500 + 1200 * np.tanh(3 * np.sin(ph)) + rng.normal(0, 15, n)
    bx = 25000 * np.cos(ph) + rng.normal(0, 150, n)
    by = 12000 * np.sin(2 * ph) + rng.normal(0, 150, n)
    data = np.stack([dose, temp, bx, by], axis=1)
    return np.clip(np.round(data), -32768, 32767).astype(">i2")


def to_payloads(data: np.ndarray):
    d = np.asarray(data, dtype=">i2").reshape(-1, RECORDS_PER_PACKET, 4)
    return [blk.tobytes() for blk in d]


def from_payload(payload: bytes) -> np.ndarray:
    return np.frombuffer(payload, dtype=">i2").reshape(RECORDS_PER_PACKET, 4).astype(np.int64)
