-- tb_atf22v10c.vhd : checks the ATF22V10C model against vectors made by pldref.py from the
-- same JEDEC file (inputs settle, one clock, outputs compared after they settle).
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;
use std.textio.all;
use work.simtiming.all;

entity tb_atf22v10c is
  generic (
    jedFile : string := "x.jed";
    vecFile : string := "x.vec"
  );
end entity tb_atf22v10c;

architecture sim of tb_atf22v10c is
  signal ext   : std_logic_vector(1 to 23) := (others => '0');   -- levels applied from outside
  signal pin   : std_logic_vector(1 to 23);
  signal drive : std_logic_vector(14 to 23);
begin

  -- a macrocell pin shows the chip's own drive, or the outside level when the chip lets go
  g : for i in 14 to 23 generate
    pin(i) <= ext(i) when drive(i) = 'Z' else drive(i);
  end generate;
  g2 : for i in 1 to 13 generate
    pin(i) <= ext(i);
  end generate;

  dut : entity work.atf22v10c
    generic map (jedFile => jedFile, refDes => "DUT")
    port map (
      pin1 => pin(1), pin2 => pin(2), pin3 => pin(3), pin4 => pin(4), pin5 => pin(5), pin6 => pin(6),
      pin7 => pin(7), pin8 => pin(8), pin9 => pin(9), pin10 => pin(10), pin11 => pin(11), pin13 => pin(13),
      pin14 => pin(14), pin15 => pin(15), pin16 => pin(16), pin17 => pin(17), pin18 => pin(18),
      pin19 => pin(19), pin20 => pin(20), pin21 => pin(21), pin22 => pin(22), pin23 => pin(23),
      pin14Drive => drive(14), pin15Drive => drive(15), pin16Drive => drive(16), pin17Drive => drive(17),
      pin18Drive => drive(18), pin19Drive => drive(19), pin20Drive => drive(20), pin21Drive => drive(21),
      pin22Drive => drive(22), pin23Drive => drive(23));

  stim : process
    file f         : text;
    variable l     : line;
    variable c     : character;
    variable reg   : boolean;
    variable n     : natural := 0;
    variable bad   : natural := 0;
    variable inp   : string(1 to 22);
    variable exp   : string(1 to 10);
    variable sp    : character;
    variable got   : character;
    constant order : integer_vector(1 to 22) := (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23);
  begin
    file_open(f, vecFile, read_mode);
    readline(f, l);
    read(l, c);
    reg := c = 'R';
    wait for 100 ns;
    while not endfile(f) loop
      readline(f, l);
      read(l, inp);
      read(l, sp);
      read(l, exp);
      for i in 1 to 22 loop
        if inp(i) = '1' then ext(order(i)) <= '1'; else ext(order(i)) <= '0'; end if;
      end loop;
      wait for 60 ns;
      if reg then
        ext(1) <= '1';
        wait for 20 ns;
        ext(1) <= '0';
      end if;
      wait for 60 ns;
      n := n + 1;
      for i in 1 to 10 loop
        case drive(13 + i) is
          when '0' => got := '0';
          when '1' => got := '1';
          when 'Z' => got := 'Z';
          when others => got := 'X';
        end case;
        if got /= exp(i) then
          bad := bad + 1;
          if bad <= 10 then
            report "vector " & integer'image(n) & " pin " & integer'image(13 + i) & ": model " & got & ", expected " & exp(i) severity warning;
          end if;
        end if;
      end loop;
    end loop;
    report "RESULT " & jedFile & ": " & integer'image(n) & " vectors, " & integer'image(bad) & " mismatches" severity note;
    simDone <= true;
    wait for 1 ns;
    std.env.finish;
  end process;
end architecture sim;
