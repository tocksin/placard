-- wire.vhd : what one receiver pin sees of one driver pin.
--
-- The driver pin changes at the time its datasheet gives for the datasheet's test load.
-- On the real track, with the real load, the receiver leaves its old valid level
-- "early" later and is at a guaranteed new level "late" later (figures from the signal-shape
-- scan, sim_nets.py: early from the strongest driver, late from the weakest).  In between
-- the input is 'X'.  Rising and falling edges have their own figures.
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;

entity wire is
  generic (
    earlyRise : time := 0 ns;   -- already includes simtiming.guardTime
    lateRise  : time := 0 ns;
    earlyFall : time := 0 ns;
    lateFall  : time := 0 ns
  );
  port (
    a : in  std_logic;          -- the driver's own contribution ('Z' when it is off)
    y : out std_logic := 'Z'
  );
end entity wire;

architecture sim of wire is
begin
  process (a)
    variable prev   : std_ulogic := 'U';
    variable v      : std_ulogic;
    variable eMin   : time;
  begin
    case a is
      when '0' | 'L' => v := '0';
      when '1' | 'H' => v := '1';
      when 'Z'       => v := 'Z';
      when others    => v := 'X';
    end case;
    eMin := minimum(earlyRise, earlyFall);
    if prev = 'U' then
      y <= v;                                   -- the value at the start of the run
    elsif v /= prev then
      case v is
        when 'X' =>
          if prev = '0' then
            y <= transport 'X' after earlyRise;
          elsif prev = '1' then
            y <= transport 'X' after earlyFall;
          else
            y <= transport 'X' after eMin;
          end if;
        when '1' =>
          if prev = 'X' then
            y <= transport '1' after lateRise;
          elsif prev = '0' and earlyRise < lateRise then
            y <= transport 'X' after earlyRise, '1' after lateRise;
          elsif prev = 'Z' and eMin < lateRise then
            y <= transport 'X' after eMin, '1' after lateRise;
          else
            y <= transport '1' after lateRise;
          end if;
        when '0' =>
          if prev = 'X' then
            y <= transport '0' after lateFall;
          elsif prev = '1' and earlyFall < lateFall then
            y <= transport 'X' after earlyFall, '0' after lateFall;
          elsif prev = 'Z' and eMin < lateFall then
            y <= transport 'X' after eMin, '0' after lateFall;
          else
            y <= transport '0' after lateFall;
          end if;
        when others =>                          -- 'Z': the driver has let go
          y <= transport 'Z' after eMin;
      end case;
    end if;
    prev := v;
  end process;
end architecture sim;
