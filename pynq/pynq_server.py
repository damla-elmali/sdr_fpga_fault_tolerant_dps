"""
pynq_server.py -- PYNQ-Z1 üzerinde çalışan TCP sunucusu (PC <-> FPGA köprüsü).

Ne yapar?
  PC'den gelen komutları (pynq/link_protocol.py biçiminde) alır, FPGA'daki fir_tmr_axi donanımına
  uygular (fir_tmr_driver.FirTmrHardware) ve sonucu geri gönderir. Tek seferde tek istemci.

Çalıştırma:
  Kartta (PYNQ Linux, root yetkisi DMA için gerekir):
      sudo python3 pynq_server.py                    # 0.0.0.0:5555, overlay/fir_tmr.bit yüklenir
  PC'de, kart olmadan (aynı protokol, bit-doğru Python modeli ile):
      python3 pynq/pynq_server.py --mock --port 5555
      python3 python/06_baglanti_testi.py --fpga tcp:127.0.0.1

Neden ayrı bir sunucu?  PC tarafı (SDR kaydı, alıcı, çizimler) ağır kütüphaneler kullanır ve PC'de
çalışır; kart yalnızca "veriyi FPGA'dan geçir" işini yapar. Arada basit, belgelenmiş bir TCP protokolü
olması, iki tarafın ayrı ayrı test edilmesini sağlar (mock sunucu <-> gerçek istemci, gerçek sunucu <->
06_baglanti_testi.py).
"""
import argparse
import os
import socket
import sys
import time
import traceback

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from link_protocol import send_msg, recv_msg  # noqa: E402


def make_backend(mock: bool, notmr: bool = False):
    if mock:
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "python"))
        from sdrtmr.link import ModelBackend
        return ModelBackend(tmr=not notmr)
    from fir_tmr_driver import FirTmrHardware
    return FirTmrHardware()


def handle(backend, header, payload):
    cmd = header.get("cmd")
    if cmd == "info":
        return {"ok": True, "info": backend.info()}, b""
    if cmd == "echo":
        return {"ok": True}, payload
    if cmd == "load_schedule":
        sched = {m: [tuple(e) for e in v] for m, v in header["schedule"].items()}
        backend.load_schedule(sched)
        return {"ok": True}, b""
    if cmd == "set_coefs":
        backend.set_coefs(header["coefs"], header.get("mask", 7))
        return {"ok": True}, b""
    if cmd == "coef_reset":
        backend.coef_reset()
        return {"ok": True}, b""
    if cmd == "run":
        x = np.frombuffer(payload, dtype="<i2")
        t = time.perf_counter()
        out, cnt = backend.run(x, inj=bool(header.get("inj", False)))
        dt = time.perf_counter() - t
        return {"ok": True, "counters": cnt, "elapsed_s": dt}, np.ascontiguousarray(out, dtype="<i2").tobytes()
    return {"ok": False, "error": f"bilinmeyen komut: {cmd}"}, b""


def serve(backend, host, port, once=False):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port))
    srv.listen(1)
    print(f"[pynq_server] {host}:{port} dinleniyor, arka uç: {backend.info()}", flush=True)
    while True:
        conn, addr = srv.accept()
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        print(f"[pynq_server] bağlantı: {addr}", flush=True)
        try:
            while True:
                try:
                    h, p = recv_msg(conn)
                except ConnectionError:
                    break
                try:
                    rh, rp = handle(backend, h, p)
                except Exception as e:  # hatayı istemciye bildir, sunucu çalışmaya devam etsin
                    traceback.print_exc()
                    rh, rp = {"ok": False, "error": repr(e)}, b""
                send_msg(conn, rh, rp)
        finally:
            conn.close()
            print("[pynq_server] bağlantı kapandı", flush=True)
        if once:
            break
    srv.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=5555)
    ap.add_argument("--mock", action="store_true", help="donanım yerine bit-doğru Python modeli")
    ap.add_argument("--notmr", action="store_true", help="(--mock ile) TMR'siz tasarımı taklit et")
    ap.add_argument("--once", action="store_true", help="ilk bağlantı kapanınca çık (testler için)")
    a = ap.parse_args()
    serve(make_backend(a.mock, a.notmr), a.host, a.port, a.once)
