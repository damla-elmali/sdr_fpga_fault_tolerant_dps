-- =============================================================================
-- tb_fir_tmr.vhd -- fir_tmr için dosya tabanlı, kendi kendini denetleyen testbench.
--
-- Girdi : G_DIR/vectors.txt  (python/05_hdl_test_vektorleri.py üretir)
--   her satır = bir adım:  x  fA tA iA bA  fB tB iB bB  fC tC iC bC  reload  expV expA expB expC
-- Her adımda: girişler sürülür, ce='1' yapılır, saat kenarından ÖNCE çıkış yazmaçları
-- (o adımın akış çıkışı) beklenen değerlerle karşılaştırılır, sonra saat ilerler.
-- Çıktı : G_DIR/actual_tmr.txt (donanımın ürettiği V A B C), konsolda özet.
-- Başarı: "SONUC: BASARILI" ve hata sayısı 0.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;
use work.fir_pkg.all;

entity tb_fir_tmr is
    generic (G_DIR : string := "data/tb/hatasiz");
end entity;

architecture sim of tb_fir_tmr is
    signal clk : std_logic := '0';
    signal rst, ce : std_logic := '0';
    signal x_in : std_logic_vector(15 downto 0) := (others => '0');
    signal inj_fire : std_logic_vector(2 downto 0) := (others => '0');
    signal inj_tgt  : std_logic_vector(5 downto 0) := (others => '0');
    signal inj_idx  : std_logic_vector(20 downto 0) := (others => '0');
    signal inj_bit  : std_logic_vector(17 downto 0) := (others => '0');
    signal coef_rst : std_logic_vector(2 downto 0) := (others => '0');
    signal y_v, y_a, y_b, y_c : std_logic_vector(15 downto 0);
    signal mm : std_logic_vector(2 downto 0);
    signal triple : std_logic;
    constant TCLK : time := 10 ns;
begin

    dut : entity work.fir_tmr
        generic map (G_TMR => true, G_INJ => true)
        port map (clk => clk, rst => rst, ce => ce, x_in => x_in,
                  coef_we => '0', coef_mask => "111", coef_addr => (others => '0'),
                  coef_data => (others => '0'), coef_rst => coef_rst,
                  inj_fire => inj_fire, inj_tgt => inj_tgt, inj_idx => inj_idx, inj_bit => inj_bit,
                  y_v => y_v, y_a => y_a, y_b => y_b, y_c => y_c, mm => mm, triple => triple);

    clk <= not clk after TCLK / 2;

    p_stim : process
        file fin  : text open read_mode is G_DIR & "/vectors.txt";
        file fout : text open write_mode is G_DIR & "/actual_tmr.txt";
        variable lin, lout : line;
        type v_t is array (0 to 17) of integer;
        variable v : v_t;
        variable n, errors : integer := 0;
        variable got : v_t;
    begin
        rst <= '1';
        wait until rising_edge(clk);
        rst <= '0';
        wait for 1 ns;
        while not endfile(fin) loop
            readline(fin, lin);
            for k in 0 to 17 loop
                read(lin, v(k));
            end loop;
            x_in <= std_logic_vector(to_signed(v(0), 16));
            for m in 0 to 2 loop
                inj_fire(m) <= '1' when v(1 + 4 * m) = 1 else '0';
                inj_tgt(2 * m + 1 downto 2 * m) <= std_logic_vector(to_unsigned(v(2 + 4 * m), 2));
                inj_idx(7 * m + 6 downto 7 * m) <= std_logic_vector(to_unsigned(v(3 + 4 * m), 7));
                inj_bit(6 * m + 5 downto 6 * m) <= std_logic_vector(to_unsigned(v(4 + 4 * m), 6));
            end loop;
            coef_rst <= (others => '1') when v(13) = 1 else (others => '0');
            ce <= '1';
            wait for TCLK / 2 - 2 ns;            -- kenardan önce çıkışları örnekle
            got(14) := to_integer(signed(y_v));
            got(15) := to_integer(signed(y_a));
            got(16) := to_integer(signed(y_b));
            got(17) := to_integer(signed(y_c));
            if got(14) /= v(14) or got(15) /= v(15) or got(16) /= v(16) or got(17) /= v(17) then
                if errors < 10 then
                    report "FARK adim " & integer'image(n) & ": V " & integer'image(got(14)) & "/" & integer'image(v(14))
                         & " A " & integer'image(got(15)) & "/" & integer'image(v(15))
                         & " B " & integer'image(got(16)) & "/" & integer'image(v(16))
                         & " C " & integer'image(got(17)) & "/" & integer'image(v(17)) severity warning;
                end if;
                errors := errors + 1;
            end if;
            write(lout, got(14)); write(lout, string'(" "));
            write(lout, got(15)); write(lout, string'(" "));
            write(lout, got(16)); write(lout, string'(" "));
            write(lout, got(17));
            writeline(fout, lout);
            wait until rising_edge(clk);
            wait for 1 ns;
            n := n + 1;
        end loop;
        ce <= '0';
        report "tb_fir_tmr [" & G_DIR & "]: " & integer'image(n) & " adim, " & integer'image(errors) & " fark";
        if errors = 0 then
            report "SONUC: BASARILI";
        else
            report "SONUC: BASARISIZ" severity failure;
        end if;
        std.env.finish;
    end process;
end architecture;
