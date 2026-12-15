-- =============================================================================
-- tb_fir_tmr_axi.vhd -- fir_tmr_axi (PYNQ'ya giden üst modül) için testbench.
--
-- PS'in (Python sürücüsünün) yapacağı her şeyi taklit eder:
--   1. AXI-Lite ile INFO oku, CLEAR yaz
--   2. Hata çizelgelerini AXI-Lite ile yükle (SCHED_SEL/ADDR/LO/HI, LEN_x), INJ_EN=1
--   3. Girdi akışını AXI-Stream ile gönder; DMA gibi RASTGELE boşluklar (tvalid=0)
--      ve alıcı tarafında RASTGELE geri basınç (tready=0) uygula
--   4. Her çıkış kelimesini beklenenle karşılaştır, tlast'ı kontrol et
--   5. Sayaçları AXI-Lite ile oku ve beklenenle karşılaştır
-- Girdi: G_DIR/{x.txt, sched.txt, lens.txt, expected.txt, counters.txt}
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity tb_fir_tmr_axi is
    generic (G_DIR : string := "data/tb/axi");
end entity;

architecture sim of tb_fir_tmr_axi is
    constant TCLK : time := 10 ns;
    signal clk : std_logic := '0';
    signal aresetn : std_logic := '0';
    signal awaddr, araddr : std_logic_vector(6 downto 0) := (others => '0');
    signal awvalid, wvalid, bready, arvalid, rready : std_logic := '0';
    signal awready, wready, bvalid, arready, rvalid : std_logic;
    signal wdata, rdata : std_logic_vector(31 downto 0) := (others => '0');
    signal bresp, rresp : std_logic_vector(1 downto 0);
    signal s_tdata : std_logic_vector(31 downto 0) := (others => '0');
    signal s_tvalid, s_tlast : std_logic := '0';
    signal s_tready : std_logic;
    signal m_tdata : std_logic_vector(63 downto 0);
    signal m_tvalid, m_tlast : std_logic;
    signal m_tready : std_logic := '0';
    signal m_tkeep : std_logic_vector(7 downto 0);
    signal n_words : integer := 0;
    signal done_tx, done_rx : boolean := false;
    signal rx_errors : integer := 0;
begin

    dut : entity work.fir_tmr_axi
        port map (aclk => clk, aresetn => aresetn,
                  s_axi_awaddr => awaddr, s_axi_awvalid => awvalid, s_axi_awready => awready,
                  s_axi_wdata => wdata, s_axi_wstrb => "1111", s_axi_wvalid => wvalid, s_axi_wready => wready,
                  s_axi_bresp => bresp, s_axi_bvalid => bvalid, s_axi_bready => bready,
                  s_axi_araddr => araddr, s_axi_arvalid => arvalid, s_axi_arready => arready,
                  s_axi_rdata => rdata, s_axi_rresp => rresp, s_axi_rvalid => rvalid, s_axi_rready => rready,
                  s_axis_tdata => s_tdata, s_axis_tvalid => s_tvalid, s_axis_tready => s_tready,
                  s_axis_tlast => s_tlast,
                  m_axis_tdata => m_tdata, m_axis_tvalid => m_tvalid, m_axis_tready => m_tready,
                  m_axis_tlast => m_tlast, m_axis_tkeep => m_tkeep);

    clk <= not clk after TCLK / 2;

    -- ------------------------------------------------------------ ana süreç: AXI-Lite + akış gönderme
    p_main : process
        procedure axil_write(addr : integer; data : integer) is
        begin
            awaddr <= std_logic_vector(to_unsigned(addr, 7));
            wdata <= std_logic_vector(to_signed(data, 32));
            awvalid <= '1'; wvalid <= '1'; bready <= '1';
            loop
                wait until rising_edge(clk);
                exit when awready = '1';
            end loop;
            awvalid <= '0'; wvalid <= '0';
            loop
                exit when bvalid = '1';
                wait until rising_edge(clk);
            end loop;
            wait until rising_edge(clk);
            bready <= '0';
        end procedure;
        procedure axil_write_u(addr : integer; data : unsigned(31 downto 0)) is
        begin
            axil_write(addr, to_integer(signed(data)));
        end procedure;
        procedure axil_read(addr : integer; data : out integer) is
        begin
            araddr <= std_logic_vector(to_unsigned(addr, 7));
            arvalid <= '1'; rready <= '1';
            loop
                wait until rising_edge(clk);
                exit when arready = '1';
            end loop;
            arvalid <= '0';
            loop
                exit when rvalid = '1';
                wait until rising_edge(clk);
            end loop;
            data := to_integer(signed(rdata));
            wait until rising_edge(clk);
            rready <= '0';
        end procedure;

        file fx  : text open read_mode is G_DIR & "/x.txt";
        file fs  : text open read_mode is G_DIR & "/sched.txt";
        file fl  : text open read_mode is G_DIR & "/lens.txt";
        file fc  : text open read_mode is G_DIR & "/counters.txt";
        variable lin : line;
        variable mi, lo, hi, v, info : integer;
        variable cnt_m : integer_vector(0 to 2) := (0, 0, 0);
        variable lens : integer_vector(0 to 2);
        variable exp_c : integer_vector(0 to 7);
        variable got : integer;
        variable errors : integer := 0;
        variable lfsr : unsigned(15 downto 0) := x"ACE1";
        variable xs : integer_vector(0 to 65535);
        variable nx : integer := 0;
        constant ADDR_CNT : integer_vector(0 to 7) := (16#08#, 16#0C#, 16#10#, 16#14#, 16#18#, 16#1C#, 16#20#, 16#24#);
    begin
        aresetn <= '0';
        for i in 0 to 4 loop wait until rising_edge(clk); end loop;
        aresetn <= '1';
        wait until rising_edge(clk);

        axil_read(16#04#, info);
        report "INFO = 0x" & to_hstring(to_signed(info, 32));
        axil_write(16#00#, 1);                           -- CLEAR

        -- hata çizelgelerini yükle
        while not endfile(fs) loop
            readline(fs, lin);
            read(lin, mi); read(lin, lo); read(lin, hi);
            axil_write(16#30#, mi);
            axil_write(16#34#, cnt_m(mi));
            axil_write_u(16#38#, to_unsigned(lo, 32));
            axil_write(16#3C#, hi);
            cnt_m(mi) := cnt_m(mi) + 1;
        end loop;
        readline(fl, lin);
        for m in 0 to 2 loop
            read(lin, lens(m));
            axil_write(16#40# + 4 * m, lens(m));
        end loop;
        axil_write(16#00#, 2);                           -- INJ_EN = 1

        -- girdi akışını belleğe oku
        while not endfile(fx) loop
            readline(fx, lin);
            read(lin, v);
            xs(nx) := v;
            nx := nx + 1;
        end loop;
        n_words <= nx;

        -- DMA MM2S gibi gönder: rastgele boşluklarla
        wait until rising_edge(clk);
        for k in 0 to nx - 1 loop
            lfsr := lfsr(14 downto 0) & (lfsr(15) xor lfsr(13) xor lfsr(12) xor lfsr(10));
            while lfsr(0) = '1' and lfsr(1) = '1' loop      -- ~%25 olasılıkla bir çevrim boşluk
                s_tvalid <= '0';
                wait until rising_edge(clk);
                lfsr := lfsr(14 downto 0) & (lfsr(15) xor lfsr(13) xor lfsr(12) xor lfsr(10));
            end loop;
            s_tdata <= std_logic_vector(resize(to_signed(xs(k), 16), 32));
            s_tvalid <= '1';
            s_tlast <= '1' when k = nx - 1 else '0';
            loop
                wait until rising_edge(clk);
                exit when s_tready = '1';
            end loop;
        end loop;
        s_tvalid <= '0';
        s_tlast <= '0';
        done_tx <= true;
        wait until done_rx;

        -- sayaçları oku ve karşılaştır
        readline(fc, lin);
        for k in 0 to 7 loop
            read(lin, exp_c(k));
        end loop;
        for k in 0 to 7 loop
            axil_read(ADDR_CNT(k), got);
            report "sayac 0x" & to_hstring(to_unsigned(ADDR_CNT(k), 8)) & " = " & integer'image(got)
                   & " (beklenen " & integer'image(exp_c(k)) & ")";
            if got /= exp_c(k) then
                errors := errors + 1;
            end if;
        end loop;
        errors := errors + rx_errors;
        report "tb_fir_tmr_axi: " & integer'image(nx) & " kelime, " & integer'image(errors) & " hata";
        if errors = 0 then
            report "SONUC: BASARILI";
        else
            report "SONUC: BASARISIZ" severity failure;
        end if;
        std.env.finish;
    end process;

    -- ------------------------------------------------------------ alıcı: rastgele geri basınç, karşılaştırma
    p_rx : process
        file fe : text open read_mode is G_DIR & "/expected.txt";
        variable lin : line;
        variable e : integer_vector(0 to 3);
        variable k : integer := 0;
        variable errs : integer := 0;
        variable lfsr : unsigned(15 downto 0) := x"1D0F";
        variable g : integer;
    begin
        m_tready <= '0';
        wait until aresetn = '1';
        loop
            lfsr := lfsr(14 downto 0) & (lfsr(15) xor lfsr(13) xor lfsr(12) xor lfsr(10));
            m_tready <= not (lfsr(2) and lfsr(5));         -- ~%25 geri basınç
            wait until rising_edge(clk);
            if m_tvalid = '1' and m_tready = '1' then
                readline(fe, lin);
                for i in 0 to 3 loop
                    read(lin, e(i));
                    g := to_integer(signed(m_tdata(16 * i + 15 downto 16 * i)));
                    if g /= e(i) then
                        if errs < 10 then
                            report "FARK kelime " & integer'image(k) & " alan " & integer'image(i) & ": "
                                   & integer'image(g) & " / " & integer'image(e(i)) severity warning;
                        end if;
                        errs := errs + 1;
                    end if;
                end loop;
                if (m_tlast = '1') /= (k = n_words - 1) then
                    report "tlast hatali, kelime " & integer'image(k) severity warning;
                    errs := errs + 1;
                end if;
                k := k + 1;
                exit when k = n_words and n_words > 0;
            end if;
        end loop;
        rx_errors <= errs;
        report "alici: " & integer'image(k) & " kelime alindi, " & integer'image(errs) & " fark";
        done_rx <= true;
        wait;
    end process;
end architecture;
