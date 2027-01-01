-- pairmon.vhd : watches two outputs that share a bus and measures how long both can be
-- driving at once (a bus fight).  Each chip model drives 'X' from the earliest moment its
-- output may turn on and lets go ('Z') only at the latest moment it may turn off, so the
-- overlap measured here is the worst case the datasheets allow.
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;
use work.simtiming.all;

entity pairmon is
  generic (
    nameA     : string := "A";
    nameB     : string := "B";
    path      : string := "direct";     -- what is between the two pins ("direct" or "47 ohm")
    maxLogged : natural := 6
  );
  port (
    a : in std_logic;
    b : in std_logic
  );
end entity pairmon;

architecture sim of pairmon is
begin
  process (a, b, simDone)
    variable both, bothPrev : boolean := false;
    variable tStart  : time := 0 ns;
    variable fight   : boolean := false;      -- one surely high while the other is surely low
    variable dur     : time;
    variable n, nFight : natural := 0;
    variable worst, worstFight : time := 0 ns;
    variable tWorst  : time := 0 ns;
    variable summarized : boolean := false;
  begin
    both := (a /= 'Z') and (b /= 'Z') and (a /= 'U') and (b /= 'U');
    if both and not bothPrev then
      tStart := now;
      fight := false;
    end if;
    if both then
      if (a = '0' and b = '1') or (a = '1' and b = '0') then
        fight := true;
      end if;
    end if;
    if bothPrev and not both then
      dur := sub(now - tStart, guardTime);
      if dur > 0 ns and tStart >= settleTime then
        n := n + 1;
        if dur > worst then
          worst := dur;
          tWorst := now;
        end if;
        if fight then
          nFight := nFight + 1;
          if dur > worstFight then
            worstFight := dur;
          end if;
        end if;
        if n <= maxLogged then
          if fight then
            logViolation("BUS", "bus_overlap", nameA & " and " & nameB & " (" & path & ")", -dur, "both may drive for " & time'image(dur) & ", at opposite levels for part of it");
          else
            logViolation("BUS", "bus_overlap", nameA & " and " & nameB & " (" & path & ")", -dur, "both may drive for " & time'image(dur) & " (levels the same or still changing)");
          end if;
        end if;
      end if;
    end if;
    bothPrev := both;
    if simDone and n > 0 and not summarized then
      summarized := true;
      logMargin("BUS", "bus_overlap", nameA & " and " & nameB & " (" & path & ")", -worst, tWorst, n);
      if nFight > 0 then
        logMargin("BUS", "bus_fight", nameA & " and " & nameB & " (" & path & ")", -worstFight, tWorst, nFight);
      end if;
    end if;
  end process;
end architecture sim;
