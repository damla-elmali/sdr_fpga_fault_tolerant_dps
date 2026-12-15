"""
faults.py -- Hata çizelgeleri (fault schedule), rastgele hata üreticileri ve
ANALİTİK hata modeli.

Bir hata = (t0, target, index, bit):
    t0     : giriş akışındaki örnek indeksi (kanal-aralanmış akışta, 0'dan)
    target : "delay" | "coef" | "prod" | "out"
    index  : hedef yazmacın numarası (delay: 0..64, coef/prod: 0..32, out: 0)
    bit    : ters çevrilecek bit (delay/coef/out: 0..15, prod: 0..31)

Aynı çizelge dosyası (CSV) üç yerde kullanılır: Python modeli, VHDL testbench'i
ve PYNQ üzerindeki donanım. Bu, dört katmanlı bit-exact doğrulamanın anahtarıdır.
Matematiksel türetim: docs/faz2/03_hata_modeli_matematigi.md
"""
from __future__ import annotations

import csv

import numpy as np

from . import params as P
from .fixed_fir import to_unsigned


# ------------------------------------------------------------------ çizelge G/Ç
def save_schedule_csv(path, sched):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["module", "t0", "target", "index", "bit"])
        for m in P.MODULES:
            for (t0, tgt, idx, bit) in sorted(sched.get(m, ()), key=lambda e: e[0]):
                w.writerow([m, t0, tgt, idx, bit])


def load_schedule_csv(path):
    sched = {m: [] for m in P.MODULES}
    with open(path) as f:
        for row in csv.DictReader(f):
            sched[row["module"]].append((int(row["t0"]), row["target"], int(row["index"]), int(row["bit"])))
    return sched


def encode_entry(t0, target, index, bit) -> int:
    """Donanım çizelge kelimesi (64 bit), hdl/src/fir_tmr_axi.vhd ile aynı düzen:
        [31:0]  t0 (örnek indeksi)
        [33:32] hedef (0 delay, 1 coef, 2 prod, 3 out)
        [46:40] yazmaç indeksi (7 bit)
        [53:48] bit (6 bit)
    """
    return (t0 & 0xFFFFFFFF) | (P.TARGETS[target] << 32) | ((index & 0x7F) << 40) | ((bit & 0x3F) << 48)


def validate(sched):
    """Donanım kısıtları: modül başına en çok SCHED_DEPTH giriş, aynı t0'da en çok
    bir hata (donanım her örnekte bir giriş tüketir), artan t0 sırası."""
    for m in P.MODULES:
        ev = sorted(sched.get(m, ()), key=lambda e: e[0])
        assert len(ev) <= P.SCHED_DEPTH, f"{m}: {len(ev)} > {P.SCHED_DEPTH} giriş"
        ts = [e[0] for e in ev]
        assert len(ts) == len(set(ts)), f"{m}: aynı t0'da birden fazla hata"
        for (t0, tgt, idx, bit) in ev:
            assert 0 <= idx < P.TARGET_COUNT[tgt] and 0 <= bit < P.TARGET_WIDTH[tgt], (m, tgt, idx, bit)
        sched[m] = ev
    return sched


# ------------------------------------------------------------------ üreticiler
def all_single_faults(t0):
    """Bir modüldeki bütün (hedef, yazmaç, bit) üçlülerini tek tek listeler (D3 taraması)."""
    for tgt in ("delay", "coef", "prod", "out"):
        for idx in range(P.TARGET_COUNT[tgt]):
            for bit in range(P.TARGET_WIDTH[tgt]):
                yield (t0, tgt, idx, bit)


def total_state_bits():
    return sum(P.TARGET_COUNT[t] * P.TARGET_WIDTH[t] for t in P.TARGET_COUNT)


def poisson_schedule(T, lam, rng, modules=P.MODULES, targets=("delay", "coef", "prod", "out"),
                     t_min=0):
    """Bağımsız Poisson SEU'ları.

    lam: BİT BAŞINA, ÖRNEK (adım) BAŞINA olay olasılığı (hızlandırılmış).
    Her modülün her biti diğerlerinden bağımsızdır: bir modülde toplam olay sayısı
    ~ Poisson(lam * bit_sayısı * T). Olay anı düzgün, hedef bit düzgün seçilir
    (her bit eşit risk -> geniş yazmaçlar daha sık vurulur, fiziksel olarak doğru).
    Aynı modülde aynı t0'ya denk gelen ikinci olay atılır ve sayılır.
    """
    pool = [(tgt, idx, bit) for tgt in targets for idx in range(P.TARGET_COUNT[tgt])
            for bit in range(P.TARGET_WIDTH[tgt])]
    nbits = len(pool)
    sched, dropped = {}, 0
    for m in modules:
        n = rng.poisson(lam * nbits * (T - t_min))
        ts = rng.integers(t_min, T, size=n)
        picks = rng.integers(0, nbits, size=n)
        seen, ev = set(), []
        for t0, pi in sorted(zip(ts.tolist(), picks.tolist())):
            if t0 in seen:
                dropped += 1
                continue
            seen.add(t0)
            tgt, idx, bit = pool[pi]
            ev.append((t0, tgt, idx, bit))
        sched[m] = ev
    return sched, dropped


# ------------------------------------------------------------------ ANALİTİK MODEL
def delta_of_flip(value, bit, width):
    """Bir bitin ters dönmesinin sayısal değerde yarattığı değişim Δ.

    İkiye tümleyende değer = -b_{W-1} 2^{W-1} + sum_{i<W-1} b_i 2^i
        b < W-1 :  Δ = (1 - 2β) 2^b
        b = W-1 :  Δ = -(1 - 2β) 2^{W-1}     (β: bitin eski değeri)
    """
    beta = (to_unsigned(value, width) >> bit) & 1
    mag = 1 << bit
    return np.where(bit == width - 1, -(1 - 2 * beta) * mag, (1 - 2 * beta) * mag)


def predict_sum_error(x, coefs, fault, T=None):
    """Tek bir hatanın, yuvarlama ÖNCESİ toplamda (out ile hizalı) yaratacağı
    hata dizisini FORMÜLLE hesaplar. fixed_fir.run_core(..., return_internal=True)
    ['sum'] farkı ile BİREBİR aynı olmalıdır (03_bittrue_model_dogrulama.py).

    delay(j,b,t0): bozulan örnek s* = t0 - j.  Δ = flip(x[s*]).
                   e_sum[t0 + 9 + (2k - j)] = Δ c[k],   2k >= j       (N - ceil(j/2) örnek sürer)
    coef(k,b,t0) : Δc = flip(c[k]).  e_sum[t] = Δc x[t - 9 - 2k],  t >= t0 + 9   (süreğen)
    prod(k,b,t0) : Δp = flip(p[k] @ t0).  e_sum[t0 + 8] = Δp            (tek örnek)
    out(b,t0)    : toplamda hata yok; out[t0 + 1] = flip(out)           (tek örnek)
    """
    x = np.asarray(x, dtype=np.int64)
    c = np.asarray(coefs, dtype=np.int64)
    T = len(x) if T is None else T
    e = np.zeros(T, dtype=np.int64)
    t0, tgt, idx, bit = fault
    D, C = P.STREAM_DELAY, P.N_CH
    xs = lambda n: x[n] if 0 <= n < len(x) else 0
    if tgt == "delay":
        d = int(delta_of_flip(xs(t0 - idx), bit, P.W_DATA))
        for k in range(len(c)):
            if C * k >= idx:
                t = t0 + D + (C * k - idx)
                if t < T:
                    e[t] += d * c[k]
    elif tgt == "coef":
        dc = int(delta_of_flip(c[idx], bit, P.W_COEF))
        for t in range(t0 + D, T):
            e[t] += dc * xs(t - D - C * idx)
    elif tgt == "prod":
        # p[k] adım t0'da = r[2k] * c[k], r[2k] adım t0-1'de = x[t0-1-2k]
        p = xs(t0 - 1 - C * idx) * c[idx]
        t = t0 + D - 1
        if t < T:
            e[t] += int(delta_of_flip(p, bit, P.W_PROD))
    return e


def error_duration(fault):
    """Hatanın (toplamda) kaç örnek boyunca etkili olduğu (kanal-aralanmış akışta)."""
    t0, tgt, idx, bit = fault
    if tgt == "delay":
        return P.N_TAPS - int(np.ceil(idx / P.N_CH))      # aynı kanalda etkilenen çıkış sayısı
    if tgt == "coef":
        return np.inf
    return 1
