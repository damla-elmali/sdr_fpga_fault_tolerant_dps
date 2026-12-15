"""
link.py -- PC tarafının "FPGA'ya veri gönder, sonucu al" arayüzü.

Ne yapar?
  Üst seviye betikler (06_baglanti_testi.py, 08_uctan_uca_demo.py) FPGA ile hep AYNI arayüzle konuşur:

      fpga = open_fpga("tcp:192.168.2.99")   # gerçek PYNQ-Z1 (kartta pynq/pynq_server.py çalışır)
      fpga = open_fpga("mock")               # kart yok: aynı davranışı bit-doğru Python modeli verir
      fpga.load_schedule(sched)              # hata çizelgesi (modül başına)
      out, cnt = fpga.run(x, inj=True)       # x: int16 I/Q aralanmış; out: (len(x), 4) [V, A, B, C]

  "mock" ile "tcp" arasındaki tek fark sonuçların nereden geldiğidir. Bu sayede bütün PC yazılımı
  kart gelmeden yazılıp test edilir; kart geldiğinde aynı betik "tcp:" ile çalıştırılır ve
  sonuçların mock ile BİREBİR aynı olması beklenir (06_baglanti_testi.py bunu kontrol eder).

Donanım anlambilimi (ModelBackend bunu birebir taklit eder, bkz. hdl/src/fir_tmr_axi.vhd):
  * Her run() başında CLEAR: boru hattı, örnek sayacı, çizelge işaretçileri ve sayaçlar sıfırlanır.
    Yani çizelgedeki t0 değerleri HER BLOĞUN başına göredir ve yüklü çizelge her run'da yeniden ateşlenir.
  * Katsayı yazmaçları CLEAR ile sıfırlanmaz: bir katsayı hatası, coef_reset() (onarım) veya
    set_coefs() çağrılana kadar sonraki bloklarda da sürer. Bu, gerçek SEU'nun davranışıdır.
  * Akışın sonuna PAD=10 sıfır eklenir; çıkışın ilk STREAM_DELAY=9 kelimesi atılır. Böylece
    out[n] giriş x[n]'ye karşılık gelen süzgeç çıkışıdır (gecikme dengelenmiş).
  * Sayaçlar (mm, triple, samples, fired) PAD dahil bütün akış üzerinden sayılır (donanım da öyle).
"""
import socket
import sys
import os

import numpy as np

from . import params as P
from .fixed_fir import run_tmr, flip_bit
from .faults import validate

PAD = 10                        # pynq/fir_tmr_driver.py ile aynı (>= STREAM_DELAY, çift)

# pynq/link_protocol.py hem kartta hem PC'de kullanılan tek dosyadır; buradan içe aktarılır.
_PYNQ_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "pynq")
if _PYNQ_DIR not in sys.path:
    sys.path.insert(0, _PYNQ_DIR)
from link_protocol import send_msg, recv_msg  # noqa: E402


def _norm_sched(sched):
    """{"A": [(t0, hedef, indeks, bit), ...]} -> t0'a göre sıralı liste sözlüğü (JSON uyumlu)."""
    out = {}
    for m in P.MODULES:
        ev = [(int(t0), str(tg), int(ix), int(b)) for (t0, tg, ix, b) in (sched or {}).get(m, [])]
        out[m] = sorted(ev, key=lambda e: e[0])
    return out


class ModelBackend:
    """PYNQ donanımının bit-doğru yazılım eşdeğeri (kart yokken ve doğrulama için)."""

    def __init__(self, tmr=True):
        self.tmr = tmr
        self.default = np.array(default_coefs(), dtype=np.int64)
        self.coefs = {m: self.default.copy() for m in P.MODULES}
        self.sched = {m: [] for m in P.MODULES}

    def info(self):
        return {"n_taps": P.N_TAPS, "n_ch": P.N_CH, "tmr": self.tmr, "inj": True,
                "version": 1, "backend": "model"}

    def echo(self, payload: bytes) -> bytes:
        return bytes(payload)

    def load_schedule(self, sched):
        s = _norm_sched(sched)
        validate(s)
        self.sched = s

    def set_coefs(self, coefs, mask=7):
        for mi, m in enumerate(P.MODULES):
            if mask >> mi & 1:
                self.coefs[m] = np.array(coefs, dtype=np.int64).copy()

    def coef_reset(self):
        self.coefs = {m: self.default.copy() for m in P.MODULES}

    def run(self, x, inj=False):
        x = np.asarray(x, dtype=np.int64)
        s = np.concatenate([x, np.zeros(PAD, dtype=np.int64)])
        T = len(s)
        sched = {m: [e for e in self.sched[m] if e[0] < T] for m in P.MODULES} if inj else {}
        res = run_tmr(s, dict(self.coefs), sched, tmr=self.tmr)
        # süreğen katsayı hatalarını sonraki bloklara taşı
        for m in P.MODULES:
            for (t0, tg, ix, b) in sched.get(m, []):
                if tg == "coef":
                    self.coefs[m][ix] = int(flip_bit(self.coefs[m][ix], b, P.W_COEF))
        if self.tmr:
            mods = P.MODULES
        else:
            mods = ("A",)
        out = np.stack([res["V"], res["A"],
                        res["B"] if self.tmr else np.zeros(T, np.int64),
                        res["C"] if self.tmr else np.zeros(T, np.int64)], axis=1)
        d = P.STREAM_DELAY
        cnt = {"samples": T,
               "mm": [int(res["mm_" + m].sum()) if m in mods else 0 for m in P.MODULES],
               "triple": int(res["triple_diff"].sum()) if self.tmr else 0,
               "fired": [len(sched.get(m, [])) for m in P.MODULES]}
        return out[d:d + len(x)].astype(np.int16), cnt

    def close(self):
        pass


def default_coefs():
    """FPGA'daki reset değerleriyle aynı Q1.15 katsayılar (02_katsayi_uret.py ile aynı hesap)."""
    from .rrc import rrc_taps, quantize_l1
    return quantize_l1(rrc_taps(P.ALPHA, P.SPS, P.SPAN), P.W_COEF)


class FpgaClient:
    """PYNQ-Z1 üzerindeki pynq_server.py'ye TCP istemcisi. ModelBackend ile aynı yöntemler."""

    def __init__(self, host=P.PYNQ_DEFAULT_IP, port=P.PYNQ_PORT, timeout=30.0):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def _call(self, header, payload=b""):
        send_msg(self.sock, header, payload)
        h, p = recv_msg(self.sock)
        if not h.get("ok", False):
            raise RuntimeError("PYNQ hatası: " + str(h.get("error")))
        return h, p

    def info(self):
        return self._call({"cmd": "info"})[0]["info"]

    def echo(self, payload: bytes) -> bytes:
        return self._call({"cmd": "echo"}, payload)[1]

    def load_schedule(self, sched):
        s = _norm_sched(sched)
        validate(s)
        self._call({"cmd": "load_schedule", "schedule": {m: [list(e) for e in s[m]] for m in s}})

    def set_coefs(self, coefs, mask=7):
        self._call({"cmd": "set_coefs", "coefs": [int(c) for c in coefs], "mask": int(mask)})

    def coef_reset(self):
        self._call({"cmd": "coef_reset"})

    def run(self, x, inj=False):
        x = np.asarray(x, dtype="<i2")
        h, p = self._call({"cmd": "run", "inj": bool(inj), "n": int(len(x))}, x.tobytes())
        out = np.frombuffer(p, dtype="<i2").reshape(-1, 4).copy()
        return out, h["counters"]

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def open_fpga(spec="mock"):
    """'mock' | 'mock-notmr' | 'tcp' | 'tcp:HOST' | 'tcp:HOST:PORT'"""
    if spec == "mock":
        return ModelBackend(tmr=True)
    if spec == "mock-notmr":
        return ModelBackend(tmr=False)
    if spec.startswith("tcp"):
        parts = spec.split(":")
        host = parts[1] if len(parts) > 1 and parts[1] else P.PYNQ_DEFAULT_IP
        port = int(parts[2]) if len(parts) > 2 else P.PYNQ_PORT
        return FpgaClient(host, port)
    raise ValueError("bilinmeyen FPGA tanımı: " + spec)


def filter_iq_blocks(fpga, i, q, inj=False, block=P.BLOCK_SAMPLES):
    """Uzun bir I/Q kaydını BLOCK_SAMPLES'lık (aralanmış kelime) bloklara bölerek işler.

    Her blok bağımsız işlenir (donanım her run'da CLEAR yapar), yani blok başında süzgecin
    gecikme hattı sıfırdır. Bir çıkış kelimesi son L_DELAY-1 = 64 giriş kelimesine bağlı olduğundan
    bloklar OVL = 64 kelime örtüştürülür ve her bloğun ilk OVL çıkışı atılır ("overlap-save").
    Sonuç, tek parça işlemle birebir aynıdır (hatasız durumda).
    Döndürür: {"V": (I,Q), "A": (I,Q), "B": ..., "C": ...}, sayaç listesi.
    """
    x = np.empty(2 * len(i), dtype=np.int16)
    x[0::2], x[1::2] = i, q
    ovl = 2 * (P.N_TAPS - 1)
    step = block - ovl
    outs, cnts = [], []
    start = 0
    while start < len(x):
        lo = max(0, start - ovl)
        seg = x[lo:start + step]
        o, c = fpga.run(seg, inj=inj)
        outs.append(o[start - lo:])
        cnts.append(c)
        start += step
    o = np.concatenate(outs, axis=0)[:len(x)]
    res = {k: (o[0::2, j].astype(np.int64), o[1::2, j].astype(np.int64)) for j, k in enumerate("VABC")}
    return res, cnts
