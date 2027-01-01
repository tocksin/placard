-- sn74hct574.vhd : SN74HCT574 octal D flip-flop with output enable, with its datasheet timing
-- (TI SCLS177H, VCC 4.5 V, -40 to 85 C column; 25 C figures in the comments).
-- Pins (from the package drawing; the "Pin Functions" table of revision H is the '244's):
-- 1 /OE, 2-9 1D-8D, 11 CLK, 19-12 1Q-8Q.  No minimum clock-to-output in the datasheet.
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;

entity sn74hct574 is
  generic (
    refDes     : string := "U?";
    tSuData    : time := 25 ns;       -- 20 ns at 25 C
    tHoldData  : time := 5 ns;
    tCoMin     : time := 1 ns;        -- ASSUMED (no minimum in the datasheet)
    tCoMax     : time := 45 ns;       -- 36 ns at 25 C
    tWidth     : time := 20 ns;       -- 16 ns at 25 C
    tPeriodMin : time := 41.67 ns     -- fmax 24 MHz (30 MHz at 25 C)
  );
  port (
    pin1, pin2, pin3, pin4, pin5, pin6, pin7, pin8, pin9, pin11 : in std_logic;
    pin12Drive, pin13Drive, pin14Drive, pin15Drive, pin16Drive, pin17Drive, pin18Drive, pin19Drive : out std_logic
  );
end entity sn74hct574;

architecture sim of sn74hct574 is
  signal d, q : std_logic_vector(7 downto 0);
begin
  d <= (7 => pin9, 6 => pin8, 5 => pin7, 4 => pin6, 3 => pin5, 2 => pin4, 1 => pin3, 0 => pin2);
  core : entity work.regcore
    generic map (refDes => refDes, useOe => true,
                 tSuData => tSuData, tHoldData => tHoldData,
                 tCoMin => tCoMin, tCoMaxRise => tCoMax, tCoMaxFall => tCoMax,
                 tWidthHigh => tWidth, tWidthLow => tWidth, tPeriodMin => tPeriodMin,
                 tOeOnMax => tCoMax, tOeOffMax => tCoMax)
    port map (clk => pin11, oeN => pin1, d => d, q => q);
  pin19Drive <= q(0);
  pin18Drive <= q(1);
  pin17Drive <= q(2);
  pin16Drive <= q(3);
  pin15Drive <= q(4);
  pin14Drive <= q(5);
  pin13Drive <= q(6);
  pin12Drive <= q(7);
end architecture sim;
