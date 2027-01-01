-- cd74act273.vhd : CD74ACT273 octal D flip-flop with reset, with its datasheet timing
-- (TI SCHS249C, ACT types, -40 to 85 C).
-- Pins: 1 /MR, 11 CP, D on 3 4 7 8 13 14 17 18, Q on 2 5 6 9 12 15 16 19.
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;

entity cd74act273 is
  generic (
    refDes        : string := "U?";
    tSuData       : time := 2.0 ns;
    tHoldData     : time := 2.0 ns;
    tCoMin        : time := 3.5 ns;
    tCoMax        : time := 12.3 ns;
    tWidth        : time := 5.3 ns;
    tPeriodMin    : time := 10.31 ns;   -- fmax 97 MHz
    tResetRecover : time := 2.0 ns
  );
  port (
    pin1, pin3, pin4, pin7, pin8, pin11, pin13, pin14, pin17, pin18 : in std_logic;
    pin2Drive, pin5Drive, pin6Drive, pin9Drive, pin12Drive, pin15Drive, pin16Drive, pin19Drive : out std_logic
  );
end entity cd74act273;

architecture sim of cd74act273 is
  signal d, q : std_logic_vector(7 downto 0);
begin
  d <= (7 => pin18, 6 => pin17, 5 => pin14, 4 => pin13, 3 => pin8, 2 => pin7, 1 => pin4, 0 => pin3);
  core : entity work.regcore
    generic map (refDes => refDes, useReset => true,
                 tSuData => tSuData, tHoldData => tHoldData,
                 tCoMin => tCoMin, tCoMaxRise => tCoMax, tCoMaxFall => tCoMax,
                 tWidthHigh => tWidth, tWidthLow => tWidth, tPeriodMin => tPeriodMin,
                 tResetRecover => tResetRecover, tResetToQMax => tCoMax)
    port map (clk => pin11, rstN => pin1, d => d, q => q);
  pin2Drive  <= q(0);
  pin5Drive  <= q(1);
  pin6Drive  <= q(2);
  pin9Drive  <= q(3);
  pin12Drive <= q(4);
  pin15Drive <= q(5);
  pin16Drive <= q(6);
  pin19Drive <= q(7);
end architecture sim;
