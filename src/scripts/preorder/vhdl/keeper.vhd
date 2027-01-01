-- keeper.vhd : what an undriven net does.  Its capacitance holds the last driven level
-- (weakly, so any driver overrides it).  With a pull resistor the level then drifts to
-- the rail: it leaves the valid level after leaveTime and is valid at the rail after
-- arriveTime (both from the resistor and the net's capacitance).
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;

entity keeper is
  generic (
    pull       : std_ulogic := 'Z';     -- 'H' pull-up, 'L' pull-down, 'Z' none
    leaveTime  : time := 380 ns;
    arriveTime : time := 1400 ns
  );
  port (
    n : inout std_logic
  );
end entity keeper;

architecture sim of keeper is
  signal k : std_logic := 'Z';
begin
  n <= k;

  process (n)
    variable last     : std_ulogic := 'U';
    variable floating : boolean := false;
    variable first    : boolean := true;
  begin
    if first then
      first := false;
      if pull = 'H' or pull = 'L' then
        k <= pull;                              -- idle for a long time before the run starts
      end if;
    end if;
    case n is
      when '0' =>
        last := '0'; floating := false;
        k <= transport 'L';
      when '1' =>
        last := '1'; floating := false;
        k <= transport 'H';
      when 'X' =>
        floating := false;
        k <= transport k;                       -- stop any drift that was under way
      when others =>
        if not floating then
          floating := true;
          if pull = 'H' and last = '0' then
            k <= transport 'W' after leaveTime, 'H' after arriveTime;
          elsif pull = 'L' and last = '1' then
            k <= transport 'W' after leaveTime, 'L' after arriveTime;
          end if;
        end if;
    end case;
  end process;
end architecture sim;
