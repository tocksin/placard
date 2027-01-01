-- cd74hct377.vhd : CD74HCT377 octal D flip-flop with clock enable, with its datasheet timing
-- (TI SCHS184C, HCT types at VCC 4.5 V, -40 to 85 C column; 25 C figures in the comments).
-- Same pins as the SN74F377A.  The datasheet gives no minimum clock-to-output time:
-- tCoMin is an assumption.
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;

entity cd74hct377 is
  generic (
    refDes      : string := "U?";
    tSuData     : time := 15 ns;      -- 12 ns at 25 C
    tHoldData   : time := 3 ns;
    tSuEnable   : time := 15 ns;      -- 12 ns at 25 C
    tHoldEnable : time := 5 ns;
    tCoMin      : time := 1 ns;       -- ASSUMED (no minimum in the datasheet)
    tCoMaxRise  : time := 48 ns;      -- 38 ns at 25 C
    tCoMaxFall  : time := 48 ns;
    tWidth      : time := 25 ns;      -- 20 ns at 25 C
    tPeriodMin  : time := 50 ns       -- fmax 20 MHz (25 MHz at 25 C = 40 ns)
  );
  port (
    pin1, pin3, pin4, pin7, pin8, pin11, pin13, pin14, pin17, pin18 : in std_logic;
    pin2Drive, pin5Drive, pin6Drive, pin9Drive, pin12Drive, pin15Drive, pin16Drive, pin19Drive : out std_logic
  );
end entity cd74hct377;

architecture sim of cd74hct377 is
  signal d, q : std_logic_vector(7 downto 0);
begin
  d <= (7 => pin18, 6 => pin17, 5 => pin14, 4 => pin13, 3 => pin8, 2 => pin7, 1 => pin4, 0 => pin3);
  core : entity work.regcore
    generic map (refDes => refDes, useEnable => true,
                 tSuData => tSuData, tHoldData => tHoldData, tSuEnable => tSuEnable, tHoldEnable => tHoldEnable,
                 tCoMin => tCoMin, tCoMaxRise => tCoMaxRise, tCoMaxFall => tCoMaxFall,
                 tWidthHigh => tWidth, tWidthLow => tWidth, tPeriodMin => tPeriodMin)
    port map (clk => pin11, enN => pin1, d => d, q => q);
  pin2Drive  <= q(0);
  pin5Drive  <= q(1);
  pin6Drive  <= q(2);
  pin9Drive  <= q(3);
  pin12Drive <= q(4);
  pin15Drive <= q(5);
  pin16Drive <= q(6);
  pin19Drive <= q(7);
end architecture sim;
