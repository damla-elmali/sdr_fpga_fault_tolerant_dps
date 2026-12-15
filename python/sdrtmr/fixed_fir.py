"""
fixed_fir.py -- FIR-TMR donanımının BİT-DOĞRU (bit-true) ve ÇEVRİM-DOĞRU Python modeli.

Bu model, hdl/src/fir_core.vhd ve hdl/src/fir_tmr.vhd ile *her çıkış kelimesinde
birebir aynı* sonucu verecek şekilde yazılmıştır (bkz. python/05_hdl_test_vektorleri.py
ve hdl/scripts/run_sim.sh). Böylece:
    - FPGA çıkışı = bu modelin çıkışı  ->  donanım doğru
    - hata enjeksiyonlu çıkış = bu modelin hatalı çıkışı  ->  enjeksiyon doğru
    - bu modelin hatası = analitik formül (faults.py)  ->  analitik model doğru

DONANIM YAPISI (her "adım" t = kabul edilen bir giriş örneği, AXI-Stream'de ce=1):

    giriş akışı:  I0 Q0 I1 Q1 I2 ...   (kanal-aralanmış, N_CH = 2)

    r[0] <= x[t];  r[i] <= r[i-1]              gecikme hattı, L = 2*(N-1)+1 = 65 yazmaç
    p[k] <= r[2k] * c[k]                       33 çarpım yazmacı ("ara işlem yazmacı")
    6 seviyeli boru hattı toplama ağacı        (hata enjeksiyonu yok)
    y    <= doyur( (toplam + 2^14) >> 15 )     çıkış yazmacı, 16 bit

Neden tap'lar r[0], r[2], r[4] ... ?  Çünkü I ve Q sırayla geliyor: r[2k], aynı
kanalın k örnek önceki değeridir. Tek bir FIR çekirdeği, iki ayrı reel FIR'ın
(I ve Q) işini yapar; çarpıcı sayısı N, gecikme hattı 2N-1 olur. Böylece I/Q için
DSP sayısı İKİ KATINA ÇIKMAZ. (docs/faz2/02_fir_tmr_mimarisi.md)

Akış çıkışı: giriş kelimesi t kabul edildiği saat çevriminde çıkışa giden kelime,
y yazmacının O ANKİ (güncellenmeden önceki) değeridir. Sonuç olarak:

    out[t] = Q( sum_k c[k] * x[t - 9 - 2k] )      (STREAM_DELAY = 9)

HATA ENJEKSİYONU ANLAMI: adım t0'da (t0. giriş örneği kabul edilirken) hedef
yazmaca YAZILAN değerin `bit` numaralı biti ters çevrilir. Bu, fiziksel SEU'nun
tam karşılığıdır: yazmaç içeriği bir kez bozulur, sonra devre normal çalışır.
"""
from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from . import params as P


# ------------------------------------------------------------------ yardımcılar
def to_unsigned(v, width):
    return np.asarray(v, dtype=np.int64) & ((1 << width) - 1)


def to_signed(u, width):
    u = np.asarray(u, dtype=np.int64)
    return np.where(u >= (1 << (width - 1)), u - (1 << width), u)


def flip_bit(v, bit, width):
    """İşaretli `width` bitlik değer(ler)in `bit` numaralı bitini ters çevir."""
    return to_signed(to_unsigned(v, width) ^ (1 << bit), width)


def round_shift_sat(s, shift=P.SHIFT, w_out=P.W_OUT):
    """Yarıyı yukarı yuvarla, aritmetik sağa kaydır, doyur. VHDL ile birebir aynı."""
    s = np.asarray(s, dtype=np.int64)
    r = (s + (1 << (shift - 1))) >> shift       # Python >> negatiflerde aritmetik kaydırma
    lo, hi = -(1 << (w_out - 1)), (1 << (w_out - 1)) - 1
    return np.clip(r, lo, hi)


# ------------------------------------------------------------------ tek çekirdek
def run_core(x, coefs, faults=(), reloads=(), return_internal=False):
    """Tek FIR çekirdeğini çevrim-doğru simüle eder.

    x       : int dizi (kanal-aralanmış 16 bit örnekler), uzunluk T
    coefs   : int dizi, N_TAPS adet Q1.15 katsayı (reset değerleri)
    faults  : [(t0, target, index, bit), ...]  target in {"delay","coef","prod","out"}
    reloads : [t, ...]  bu adımlarda katsayılar reset değerine yeniden yüklenir (onarım)

    Döndürür: out (akış çıkışı, uzunluk T); return_internal=True ise ayrıca
              'sum' (yuvarlama öncesi toplam, out ile hizalı) ve iç durumlar.
    """
    x = np.asarray(x, dtype=np.int64)
    coefs = np.asarray(coefs, dtype=np.int64)
    T, L, N, C = len(x), P.L_DELAY, len(coefs), P.N_CH
    assert L == C * (N - 1) + 1

    # R[t, i] = adım t'den sonra r[i] = x[t-i]
    xpad = np.concatenate([np.zeros(L - 1, dtype=np.int64), x])
    R = sliding_window_view(xpad, L)[:, ::-1]
    # CF[t, k] = adım t'den sonra c[k]
    CF = np.broadcast_to(coefs, (T, N))

    faults = sorted(faults, key=lambda f: f[0])
    if any(f[1] in ("delay", "coef") for f in faults) or len(reloads):
        R = R.copy()
        CF = CF.copy()
    for (t0, tgt, idx, bit) in faults:
        if tgt == "delay":
            # bozuk değer her adımda bir sonraki yazmaca kayar (köşegen)
            m = np.arange(0, min(L - idx, T - t0))
            R[t0 + m, idx + m] = flip_bit(R[t0 + m, idx + m], bit, P.W_DATA)
        elif tgt == "coef":
            # katsayı yazmacı yeniden yazılana kadar bozuk kalır (süreğen)
            nxt = [r for r in reloads if r > t0]
            end = min(nxt) if nxt else T
            # XOR'lar üst üste binebilir; her bozulma bir sonraki onarıma kadar sürer
            CF[t0:end, idx] = flip_bit(CF[t0:end, idx], bit, P.W_COEF)

    # Pp[t, k] = adım t'den sonra p[k] = r[2k] * c[k] (adım t-1 değerleri)
    taps = R[:, ::C]                       # T x N
    prod_now = taps * CF                   # adım t'deki r ve c ile çarpım
    Pp = np.zeros((T, N), dtype=np.int64)
    Pp[1:] = prod_now[:-1]
    for (t0, tgt, idx, bit) in faults:
        if tgt == "prod":
            Pp[t0, idx] = flip_bit(Pp[t0, idx], bit, P.W_PROD)

    # SUM[t] = sum_k Pp[t-6, k]   (6 seviyeli ağaç, ara seviyelere hata yok)
    psum = Pp.sum(axis=1)
    SUM = np.zeros(T, dtype=np.int64)
    SUM[P.TREE_LEVELS:] = psum[:T - P.TREE_LEVELS]

    # Y[t] = Q(SUM[t-1]),  çıkış yazmacı
    Y = np.zeros(T, dtype=np.int64)
    Y[1:] = round_shift_sat(SUM[:-1])
    for (t0, tgt, idx, bit) in faults:
        if tgt == "out":
            Y[t0] = flip_bit(Y[t0], bit, P.W_OUT)

    # akış çıkışı: out[t] = Y[t-1]
    out = np.zeros(T, dtype=np.int64)
    out[1:] = Y[:-1]
    if not return_internal:
        return out
    sum_aligned = np.zeros(T, dtype=np.int64)       # out[t] = Q(sum_aligned[t]) (out hatası hariç)
    sum_aligned[2:] = SUM[:-2]
    return {"out": out, "sum": sum_aligned}


# ------------------------------------------------------------------ TMR
def majority(a, b, c, width=P.W_OUT):
    """Bit başına çoğunluk oylayıcı: Y = (A&B) | (A&C) | (B&C)."""
    ua, ub, uc = (to_unsigned(v, width) for v in (a, b, c))
    return to_signed((ua & ub) | (ua & uc) | (ub & uc), width)


def run_tmr(x, coefs, sched=None, reloads=(), tmr=True):
    """Üç çekirdek + oylayıcı + uyuşmazlık bayrakları.

    sched: {"A": [faults], "B": [...], "C": [...]}   (modül başına bağımsız çizelge)
    tmr=False: sadece A çekirdeği vardır; oylayıcı çıkışı = A (TMR'siz tasarım)
    """
    sched = sched or {}
    # coefs: tek dizi (üç modül aynı) veya {"A": dizi, ...} (modüllerin katsayı durumu farklıysa,
    # ör. önceki bloklardan kalan süreğen katsayı hataları -- PYNQ sahte arka ucu böyle kullanır)
    cm = coefs if isinstance(coefs, dict) else {m: coefs for m in P.MODULES}
    outs = {m: run_core(x, cm[m], sched.get(m, ()), reloads) for m in P.MODULES}
    if tmr:
        v = majority(outs["A"], outs["B"], outs["C"])
    else:
        v = outs["A"].copy()
    res = dict(outs)
    res["V"] = v
    for m in P.MODULES:
        res["mm_" + m] = outs[m] != v
    res["triple_diff"] = (outs["A"] != outs["B"]) & (outs["B"] != outs["C"]) & (outs["A"] != outs["C"])
    return res


# ------------------------------------------------------------------ yardımcı arayüzler
def float_reference(x, coefs):
    """Kayan noktalı referans (sabit nokta etkisini görmek için): aynı gecikmeyle."""
    x = np.asarray(x, dtype=float)
    T, C = len(x), P.N_CH
    y = np.zeros(T)
    for k, ck in enumerate(np.asarray(coefs, dtype=float)):
        d = P.STREAM_DELAY + C * k
        y[d:] += ck * x[:T - d]
    return y / 2 ** P.SHIFT


def interleave(i, q):
    s = np.empty(2 * len(i), dtype=np.int64)
    s[0::2], s[1::2] = i, q
    return s


def deinterleave(s):
    return np.asarray(s[0::2]), np.asarray(s[1::2])


def filter_iq(i, q, coefs, sched=None, tmr=True):
    """Kolaylık: I/Q dizilerini FPGA'nın göreceği biçimde işler ve gecikmeyi atar.

    Akışın sonuna STREAM_DELAY kadar sıfır eklenir (boru hattını boşaltmak için),
    çıkışın ilk STREAM_DELAY kelimesi atılır. PYNQ sürücüsü de aynı şeyi yapar.
    Döndürür: res sözlüğü; her anahtar için (I, Q) dizileri.
    """
    s = interleave(np.asarray(i), np.asarray(q))
    s = np.concatenate([s, np.zeros(P.STREAM_DELAY + (P.STREAM_DELAY % 2), dtype=np.int64)])
    res = run_tmr(s, coefs, sched, tmr=tmr)
    d = P.STREAM_DELAY
    n = 2 * len(i)
    out = {}
    for k in ("A", "B", "C", "V"):
        o = res[k][d:d + n]
        out[k] = (o[0::2], o[1::2])
    for k in ("mm_A", "mm_B", "mm_C", "triple_diff"):
        out[k] = res[k]
    return out
