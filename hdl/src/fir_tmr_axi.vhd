-- =============================================================================
-- fir_tmr_axi.vhd -- fir_tmr'yi Zynq PS'e bağlayan üst modül.
--
--   AXI4-Stream slave  (s_axis, 32 bit) : DMA MM2S'ten gelen örnekler. [15:0] = I veya Q
--   AXI4-Stream master (m_axis, 64 bit) : DMA S2MM'e giden sonuçlar
--                                          [15:0]=oylayıcı, [31:16]=A, [47:32]=B, [63:48]=C
--   AXI4-Lite slave    (s_axi)          : kontrol, katsayı, hata çizelgesi, sayaçlar
--
-- Akış el sıkışması: bir giriş kelimesi kabul edildiği çevrimde (ce) bir çıkış kelimesi
-- gönderilir (1 giriş = 1 çıkış). m_tvalid = s_tvalid, s_tready = m_tready, tlast aynen
-- geçer. Boru hattı ce'ye bağlı olduğu için akışın sonuna 9 sıfır eklenip çıkışın ilk 9
-- kelimesi atılır (PYNQ sürücüsü bunu yapar).
--
-- HATA ÇİZELGESİ: Her modülün (A, B, C) KENDİ çizelge belleği ve işaretçisi vardır
-- (bağımsız fiziksel olayları temsil eder). Giriş kelimesi (64 bit, python/sdrtmr/faults.py):
--   [31:0] örnek indeksi t0, [33:32] hedef, [46:40] yazmaç indeksi, [53:48] bit
-- Örnek sayacı = t0 olduğunda ve INJ_EN=1 iken o modülün enjeksiyonu tetiklenir.
--
-- YAZMAÇ HARİTASI (bayt adresi):
--   0x00 CTRL       W: b0 CLEAR (darbe: boru hattı, sayaçlar, işaretçiler), b1 INJ_EN, b2 COEF_RST (darbe)
--   0x04 INFO       R: [7:0] N_TAPS, [15:8] N_CH, b16 G_TMR, b17 G_INJ, [31:24] sürüm
--   0x08 SAMPLE_CNT R: kabul edilen giriş kelimesi sayısı
--   0x0C MM_A  0x10 MM_B  0x14 MM_C   R: modülün oylayıcıdan farklı olduğu çıkış sayısı
--   0x18 TRIPLE     R: üç çıkışın da farklı olduğu çıkış sayısı
--   0x1C FIRED_A 0x20 FIRED_B 0x24 FIRED_C   R: tetiklenen enjeksiyon sayısı
--   0x28 COEF_ADDR  W/R: [6:0] katsayı indeksi, [10:8] modül maskesi
--   0x2C COEF_DATA  W: yazınca katsayı maskelenmiş modüllere yazılır
--   0x30 SCHED_SEL  W/R: 0=A 1=B 2=C       0x34 SCHED_ADDR W/R
--   0x38 SCHED_LO   W: kelime [31:0]       0x3C SCHED_HI   W: kelime [63:32] (yazınca kaydeder)
--   0x40 LEN_A 0x44 LEN_B 0x48 LEN_C        W/R: çizelgedeki giriş sayısı
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.fir_pkg.all;

entity fir_tmr_axi is
    generic (
        G_TMR         : boolean := true;
        G_INJ         : boolean := true;
        G_SCHED_DEPTH : integer := 256
    );
    port (
        aclk          : in  std_logic;
        aresetn       : in  std_logic;
        -- AXI4-Lite
        s_axi_awaddr  : in  std_logic_vector(6 downto 0);
        s_axi_awvalid : in  std_logic;
        s_axi_awready : out std_logic;
        s_axi_wdata   : in  std_logic_vector(31 downto 0);
        s_axi_wstrb   : in  std_logic_vector(3 downto 0);
        s_axi_wvalid  : in  std_logic;
        s_axi_wready  : out std_logic;
        s_axi_bresp   : out std_logic_vector(1 downto 0);
        s_axi_bvalid  : out std_logic;
        s_axi_bready  : in  std_logic;
        s_axi_araddr  : in  std_logic_vector(6 downto 0);
        s_axi_arvalid : in  std_logic;
        s_axi_arready : out std_logic;
        s_axi_rdata   : out std_logic_vector(31 downto 0);
        s_axi_rresp   : out std_logic_vector(1 downto 0);
        s_axi_rvalid  : out std_logic;
        s_axi_rready  : in  std_logic;
        -- AXI4-Stream giriş
        s_axis_tdata  : in  std_logic_vector(31 downto 0);
        s_axis_tvalid : in  std_logic;
        s_axis_tready : out std_logic;
        s_axis_tlast  : in  std_logic;
        -- AXI4-Stream çıkış
        m_axis_tdata  : out std_logic_vector(63 downto 0);
        m_axis_tvalid : out std_logic;
        m_axis_tready : in  std_logic;
        m_axis_tlast  : out std_logic;
        m_axis_tkeep  : out std_logic_vector(7 downto 0)
    );
    -- Vivado blok tasarımında arayüzlerin otomatik tanınması için (module reference)
    attribute X_INTERFACE_INFO : string;
    attribute X_INTERFACE_PARAMETER : string;
    attribute X_INTERFACE_INFO of aclk : signal is "xilinx.com:signal:clock:1.0 aclk CLK";
    attribute X_INTERFACE_PARAMETER of aclk : signal is "ASSOCIATED_BUSIF s_axi:s_axis:m_axis, ASSOCIATED_RESET aresetn";
    attribute X_INTERFACE_INFO of aresetn : signal is "xilinx.com:signal:reset:1.0 aresetn RST";
    attribute X_INTERFACE_PARAMETER of aresetn : signal is "POLARITY ACTIVE_LOW";
end entity fir_tmr_axi;

architecture rtl of fir_tmr_axi is

    constant C_VERSION : std_logic_vector(7 downto 0) := x"01";

    type u32_arr_t   is array (0 to 2) of unsigned(31 downto 0);
    type u9_arr_t    is array (0 to 2) of unsigned(8 downto 0);

    signal sched_we    : std_logic_vector(2 downto 0) := (others => '0');
    signal sched_wdata : std_logic_vector(53 downto 0) := (others => '0');
    signal ptr      : u9_arr_t  := (others => (others => '0'));
    signal len      : u9_arr_t  := (others => (others => '0'));
    signal fired_n  : u32_arr_t := (others => (others => '0'));
    signal mm_n     : u32_arr_t := (others => (others => '0'));
    signal triple_n : unsigned(31 downto 0) := (others => '0');
    signal smp_cnt  : unsigned(31 downto 0) := (others => '0');

    signal rst, ce       : std_logic;
    signal clear_p       : std_logic := '0';
    signal coef_rst_p    : std_logic := '0';
    signal coef_rst3     : std_logic_vector(2 downto 0);
    signal inj_en        : std_logic := '0';
    signal coef_addr_r   : std_logic_vector(10 downto 0) := (others => '0');
    signal coef_we_p     : std_logic := '0';
    signal coef_data_r   : std_logic_vector(15 downto 0) := (others => '0');
    signal sched_sel     : unsigned(1 downto 0) := (others => '0');
    signal sched_addr    : unsigned(8 downto 0) := (others => '0');
    signal sched_lo      : std_logic_vector(31 downto 0) := (others => '0');

    type head_arr_t is array (0 to 2) of std_logic_vector(53 downto 0);
    signal head     : head_arr_t;
    signal fire     : std_logic_vector(2 downto 0);
    signal inj_tgt  : std_logic_vector(5 downto 0);
    signal inj_idx  : std_logic_vector(20 downto 0);
    signal inj_bit  : std_logic_vector(17 downto 0);

    signal y_v, y_a, y_b, y_c : std_logic_vector(15 downto 0);
    signal mm     : std_logic_vector(2 downto 0);
    signal triple : std_logic;

    -- AXI-Lite iç sinyaller
    signal awready_i, wready_i, bvalid_i, arready_i, rvalid_i : std_logic := '0';
    signal rdata_i : std_logic_vector(31 downto 0) := (others => '0');

begin

    assert G_SCHED_DEPTH = 256 report "fir_tmr_axi: cizelge adresleri 8 bit (256 giris) icin yazildi" severity failure;

    rst <= (not aresetn) or clear_p;
    coef_rst3 <= (others => coef_rst_p);
    ce  <= s_axis_tvalid and m_axis_tready;

    -- ---------------------------------------------------------------- akış
    s_axis_tready <= m_axis_tready;
    m_axis_tvalid <= s_axis_tvalid;
    m_axis_tlast  <= s_axis_tlast;
    m_axis_tkeep  <= (others => '1');
    m_axis_tdata  <= y_c & y_b & y_a & y_v;

    -- ---------------------------------------------------------------- çizelge okuma (LUTRAM, asenkron)
    gen_ram : for m in 0 to 2 generate
        u_ram : entity work.sched_ram
            port map (clk => aclk, we => sched_we(m), waddr => std_logic_vector(sched_addr(7 downto 0)),
                      wdata => sched_wdata, raddr => std_logic_vector(ptr(m)(7 downto 0)), rdata => head(m));
    end generate;

    gen_fire : for m in 0 to 2 generate
        fire(m) <= '1' when (G_INJ and inj_en = '1' and ce = '1' and ptr(m) < len(m)
                             and unsigned(head(m)(31 downto 0)) = smp_cnt) else '0';
        inj_tgt(2 * m + 1 downto 2 * m) <= head(m)(33 downto 32);
        inj_idx(7 * m + 6 downto 7 * m) <= head(m)(46 downto 40);
        inj_bit(6 * m + 5 downto 6 * m) <= head(m)(53 downto 48);
    end generate;

    -- ---------------------------------------------------------------- TMR çekirdeği
    u_tmr : entity work.fir_tmr
        generic map (G_TMR => G_TMR, G_INJ => G_INJ)
        port map (
            clk => aclk, rst => rst, ce => ce, x_in => s_axis_tdata(15 downto 0),
            coef_we => coef_we_p, coef_mask => coef_addr_r(10 downto 8),
            coef_addr => coef_addr_r(6 downto 0), coef_data => coef_data_r,
            coef_rst => coef_rst3,
            inj_fire => fire, inj_tgt => inj_tgt, inj_idx => inj_idx, inj_bit => inj_bit,
            y_v => y_v, y_a => y_a, y_b => y_b, y_c => y_c, mm => mm, triple => triple);

    -- ---------------------------------------------------------------- sayaçlar ve işaretçiler
    p_cnt : process (aclk)
    begin
        if rising_edge(aclk) then
            if rst = '1' then
                smp_cnt  <= (others => '0');
                ptr      <= (others => (others => '0'));
                fired_n  <= (others => (others => '0'));
                mm_n     <= (others => (others => '0'));
                triple_n <= (others => '0');
            elsif ce = '1' then
                smp_cnt <= smp_cnt + 1;
                for m in 0 to 2 loop
                    if fire(m) = '1' then
                        ptr(m)     <= ptr(m) + 1;
                        fired_n(m) <= fired_n(m) + 1;
                    end if;
                    if mm(m) = '1' then
                        mm_n(m) <= mm_n(m) + 1;
                    end if;
                end loop;
                if triple = '1' then
                    triple_n <= triple_n + 1;
                end if;
            end if;
        end if;
    end process;

    -- ---------------------------------------------------------------- AXI4-Lite yazma
    s_axi_awready <= awready_i;
    s_axi_wready  <= wready_i;
    s_axi_bvalid  <= bvalid_i;
    s_axi_bresp   <= "00";

    p_wr : process (aclk)
        variable a : integer;
    begin
        if rising_edge(aclk) then
            clear_p    <= '0';
            coef_rst_p <= '0';
            coef_we_p  <= '0';
            sched_we   <= (others => '0');
            awready_i  <= '0';
            wready_i   <= '0';
            if aresetn = '0' then
                bvalid_i <= '0';
                inj_en   <= '0';
                len      <= (others => (others => '0'));
            else
                if bvalid_i = '1' and s_axi_bready = '1' then
                    bvalid_i <= '0';
                end if;
                -- adres ve veri birlikte geldiğinde tek çevrimde kabul et
                if s_axi_awvalid = '1' and s_axi_wvalid = '1' and awready_i = '0' and bvalid_i = '0' then
                    awready_i <= '1';
                    wready_i  <= '1';
                    bvalid_i  <= '1';
                    a := to_integer(unsigned(s_axi_awaddr(6 downto 2)));
                    case a is
                        when 0 =>      -- CTRL
                            clear_p    <= s_axi_wdata(0);
                            inj_en     <= s_axi_wdata(1);
                            coef_rst_p <= s_axi_wdata(2);
                        when 10 =>     -- 0x28 COEF_ADDR
                            coef_addr_r <= s_axi_wdata(10 downto 0);
                        when 11 =>     -- 0x2C COEF_DATA
                            coef_data_r <= s_axi_wdata(15 downto 0);
                            coef_we_p   <= '1';
                        when 12 =>     -- 0x30 SCHED_SEL
                            sched_sel <= unsigned(s_axi_wdata(1 downto 0));
                        when 13 =>     -- 0x34 SCHED_ADDR
                            sched_addr <= unsigned(s_axi_wdata(8 downto 0));
                        when 14 =>     -- 0x38 SCHED_LO
                            sched_lo <= s_axi_wdata;
                        when 15 =>     -- 0x3C SCHED_HI: kelimeyi kaydet
                            -- bir sonraki çevrimde ilgili modülün belleğine yazılır
                            sched_wdata <= s_axi_wdata(21 downto 0) & sched_lo;
                            if sched_sel /= 3 then
                                sched_we(to_integer(sched_sel)) <= '1';
                            end if;
                        when 16 => len(0) <= unsigned(s_axi_wdata(8 downto 0));
                        when 17 => len(1) <= unsigned(s_axi_wdata(8 downto 0));
                        when 18 => len(2) <= unsigned(s_axi_wdata(8 downto 0));
                        when others => null;
                    end case;
                end if;
            end if;
        end if;
    end process;

    -- ---------------------------------------------------------------- AXI4-Lite okuma
    s_axi_arready <= arready_i;
    s_axi_rvalid  <= rvalid_i;
    s_axi_rdata   <= rdata_i;
    s_axi_rresp   <= "00";

    p_rd : process (aclk)
        variable a    : integer;
        variable info : std_logic_vector(31 downto 0);
    begin
        if rising_edge(aclk) then
            arready_i <= '0';
            if aresetn = '0' then
                rvalid_i <= '0';
            else
                if rvalid_i = '1' and s_axi_rready = '1' then
                    rvalid_i <= '0';
                end if;
                if s_axi_arvalid = '1' and arready_i = '0' and rvalid_i = '0' then
                    arready_i <= '1';
                    rvalid_i  <= '1';
                    a := to_integer(unsigned(s_axi_araddr(6 downto 2)));
                    info := (others => '0');
                    info(7 downto 0)   := std_logic_vector(to_unsigned(C_N_TAPS, 8));
                    info(15 downto 8)  := std_logic_vector(to_unsigned(C_N_CH, 8));
                    if G_TMR then info(16) := '1'; end if;
                    if G_INJ then info(17) := '1'; end if;
                    info(31 downto 24) := C_VERSION;
                    case a is
                        when 0  => rdata_i <= (1 => inj_en, others => '0');
                        when 1  => rdata_i <= info;
                        when 2  => rdata_i <= std_logic_vector(smp_cnt);
                        when 3  => rdata_i <= std_logic_vector(mm_n(0));
                        when 4  => rdata_i <= std_logic_vector(mm_n(1));
                        when 5  => rdata_i <= std_logic_vector(mm_n(2));
                        when 6  => rdata_i <= std_logic_vector(triple_n);
                        when 7  => rdata_i <= std_logic_vector(fired_n(0));
                        when 8  => rdata_i <= std_logic_vector(fired_n(1));
                        when 9  => rdata_i <= std_logic_vector(fired_n(2));
                        when 10 => rdata_i <= (31 downto 11 => '0') & coef_addr_r;
                        when 12 => rdata_i <= (31 downto 2 => '0') & std_logic_vector(sched_sel);
                        when 13 => rdata_i <= (31 downto 9 => '0') & std_logic_vector(sched_addr);
                        when 16 => rdata_i <= (31 downto 9 => '0') & std_logic_vector(len(0));
                        when 17 => rdata_i <= (31 downto 9 => '0') & std_logic_vector(len(1));
                        when 18 => rdata_i <= (31 downto 9 => '0') & std_logic_vector(len(2));
                        when others => rdata_i <= (others => '0');
                    end case;
                end if;
            end if;
        end if;
    end process;

end architecture rtl;
