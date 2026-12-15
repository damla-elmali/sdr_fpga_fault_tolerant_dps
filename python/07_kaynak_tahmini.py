"""
07_kaynak_tahmini.py -- FPGA kaynak kullanımının (LUT, FF, DSP, BRAM) ÖN tahmini.

Çalıştır:  cd python && python 07_kaynak_tahmini.py      (GHDL + Yosys gerekir, ~2-3 dk)
Üretir:    results/07_kaynak/tahmin.csv, tahmin.png
Açıklama:  docs/faz2/06_kaynak_ve_vivado.md

Yöntem: VHDL -> (GHDL --synth) -> Verilog -> (Yosys synth_xilinx -family xc7) -> hücre sayıları.
Bu, açık kaynak araçlarla yapılan BAĞIMSIZ bir tahmindir. KESİN sayılar Vivado'dan
gelir: hdl/vivado/ooc_synth.tcl. Yosys ile Vivado arasında %10-30 fark normaldir
(farklı optimizasyonlar). Sonuç raporunda VIVADO sayılarını kullanın; bu tablo,
Vivado'yu çalıştırmadan önce "sığar mı?" sorusunun cevabı ve çapraz kontroldür.

Not: GHDL, 16x16 işaretli çarpmayı 32x32'ye işaret-genişleterek yazıyor; Yosys bunu
3 DSP'ye bölüyor. Matematiksel olarak aynı olan 16x16 çarpıma geri yazıyoruz
(patch_smul) ki tahmin Vivado'nun davranışına (1 DSP / çarpım) uysun.
"""
import csv
import os
import re
import subprocess
import tempfile

from sdrtmr.plotting import plt, outdir, save, ROOT, BLUE, ORANGE, AQUA, YELLOW, TEXT2

OUT = outdir("07_kaynak")
SRC = ["fir_pkg", "majority_voter", "sched_ram", "fir_core", "fir_tmr", "fir_tmr_axi"]
SRC = [os.path.join(ROOT, "hdl", "src", f + ".vhd") for f in SRC]
XC7Z020 = {"LUT": 53200, "FF": 106400, "DSP": 220, "BRAM36": 140}

VARIANTS = [
    ("Tek FIR (enjeksiyonsuz)", "fir_core", ["-gG_INJ=false"]),
    ("Tek FIR (enjeksiyonlu)", "fir_core", ["-gG_INJ=true"]),
    ("TMR (enjeksiyonsuz)", "fir_tmr", ["-gG_TMR=true", "-gG_INJ=false"]),
    ("TMR (enjeksiyonlu)", "fir_tmr", ["-gG_TMR=true", "-gG_INJ=true"]),
    ("Üst modül AXI + TMR + enjeksiyon", "fir_tmr_axi", []),
]


def patch_smul(v):
    """{{16{a[15]}}, a} * {{16{b[15]}}, b}  ->  $signed(a) * $signed(b)"""
    sext = dict(re.findall(r"assign (\w+) = \{\{16\{(\w+)\[15\]\}\}, \2\}; // sext", v))
    def rep(m):
        lhs, a, b = m.group(1), m.group(2), m.group(3)
        if a in sext and b in sext:
            return f"assign {lhs} = $signed({sext[a]}) * $signed({sext[b]}); // smul16"
        return m.group(0)
    return re.sub(r"assign (\w+) = (\w+) \* (\w+); // smul", rep, v)


def run(top, gens):
    with tempfile.TemporaryDirectory() as d:
        vfile = os.path.join(d, "net.v")
        r = subprocess.run(["ghdl", "--synth", "--std=08", "-frelaxed", *gens, "--out=verilog", *SRC,
                            "-e", top], capture_output=True, text=True, cwd=d)
        if r.returncode:
            raise RuntimeError(r.stderr)
        with open(vfile, "w") as f:
            f.write(patch_smul(r.stdout))
        stat = os.path.join(d, "stat.txt")
        subprocess.run(["yosys", "-q", "-p",
                        f"read_verilog {vfile}; synth_xilinx -family xc7 -top {top} -flatten; tee -q -o {stat} stat"],
                       capture_output=True, text=True, check=True)
        txt = open(stat).read()
    cells = {k: int(v) for k, v in re.findall(r"^\s+(\w+)\s+(\d+)$", txt, re.M)}
    lut = sum(v for k, v in cells.items() if re.fullmatch(r"LUT\d", k)) \
        + sum(v * 2 for k, v in cells.items() if k.startswith("RAM") and "M" in k) \
        + sum(v for k, v in cells.items() if k.startswith("RAM") and "M" not in k) \
        + sum(v for k, v in cells.items() if k.startswith("SRL"))
    ff = sum(v for k, v in cells.items() if re.fullmatch(r"FD\w+", k))
    return {"LUT": lut, "FF": ff, "DSP": cells.get("DSP48E1", 0),
            "BRAM36": cells.get("RAMB36E1", 0) + cells.get("RAMB18E1", 0) / 2, "CARRY4": cells.get("CARRY4", 0)}


rows = []
for name, top, gens in VARIANTS:
    print("sentezleniyor:", name, "...", flush=True)
    r = run(top, gens)
    r["tasarim"] = name
    rows.append(r)
    print("   LUT %6d  FF %6d  DSP %3d  BRAM36 %g" % (r["LUT"], r["FF"], r["DSP"], r["BRAM36"]))

with open(os.path.join(OUT, "tahmin.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["tasarim", "LUT", "FF", "DSP", "BRAM36", "CARRY4"])
    w.writeheader()
    w.writerows(rows)
    w.writerow({"tasarim": "XC7Z020 toplam", **XC7Z020, "CARRY4": 13300})
print("  yazıldı: results/07_kaynak/tahmin.csv")

fig, ax = plt.subplots(figsize=(8.5, 3.8))
keys = ["LUT", "FF", "DSP"]
cols = [BLUE, ORANGE, AQUA]
idx = [0, 2, 1, 3, 4]
names = [rows[i]["tasarim"] for i in idx]
y = range(len(idx))
bh = 0.26
for j, (k, col) in enumerate(zip(keys, cols)):
    vals = [100 * rows[i][k] / XC7Z020[k] for i in idx]
    ax.barh([v + (j - 1) * bh for v in y], vals, height=bh * 0.9, color=col, label=k)
    for yy, v in zip(y, vals):
        ax.text(v + 0.5, yy + (j - 1) * bh, f"{v:.1f}%", va="center", fontsize=8, color=TEXT2)
ax.set_yticks(list(y))
ax.set_yticklabels(names)
ax.invert_yaxis()
ax.set_xlabel("XC7Z020 kaynak kullanımı [%]  (Yosys tahmini)")
ax.set_title("TMR'nin donanım maliyeti")
ax.legend(loc="lower right")
save(fig, os.path.join(OUT, "tahmin.png"))
