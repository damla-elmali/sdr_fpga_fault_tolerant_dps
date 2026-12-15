"""
06_baglanti_testi.py -- PC <-> PYNQ-Z1 bağlantısını ve FPGA'nın bit-doğruluğunu adım adım sınar.

Çalıştır:
    cd python
    python 06_baglanti_testi.py                       # kart yok: sahte kart (mock) sunucusu otomatik başlatılır,
                                                      #  TCP protokolü dahil her şey yerelde sınanır
    python 06_baglanti_testi.py --fpga tcp:192.168.2.99   # gerçek kart (kartta: sudo python3 pynq_server.py)
Üretir:    results/06_baglanti/ozet.csv, aktarim_hizi.csv, aktarim_hizi.png
Açıklama:  docs/faz2/07_pc_pynq_baglantisi.md

Testler (her biri GECTI/KALDI yazar; hepsi geçmeden SDR verisine geçmeyin):
  T1 bilgi      : kart cevap veriyor mu, TMR ve enjeksiyon donanımda var mı?
  T2 yankı      : 1 kB..4 MB rastgele veri gönder-al, SHA-256 aynı mı? aktarım hızı?
  T3 dürtü      : I kanalına dürtü -> çıkış = katsayılar (I/Q karışmıyor mu? gecikme 9 mu?)
  T4 bit-doğru  : gerçekçi BPSK I/Q bloğu (hatasız) -> FPGA çıkışı == bit-doğru model, kelime kelime
  T5 enjeksiyon : bilinen tekil hata çizelgesi -> V,A,B,C ve 8 sayaç == model
  T6 süreğenlik : aynı blok tekrar (enjeksiyon kapalı) -> katsayı hatası sürüyor mu? coef_reset onarıyor mu?
  T7 bloklama   : uzun kayıt, örtüşmeli bloklarla işlenince tek parça işlemle aynı mı?
"""
import argparse
import hashlib
import os
import subprocess
import sys
import time

import numpy as np

from sdrtmr import params as P
from sdrtmr import fixed_fir as F, tx, channel
from sdrtmr.link import open_fpga, ModelBackend, filter_iq_blocks, default_coefs
from sdrtmr.plotting import outdir, save, plt, BLUE, ROOT

ap = argparse.ArgumentParser()
ap.add_argument("--fpga", default="selfmock",
                help="selfmock (yerel sahte sunucu + TCP), mock (TCP'siz), tcp:IP")
ap.add_argument("--port", type=int, default=5577)
a = ap.parse_args()

srv = None
spec = a.fpga
if spec == "selfmock":
    srv = subprocess.Popen([sys.executable, os.path.join(ROOT, "pynq", "pynq_server.py"),
                            "--mock", "--host", "127.0.0.1", "--port", str(a.port), "--once"],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    srv.stdout.readline()          # "dinleniyor" satırını bekle
    spec = f"tcp:127.0.0.1:{a.port}"

fpga = open_fpga(spec)
ref = ModelBackend(tmr=True)       # her zaman yerel referans
OUT = outdir("06_baglanti")
rows = []


def report(name, ok, detail):
    rows.append((name, "GECTI" if ok else "KALDI", detail))
    print(f"  [{('GECTI' if ok else 'KALDI'):5s}] {name}: {detail}")


print(f"Bağlantı testi, FPGA = {a.fpga} ({spec})")

# T1 ---------------------------------------------------------------------------------------
info = fpga.info()
report("T1 bilgi", info["n_taps"] == P.N_TAPS and info["n_ch"] == P.N_CH and info["tmr"] and info["inj"],
       str(info))

# T2 ---------------------------------------------------------------------------------------
rng = np.random.default_rng(0)
speeds, all_ok = [], True
if hasattr(fpga, "echo"):
    for nb in [1 << 10, 1 << 14, 1 << 18, 1 << 20, 1 << 22]:
        data = rng.integers(0, 256, nb, dtype=np.uint8).tobytes()
        t = time.perf_counter()
        back = fpga.echo(data)
        dt = time.perf_counter() - t
        ok = hashlib.sha256(back).hexdigest() == hashlib.sha256(data).hexdigest()
        all_ok &= ok
        speeds.append((nb, dt, 2 * nb / dt / 1e6))
    report("T2 yankı", all_ok, "SHA-256 eşleşti; en büyük blokta gidiş-dönüş %.1f MB/s" % speeds[-1][2])
    with open(os.path.join(OUT, "aktarim_hizi.csv"), "w") as f:
        f.write("bayt,sure_s,gidis_donus_MBps\n")
        for r in speeds:
            f.write("%d,%.6f,%.2f\n" % r)
    fig, ax = plt.subplots(figsize=(6, 3.4))
    ax.semilogx([s[0] for s in speeds], [s[2] for s in speeds], "o-", color=BLUE)
    ax.set_xlabel("Blok boyutu [bayt]")
    ax.set_ylabel("Gidiş-dönüş hızı [MB/s]")
    ax.set_title(f"T2: TCP yankı aktarım hızı ({a.fpga})")
    ax.axhline(2 * 4 * P.FS / 1e6, color="#666666", lw=0.8, ls="--")
    ax.text(speeds[0][0], 2 * 4 * P.FS / 1e6, "  gerçek zaman eşiği: 1 MS/s × 4 B × 2 yön", va="bottom",
            fontsize=8, color="#666666")
    save(fig, os.path.join(OUT, "aktarim_hizi.png"))

# T3 ---------------------------------------------------------------------------------------
C = default_coefs()
imp = np.zeros(200, dtype=np.int16)
imp[0] = 32767
out, cnt = fpga.run(imp)
expect = np.round(C * 32767 / 2 ** 15).astype(int)     # c*32767/2^15 ~ c (en fazla 1 LSB yuvarlama farkı)
got_i = out[0::2, 0][:P.N_TAPS].astype(int)
got_q = out[1::2, 0]
ok = np.all(np.abs(got_i - expect) <= 1) and np.all(got_q == 0) and np.all(out[0::2, 0][P.N_TAPS:] == 0)
report("T3 dürtü", ok, "I çıkışı = katsayılar (±1 LSB), Q = 0, 33 sembol sonrası 0")

# T4 ---------------------------------------------------------------------------------------
frames, _, _ = tx.make_sensor_frames(4, seed=3)
wf, _ = tx.build_burst_waveform(frames)
i, q = channel.apply(wf, ebn0_db=10, cfo_hz=7000, phase=1.0, delay_samples=0.3,
                     rng=np.random.default_rng(3))
x = F.interleave(i, q).astype(np.int16)
o_f, c_f = fpga.run(x)
o_r, c_r = ref.run(x)
nd = int(np.sum(o_f != o_r))
report("T4 bit-doğru", nd == 0 and c_f == c_r, f"{len(x)} kelime x 4 çıkış, {nd} fark; sayaçlar {c_f}")

# T5 ---------------------------------------------------------------------------------------
sched = {"A": [(400, "delay", 0, 15), (900, "delay", 37, 9), (1500, "prod", 16, 30),
               (2100, "out", 0, 14), (2600, "coef", 16, 13)],
         "B": [(700, "delay", 64, 15), (1800, "prod", 0, 31), (3200, "coef", 5, 15)],
         "C": [(1200, "out", 0, 15), (2400, "delay", 20, 12)]}
for d in (fpga, ref):
    d.coef_reset()
    d.load_schedule(sched)
o_f, c_f = fpga.run(x, inj=True)
o_r, c_r = ref.run(x, inj=True)
nd = int(np.sum(o_f != o_r))
ref_clean = ModelBackend().run(x)[0][:, 0]           # hatasız çıkış (karşılaştırma için)
v_err = int(np.sum(o_f[:, 0] != ref_clean))
a_err = int(np.sum(o_f[:, 1] != ref_clean))
report("T5 enjeksiyon", nd == 0 and c_f == c_r,
       f"{nd} fark; ateşlenen {c_f['fired']}; hatalı kelime: A={a_err}, V={v_err}")

# T6 ---------------------------------------------------------------------------------------
o_f2, c_f2 = fpga.run(x, inj=False)
o_r2, c_r2 = ref.run(x, inj=False)
persist = c_f2["mm"][0] > 0 and c_f2["mm"][1] > 0          # A ve B'nin katsayı hataları sürüyor
for d in (fpga, ref):
    d.coef_reset()
o_f3, c_f3 = fpga.run(x, inj=False)
repaired = c_f3["mm"] == [0, 0, 0] and np.array_equal(o_f3[:, 0], ref_clean)
report("T6 süreğenlik", persist and repaired and np.array_equal(o_f2, o_r2),
       f"onarım öncesi mm={c_f2['mm']}, onarım sonrası mm={c_f3['mm']}")

# T7 ---------------------------------------------------------------------------------------
frames, _, _ = tx.make_sensor_frames(150, seed=4)
wf, _ = tx.build_burst_waveform(frames)
i, q = channel.apply(wf, ebn0_db=10, cfo_hz=7000, rng=np.random.default_rng(4))
t = time.perf_counter()
res, cnts = filter_iq_blocks(fpga, i, q)
dt = time.perf_counter() - t
whole = F.filter_iq(i, q, C, tmr=True)
ok = np.array_equal(res["V"][0], whole["V"][0]) and np.array_equal(res["V"][1], whole["V"][1])
report("T7 bloklama", ok, f"{len(i)} I/Q örneği, {len(cnts)} blok, {dt:.2f} s "
       f"({len(i) / dt / 1e6:.2f} MS/s uçtan uca)")

fpga.close()
if srv:
    srv.wait(timeout=10)

with open(os.path.join(OUT, "ozet.csv"), "w") as f:
    f.write("test,sonuc,ayrinti\n")
    for r in rows:
        f.write('%s,%s,"%s"\n' % (r[0], r[1], str(r[2]).replace('"', "'")))
print("  yazıldı:", os.path.relpath(os.path.join(OUT, "ozet.csv"), ROOT))
n_fail = sum(r[1] != "GECTI" for r in rows)
print("SONUC:", "BASARILI" if n_fail == 0 else f"{n_fail} TEST KALDI")
sys.exit(1 if n_fail else 0)
