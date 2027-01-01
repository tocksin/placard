-- busjoin.vhd : one receiver pin on a bus that has drivers straight on it and drivers
-- behind a series resistor (the 47 ohm resistors between the source buffers and the data bus).
--
--   s : what the drivers straight on the bus give this pin ('Z' when none drives)
--   r : what the drivers behind the resistor give it, already delayed by their own wires
--   q : the pins of the drivers behind the resistor themselves, no delay ('Z' = all off)
--
-- A driver straight on the bus decides the level while it drives: the one behind the
-- resistor cannot move the bus against it.  When the straight driver lets go, the resistor
-- has to move the bus from wherever it was left, which takes the time of a full edge
-- through the resistor (recoverRise, recoverFall, from the signal-shape scan), counted from
-- that moment.  If the bus was left at the level the resistor wants, nothing has to move.
-- fightIsX (the tolerance run): while both drive opposite levels the pin is unknown, because
-- a weak memory output cannot pull the bus to a valid level against the buffer.
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;

entity busjoin is
  generic (
    recoverRise : time := 0 ns;
    recoverFall : time := 0 ns;
    fightIsX    : boolean := false
  );
  port (
    s : in  std_logic;
    r : in  std_logic;
    q : in  std_logic;
    y : out std_logic := 'Z'
  );
end entity busjoin;

architecture sim of busjoin is
  signal wake : boolean := false;
  function lvl(v : std_logic) return std_ulogic is
  begin
    case v is
      when '0' | 'L' => return '0';
      when '1' | 'H' => return '1';
      when 'Z'       => return 'Z';
      when others    => return 'X';
    end case;
  end function;
begin
  process (s, r, q, wake)
    variable sv, rv, qv : std_ulogic;
    variable sPrev      : std_ulogic := 'Z';
    variable lastLevel  : std_ulogic := 'Z';
    variable tFree      : time := 0 ns;
    variable same       : boolean := false;     -- the bus was left at the level the resistor wants
    variable sameVal    : std_ulogic := 'Z';
    variable d          : time;
  begin
    sv := lvl(s);
    rv := lvl(r);
    qv := lvl(q);
    if sv /= 'Z' then
      if fightIsX and rv /= 'Z' and rv /= sv then
        y <= 'X';
      else
        y <= sv;
      end if;
      lastLevel := sv;
      tFree := 0 ns;
      same := false;
    else
      if sPrev /= 'Z' then
        -- the straight driver has just let go
        same := false;
        tFree := 0 ns;
        if qv = '0' or qv = '1' then
          if qv = lastLevel then
            same := true;
            sameVal := qv;
          else
            if qv = '1' then d := recoverRise; else d := recoverFall; end if;
            tFree := now + d;
            wake <= transport not wake after d;
          end if;
        elsif qv = 'X' then
          d := maximum(recoverRise, recoverFall);
          tFree := now + d;
          wake <= transport not wake after d;
        end if;
      end if;
      if same and qv /= sameVal then
        same := false;
      end if;
      if same then
        y <= sameVal;
      elsif now >= tFree then
        y <= rv;
      else
        y <= 'X';
      end if;
    end if;
    sPrev := sv;
  end process;
end architecture sim;
