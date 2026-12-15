-- =============================================================================
-- fir_core.vhd -- Hata enjeksiyonu yapılabilen, I/Q aralanmış, boru hatlı
--                 doğrudan biçim (direct-form) FIR çekirdeği.
--
-- Ne yapar?  Giriş akışı I0,Q0,I1,Q1,... olarak gelir. Gecikme hattı 65 yazmaçtır;
--            k. katsayı r(2k) yazmacını çarpar. Böylece TEK çekirdek, I ve Q için
--            iki ayrı 33 katsayılı reel FIR gibi davranır ve sadece 33 çarpıcı kullanır.
--
-- Boru hattı (her ce=1 çevriminde bir adım ilerler, ce=0 iken her şey durur):
--     r(0) <= x ;  r(i) <= r(i-1)                 gecikme hattı          [hedef: delay]
--     p(k) <= r(2k) * c(k)                        çarpım yazmaçları      [hedef: prod]
--     t1..t6 : 33-17-9-5-3-2-1 toplama ağacı      (hata enjeksiyonu yok)
--     y    <= doyur((t6 + 2^14) >> 15)            çıkış yazmacı          [hedef: out]
--     c(k)  : katsayı yazmaçları                  (süreğen)              [hedef: coef]
--   Akış gecikmesi: çıkış, girişten 9 adım sonra (bkz. python/sdrtmr/fixed_fir.py).
--
-- Hata enjeksiyonu (inj_fire='1' ve ce='1' olan çevrimde):
--     hedef yazmaca YAZILAN değerin inj_bit numaralı biti XOR ile ters çevrilir.
--     Bu, SEU'nun tam karşılığıdır: içerik bir kez bozulur, devre normal sürer.
--   G_INJ = false ise enjeksiyon mantığı sentezde tamamen kaldırılır (kaynak ölçümü için).
--
-- Python bit-true modeli (python/sdrtmr/fixed_fir.py) ile HER ÇIKIŞTA birebir aynıdır.
-- VHDL-93 uyumlu yazılmıştır.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.fir_pkg.all;

entity fir_core is
    generic (
        G_INJ : boolean := true
    );
    port (
        clk       : in  std_logic;
        rst       : in  std_logic;                       -- senkron, boru hattını temizler (katsayılar hariç)
        ce        : in  std_logic;                       -- '1': bir giriş örneği kabul edildi
        x_in      : in  std_logic_vector(C_W_DATA - 1 downto 0);
        y_out     : out std_logic_vector(C_W_OUT - 1 downto 0);
        -- katsayı yazma / onarım
        coef_we   : in  std_logic;
        coef_addr : in  std_logic_vector(6 downto 0);
        coef_data : in  std_logic_vector(C_W_COEF - 1 downto 0);
        coef_rst  : in  std_logic;                       -- katsayıları varsayılana döndür (onarım)
        -- hata enjeksiyonu
        inj_fire  : in  std_logic;
        inj_tgt   : in  std_logic_vector(1 downto 0);
        inj_idx   : in  std_logic_vector(6 downto 0);
        inj_bit   : in  std_logic_vector(5 downto 0)
    );
end entity fir_core;

architecture rtl of fir_core is

    type data_arr_t is array (0 to C_L_DELAY - 1) of signed(C_W_DATA - 1 downto 0);
    type coef_arr_t is array (0 to C_N_TAPS - 1) of signed(C_W_COEF - 1 downto 0);
    type prod_arr_t is array (0 to C_N_TAPS - 1) of signed(C_W_PROD - 1 downto 0);
    type acc_arr_t  is array (0 to C_N_TAPS - 1) of signed(C_W_ACC - 1 downto 0);
    type tree_t     is array (0 to 6) of acc_arr_t;
    type cnt_t      is array (0 to 6) of integer;
    constant C_CNT : cnt_t := (33, 17, 9, 5, 3, 2, 1);   -- her ağaç seviyesindeki terim sayısı

    function init_coefs return coef_arr_t is
        variable v : coef_arr_t;
    begin
        for k in 0 to C_N_TAPS - 1 loop
            v(k) := to_signed(C_RRC_COEFS(k), C_W_COEF);
        end loop;
        return v;
    end function;

    -- tek bitlik XOR maskesi: hedef/indeks eşleşirse 2^bit, değilse 0
    function mask(fire : std_logic; tgt, tgt_ref : std_logic_vector(1 downto 0);
                  idx : std_logic_vector(6 downto 0); idx_ref : integer;
                  bitn : std_logic_vector(5 downto 0); width : integer) return signed is
        variable m : signed(width - 1 downto 0) := (others => '0');
    begin
        if G_INJ and fire = '1' and tgt = tgt_ref and to_integer(unsigned(idx)) = idx_ref then
            for b in 0 to width - 1 loop
                if to_integer(unsigned(bitn)) = b then
                    m(b) := '1';
                end if;
            end loop;
        end if;
        return m;
    end function;

    signal r    : data_arr_t := (others => (others => '0'));
    signal c    : coef_arr_t := init_coefs;
    signal p    : prod_arr_t := (others => (others => '0'));
    signal tr   : tree_t     := (others => (others => (others => '0')));
    signal y_r  : signed(C_W_OUT - 1 downto 0) := (others => '0');

begin

    -- Toplama ağacı (C_CNT) 33 katsayı için yazıldı; parametre değişirse burası da değişmeli.
    assert C_N_TAPS = 33 and C_N_CH = 2
        report "fir_core: toplama agaci 33 tap / 2 kanal icin yazildi" severity failure;

    -- ---------------------------------------------------------------- gecikme hattı
    p_delay : process (clk)
    begin
        if rising_edge(clk) then
            if rst = '1' then
                r <= (others => (others => '0'));
            elsif ce = '1' then
                r(0) <= signed(x_in) xor mask(inj_fire, inj_tgt, TGT_DELAY, inj_idx, 0, inj_bit, C_W_DATA);
                for i in 1 to C_L_DELAY - 1 loop
                    r(i) <= r(i - 1) xor mask(inj_fire, inj_tgt, TGT_DELAY, inj_idx, i, inj_bit, C_W_DATA);
                end loop;
            end if;
        end if;
    end process;

    -- ---------------------------------------------------------------- katsayı yazmaçları
    p_coef : process (clk)
    begin
        if rising_edge(clk) then
            if coef_rst = '1' then
                c <= init_coefs;
            else
                for k in 0 to C_N_TAPS - 1 loop
                    if coef_we = '1' and to_integer(unsigned(coef_addr)) = k then
                        c(k) <= signed(coef_data);
                    elsif ce = '1' then
                        c(k) <= c(k) xor mask(inj_fire, inj_tgt, TGT_COEF, inj_idx, k, inj_bit, C_W_COEF);
                    end if;
                end loop;
            end if;
        end if;
    end process;

    -- ---------------------------------------------------------------- çarpım + toplama ağacı + çıkış
    p_mac : process (clk)
        variable n_in : integer;
        variable s    : signed(C_W_ACC - 1 downto 0);
        variable sh   : signed(C_W_ACC - 1 downto 0);
    begin
        if rising_edge(clk) then
            if rst = '1' then
                p   <= (others => (others => '0'));
                tr  <= (others => (others => (others => '0')));
                y_r <= (others => '0');
            elsif ce = '1' then
                -- çarpımlar (DSP48). Enjeksiyon XOR'u çarpımdan SONRA olduğu için
                -- p yazmacı DSP içine alınamaz, fabric FF olarak kalır (hedeflenebilir).
                for k in 0 to C_N_TAPS - 1 loop
                    p(k) <= (r(C_N_CH * k) * c(k))
                            xor mask(inj_fire, inj_tgt, TGT_PROD, inj_idx, k, inj_bit, C_W_PROD);
                end loop;
                -- seviye 1: 33 çarpımı 38 bite genişlet, 16 çift topla + 1 tek terim
                for j in 0 to 15 loop
                    tr(1)(j) <= resize(p(2 * j), C_W_ACC) + resize(p(2 * j + 1), C_W_ACC);
                end loop;
                tr(1)(16) <= resize(p(32), C_W_ACC);
                -- seviye 2..6: (17->9->5->3->2->1). Döngü sınırı 8: indeksler hep 0..17 içinde kalır.
                for lv in 2 to 6 loop
                    n_in := C_CNT(lv - 1);
                    for j in 0 to 8 loop
                        if j < C_CNT(lv) then
                            if 2 * j + 1 < n_in then
                                tr(lv)(j) <= tr(lv - 1)(2 * j) + tr(lv - 1)(2 * j + 1);
                            else
                                tr(lv)(j) <= tr(lv - 1)(2 * j);
                            end if;
                        end if;
                    end loop;
                end loop;
                -- çıkış: yarıyı yukarı yuvarla, 15 bit aritmetik sağa kaydır, 16 bite doyur
                s  := tr(6)(0) + to_signed(2 ** (C_SHIFT - 1), C_W_ACC);
                sh := shift_right(s, C_SHIFT);
                if sh > to_signed(2 ** (C_W_OUT - 1) - 1, C_W_ACC) then
                    y_r <= to_signed(2 ** (C_W_OUT - 1) - 1, C_W_OUT)
                           xor mask(inj_fire, inj_tgt, TGT_OUT, inj_idx, 0, inj_bit, C_W_OUT);
                elsif sh < to_signed(-(2 ** (C_W_OUT - 1)), C_W_ACC) then
                    y_r <= to_signed(-(2 ** (C_W_OUT - 1)), C_W_OUT)
                           xor mask(inj_fire, inj_tgt, TGT_OUT, inj_idx, 0, inj_bit, C_W_OUT);
                else
                    y_r <= resize(sh, C_W_OUT)
                           xor mask(inj_fire, inj_tgt, TGT_OUT, inj_idx, 0, inj_bit, C_W_OUT);
                end if;
            end if;
        end if;
    end process;

    y_out <= std_logic_vector(y_r);

end architecture rtl;
