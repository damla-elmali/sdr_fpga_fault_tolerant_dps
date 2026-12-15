-- =============================================================================
-- fir_pkg.vhd  --  OTOMATİK ÜRETİLDİ: python/02_katsayi_uret.py   (ELLE DEĞİŞTİRMEYİN)
-- Kaynak parametreler: python/sdrtmr/params.py
--   RRC: alpha=0.35, sps=4, span=8 -> N=33 katsayı, Q1.15, sum|c| <= 2^15
-- VHDL-93 uyumludur (Vivado blok tasarımında "module reference" olarak kullanılabilir).
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

package fir_pkg is
    constant C_N_TAPS  : integer := 33;
    constant C_N_CH    : integer := 2;
    constant C_L_DELAY : integer := 65;
    constant C_W_DATA  : integer := 16;
    constant C_W_COEF  : integer := 16;
    constant C_W_PROD  : integer := 32;
    constant C_W_ACC   : integer := 38;
    constant C_SHIFT   : integer := 15;
    constant C_W_OUT   : integer := 16;

    -- hata hedefi kodları (python/sdrtmr/params.py TARGETS ile aynı)
    constant TGT_DELAY : std_logic_vector(1 downto 0) := "00";
    constant TGT_COEF  : std_logic_vector(1 downto 0) := "01";
    constant TGT_PROD  : std_logic_vector(1 downto 0) := "10";
    constant TGT_OUT   : std_logic_vector(1 downto 0) := "11";

    type int_array_t is array (natural range <>) of integer;
    constant C_RRC_COEFS : int_array_t(0 to C_N_TAPS - 1) := (
            11,     73,     53,    -53,   -140,    -81,    141,    360,
           315,   -122,   -745,  -1040,   -467,   1140,   3349,   5275,
          6038,   5275,   3349,   1140,   -467,  -1040,   -745,   -122,
           315,    360,    141,    -81,   -140,    -53,     53,     73,
            11
    );
end package fir_pkg;
