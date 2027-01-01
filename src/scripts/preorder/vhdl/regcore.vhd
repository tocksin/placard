-- regcore.vhd : an eight-bit edge-triggered register with the checks a datasheet asks for.
-- Used by the 74F377 / 74HCT377 (clock enable), 74ACT273 (asynchronous reset) and
-- 74HCT574 (output enable) models.
--
-- The clock may arrive as a window: '0', then 'X' while the pin is between 0.8 V and 2.0 V,
-- then '1'.  The register may have clocked anywhere in the window, so
--   setup is checked against the start of the window,
--   hold against its end,
--   and the outputs are 'X' from (start + shortest clock-to-output) to (end + longest).
-- A violation is logged with its slack and the register then carries on with the value
-- that was meant (the late value for a setup miss, the old value for a hold miss), so one
-- violation does not hide the ones after it.
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;
use work.simtiming.all;

entity regcore is
  generic (
    refDes        : string  := "U?";
    useEnable     : boolean := false;   -- loads only when enN is low at the clock edge
    useReset      : boolean := false;   -- rstN low clears the register at once
    useOe         : boolean := false;   -- oeN high turns the outputs off
    tSuData       : time := 0 ns;
    tHoldData     : time := 0 ns;
    tSuEnable     : time := 0 ns;
    tHoldEnable   : time := 0 ns;
    tCoMin        : time := 0 ns;
    tCoMaxRise    : time := 0 ns;
    tCoMaxFall    : time := 0 ns;
    tWidthHigh    : time := 0 ns;
    tWidthLow     : time := 0 ns;
    tPeriodMin    : time := 0 ns;
    tResetRecover : time := 0 ns;
    tResetToQMax  : time := 0 ns;
    tOeOnMax      : time := 0 ns;
    tOeOffMax     : time := 0 ns;
    maxLogged     : natural := 40       -- violations written per check; the rest are only counted
  );
  port (
    clk  : in  std_logic;
    enN  : in  std_logic := '0';
    rstN : in  std_logic := '1';
    oeN  : in  std_logic := '0';
    d    : in  std_logic_vector(7 downto 0);
    q    : out std_logic_vector(7 downto 0)
  );
end entity regcore;

architecture sim of regcore is
begin

  main : process (clk, enN, rstN, oeN, d, simDone)
    constant enIdx : natural := 8;
    type timeArr is array (0 to 8) of time;
    type ternArr is array (0 to 8) of std_ulogic;
    type boolArr is array (0 to 8) of boolean;
    variable summarized : boolean := false;
    type clkStateT is (csUnknown, csLow, csRising, csHigh, csFalling);
    type marginT is record
      worst : time;
      at    : time;
      obj   : integer;
      count : natural;
      bad   : natural;
    end record;
    constant noMargin : marginT := (time'high, 0 ns, -1, 0, 0);

    variable first       : boolean := true;
    variable cur         : ternArr := (others => 'U');
    variable lastGood    : ternArr := (others => 'U');
    variable atEarly     : ternArr := (others => 'U');
    variable stableSince : timeArr := (others => 0 ns);
    variable xSince      : timeArr := (others => 0 ns);
    variable xAtEarly    : timeArr := (others => 0 ns);
    variable firstChange : timeArr := (others => 0 ns);
    variable deferred    : boolArr := (others => false);
    variable holdType    : boolArr := (others => false);
    variable holdOpen    : boolArr := (others => false);
    variable changedIn   : boolArr := (others => false);
    variable qv          : std_ulogic_vector(7 downto 0) := (others => '0');
    variable mayX        : boolArr := (others => false);
    variable cs          : clkStateT := csUnknown;
    variable clkPrev     : std_ulogic := 'U';
    variable tEarly, tLate, tFallLate, tRstEnd : time := 0 ns;
    variable haveRise, haveFall, haveRstEnd : boolean := false;
    variable loading     : std_ulogic := '0';
    variable inReset     : boolean := false;
    variable rstPrev     : std_ulogic := 'U';
    variable oeOn        : boolean := true;
    variable c, v, r     : std_ulogic;
    variable m           : time;
    variable tH, tS      : time;
    variable mSetup, mHold, mHigh, mLow, mPeriod, mEnSetup, mEnHold, mRecover : marginT := noMargin;
    variable nGlitch     : natural := 0;
    variable pinSetup    : timeArr := (others => time'high);
    variable pinSetupAt  : timeArr := (others => 0 ns);

    function bitName(i : integer) return string is
    begin
      if i = enIdx then
        return "enable";
      elsif i < 0 then
        return "clk";
      end if;
      return "D" & integer'image(i);
    end function;

    procedure note(mm : inout marginT; margin : in time; obj : in integer; check : in string; detail : in string) is
    begin
      if (check = "setup" or check = "enable_setup") and obj >= 0 then
        if margin < pinSetup(obj) then
          pinSetup(obj) := margin;
          pinSetupAt(obj) := now;
        end if;
        if check = "setup" then
          logEvent(refDes, check, bitName(obj), margin, tSuData);
        else
          logEvent(refDes, check, bitName(obj), margin, tSuEnable);
        end if;
      end if;
      mm.count := mm.count + 1;
      if margin < mm.worst then
        mm.worst := margin;
        mm.at := now;
        mm.obj := obj;
      end if;
      if margin < 0 ns then
        mm.bad := mm.bad + 1;
        if mm.bad <= maxLogged then
          logViolation(refDes, check, bitName(obj), margin, detail);
        end if;
      end if;
    end procedure;

    procedure put(i : in integer; value : in std_ulogic; after_t : in time) is
    begin
      if oeOn then
        q(i) <= transport value after after_t;
      end if;
    end procedure;

    function tCoMax(value : std_ulogic) return time is
    begin
      if value = '0' then
        return tCoMaxFall;
      end if;
      return tCoMaxRise;
    end function;

    procedure summary(mm : in marginT; check : in string) is
    begin
      if mm.count > 0 then
        logMargin(refDes, check, bitName(mm.obj), mm.worst, mm.at, mm.bad);
      end if;
    end procedure;

  begin
    if simDone and not summarized then
      summarized := true;
      summary(mSetup, "setup");
      for i in 0 to 8 loop
        if pinSetup(i) < time'high then
          logMargin(refDes, "setup_pin", bitName(i), pinSetup(i), pinSetupAt(i), 0);
        end if;
      end loop;
      summary(mHold, "hold");
      summary(mEnSetup, "enable_setup");
      summary(mEnHold, "enable_hold");
      summary(mHigh, "clock_high");
      summary(mLow, "clock_low");
      summary(mPeriod, "clock_period");
      summary(mRecover, "reset_recovery");
      if nGlitch > 0 then
        logMargin(refDes, "clock_glitch", "clk", 0 ns, now, nGlitch);
      end if;
    end if;

    -- ------------------------------------------------------------ the first instant
    if first then
      first := false;
      for i in 0 to 8 loop
        if i = enIdx then
          if useEnable then v := tern(enN); else v := '0'; end if;
        else
          v := tern(d(i));
        end if;
        cur(i) := v;
        if v /= 'X' then
          lastGood(i) := v;
        end if;
      end loop;
      clkPrev := tern(clk);
      if clkPrev = '0' then cs := csLow; elsif clkPrev = '1' then cs := csHigh; end if;
      oeOn := (not useOe) or tern(oeN) = '0';
      for i in 0 to 7 loop
        if oeOn then q(i) <= qv(i); else q(i) <= 'Z'; end if;
      end loop;
      rstPrev := tern(rstN);
      inReset := useReset and rstPrev = '0';

    else
      -- ---------------------------------------------------------- output enable (574)
      if useOe then
        if tern(oeN) = '0' and not oeOn then
          oeOn := true;
          for i in 0 to 7 loop
            q(i) <= transport 'X' after 0 ns, qv(i) after tOeOnMax;
          end loop;
        elsif tern(oeN) = '1' and oeOn then
          for i in 0 to 7 loop
            q(i) <= transport 'Z' after tOeOffMax;
          end loop;
          oeOn := false;
        end if;
      end if;

      -- ---------------------------------------------------------- asynchronous reset (273)
      if useReset then
        r := tern(rstN);
        if r /= rstPrev then
          if r = '0' then
            inReset := true;
            for i in 0 to 7 loop
              if qv(i) /= '0' then
                put(i, 'X', 0 ns);
                put(i, '0', tResetToQMax);
              end if;
              qv(i) := '0';
              deferred(i) := false;
            end loop;
          elsif r = '1' then
            inReset := false;
            tRstEnd := now;
            haveRstEnd := true;
          elsif rstPrev = '1' then
            nGlitch := nGlitch + 1;
            if nGlitch <= maxLogged then
              logViolation(refDes, "reset_glitch", "rstN", 0 ns, "reset input undefined while it should be high; the register may clear");
            end if;
          end if;
          rstPrev := r;
        end if;
      end if;

      -- ---------------------------------------------------------- follow the data and enable inputs
      for i in 0 to 8 loop
        if i = enIdx then
          if useEnable then v := tern(enN); else v := '0'; end if;
          tH := tHoldEnable;
        else
          v := tern(d(i));
          tH := tHoldData;
        end if;
        if v /= cur(i) then
          if holdOpen(i) then
            if cs = csRising then
              if not changedIn(i) then
                changedIn(i) := true;
                firstChange(i) := now;
              end if;
            else
              m := now - tLate - tH;
              if i = enIdx then
                note(mEnHold, m, i, "enable_hold", "enable changed " & time'image(now - tLate) & " after the clock; needs " & time'image(tH));
              elsif loading /= '0' then
                note(mHold, m, i, "hold", "data changed " & time'image(now - tLate) & " after the clock; needs " & time'image(tH));
              end if;
              holdOpen(i) := false;
            end if;
          end if;
          if v = 'X' then
            xSince(i) := now;
          else
            stableSince(i) := now;
            lastGood(i) := v;
          end if;
          cur(i) := v;
        end if;
      end loop;

      -- ---------------------------------------------------------- late arrivals from the last clock edge
      if deferred(enIdx) and cur(enIdx) /= 'X' and cs /= csRising then
        deferred(enIdx) := false;
        note(mEnSetup, tEarly - now - tSuEnable, enIdx, "enable_setup",
             "enable settled " & time'image(now - tEarly) & " after the clock; needs " & time'image(tSuEnable) & " before it");
        if cur(enIdx) = '0' then
          loading := '1';
          for i in 0 to 7 loop
            if cur(i) /= 'X' then
              qv(i) := cur(i);
              put(i, cur(i), tCoMax(cur(i)));
            else
              deferred(i) := true;
            end if;
          end loop;
        else
          loading := '0';
          for i in 0 to 7 loop
            if mayX(i) then
              put(i, qv(i), tCoMax(qv(i)));
            end if;
          end loop;
        end if;
      end if;
      if not deferred(enIdx) and cs /= csRising then
        for i in 0 to 7 loop
          if deferred(i) and cur(i) /= 'X' then
            deferred(i) := false;
            note(mSetup, tEarly - now - tSuData, i, "setup",
                 "data settled " & time'image(now - tEarly) & " after the clock; needs " & time'image(tSuData) & " before it");
            qv(i) := cur(i);
            put(i, cur(i), tCoMax(cur(i)));
          end if;
        end loop;
      end if;

      -- ---------------------------------------------------------- the clock
      c := tern(clk);
      if c /= clkPrev then
        -- start of a rising edge (or the whole edge when there is no window)
        if (cs = csLow and (c = '1' or c = 'X')) then
          if haveFall then
            note(mLow, (now - tFallLate) - tWidthLow, -1, "clock_low",
                 "clock low for " & time'image(now - tFallLate) & "; needs " & time'image(tWidthLow));
          end if;
          if haveRise then
            note(mPeriod, (now - tLate) - tPeriodMin, -1, "clock_period",
                 "clock period " & time'image(now - tLate) & "; needs " & time'image(tPeriodMin));
          end if;
          if haveRstEnd and useReset then
            note(mRecover, (now - tRstEnd) - tResetRecover, -1, "reset_recovery",
                 "reset released " & time'image(now - tRstEnd) & " before the clock; needs " & time'image(tResetRecover));
            haveRstEnd := false;
          end if;
          tEarly := now;
          for i in 0 to 8 loop
            if deferred(i) then
              deferred(i) := false;
              logViolation(refDes, "setup", bitName(i), -(now - tEarly), "input never settled before the next clock edge");
              if i /= enIdx then
                qv(i) := lastGood(i);
                put(i, qv(i), tCoMax(qv(i)));
              end if;
            end if;
            changedIn(i) := false;
            holdType(i) := false;
            mayX(i) := false;
          end loop;
          -- the enable
          if not useEnable then
            loading := '1';
          elsif cur(enIdx) /= 'X' then
            loading := not cur(enIdx);
            note(mEnSetup, (now - stableSince(enIdx)) - tSuEnable, enIdx, "enable_setup",
                 "enable settled " & time'image(now - stableSince(enIdx)) & " before the clock; needs " & time'image(tSuEnable));
          elsif (now - xSince(enIdx)) < holdClassTime and (xSince(enIdx) - stableSince(enIdx)) >= holdStableTime then
            loading := not lastGood(enIdx);
            holdType(enIdx) := true;
            xAtEarly(enIdx) := xSince(enIdx);
          else
            loading := 'X';
            deferred(enIdx) := true;
          end if;
          if inReset then
            loading := '0';
            deferred(enIdx) := false;
          end if;
          holdOpen(enIdx) := useEnable;
          -- the data
          for i in 0 to 7 loop
            holdOpen(i) := loading /= '0';
            if loading /= '0' then
              if cur(i) /= 'X' then
                atEarly(i) := cur(i);
                if loading = '1' then
                  note(mSetup, (now - stableSince(i)) - tSuData, i, "setup",
                       "data settled " & time'image(now - stableSince(i)) & " before the clock; needs " & time'image(tSuData));
                end if;
              elsif (now - xSince(i)) < holdClassTime and (xSince(i) - stableSince(i)) >= holdStableTime then
                atEarly(i) := lastGood(i);
                holdType(i) := true;
                xAtEarly(i) := xSince(i);
              else
                atEarly(i) := 'X';
                if loading = '1' then
                  deferred(i) := true;
                end if;
              end if;
              if atEarly(i) /= qv(i) or loading = 'X' then
                mayX(i) := true;
                put(i, 'X', sub(tCoMin, guardTime));
              end if;
            end if;
          end loop;
          if c = 'X' then cs := csRising; end if;
        end if;

        -- end of a rising edge
        if (cs = csLow and c = '1') or (cs = csRising and c = '1') then
          tLate := now;
          haveRise := true;
          for i in 0 to 8 loop
            if i = enIdx then tH := tHoldEnable; else tH := tHoldData; end if;
            if changedIn(i) and (i = enIdx or loading /= '0') then
              m := firstChange(i) - (tLate + tH);
              if i = enIdx then
                note(mEnHold, m, i, "enable_hold", "enable changed inside the clock edge, " & time'image(tLate - firstChange(i)) & " before the clock was surely high");
              else
                note(mHold, m, i, "hold", "data changed inside the clock edge, " & time'image(tLate - firstChange(i)) & " before the clock was surely high");
              end if;
              holdOpen(i) := false;
            elsif holdType(i) and (i = enIdx or loading /= '0') then
              m := xAtEarly(i) - (tLate + tH);
              if i = enIdx then
                note(mEnHold, m, i, "enable_hold", "enable began to change " & time'image(tLate - xAtEarly(i)) & " before the clock was surely high");
              else
                note(mHold, m, i, "hold", "data began to change " & time'image(tLate - xAtEarly(i)) & " before the clock was surely high");
              end if;
              holdOpen(i) := false;
            end if;
          end loop;
          if loading = '1' then
            for i in 0 to 7 loop
              if not deferred(i) then
                if atEarly(i) /= qv(i) or mayX(i) then
                  put(i, atEarly(i), tCoMax(atEarly(i)));
                end if;
                qv(i) := atEarly(i);
              end if;
            end loop;
          end if;
          cs := csHigh;

        elsif cs = csRising and c = '0' then
          -- the pin went into the undefined band and came back without reaching a high level
          nGlitch := nGlitch + 1;
          if nGlitch <= maxLogged then
            logViolation(refDes, "clock_glitch", "clk", -(now - tEarly),
                         "clock pin between the low and high thresholds for " & time'image(now - tEarly) & " without reaching a high level; the register may or may not have clocked");
          end if;
          for i in 0 to 7 loop
            if mayX(i) then
              put(i, qv(i), tCoMax(qv(i)));
            end if;
            deferred(i) := false;
            holdOpen(i) := false;
          end loop;
          deferred(enIdx) := false;
          holdOpen(enIdx) := false;
          tFallLate := now;
          cs := csLow;

        elsif cs = csHigh and (c = '0' or c = 'X') then
          note(mHigh, (now - tLate) - tWidthHigh, -1, "clock_high",
               "clock high for " & time'image(now - tLate) & "; needs " & time'image(tWidthHigh));
          if c = '0' then
            tFallLate := now;
            haveFall := true;
            cs := csLow;
          else
            cs := csFalling;
          end if;

        elsif cs = csFalling and c = '0' then
          tFallLate := now;
          haveFall := true;
          cs := csLow;

        elsif cs = csFalling and c = '1' then
          nGlitch := nGlitch + 1;
          if nGlitch <= maxLogged then
            logViolation(refDes, "clock_glitch", "clk", 0 ns,
                         "clock pin dipped between the thresholds while high and came back; the register may clock a second time");
          end if;
          cs := csHigh;

        elsif cs = csUnknown then
          if c = '0' then cs := csLow; elsif c = '1' then cs := csHigh; end if;
        end if;
        clkPrev := c;
      end if;
    end if;
  end process main;

end architecture sim;
