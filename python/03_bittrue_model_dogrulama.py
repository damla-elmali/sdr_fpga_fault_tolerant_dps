"""
03_bittrue_model_dogrulama.py -- Hata enjeksiyon modelinin dört seviyede doğrulanması ve
YAZMAÇ TÜRÜNE GÖRE hata etkisinin ayrı ayrı incelenmesi.

Çalıştır:  cd python && python 03_bittrue_model_dogrulama.py        (~30 s; GHDL varsa RTL de çalışır)
Üretir:    results/03_hata_modeli/
             tum_tekil_hatalar.csv   2640 satır: her durum bitine tek hata, analitik = model mi, çıkış etkisi
             tur_ozeti.csv           yazmaç türü başına: maskelenme oranı, etkilenen kelime, en büyük hata
             etki_haritasi.png       4 panel: (indeks, bit) -> çıkıştaki en büyük hata [LSB]
             analitik_model_rtl.png  4 tür için hata dizisi: analitik formül, Python modeli, VHDL (GHDL)
Açıklama:  docs/faz2/03_hata_modeli_matematigi.md

Mantık:
  Seviye 1 (analitik) : faults.predict_sum_error() -- docs'taki kapalı formüller
  Seviye 2 (model)    : fixed_fir.run_core()       -- çevrim-doğru bit-doğru simülasyon
  Seviye 3 (RTL)      : hdl/tb/tb_fir_tmr.vhd      -- GHDL ile gerçek VHDL
  Seviye 4 (donanım)  : 06_baglanti_testi.py --fpga tcp:...  (T5: kart == model)
  1=2 HER hata için, 2=3 seçilmiş hatalar için (ve 05/run_sim.sh'deki bütün senaryolarda) gösterilir.
"""
import csv
import os
import shutil
import subprocess

import numpy as np

from sdrtmr import params as P
from sdrtmr import rrc, fixed_fir as F, faults as FL, tx, channel
from sdrtmr.plotting import plt, outdir, save, BLUE, ORANGE, AQUA, TEXT2, ROOT

OUT = outdir("03_hata_modeli")
C = rrc.quantize_l1(rrc.rrc_taps(P.ALPHA, P.SPS, P.SPAN), P.W_COEF)


def bpsk_stream(n_frames, seed):
    frames, _, _ = tx.make_sensor_frames(n_frames, seed=seed)
    wf, _ = tx.build_burst_waveform(frames)
    i, q = channel.apply(wf, ebn0_db=10, cfo_hz=5000, phase=0.4, delay_samples=0.7,
                         rng=np.random.default_rng(seed))
    return F.interleave(i, q)


def analytic_out(sum_clean, fault):
    """Analitik toplam hatasından çıkış hatasını üret: out = Q(sum + e)  (out hedefi: tek bit çevirme)."""
    t0, tgt, idx, bit = fault
    if tgt == "out":
        o = F.round_shift_sat(sum_clean).copy()
        o[t0 + 1] = F.flip_bit(o[t0 + 1], bit, P.W_OUT)
        return o
    return F.round_shift_sat(sum_clean + FL.predict_sum_error(X, C, fault, len(X)))


# ---------------------------------------------------------------- 1) bütün tekil hatalar
X = bpsk_stream(1, seed=21)[1000:1400]          # gerçekçi eşleşmiş filtre girişi, 400 kelime
T0 = 150
clean = F.run_core(X, C, return_internal=True)
rows, n_mis = [], 0
for f in FL.all_single_faults(T0):
    _, tgt, idx, bit = f
    r = F.run_core(X, C, faults=[f], return_internal=True)
    e_model = r["sum"] - clean["sum"]
    if tgt == "out":
        match = np.array_equal(e_model, np.zeros_like(e_model))
    else:
        match = np.array_equal(e_model, FL.predict_sum_error(X, C, f, len(X)))
    match &= np.array_equal(r["out"], analytic_out(clean["sum"], f))
    n_mis += not match
    d_out = r["out"] - clean["out"]
    rows.append({"hedef": tgt, "indeks": idx, "bit": bit, "analitik_esit": int(match),
                 "toplam_hata_max": int(np.max(np.abs(e_model))) if tgt != "out" else 0,
                 "cikis_hata_max_lsb": int(np.max(np.abs(d_out))),
                 "etkilenen_kelime": int(np.sum(d_out != 0)),
                 "sure_formul": FL.error_duration(f) if np.isfinite(FL.error_duration(f)) else -1})
print(f"Seviye 1 = Seviye 2: {len(rows)} tekil hatanın {len(rows) - n_mis}'i birebir eşleşti "
      f"({n_mis} uyuşmazlık)")

with open(os.path.join(OUT, "tum_tekil_hatalar.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print("  yazıldı: results/03_hata_modeli/tum_tekil_hatalar.csv")

# ---------------------------------------------------------------- 2) tür bazında özet
summ = []
for tgt in P.TARGETS:
    rr = [r for r in rows if r["hedef"] == tgt]
    masked = sum(r["etkilenen_kelime"] == 0 for r in rr)
    eff = [r["etkilenen_kelime"] for r in rr if r["etkilenen_kelime"] > 0]
    summ.append({"hedef": tgt, "bit_sayisi": len(rr), "yazmac": P.TARGET_COUNT[tgt],
                 "genislik": P.TARGET_WIDTH[tgt],
                 "maskelenen_orani": round(masked / len(rr), 3),
                 "etkilenen_kelime_ort": round(float(np.mean(eff)), 1) if eff else 0,
                 "etkilenen_kelime_max": max(eff) if eff else 0,
                 "cikis_hata_max_lsb": max(r["cikis_hata_max_lsb"] for r in rr),
                 "sure_formul": "N - ceil(j/2) = 1..33" if tgt == "delay" else
                                ("onarıma kadar (süreğen)" if tgt == "coef" else "1")})
with open(os.path.join(OUT, "tur_ozeti.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(summ[0]))
    w.writeheader()
    w.writerows(summ)
print("  yazıldı: results/03_hata_modeli/tur_ozeti.csv")
for s in summ:
    print(f"  {s['hedef']:6s}: {s['bit_sayisi']:4d} bit, maskelenen %{100 * s['maskelenen_orani']:.0f}, "
          f"etkilenen kelime ort {s['etkilenen_kelime_ort']}, en büyük çıkış hatası {s['cikis_hata_max_lsb']} LSB")

# ---------------------------------------------------------------- 3) etki haritası
fig, axs = plt.subplots(1, 4, figsize=(13, 4.2), gridspec_kw={"width_ratios": [65, 33, 33, 6]})
vmax = np.log2(2 ** 16)
cmap = plt.get_cmap("Blues").copy()
cmap.set_under("#d0d0d0")                        # gri = maskelendi (çıkışa hiç yansımadı)
for ax, tgt in zip(axs, P.TARGETS):
    nI, nB = P.TARGET_COUNT[tgt], P.TARGET_WIDTH[tgt]
    M = np.full((nB, nI), np.nan)
    for r in rows:
        if r["hedef"] == tgt:
            M[r["bit"], r["indeks"]] = np.log2(r["cikis_hata_max_lsb"]) if r["cikis_hata_max_lsb"] else -1
    im = ax.imshow(M, origin="lower", aspect="auto", cmap=cmap, vmin=0, vmax=vmax,
                   interpolation="nearest")
    ax.grid(False)
    ax.set_title({"delay": "Gecikme hattı r[j]", "coef": "Katsayı c[k] (süreğen)",
                  "prod": "Çarpım p[k]", "out": "Çıkış y"}[tgt], fontsize=10)
    ax.set_xlabel("indeks" if tgt != "out" else "")
    if tgt == "out":
        ax.set_xticks([0])
    if ax is axs[0]:
        ax.set_ylabel("çevrilen bit (0 = LSB)")
cb = fig.colorbar(im, ax=axs, shrink=0.85, pad=0.01)
cb.set_label("log2(çıkıştaki en büyük hata [LSB]);  gri = maskelendi")
fig.suptitle(f"Tek bit hatasının çıkışa etkisi, yazmaç türüne göre (t0 = {T0}, gerçekçi BPSK girişi)")
save(fig, os.path.join(OUT, "etki_haritasi.png"))

# ---------------------------------------------------------------- 4) RTL karşılaştırması
SEL = [(300, "delay", 10, 14), (600, "coef", 16, 12), (1000, "prod", 16, 29), (1200, "out", 0, 14)]
RELOAD = 800                                     # katsayı hatası 800'de onarılır (coef_rst)
XR = bpsk_stream(1, seed=22)[2000:3400]
model = F.run_core(XR, C, faults=SEL, reloads=[RELOAD])
model_clean = F.run_core(XR, C, return_internal=True)
X = XR                                           # analytic_out global girişi
ana = model_clean["out"].copy()
for f in SEL:
    o = analytic_out(model_clean["sum"], f) if f[1] != "coef" else None
    if f[1] == "coef":   # onarımlı süreğen hata: formül t0+9 .. RELOAD+9 arası geçerli
        e = FL.predict_sum_error(XR, C, f, len(XR))
        e[RELOAD + P.STREAM_DELAY:] = 0
        o = F.round_shift_sat(model_clean["sum"] + e)
    ana = np.where(o != model_clean["out"], o, ana)

rtl = None
if shutil.which("ghdl"):
    d = os.path.join(ROOT, "data", "tb", "d2_rtl")
    os.makedirs(d, exist_ok=True)
    T = len(XR)
    ctl = np.zeros((T, 12), dtype=np.int64)
    for (t0, tgt, idx, bit) in SEL:
        ctl[t0, 0:4] = (1, P.TARGETS[tgt], idx, bit)
    rl = np.zeros(T, dtype=np.int64)
    rl[RELOAD] = 1
    res = F.run_tmr(XR, C, {"A": SEL}, reloads=[RELOAD])
    np.savetxt(os.path.join(d, "vectors.txt"),
               np.column_stack([XR, ctl, rl, res["V"], res["A"], res["B"], res["C"]]), fmt="%d")
    subprocess.run(["bash", os.path.join(ROOT, "hdl", "scripts", "run_sim.sh"), "--only", "data/tb/d2_rtl"],
                   cwd=ROOT, check=False, capture_output=True)
    act = os.path.join(d, "actual_tmr.txt")
    if os.path.exists(act):
        rtl = np.loadtxt(act, dtype=np.int64)[:, 1]          # A çekirdeği
        print(f"Seviye 2 = Seviye 3 (GHDL): {int(np.sum(rtl != model))} fark / {len(model)} kelime")
else:
    print("GHDL bulunamadı: RTL eğrisi çizilmeyecek (bash hdl/scripts/run_sim.sh ayrıca çalıştırılabilir)")

fig, axs = plt.subplots(2, 2, figsize=(11, 6.4))
wins = [(290, 380), (590, 900), (1000, 1020), (1195, 1215)]
titles = ["Gecikme hattı r[10], bit 14 (t0=300): 28 çıkış boyunca Δ·c[k]",
          "Katsayı c[16], bit 12 (t0=600, onarım 800): süreğen",
          "Çarpım p[16], bit 29 (t0=1000): tek kelime", "Çıkış y, bit 14 (t0=1200): tek kelime"]
for ax, (lo, hi), ttl in zip(axs.ravel(), wins, titles):
    t = np.arange(lo, hi)
    ax.plot(t, (ana - model_clean["out"])[lo:hi], color=BLUE, lw=3.0, label="analitik formül")
    ax.plot(t, (model - model_clean["out"])[lo:hi], color=ORANGE, lw=1.6, label="Python bit-doğru model")
    if rtl is not None:
        ax.plot(t, (rtl - model_clean["out"])[lo:hi], "o", ms=3, color=AQUA, label="VHDL (GHDL)")
    ax.set_title(ttl, fontsize=9.5)
    ax.set_xlabel("akış adımı (I/Q aralanmış kelime)")
    ax.set_ylabel("çıkış hatası [LSB]")
axs[0, 0].legend(fontsize=8)
fig.suptitle("Aynı hata, üç seviyede: analitik = model = RTL")
fig.tight_layout()
save(fig, os.path.join(OUT, "analitik_model_rtl.png"))
