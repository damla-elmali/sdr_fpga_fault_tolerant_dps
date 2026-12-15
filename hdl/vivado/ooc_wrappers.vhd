-- =============================================================================
-- ooc_wrappers.vhd -- Kaynak/Fmax karşılaştırması için generic'leri sabitlenmiş sarmalayıcılar.
-- hdl/vivado/ooc_synth.tcl bunları ayrı ayrı "out-of-context" sentezler ve yerleştirir.
--
--   w_fir_single   : tek FIR, enjeksiyon YOK   -> "TMR'siz tasarım" (temel maliyet)
--   w_fir_tmr      : TMR (3 FIR + oylayıcı), enjeksiyon YOK -> "TMR'li tasarım"
--   w_fir_tmr_inj  : TMR + enjeksiyon mantığı -> deney donanımı (enjeksiyonun ek maliyeti)
--   Karşılaştırma: TMR maliyeti = w_fir_tmr - w_fir_single  (enjeksiyon mantığı hariç!)
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use work.fir_pkg.all;

entity w_fir_single is
    port (clk, rst, ce : in std_logic; x_in : in std_logic_vector(15 downto 0);
          y : out std_logic_vector(15 downto 0); mm : out std_logic_vector(2 downto 0));
end entity;
architecture rtl of w_fir_single is
begin
    u : entity work.fir_tmr generic map (G_TMR => false, G_INJ => false)
        port map (clk => clk, rst => rst, ce => ce, x_in => x_in, coef_we => '0', coef_mask => "000",
                  coef_addr => (others => '0'), coef_data => (others => '0'), coef_rst => "000",
                  inj_fire => "000", inj_tgt => (others => '0'), inj_idx => (others => '0'),
                  inj_bit => (others => '0'), y_v => y, y_a => open, y_b => open, y_c => open,
                  mm => mm, triple => open);
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use work.fir_pkg.all;
entity w_fir_tmr is
    port (clk, rst, ce : in std_logic; x_in : in std_logic_vector(15 downto 0);
          y : out std_logic_vector(15 downto 0); mm : out std_logic_vector(2 downto 0));
end entity;
architecture rtl of w_fir_tmr is
begin
    u : entity work.fir_tmr generic map (G_TMR => true, G_INJ => false)
        port map (clk => clk, rst => rst, ce => ce, x_in => x_in, coef_we => '0', coef_mask => "000",
                  coef_addr => (others => '0'), coef_data => (others => '0'), coef_rst => "000",
                  inj_fire => "000", inj_tgt => (others => '0'), inj_idx => (others => '0'),
                  inj_bit => (others => '0'), y_v => y, y_a => open, y_b => open, y_c => open,
                  mm => mm, triple => open);
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use work.fir_pkg.all;
entity w_fir_tmr_inj is
    port (clk, rst, ce : in std_logic; x_in : in std_logic_vector(15 downto 0);
          inj_fire : in std_logic_vector(2 downto 0); inj_tgt : in std_logic_vector(5 downto 0);
          inj_idx : in std_logic_vector(20 downto 0); inj_bit : in std_logic_vector(17 downto 0);
          y : out std_logic_vector(15 downto 0); mm : out std_logic_vector(2 downto 0));
end entity;
architecture rtl of w_fir_tmr_inj is
begin
    u : entity work.fir_tmr generic map (G_TMR => true, G_INJ => true)
        port map (clk => clk, rst => rst, ce => ce, x_in => x_in, coef_we => '0', coef_mask => "000",
                  coef_addr => (others => '0'), coef_data => (others => '0'), coef_rst => "000",
                  inj_fire => inj_fire, inj_tgt => inj_tgt, inj_idx => inj_idx, inj_bit => inj_bit,
                  y_v => y, y_a => open, y_b => open, y_c => open, mm => mm, triple => open);
end architecture;
