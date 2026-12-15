"""
packet.py -- Çerçeve (paket) yapısı: önsöz, CCSDS senkron işareti, rastgeleleştirici, CRC.

Bir çerçeve (640 sembol = 640 bit, BPSK'de bit = sembol):

    | önsöz 64 | ASM 32 | ---------- rastgeleleştirilmiş 544 bit ---------- |
                         | sıra no 16 | yük 512 (64 bayt) | CRC-16 16 |

- Önsöz (0101...): alıcıda zamanlama ve faz/frekans kestirimi için bilinen semboller.
- ASM 0x1ACFFC1D: CCSDS 131.0-B "Attached Sync Marker". Çerçevenin başını bulmak
  ve BPSK'nin 180° faz belirsizliğini çözmek için (bilinen dizi).
- Rastgeleleştirici (CCSDS pseudo-randomizer, h(x) = x^8+x^7+x^5+x^3+1): veri uzun
  süre sabit kalsa bile (ör. sensör değeri değişmiyor) sembol geçişleri olsun diye.
  Zamanlama kestiricisi geçişlere ihtiyaç duyar.
- CRC-16-CCITT (poly 0x1021, başlangıç 0xFFFF): çerçevenin hatasız alınıp
  alınmadığını anlamak için. CRC DÜZELTMEZ, sadece TESPİT eder.

Bit -> sembol eşlemesi: bit 0 -> +1, bit 1 -> -1.
"""
from __future__ import annotations

import numpy as np

from . import params as P


def bytes_to_bits(b: bytes) -> np.ndarray:
    return np.unpackbits(np.frombuffer(bytes(b), dtype=np.uint8))


def bits_to_bytes(bits) -> bytes:
    return np.packbits(np.asarray(bits, dtype=np.uint8)).tobytes()


def int_to_bits(v: int, n: int) -> np.ndarray:
    return np.array([(v >> (n - 1 - i)) & 1 for i in range(n)], dtype=np.uint8)


def bits_to_int(bits) -> int:
    v = 0
    for b in bits:
        v = (v << 1) | int(b)
    return v


def crc16_ccitt(data: bytes, init: int = 0xFFFF) -> int:
    crc = init
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


def ccsds_randomizer(nbits: int) -> np.ndarray:
    """CCSDS sözde-rastgele dizisi. İlk baytlar: FF 48 0E C0 9A 0D 70 BC ..."""
    reg = [1] * 8                      # x^8+x^7+x^5+x^3+1, hepsi 1 ile başlar
    out = np.zeros(nbits, dtype=np.uint8)
    for i in range(nbits):
        out[i] = reg[0]
        fb = reg[0] ^ reg[3] ^ reg[5] ^ reg[7]
        reg = reg[1:] + [fb]
    return out


PREAMBLE_BITS = np.array([i % 2 for i in range(P.PREAMBLE_LEN)], dtype=np.uint8)
ASM_BITS = int_to_bits(P.ASM, 32)
SYNC_BITS = np.concatenate([PREAMBLE_BITS, ASM_BITS])          # 96 bilinen bit
BODY_BITS = P.HEADER_BITS + 8 * P.PAYLOAD_BYTES + P.CRC_BITS   # 544
FRAME_BITS = len(SYNC_BITS) + BODY_BITS                        # 640
RAND = ccsds_randomizer(BODY_BITS)


def bits_to_symbols(bits) -> np.ndarray:
    return 1.0 - 2.0 * np.asarray(bits, dtype=float)


SYNC_SYMBOLS = bits_to_symbols(SYNC_BITS)


def build_frame(seq: int, payload: bytes) -> np.ndarray:
    assert len(payload) == P.PAYLOAD_BYTES
    hdr = (seq & 0xFFFF).to_bytes(2, "big")
    crc = crc16_ccitt(hdr + payload).to_bytes(2, "big")
    body = bytes_to_bits(hdr + payload + crc) ^ RAND
    return np.concatenate([SYNC_BITS, body])


def parse_body(body_bits) -> dict:
    """Rastgeleleştirmeyi geri al, alanları ayır, CRC'yi kontrol et."""
    raw = np.asarray(body_bits, dtype=np.uint8) ^ RAND
    data = bits_to_bytes(raw)
    hdr, payload, crc = data[:2], data[2:2 + P.PAYLOAD_BYTES], data[2 + P.PAYLOAD_BYTES:]
    ok = crc16_ccitt(hdr + payload) == int.from_bytes(crc, "big")
    return {"seq": int.from_bytes(hdr, "big"), "payload": payload, "crc_ok": ok}
