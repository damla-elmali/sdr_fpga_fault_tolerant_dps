-- =============================================================================
-- majority_voter.vhd -- Bit başına çoğunluk oylayıcı (TMR'nin kalbi)
--
--   Y(i) = (A(i) and B(i)) or (A(i) and C(i)) or (B(i) and C(i))
--
-- Her bit AYRI oylanır. Sonuç: A 3. bitte, B 7. bitte hatalıysa çıkış yine doğrudur;
-- TMR'nin başarısız olması için iki modülün AYNI bitte aynı anda hatalı olması gerekir.
-- Kombinasyonel: gecikme eklemez. Her bit için tek bir 3 girişli LUT -> 16 LUT.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;

entity majority_voter is
    generic (G_W : integer := 16);
    port (
        a, b, c : in  std_logic_vector(G_W - 1 downto 0);
        y       : out std_logic_vector(G_W - 1 downto 0)
    );
end entity majority_voter;

architecture rtl of majority_voter is
begin
    y <= (a and b) or (a and c) or (b and c);
end architecture rtl;
