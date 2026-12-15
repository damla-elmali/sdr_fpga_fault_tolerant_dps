"""
05_hdl_test_vektorleri.py -- VHDL testbench'leri için girdi + BEKLENEN çıktı dosyaları üretir.

Çalıştır:  cd python && python 05_hdl_test_vektorleri.py
Sonra:     bash hdl/scripts/run_sim.sh          (GHDL ile tüm testbench'ler)
Üretir:    data/tb/<durum>/...
Açıklama:  docs/faz2/05_vhdl_ve_testbench.md

Mantık: Beklenen çıktıyı Python bit-true modeli (fixed_fir.py) hesaplar. VHDL
testbench'i aynı girdiyi ve aynı hata çizelgesini donanıma uygular ve HER ÇIKIŞ
KELİMESİNİ karşılaştırır. Tek bir bit farkı bile hata sayılır.

Durumlar:
  hatasiz : gerçekçi BPSK IQ (gürültü + CFO), hata yok             -> FIR ve oylayıcı doğru mu?
  tekil   : her hedef türünden tek hatalar (A, B, C'de ayrı anlarda) + katsayı onarımı
  poisson : üç modülde bağımsız, yoğun rastgele hatalar (çakışmalar dahil -> TMR bazen yanılır)
  axi     : poisson çizelgesi AXI-Lite ile yüklenir, akış rastgele boşluklu (fir_tmr_axi testi)
"""
import os

import numpy as np

from sdrtmr import params as P
from sdrtmr import rrc, fixed_fir as F, faults as FL, tx, channel
from sdrtmr.plotting import ROOT

C = rrc.quantize_l1(rrc.rrc_taps(P.ALPHA, P.SPS, P.SPAN), P.W_COEF)
TGT = P.TARGETS


def bpsk_stream(n_frames, seed):
    frames, _, _ = tx.make_sensor_frames(n_frames, seed=seed)
    wf, _ = tx.build_burst_waveform(frames)
    i, q = channel.apply(wf, ebn0_db=12, cfo_hz=5000, phase=0.4, delay_samples=0.7,
                         rng=np.random.default_rng(seed))
    return F.interleave(i, q)


def write_direct(name, x, sched, reloads=()):
    """Doğrudan fir_tmr testbench'i için: her satır bir adım (18 tamsayı)."""
    d = os.path.join(ROOT, "data", "tb", name)
    os.makedirs(d, exist_ok=True)
    res = F.run_tmr(x, C, sched, reloads=reloads)
    T = len(x)
    ctl = np.zeros((T, 12), dtype=np.int64)
    for mi, m in enumerate(P.MODULES):
        for (t0, tgt, idx, bit) in sched.get(m, ()):
            ctl[t0, 4 * mi:4 * mi + 4] = (1, TGT[tgt], idx, bit)
    rl = np.zeros(T, dtype=np.int64)
    rl[list(reloads)] = 1
    rows = np.column_stack([x, ctl, rl, res["V"], res["A"], res["B"], res["C"]])
    np.savetxt(os.path.join(d, "vectors.txt"), rows, fmt="%d")
    FL.save_schedule_csv(os.path.join(d, "schedule.csv"), sched)
    nbad = int(np.sum(res["V"] != F.run_tmr(x, C)["V"]))
    print(f"  {name:8s}: {T} adım, hata sayısı A/B/C = "
          f"{len(sched.get('A', ()))}/{len(sched.get('B', ()))}/{len(sched.get('C', ()))}, "
          f"oylayıcı çıkışının hatasız referanstan farklı olduğu adım: {nbad}")
    return res


def write_axi(name, x, sched):
    d = os.path.join(ROOT, "data", "tb", name)
    os.makedirs(d, exist_ok=True)
    res = F.run_tmr(x, C, sched)
    np.savetxt(os.path.join(d, "x.txt"), x, fmt="%d")
    with open(os.path.join(d, "sched.txt"), "w") as f:
        for mi, m in enumerate(P.MODULES):
            for e in sched.get(m, ()):
                w = FL.encode_entry(*e)
                f.write(f"{mi} {w & 0xFFFFFFFF} {w >> 32}\n")
    lens = [len(sched.get(m, ())) for m in P.MODULES]
    np.savetxt(os.path.join(d, "expected.txt"),
               np.column_stack([res["V"], res["A"], res["B"], res["C"]]), fmt="%d")
    cnt = [len(x), int(res["mm_A"].sum()), int(res["mm_B"].sum()), int(res["mm_C"].sum()),
           int(res["triple_diff"].sum())] + lens
    with open(os.path.join(d, "counters.txt"), "w") as f:
        f.write(" ".join(str(v) for v in cnt) + "\n")
    with open(os.path.join(d, "lens.txt"), "w") as f:
        f.write(" ".join(str(v) for v in lens) + "\n")
    print(f"  {name:8s}: {len(x)} kelime, beklenen sayaçlar "
          f"(örnek, mmA, mmB, mmC, üçlü, ateşA, ateşB, ateşC) = {cnt}")


print("VHDL test vektörleri üretiliyor:")
x = bpsk_stream(2, seed=11)[:5000]
write_direct("hatasiz", x, {})

sched = {"A": [(400, "delay", 0, 15), (900, "delay", 37, 9), (1500, "prod", 16, 30),
               (2100, "out", 0, 14), (2600, "coef", 16, 13)],
         "B": [(700, "delay", 64, 15), (1800, "prod", 0, 31), (3200, "coef", 5, 15)],
         "C": [(1200, "out", 0, 15), (2400, "delay", 20, 12)]}
write_direct("tekil", x, FL.validate(sched), reloads=[3000, 3600])

rng = np.random.default_rng(5)
psched, dropped = FL.poisson_schedule(len(x), lam=8e-7, rng=rng)
psched = FL.validate(psched)
write_direct("poisson", x, psched)
write_axi("axi", x, psched)
