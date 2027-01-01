-- sn74f377.vhd : SN74F377A octal D flip-flop with clock enable, with its datasheet timing
-- (TI SDFS018D; figures for VCC 4.5 to 5.5 V, 0 to 70 C, CL 50 pF).
-- Pins: 1 /E, 11 CLK, D on 3 4 7 8 13 14 17 18, Q on 2 5 6 9 12 15 16 19.
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;

entity sn74f377 is
  generic (
    refDes      : string := "U?";
    tSuData     : time := 2.0 ns;
    tHoldData   : time := 1.0 ns;
    tSuEnable   : time := 4.5 ns;     -- /E low before the clock (2.5 ns for /E high)
    tHoldEnable : time := 0 ns;
    tCoMin      : time := 4.0 ns;
    tCoMaxRise  : time := 10.0 ns;
    tCoMaxFall  : time := 10.5 ns;
    tWidth      : time := 5.0 ns;
    tPeriodMin  : time := 9.09 ns     -- fmax 110 MHz
  );
  port (
    pin1, pin3, pin4, pin7, pin8, pin11, pin13, pin14, pin17, pin18 : in std_logic;
    pin2Drive, pin5Drive, pin6Drive, pin9Drive, pin12Drive, pin15Drive, pin16Drive, pin19Drive : out std_logic
  );
end entity sn74f377;

architecture sim of sn74f377 is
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
