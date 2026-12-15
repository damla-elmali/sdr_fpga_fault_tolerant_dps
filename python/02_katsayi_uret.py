"""
02_katsayi_uret.py -- RRC katsayılarını üretir ve DONANIMA aktarır.

Çalıştır:  cd python && python 02_katsayi_uret.py
Üretir:
    data/rrc_katsayilari.csv           (indeks, kayan nokta, Q1.15 tamsayı)
    hdl/src/fir_pkg.vhd                (VHDL paketi: parametreler + reset katsayıları)
Açıklama: docs/faz2/01_parametre_secimi.md §5

Neden kodla üretiyoruz?  Katsayıları elle VHDL'e kopyalamak hata kaynağıdır.
Tek kaynak (params.py) -> Python modeli ve VHDL aynı sayıları kullanır.
"""
import os

import numpy as np

from sdrtmr import params as P, rrc
from sdrtmr.plotting import ROOT

h = rrc.rrc_taps(P.ALPHA, P.SPS, P.SPAN)
c = rrc.quantize_l1(h, P.W_COEF)

os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
csv_path = os.path.join(ROOT, "data", "rrc_katsayilari.csv")
with open(csv_path, "w") as f:
    f.write("k,h_float_birim_enerji,c_q15\n")
    for k in range(len(c)):
        f.write(f"{k},{h[k]:.9f},{c[k]}\n")
print("yazıldı:", os.path.relpath(csv_path, ROOT))
print("  N = %d, sum|c| = %d (<= 32768: taşma imkânsız), en büyük katsayı = %d"
      % (len(c), np.sum(np.abs(c)), np.max(np.abs(c))))

coef_lines = ",\n".join(
    "        " + ", ".join(f"{v:6d}" for v in c[i:i + 8]) for i in range(0, len(c), 8))
vhd = f"""-- =============================================================================
-- fir_pkg.vhd  --  OTOMATİK ÜRETİLDİ: python/02_katsayi_uret.py   (ELLE DEĞİŞTİRMEYİN)
-- Kaynak parametreler: python/sdrtmr/params.py
--   RRC: alpha={P.ALPHA}, sps={P.SPS}, span={P.SPAN} -> N={P.N_TAPS} katsayı, Q1.15, sum|c| <= 2^15
-- VHDL-93 uyumludur (Vivado blok tasarımında "module reference" olarak kullanılabilir).
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

package fir_pkg is
    constant C_N_TAPS  : integer := {P.N_TAPS};
    constant C_N_CH    : integer := {P.N_CH};
    constant C_L_DELAY : integer := {P.L_DELAY};
    constant C_W_DATA  : integer := {P.W_DATA};
    constant C_W_COEF  : integer := {P.W_COEF};
    constant C_W_PROD  : integer := {P.W_PROD};
    constant C_W_ACC   : integer := {P.W_ACC};
    constant C_SHIFT   : integer := {P.SHIFT};
    constant C_W_OUT   : integer := {P.W_OUT};

    -- hata hedefi kodları (python/sdrtmr/params.py TARGETS ile aynı)
    constant TGT_DELAY : std_logic_vector(1 downto 0) := "00";
    constant TGT_COEF  : std_logic_vector(1 downto 0) := "01";
    constant TGT_PROD  : std_logic_vector(1 downto 0) := "10";
    constant TGT_OUT   : std_logic_vector(1 downto 0) := "11";

    type int_array_t is array (natural range <>) of integer;
    constant C_RRC_COEFS : int_array_t(0 to C_N_TAPS - 1) := (
{coef_lines}
    );
end package fir_pkg;
"""
vhd_path = os.path.join(ROOT, "hdl", "src", "fir_pkg.vhd")
os.makedirs(os.path.dirname(vhd_path), exist_ok=True)
with open(vhd_path, "w") as f:
    f.write(vhd)
print("yazıldı:", os.path.relpath(vhd_path, ROOT))
