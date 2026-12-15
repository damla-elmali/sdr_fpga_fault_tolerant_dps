-- =============================================================================
-- sched_ram.vhd -- Hata çizelgesi belleği: 256 x 54 bit, senkron yazma, ASENKRON okuma.
--
-- Bu kalıp (template) Xilinx araçlarında "dağıtılmış RAM" (LUTRAM) olarak çıkarılır:
-- her 64 derinlikli dilim için bir LUT (RAM64X1D) -> yaklaşık 4 x 54 = 216 LUT.
-- Asenkron okuma gerekli, çünkü işaretçi bir örnekte ilerlediğinde bir sonraki
-- girişin AYNI çevrimde hazır olması gerekir (art arda örneklerde hata olabilir).
-- Blok RAM (BRAM) senkron okumalıdır; o zaman bir çevrim gecikmeli "önden okuma"
-- mantığı gerekirdi. 256 giriş için LUTRAM daha basit ve yeterince küçük.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity sched_ram is
    port (
        clk   : in  std_logic;
        we    : in  std_logic;
        waddr : in  std_logic_vector(7 downto 0);
        wdata : in  std_logic_vector(53 downto 0);
        raddr : in  std_logic_vector(7 downto 0);
        rdata : out std_logic_vector(53 downto 0)
    );
end entity sched_ram;

architecture rtl of sched_ram is
    type mem_t is array (0 to 255) of std_logic_vector(53 downto 0);
    signal mem : mem_t := (others => (others => '0'));
    attribute ram_style : string;
    attribute ram_style of mem : signal is "distributed";
begin
    process (clk)
    begin
        if rising_edge(clk) then
            if we = '1' then
                mem(to_integer(unsigned(waddr))) <= wdata;
            end if;
        end if;
    end process;
    rdata <= mem(to_integer(unsigned(raddr)));
end architecture rtl;
