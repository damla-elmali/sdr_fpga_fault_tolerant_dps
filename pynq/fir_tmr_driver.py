"""
fir_tmr_driver.py -- PYNQ-Z1 üzerinde fir_tmr_axi donanımını süren Python sürücüsü.
(Kartın ARM işlemcisinde, PYNQ Linux'ta çalışır.)

Ne yapar?
  * Overlay'i (pynq/overlay/fir_tmr.bit + .hwh) FPGA'ya yükler
  * AXI-Lite yazmaçları ile: CLEAR, INJ_EN, katsayı yazma/onarım, hata çizelgesi yükleme, sayaç okuma
  * AXI DMA ile: DDR'deki giriş tamponunu PL'ye akıtır, PL çıkışını DDR'e yazdırır

Yazmaç haritası hdl/src/fir_tmr_axi.vhd başlığında. Bu dosyadaki sabitler onunla AYNI olmalıdır.

Hızlı deneme (kartta):
    sudo python3 fir_tmr_driver.py          # INFO okur, kısa bir kendini test çalıştırır
"""
import os

import numpy as np

STREAM_DELAY = 9          # python/sdrtmr/params.py ile aynı
PAD = 10                  # akış sonuna eklenen sıfır sayısı (>= STREAM_DELAY, çift)
TARGETS = {"delay": 0, "coef": 1, "prod": 2, "out": 3}
MODULES = ("A", "B", "C")

R_CTRL, R_INFO, R_SAMPLE = 0x00, 0x04, 0x08
R_MM = (0x0C, 0x10, 0x14)
R_TRIPLE = 0x18
R_FIRED = (0x1C, 0x20, 0x24)
R_COEF_ADDR, R_COEF_DATA = 0x28, 0x2C
R_SCHED_SEL, R_SCHED_ADDR, R_SCHED_LO, R_SCHED_HI = 0x30, 0x34, 0x38, 0x3C
R_LEN = (0x40, 0x44, 0x48)


def encode_entry(t0, target, index, bit):
    return (t0 & 0xFFFFFFFF) | (TARGETS[target] << 32) | ((index & 0x7F) << 40) | ((bit & 0x3F) << 48)


class FirTmrHardware:
    def __init__(self, bitfile=None):
        from pynq import Overlay  # sadece kartta bulunur
        bitfile = bitfile or os.path.join(os.path.dirname(os.path.abspath(__file__)), "overlay", "fir_tmr.bit")
        self.ol = Overlay(bitfile)
        self.dma = self.ol.axi_dma_0
        self.ip = self.ol.fir_tmr_axi_0
        self._inj = False

    # ------------------------------------------------------------ yazmaç erişimi
    def rd(self, off):
        return self.ip.read(off)

    def wr(self, off, val):
        self.ip.write(off, int(val) & 0xFFFFFFFF)

    def info(self):
        v = self.rd(R_INFO)
        return {"n_taps": v & 0xFF, "n_ch": (v >> 8) & 0xFF, "tmr": bool(v >> 16 & 1),
                "inj": bool(v >> 17 & 1), "version": v >> 24, "backend": "pynq"}

    def clear(self, inj=False):
        """Boru hattını, örnek sayacını, çizelge işaretçilerini ve sayaçları sıfırla; INJ_EN ayarla.
        Katsayılar (ve içlerindeki süreğen hatalar) KORUNUR."""
        self.wr(R_CTRL, 1 | (2 if inj else 0))
        self._inj = inj

    def coef_reset(self):
        """Onarım: üç modülün katsayılarını varsayılana döndür (süreğen hataları temizler)."""
        self.wr(R_CTRL, 4 | (2 if self._inj else 0))

    def set_coefs(self, coefs, mask=7):
        for k, c in enumerate(coefs):
            self.wr(R_COEF_ADDR, k | (mask << 8))
            self.wr(R_COEF_DATA, int(c) & 0xFFFF)

    def load_schedule(self, sched):
        for mi, m in enumerate(MODULES):
            ev = sorted(sched.get(m, []), key=lambda e: e[0])
            if len(ev) > 256:
                raise ValueError(f"{m}: en fazla 256 hata")
            self.wr(R_SCHED_SEL, mi)
            for a, e in enumerate(ev):
                w = encode_entry(*e)
                self.wr(R_SCHED_ADDR, a)
                self.wr(R_SCHED_LO, w & 0xFFFFFFFF)
                self.wr(R_SCHED_HI, w >> 32)
            self.wr(R_LEN[mi], len(ev))

    def counters(self):
        return {"samples": self.rd(R_SAMPLE),
                "mm": [self.rd(r) for r in R_MM], "triple": self.rd(R_TRIPLE),
                "fired": [self.rd(r) for r in R_FIRED]}

    # ------------------------------------------------------------ veri işleme
    def run(self, x, inj=False):
        """x: int16 I/Q aralanmış örnekler. Döndürür: (out (len(x), 4) int16 [V,A,B,C], sayaçlar)."""
        from pynq import allocate
        x = np.asarray(x, dtype=np.int16)
        n = len(x) + PAD
        inbuf = allocate(shape=(n,), dtype=np.int32)
        outbuf = allocate(shape=(n,), dtype=np.uint64)
        inbuf[:len(x)] = x
        inbuf[len(x):] = 0
        self.clear(inj)
        self.dma.recvchannel.transfer(outbuf)
        self.dma.sendchannel.transfer(inbuf)
        self.dma.sendchannel.wait()
        self.dma.recvchannel.wait()
        w = np.array(outbuf, dtype=np.uint64)
        fields = np.stack([((w >> np.uint64(16 * i)) & np.uint64(0xFFFF)).astype(np.uint16).view(np.int16)
                           for i in range(4)], axis=1)
        inbuf.freebuffer()
        outbuf.freebuffer()
        return fields[STREAM_DELAY:STREAM_DELAY + len(x)].copy(), self.counters()


if __name__ == "__main__":
    hw = FirTmrHardware()
    print("INFO:", hw.info())
    imp = np.zeros(200, dtype=np.int16)
    imp[0] = 32767                      # I kanalına dürtü
    out, cnt = hw.run(imp)
    print("Dürtü yanıtı (I kanalı, oylayıcı), ilk 33 katsayı * 32767 / 2^15:")
    print(out[0::2, 0][:33])
    print("Sayaçlar:", cnt)
