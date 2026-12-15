"""
link_protocol.py -- PC <-> PYNQ TCP mesaj biçimi (iki tarafta da AYNI dosya kullanılır).

Her mesaj:
    [4 bayt: başlık uzunluğu, big-endian] [JSON başlık] [ikili yük: başlıktaki "nbytes" kadar]

Neden JSON + ikili?  Komutlar ve sayaçlar okunabilir (JSON) olsun, büyük örnek blokları
ise dönüştürmeden, hızlı (ikili, int16 little-endian) gitsin.

Komutlar (PC -> PYNQ):
    {"cmd": "info"}                                     -> kart/arka uç bilgisi
    {"cmd": "echo"} + yük                               -> yükü aynen geri gönder (bağlantı testi)
    {"cmd": "load_schedule", "schedule": {"A": [[t0, hedef, indeks, bit], ...], "B": ..., "C": ...}}
    {"cmd": "set_coefs", "coefs": [...], "mask": 7}     -> katsayı yaz (mask: hangi modüller)
    {"cmd": "coef_reset"}                               -> katsayıları varsayılana döndür (onarım)
    {"cmd": "run", "inj": true} + int16 I/Q aralanmış   -> işle; cevap yükü int16 (n, 4) = [V, A, B, C]
Her cevapta {"ok": true/false, ...} bulunur.
"""
import json
import socket
import struct

MAX_HEADER = 1 << 20


def recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(min(n - len(buf), 1 << 20))
        if not chunk:
            raise ConnectionError("bağlantı kapandı")
        buf.extend(chunk)
    return bytes(buf)


def send_msg(sock: socket.socket, header: dict, payload: bytes = b"") -> None:
    header = dict(header)
    header["nbytes"] = len(payload)
    h = json.dumps(header).encode("utf-8")
    sock.sendall(struct.pack(">I", len(h)) + h)
    if payload:
        sock.sendall(payload)


def recv_msg(sock: socket.socket):
    (hlen,) = struct.unpack(">I", recv_exact(sock, 4))
    if hlen > MAX_HEADER:
        raise ValueError("başlık çok büyük")
    header = json.loads(recv_exact(sock, hlen).decode("utf-8"))
    payload = recv_exact(sock, header.get("nbytes", 0)) if header.get("nbytes", 0) else b""
    return header, payload
