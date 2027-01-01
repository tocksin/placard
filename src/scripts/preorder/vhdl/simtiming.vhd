-- simtiming.vhd : shared pieces of the board timing simulation.
--
-- Every chip model drives its outputs with the datasheet delay as a window: the output is
-- 'X' from the minimum delay to the maximum delay and only then takes the new value.  A
-- wire then widens the window by what the real track and load add (wire.vhd).  A checker
-- that finds an input still 'X' when it needs it has found a path that is not guaranteed.
--
-- Violations and margins go to two text files in the working directory:
--   violations.log   V|time|chip|check|object|slack|detail
--   margins.log      M|chip|check|object|smallest margin|time of it|count
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;
use std.textio.all;

package simtiming is
  -- Each model shortens its minimum delays by guardTime and each wire lengthens its early
  -- figure by the same amount.  The sum is unchanged; it only keeps a wire's early figure,
  -- which can be slightly negative (an input leaves 0.8 V before the datasheet's 1.5 V
  -- reference point), from asking for a negative delay.
  constant guardTime : time := 700 ps;

  -- set true by the test bench at the end of the run; every model then writes its margins
  signal simDone : boolean := false;

  -- the run starts with every net unknown; the clock is held off and nothing is reported
  -- until the nets have settled
  constant settleTime : time := 150 ns;

  -- how long before a clock edge an input may have started to change and still be judged
  -- a hold problem (the old value was the intended one) rather than a setup problem
  constant holdClassTime : time := 8 ns;
  constant holdStableTime : time := 10 ns;

  function tern(s : std_ulogic) return std_ulogic;
  function sub(a, b : time) return time;
  procedure logViolation(refDes, check, obj : in string; slack : in time; detail : in string);
  procedure logMargin(refDes, check, obj : in string; margin, at : in time; count : in natural);
  procedure logNote(refDes, msg : in string);
  procedure logWrite(refDes : in string; addr, data : in integer);
  procedure logEvent(refDes, check, obj : in string; margin, need : in time);
end package simtiming;

package body simtiming is

  function tern(s : std_ulogic) return std_ulogic is
  begin
    case s is
      when '0' | 'L' => return '0';
      when '1' | 'H' => return '1';
      when others    => return 'X';
    end case;
  end function;

  -- a - b, but never below zero (for "minimum delay less the guard")
  function sub(a, b : time) return time is
  begin
    if a > b then
      return a - b;
    end if;
    return 0 ns;
  end function;

  procedure logViolation(refDes, check, obj : in string; slack : in time; detail : in string) is
    file f : text open append_mode is "violations.log";
    variable l : line;
  begin
    if now < settleTime then
      return;
    end if;
    write(l, string'("V|") & time'image(now) & "|" & refDes & "|" & check & "|" & obj & "|" & time'image(slack) & "|" & detail);
    writeline(f, l);
  end procedure;

  procedure logMargin(refDes, check, obj : in string; margin, at : in time; count : in natural) is
    file f : text open append_mode is "margins.log";
    variable l : line;
  begin
    write(l, string'("M|") & refDes & "|" & check & "|" & obj & "|" & time'image(margin) & "|" & time'image(at) & "|" & integer'image(count));
    writeline(f, l);
  end procedure;

  procedure logNote(refDes, msg : in string) is
    file f : text open append_mode is "violations.log";
    variable l : line;
  begin
    write(l, string'("N|") & time'image(now) & "|" & refDes & "|" & msg);
    writeline(f, l);
  end procedure;

  -- one line per setup-type measurement (events.log): time, chip, check, pin, margin and the
  -- time the part needs.  The path analysis (paths.py) sorts these by what the CPU was doing.
  procedure logEvent(refDes, check, obj : in string; margin, need : in time) is
    file f : text open append_mode is "events.log";
    variable l : line;
  begin
    if now >= settleTime then
      write(l, string'("E|") & time'image(now) & "|" & refDes & "|" & check & "|" & obj & "|" & time'image(margin) & "|" & time'image(need));
      writeline(f, l);
    end if;
  end procedure;

  -- one line per byte a memory takes in: time, chip, address and data (decimal)
  procedure logWrite(refDes : in string; addr, data : in integer) is
    file f : text open append_mode is "writes.log";
    variable l : line;
  begin
    write(l, string'("W|") & time'image(now) & "|" & refDes & "|" & integer'image(addr) & "|" & integer'image(data));
    writeline(f, l);
  end procedure;

end package body simtiming;
