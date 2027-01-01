-- sn74f541.vhd : SN74F541 octal buffer with two active-low output enables, with its
-- datasheet timing (TI SDFS029; figures for VCC 4.5 to 5.5 V, 0 to 70 C, CL 50 pF).
-- Pins: 1 /OE1, 19 /OE2, A1..A8 on 2..9, Y1..Y8 on 18..11.
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;
use work.simtiming.all;

entity sn74f541 is
  generic (
    refDes  : string := "U?";
    tPdMin  : time := 1.5 ns;
    tPlhMax : time := 6.0 ns;
    tPhlMax : time := 6.0 ns;
    tOnMin  : time := 2.5 ns;     -- tPZH from 2.5 ns, tPZL from 3.0 ns
    tPzhMax : time := 9.5 ns;
    tPzlMax : time := 9.5 ns;
    tOffMax : time := 6.5 ns      -- tPHZ to 6.5 ns, tPLZ to 6.0 ns
  );
  port (
    pin1, pin19 : in std_logic;
    pin2, pin3, pin4, pin5, pin6, pin7, pin8, pin9 : in std_logic;
    pin18Drive, pin17Drive, pin16Drive, pin15Drive, pin14Drive, pin13Drive, pin12Drive, pin11Drive : out std_logic
  );
end entity sn74f541;

architecture sim of sn74f541 is
  signal a : std_logic_vector(0 to 7);
  signal y : std_logic_vector(0 to 7) := (others => 'Z');
begin
  a <= (pin2, pin3, pin4, pin5, pin6, pin7, pin8, pin9);
  pin18Drive <= y(0);
  pin17Drive <= y(1);
  pin16Drive <= y(2);
  pin15Drive <= y(3);
  pin14Drive <= y(4);
  pin13Drive <= y(5);
  pin12Drive <= y(6);
  pin11Drive <= y(7);

  process (pin1, pin19, a)
    variable first    : boolean := true;
    variable e1, e2   : std_ulogic;
    variable en       : std_ulogic;
    variable enPrev   : std_ulogic := '0';
    variable enSolid  : std_ulogic := '0';
    variable av       : std_ulogic_vector(0 to 7);
    variable aPrev    : std_ulogic_vector(0 to 7) := (others => 'X');
    variable validAt  : time := 0 ns;      -- an output is not valid before this (enable path)
    variable tv       : time;

    function tPd(v : std_ulogic) return time is
    begin
      if v = '1' then return tPlhMax; end if;
      return tPhlMax;
    end function;
    function tPz(v : std_ulogic) return time is
    begin
      if v = '1' then return tPzhMax; end if;
      return tPzlMax;
    end function;
  begin
    e1 := tern(pin1);
    e2 := tern(pin19);
    if e1 = '1' or e2 = '1' then
      en := '0';
    elsif e1 = '0' and e2 = '0' then
      en := '1';
    else
      en := 'X';
    end if;
    for i in 0 to 7 loop
      av(i) := tern(a(i));
    end loop;

    if first then
      first := false;
      for i in 0 to 7 loop
        if en = '1' then
          y(i) <= av(i);
        elsif en = 'X' then
          y(i) <= 'X';
        else
          y(i) <= 'Z';
        end if;
      end loop;
      if en /= 'X' then enSolid := en; end if;
    else
      for i in 0 to 7 loop
        if en /= enPrev then
          if en = '0' then
            y(i) <= transport 'Z' after tOffMax;
          elsif en = 'X' then
            if enSolid = '0' then
              y(i) <= transport 'X' after sub(tOnMin, guardTime);       -- may be turning on
            end if;
          else
            if enSolid = '0' then
              if i = 0 then validAt := now + maximum(tPzhMax, tPzlMax); end if;
              if av(i) = 'X' then
                y(i) <= transport 'X' after sub(tOnMin, guardTime);
              elsif enPrev = '0' then
                y(i) <= transport 'X' after sub(tOnMin, guardTime), av(i) after tPz(av(i));
              else
                y(i) <= transport av(i) after tPz(av(i));
              end if;
            end if;
          end if;
        elsif av(i) /= aPrev(i) and (en = '1' or (en = 'X' and enSolid = '1')) then
          if av(i) = 'X' then
            y(i) <= transport 'X' after sub(tPdMin, guardTime);
          else
            tv := maximum(tPd(av(i)), validAt - now);
            if aPrev(i) = 'X' then
              y(i) <= transport av(i) after tv;
            else
              y(i) <= transport 'X' after sub(tPdMin, guardTime), av(i) after tv;
            end if;
          end if;
        end if;
      end loop;
      if en /= 'X' then enSolid := en; end if;
    end if;
    enPrev := en;
    aPrev := av;
  end process;
end architecture sim;
