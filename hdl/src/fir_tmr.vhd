-- =============================================================================
-- fir_tmr.vhd -- Üçlü Modüler Yedekli (TMR) FIR: 3 bağımsız fir_core + oylayıcı
--                + uyuşmazlık (hangi modül farklı) bayrakları.
--
--          x_in ──┬──► fir_core A ──► y_a ──┐
--                 ├──► fir_core B ──► y_b ──┼──► majority_voter ──► y_v
--                 └──► fir_core C ──► y_c ──┘
--   mm(0) = (y_a /= y_v), mm(1) = (y_b /= y_v), mm(2) = (y_c /= y_v)
--   triple = üç çıkış da birbirinden farklı (oylayıcının "emin olamadığı" durum)
--
-- Bölünme noktası: x_in teli. Her çekirdeğin KENDİ giriş yazmacı (r(0)) vardır;
-- bu yüzden giriş yazmacındaki SEU tek modülü etkiler. x_in'den ÖNCEKİ her şey
-- (DMA, PC, RF) ortak moddur ve TMR tarafından korunmaz.
--
-- Vivado'nun üç özdeş çekirdeği birleştirmesini engellemek için:
--   * her örneğe DONT_TOUCH + KEEP_HIERARCHY öznitelikleri,
--   * her çekirdeğin AYRI enjeksiyon portları (çekirdekler artık özdeş değil).
--   Doğrulama: report_utilization -hierarchical çıktısında u_fir_a/b/c ayrı görünmeli.
--
-- G_TMR = false : yalnızca A çekirdeği üretilir, y_v = y_a (TMR'siz karşılaştırma tasarımı).
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.fir_pkg.all;

entity fir_tmr is
    generic (
        G_TMR : boolean := true;
        G_INJ : boolean := true
    );
    port (
        clk       : in  std_logic;
        rst       : in  std_logic;
        ce        : in  std_logic;
        x_in      : in  std_logic_vector(C_W_DATA - 1 downto 0);
        -- katsayı yazma: coef_mask(i)='1' olan modüllere yazılır (onarım deneyleri için)
        coef_we   : in  std_logic;
        coef_mask : in  std_logic_vector(2 downto 0);
        coef_addr : in  std_logic_vector(6 downto 0);
        coef_data : in  std_logic_vector(C_W_COEF - 1 downto 0);
        coef_rst  : in  std_logic_vector(2 downto 0);
        -- modül başına hata enjeksiyonu (A: bit 0 / [1:0] / [6:0] / [5:0], B: sonraki dilim, ...)
        inj_fire  : in  std_logic_vector(2 downto 0);
        inj_tgt   : in  std_logic_vector(5 downto 0);
        inj_idx   : in  std_logic_vector(20 downto 0);
        inj_bit   : in  std_logic_vector(17 downto 0);
        -- çıkışlar
        y_v       : out std_logic_vector(C_W_OUT - 1 downto 0);
        y_a       : out std_logic_vector(C_W_OUT - 1 downto 0);
        y_b       : out std_logic_vector(C_W_OUT - 1 downto 0);
        y_c       : out std_logic_vector(C_W_OUT - 1 downto 0);
        mm        : out std_logic_vector(2 downto 0);
        triple    : out std_logic
    );
end entity fir_tmr;

architecture rtl of fir_tmr is

    type y_arr_t is array (0 to 2) of std_logic_vector(C_W_OUT - 1 downto 0);
    signal ys   : y_arr_t := (others => (others => '0'));
    signal yv_i : std_logic_vector(C_W_OUT - 1 downto 0);
    signal we_m : std_logic_vector(2 downto 0);

    attribute DONT_TOUCH     : string;
    attribute KEEP_HIERARCHY : string;

begin

    gen_mod : for m in 0 to 2 generate
        gen_on : if G_TMR or m = 0 generate
            attribute DONT_TOUCH of u_core     : label is "true";
            attribute KEEP_HIERARCHY of u_core : label is "yes";
        begin
            we_m(m) <= coef_we and coef_mask(m);
            u_core : entity work.fir_core
                generic map (G_INJ => G_INJ)
                port map (
                    clk       => clk,
                    rst       => rst,
                    ce        => ce,
                    x_in      => x_in,
                    y_out     => ys(m),
                    coef_we   => we_m(m),
                    coef_addr => coef_addr,
                    coef_data => coef_data,
                    coef_rst  => coef_rst(m),
                    inj_fire  => inj_fire(m),
                    inj_tgt   => inj_tgt(2 * m + 1 downto 2 * m),
                    inj_idx   => inj_idx(7 * m + 6 downto 7 * m),
                    inj_bit   => inj_bit(6 * m + 5 downto 6 * m));
        end generate gen_on;
        gen_off : if not (G_TMR or m = 0) generate
            ys(m)   <= (others => '0');
            we_m(m) <= '0';
        end generate gen_off;
    end generate gen_mod;

    gen_vote : if G_TMR generate
        u_voter : entity work.majority_voter
            generic map (G_W => C_W_OUT)
            port map (a => ys(0), b => ys(1), c => ys(2), y => yv_i);
    end generate;
    gen_novote : if not G_TMR generate
        yv_i <= ys(0);
    end generate;

    y_v <= yv_i;
    y_a <= ys(0);
    y_b <= ys(1);
    y_c <= ys(2);

    mm(0)  <= '1' when ys(0) /= yv_i else '0';
    mm(1)  <= '1' when (ys(1) /= yv_i and G_TMR) else '0';
    mm(2)  <= '1' when (ys(2) /= yv_i and G_TMR) else '0';
    triple <= '1' when (G_TMR and ys(0) /= ys(1) and ys(1) /= ys(2) and ys(0) /= ys(2)) else '0';

end architecture rtl;
