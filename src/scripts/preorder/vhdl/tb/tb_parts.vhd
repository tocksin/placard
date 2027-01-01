-- tb_parts.vhd : a small bench that walks the RAM and buffer models through a read, a good
-- write, a short write and a bus hand-over, and prints every change at their outputs.
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;
use std.textio.all;
use work.simtiming.all;

entity tb_parts is
end entity tb_parts;

architecture sim of tb_parts is
  signal adr : std_logic_vector(14 downto 0) := (others => '0');
  signal ceN, oeN, weN : std_logic := '1';
  signal dIn, dOut : std_logic_vector(7 downto 0) := (others => 'Z');
  signal bus8 : std_logic_vector(7 downto 0);
  signal bOe1, bOe2 : std_logic := '1';
  signal bA, bY : std_logic_vector(7 downto 0) := (others => '0');

  function img(v : std_logic_vector) return string is
    variable s : string(1 to v'length);
    variable k : natural := 1;
  begin
    for i in v'range loop
      s(k) := std_logic'image(v(i))(2);
      k := k + 1;
    end loop;
    return s;
  end function;
begin
  bus8 <= dIn;
  bus8 <= dOut;

  ram : entity work.as7c256c
    generic map (refDes => "RAM", seed => 3)
    port map (pin10 => adr(0), pin9 => adr(1), pin8 => adr(2), pin7 => adr(3), pin6 => adr(4), pin5 => adr(5),
              pin4 => adr(6), pin3 => adr(7), pin25 => adr(8), pin24 => adr(9), pin21 => adr(10), pin23 => adr(11),
              pin2 => adr(12), pin26 => adr(13), pin1 => adr(14), pin20 => ceN, pin22 => oeN, pin27 => weN,
              pin11 => bus8(0), pin12 => bus8(1), pin13 => bus8(2), pin15 => bus8(3), pin16 => bus8(4),
              pin17 => bus8(5), pin18 => bus8(6), pin19 => bus8(7),
              pin11Drive => dOut(0), pin12Drive => dOut(1), pin13Drive => dOut(2), pin15Drive => dOut(3),
              pin16Drive => dOut(4), pin17Drive => dOut(5), pin18Drive => dOut(6), pin19Drive => dOut(7));

  buf : entity work.sn74f541
    generic map (refDes => "BUF")
    port map (pin1 => bOe1, pin19 => bOe2, pin2 => bA(0), pin3 => bA(1), pin4 => bA(2), pin5 => bA(3),
              pin6 => bA(4), pin7 => bA(5), pin8 => bA(6), pin9 => bA(7),
              pin18Drive => bY(0), pin17Drive => bY(1), pin16Drive => bY(2), pin15Drive => bY(3),
              pin14Drive => bY(4), pin13Drive => bY(5), pin12Drive => bY(6), pin11Drive => bY(7));

  mon : process (dOut, bY)
  begin
    report "t=" & time'image(now) & "  ram.dq=" & img(dOut) & "  buf.y=" & img(bY) severity note;
  end process;

  stim : process
  begin
    wait for 50 ns;
    report "--- read: /CE and /OE low together at 50 ns" severity note;
    ceN <= '0'; oeN <= '0';
    wait for 40 ns;
    report "--- address change at 90 ns (with a 2 ns undefined window)" severity note;
    adr(3 downto 0) <= "XXXX", "0101" after 2 ns;
    wait for 40 ns;
    report "--- /OE high at 130 ns" severity note;
    oeN <= '1';
    wait for 30 ns;
    report "--- good write: data at 160, /WE low 170 to 185" severity note;
    dIn <= x"A5";
    wait for 10 ns;
    weN <= 'X', '0' after 1 ns;
    wait for 15 ns;
    weN <= 'X', '1' after 1 ns;
    wait for 5 ns;
    dIn <= (others => 'Z');
    wait for 20 ns;
    report "--- read it back: /OE low at 210" severity note;
    oeN <= '0';
    wait for 30 ns;
    oeN <= '1';
    wait for 20 ns;
    report "--- short write with late data: /WE low 260 to 266, data at 262" severity note;
    weN <= '0';
    dIn <= x"3C" after 2 ns;
    wait for 6 ns;
    weN <= '1';
    wait for 10 ns;
    dIn <= (others => 'Z');
    wait for 20 ns;
    report "--- /WE wavers without going low at 296" severity note;
    weN <= 'X', '1' after 2 ns;
    wait for 20 ns;
    report "--- buffer: enable at 316, data change at 340, disable at 360" severity note;
    bOe1 <= '0'; bOe2 <= 'X', '0' after 1 ns;
    wait for 24 ns;
    bA <= x"0F";
    wait for 20 ns;
    bOe1 <= '1';
    wait for 30 ns;
    simDone <= true;
    wait for 1 ns;
    std.env.finish;
  end process;
end architecture sim;
