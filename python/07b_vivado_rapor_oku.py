"""
07b_vivado_rapor_oku.py -- Vivado OOC raporlarını (hdl/vivado/ooc_synth.tcl çıktısı) okur,
TMR maliyetini hesaplar ve Yosys ön tahminiyle karşılaştırır.

Çalıştır:  (önce)  vivado -mode batch -source hdl/vivado/ooc_synth.tcl
           (sonra) cd python && python 07b_vivado_rapor_oku.py
Üretir:    results/07_kaynak/vivado.csv  ve ekrana karşılaştırma tablosu
Açıklama:  docs/faz2/06_kaynak_ve_vivado.md

Sonuç raporuna girecek "TMR maliyeti" = tmr / tmrsiz oranı (enjeksiyon mantığı HARİÇ).
"""
import csv
import os
import re

from sdrtmr.plotting import ROOT, outdir

OOC = os.path.join(ROOT, "hdl", "vivado", "out", "ooc")
OUT = outdir("07_kaynak")
ROWS = {"Slice LUTs": "LUT", "Slice Registers": "FF", "DSPs": "DSP", "Block RAM Tile": "BRAM36",
        "LUT as Memory": "LUTRAM"}


def parse_util(path):
    res = {}
    for line in open(path, errors="ignore"):
        cols = [c.strip() for c in line.split("|")]
        if len(cols) > 3:
            name = re.sub(r"\*", "", cols[1]).strip()
            if name in ROWS and ROWS[name] not in res:
                try:
                    res[ROWS[name]] = float(cols[2])
                except ValueError:
                    pass
    return res


def parse_wns(path):
    txt = open(path, errors="ignore").read()
    m = re.search(r"WNS\(ns\).*?\n\s*-+.*?\n\s*(-?\d+\.\d+)", txt, re.S)
    return float(m.group(1)) if m else None


rows = []
for name in ("tmrsiz", "tmr", "tmr_enj", "ust_modul"):
    d = os.path.join(OOC, name)
    if not os.path.isdir(d):
        print("rapor yok:", d, "(önce ooc_synth.tcl çalıştırın)")
        continue
    r = parse_util(os.path.join(d, "util.rpt"))
    wns = parse_wns(os.path.join(d, "timing.rpt"))
    r.update(tasarim=name, WNS_ns=wns, Fmax_MHz=round(1000 / (10 - wns), 1) if wns is not None else None)
    rows.append(r)

if rows:
    keys = ["tasarim", "LUT", "LUTRAM", "FF", "DSP", "BRAM36", "WNS_ns", "Fmax_MHz"]
    with open(os.path.join(OUT, "vivado.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print("%-10s %8s %8s %6s %7s %8s %9s" % ("tasarım", "LUT", "FF", "DSP", "BRAM36", "WNS[ns]", "Fmax[MHz]"))
    for r in rows:
        print("%-10s %8s %8s %6s %7s %8s %9s" % (r["tasarim"], r.get("LUT"), r.get("FF"), r.get("DSP"),
                                                  r.get("BRAM36"), r.get("WNS_ns"), r.get("Fmax_MHz")))
    by = {r["tasarim"]: r for r in rows}
    if "tmr" in by and "tmrsiz" in by:
        print("\nTMR maliyet oranı (tmr / tmrsiz):")
        for k in ("LUT", "FF", "DSP"):
            if by["tmrsiz"].get(k):
                print("   %-4s x%.2f" % (k, by["tmr"][k] / by["tmrsiz"][k]))
    yo = os.path.join(OUT, "tahmin.csv")
    if os.path.exists(yo):
        print("\nYosys ön tahmini (results/07_kaynak/tahmin.csv) ile karşılaştırın.")
    print("yazıldı: results/07_kaynak/vivado.csv")
