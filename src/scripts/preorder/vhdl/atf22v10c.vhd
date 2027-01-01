-- atf22v10c.vhd : an ATF22V10C that loads a JEDEC fuse file, with its datasheet timing.
--
-- The same .jed file that goes into the programmer goes into this model (generic jedFile),
-- so the simulation runs what is in the chip.  The product terms are evaluated in three
-- values ('0', '1', 'X'): while an input is changing it is 'X', and an output that can
-- glitch for that input (a logic hazard) goes 'X' for the delay window.
--
-- Fuse map (device g22v10, 5892 fuses; same reading as jed.py, which is proved against
-- every CUPL source by eqcheck.py):
--   44 columns per row, a true / complement pair per array input, in the pin order
--     1, 23, 2, 22, 3, 21, 4, 20, 5, 19, 6, 18, 7, 17, 8, 16, 9, 15, 10, 14, 11, 13
--   fuse '0' = the literal is in the product term; a row with both literals of one input
--   is never true; a row with no literal is always true
--   row 0 = asynchronous reset; then for pins 23 down to 14 one output-enable row and
--   8, 10, 12, 14, 16, 16, 14, 12, 10, 8 product terms; row 131 = synchronous preset
--   fuse 5808 + 2k: '1' = pin k active high; fuse 5809 + 2k: '0' = registered
--   a registered macrocell feeds /Q back to the array, a combinatorial one its pin
--
-- Timing generics default to the ATF22V10C-7 in the DIP package (Atmel 0735U).
-- Each macrocell pin has two ports: pinNN is what the pin sees, pinNNDrive is what this
-- chip drives onto it ('Z' when its output is off).
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;
use std.textio.all;
use work.simtiming.all;

entity atf22v10c is
  generic (
    jedFile    : string;
    refDes     : string := "U?";
    initState  : string := "";          -- registers at the start, pins 23 down to 14: '0' or '1' (default all '0', the power-up reset)
    tPdMin     : time := 3.0 ns;
    tPdMax     : time := 7.5 ns;
    tCoMin     : time := 2.0 ns;
    tCoMax     : time := 5.5 ns;
    tCfMax     : time := 2.5 ns;
    tSu        : time := 3.5 ns;
    tHold      : time := 0 ns;
    tWidth     : time := 3.0 ns;
    tPeriodMin : time := 9.0 ns;        -- 1 / fmax with external feedback (111 MHz)
    tEaMin     : time := 3.0 ns;
    tEaMax     : time := 7.5 ns;
    tErMax     : time := 7.5 ns;
    tApMin     : time := 3.0 ns;
    tApMax     : time := 10.0 ns;
    tArRecover : time := 5.0 ns;
    tArWidth   : time := 7.0 ns;
    maxLogged  : natural := 40
  );
  port (
    pin1, pin2, pin3, pin4, pin5, pin6, pin7, pin8, pin9, pin10, pin11, pin13 : in std_logic;
    pin14, pin15, pin16, pin17, pin18, pin19, pin20, pin21, pin22, pin23 : in std_logic;
    pin14Drive, pin15Drive, pin16Drive, pin17Drive, pin18Drive : out std_logic;
    pin19Drive, pin20Drive, pin21Drive, pin22Drive, pin23Drive : out std_logic
  );
end entity atf22v10c;

architecture sim of atf22v10c is

  type intArr is array (natural range <>) of integer;
  type bitArr is array (natural range <>) of bit;
  subtype fuseT is bitArr(0 to 5891);
  subtype colVecT is std_ulogic_vector(0 to 21);
  subtype cellVecT is std_ulogic_vector(0 to 9);

  constant colPin    : intArr(0 to 21) := (1, 23, 2, 22, 3, 21, 4, 20, 5, 19, 6, 18, 7, 17, 8, 16, 9, 15, 10, 14, 11, 13);
  constant cellTerms : intArr(0 to 9) := (8, 10, 12, 14, 16, 16, 14, 12, 10, 8);
  constant spRow     : natural := 131;

  type rowT is record
    live : boolean;
    n    : natural;
    col  : intArr(0 to 21);
    pol  : bitArr(0 to 21);
  end record;
  type rowTabT is array (0 to 131) of rowT;

  type cellT is record
    oeRow      : natural;
    firstRow   : natural;
    nTerms     : natural;
    activeHigh : boolean;
    registered : boolean;
    canDrive   : boolean;
  end record;
  type cellTabT is array (0 to 9) of cellT;

  -- ------------------------------------------------------------ read the JEDEC file
  impure function loadJed(name : string) return fuseT is
    file f          : text;
    variable status : file_open_status;
    variable l      : line;
    variable fu     : fuseT := (others => '0');
    variable c      : character;
    variable addr   : integer := 0;
    type stT is (stText, stStar, stAddr, stBits);
    variable st     : stT := stText;
  begin
    file_open(status, f, name, read_mode);
    assert status = open_ok report "cannot open JEDEC file " & name severity failure;
    while not endfile(f) loop
      readline(f, l);
      for i in l'range loop
        c := l(i);
        case st is
          when stText =>
            if c = '*' then st := stStar; end if;
          when stStar =>
            if c = 'L' then
              st := stAddr;
              addr := 0;
            elsif c = '*' then
              st := stStar;
            elsif c = ' ' or c = cr or c = ht then
              st := stStar;
            else
              st := stText;
            end if;
          when stAddr =>
            if c >= '0' and c <= '9' then
              addr := addr * 10 + (character'pos(c) - character'pos('0'));
            else
              st := stBits;
            end if;
          when stBits =>
            if c = '0' then
              fu(addr) := '0'; addr := addr + 1;
            elsif c = '1' then
              fu(addr) := '1'; addr := addr + 1;
            elsif c = '*' then
              st := stStar;
            end if;
        end case;
      end loop;
    end loop;
    file_close(f);
    return fu;
  end function;

  function buildRows(fu : fuseT) return rowTabT is
    variable t  : rowTabT;
    variable a  : natural;
    variable tf, cf : bit;
  begin
    for r in 0 to 131 loop
      a := r * 44;
      t(r).live := true;
      t(r).n := 0;
      t(r).col := (others => 0);
      t(r).pol := (others => '0');
      for c in 0 to 21 loop
        tf := fu(a + 2 * c);
        cf := fu(a + 2 * c + 1);
        if tf = '0' and cf = '0' then
          t(r).live := false;
        elsif tf = '0' then
          t(r).col(t(r).n) := c; t(r).pol(t(r).n) := '1'; t(r).n := t(r).n + 1;
        elsif cf = '0' then
          t(r).col(t(r).n) := c; t(r).pol(t(r).n) := '0'; t(r).n := t(r).n + 1;
        end if;
      end loop;
    end loop;
    return t;
  end function;

  constant fuses : fuseT := loadJed(jedFile);
  constant rows  : rowTabT := buildRows(fuses);

  function buildCells return cellTabT is
    variable t : cellTabT;
    variable r : natural := 1;
  begin
    for k in 0 to 9 loop
      t(k).oeRow := r;
      t(k).firstRow := r + 1;
      t(k).nTerms := cellTerms(k);
      r := r + 1 + cellTerms(k);
      t(k).activeHigh := fuses(5808 + 2 * k) = '1';
      t(k).registered := fuses(5809 + 2 * k) = '0';
      t(k).canDrive := rows(t(k).oeRow).live;
    end loop;
    return t;
  end function;

  constant cells : cellTabT := buildCells;

  function anyRegister return boolean is
  begin
    for k in 0 to 9 loop
      if cells(k).registered and cells(k).canDrive then
        return true;
      end if;
    end loop;
    return false;
  end function;

  constant hasReg : boolean := anyRegister;

  function evalRow(r : natural; v : colVecT) return std_ulogic is
    variable res : std_ulogic := '1';
    variable x   : std_ulogic;
  begin
    if not rows(r).live then
      return '0';
    end if;
    for i in 0 to rows(r).n - 1 loop
      x := v(rows(r).col(i));
      if rows(r).pol(i) = '0' and x /= 'X' then
        x := not x;
      end if;
      if x = '0' then
        return '0';
      elsif x = 'X' then
        res := 'X';
      end if;
    end loop;
    return res;
  end function;

  function evalSum(k : natural; v : colVecT) return std_ulogic is
    variable res : std_ulogic := '0';
    variable x   : std_ulogic;
  begin
    for r in cells(k).firstRow to cells(k).firstRow + cells(k).nTerms - 1 loop
      x := evalRow(r, v);
      if x = '1' then
        return '1';
      elsif x = 'X' then
        res := 'X';
      end if;
    end loop;
    return res;
  end function;

  -- the pin level for a sum or a register value
  function pinLevel(k : natural; s : std_ulogic) return std_ulogic is
  begin
    if s = 'X' or cells(k).activeHigh then
      return s;
    end if;
    return not s;
  end function;

  signal drv : std_logic_vector(0 to 9) := (others => 'Z');   -- pins 23 down to 14

begin

  pin23Drive <= drv(0);
  pin22Drive <= drv(1);
  pin21Drive <= drv(2);
  pin20Drive <= drv(3);
  pin19Drive <= drv(4);
  pin18Drive <= drv(5);
  pin17Drive <= drv(6);
  pin16Drive <= drv(7);
  pin15Drive <= drv(8);
  pin14Drive <= drv(9);

  main : process (pin1, pin2, pin3, pin4, pin5, pin6, pin7, pin8, pin9, pin10, pin11, pin13,
                  pin14, pin15, pin16, pin17, pin18, pin19, pin20, pin21, pin22, pin23, simDone)
    type timeArr is array (0 to 9) of time;
    type colTimeArr is array (0 to 21) of time;
    type boolArr is array (0 to 9) of boolean;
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
    variable summarized  : boolean := false;
    variable pinV        : std_ulogic_vector(1 to 23) := (others => 'X');
    variable colReg, colOut, colOld, colX, colSnap : colVecT := (others => 'X');
    variable qv, qFb, qSnap : cellVecT := (others => '0');
    variable dVal, dLastGood, atEarly : cellVecT := (others => '0');
    variable dStableSince, dXSince, xAtEarly, firstChange : timeArr := (others => 0 ns);
    variable deferred, holdType, holdOpen, changedIn, mayX : boolArr := (others => false);
    variable outVal      : cellVecT := (others => 'X');
    variable oeVal       : cellVecT := (others => '0');
    variable cs          : clkStateT := csUnknown;
    variable clkPrev     : std_ulogic := 'U';
    variable tEarly, tLate, tFallLate : time := 0 ns;
    variable haveRise, haveFall : boolean := false;
    variable arPrev      : std_ulogic := '0';
    variable tArStart, tArEnd : time := 0 ns;
    variable haveArEnd   : boolean := false;
    variable c, s, sx, v, oeNew, oeX, valNew, valX, arNew, arX : std_ulogic;
    variable m, tMaxD    : time;
    variable fbChanged, dataEvent, anyChange, regChange : boolean;
    variable mSetup, mHold, mHigh, mLow, mPeriod, mRecover, mArWidth : marginT := noMargin;
    variable nClkGlitch, nArGlitch : natural := 0;
    variable latePin     : integer;
    variable lateTime    : time;
    variable colSince    : colTimeArr := (others => 0 ns);
    variable k2          : integer;
    variable internalChange : boolean := false;
    variable pinSetup    : timeArr := (others => time'high);
    variable pinSetupAt  : timeArr := (others => 0 ns);
    variable pinSetupFrom : intArr(0 to 9) := (others => 0);

    function cellName(k : integer) return string is
    begin
      if k < 0 then
        return "pin1";
      end if;
      return "pin" & integer'image(23 - k);
    end function;

    procedure note(mm : inout marginT; margin : in time; obj : in integer; check : in string; detail : in string) is
    begin
      if check = "setup" and obj >= 0 then
        if margin < pinSetup(obj) then
          pinSetup(obj) := margin;
          pinSetupAt(obj) := now;
          pinSetupFrom(obj) := latePin;
        end if;
        logEvent(refDes, check, cellName(obj) & " from pin " & integer'image(latePin), margin, tSu);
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
          logViolation(refDes, check, cellName(obj), margin, detail);
        end if;
      end if;
    end procedure;

    procedure summary(mm : in marginT; check : in string) is
    begin
      if mm.count > 0 then
        logMargin(refDes, check, cellName(mm.obj), mm.worst, mm.at, mm.bad);
      end if;
    end procedure;

    -- which array input of macrocell k settled last (for the violation text)
    procedure lastInput(k : in integer; pin : out integer; t : out time) is
      variable best : time := 0 ns;
      variable bp   : integer := 0;
      variable used : boolean;
    begin
      for cidx in 0 to 21 loop
        used := false;
        for r in cells(k).firstRow to cells(k).firstRow + cells(k).nTerms - 1 loop
          if rows(r).live then
            for i in 0 to rows(r).n - 1 loop
              if rows(r).col(i) = cidx then
                used := true;
              end if;
            end loop;
          end if;
        end loop;
        if used and (colSince(cidx) > best or bp = 0) and colPin(cidx) /= 0 then
          if colSince(cidx) >= best then
            best := colSince(cidx);
            bp := colPin(cidx);
          end if;
        end if;
      end loop;
      pin := bp;
      t := best;
    end procedure;

    -- the array's view of each column: pins, and /Q for registered macrocells
    procedure buildCols(fb : in cellVecT; res : out colVecT) is
      variable p : integer;
      variable kk : integer;
    begin
      for cidx in 0 to 21 loop
        p := colPin(cidx);
        res(cidx) := pinV(p);
        if p >= 14 then
          kk := 23 - p;
          if cells(kk).registered and cells(kk).canDrive then
            if fb(kk) = 'X' then
              res(cidx) := 'X';
            else
              res(cidx) := not fb(kk);
            end if;
          end if;
        end if;
      end loop;
    end procedure;

    procedure trackD is
    begin
      for k in 0 to 9 loop
        if cells(k).registered and cells(k).canDrive then
          s := evalSum(k, colReg);
          if s /= dVal(k) then
            if holdOpen(k) and internalChange then
              holdOpen(k) := false;          -- the chip's own registers changed D: its internal hold is its maker's business
            elsif holdOpen(k) then
              if cs = csRising then
                if not changedIn(k) then
                  changedIn(k) := true;
                  firstChange(k) := now;
                end if;
              else
                note(mHold, now - tLate - tHold, k, "hold", "D changed " & time'image(now - tLate) & " after the clock; needs " & time'image(tHold));
                holdOpen(k) := false;
              end if;
            end if;
            if s = 'X' then
              dXSince(k) := now;
            else
              dStableSince(k) := now;
              dLastGood(k) := s;
            end if;
            dVal(k) := s;
          end if;
        end if;
      end loop;
    end procedure;

  begin
    if simDone and not summarized then
      summarized := true;
      summary(mSetup, "setup");
      for k in 0 to 9 loop
        if pinSetup(k) < time'high then
          logMargin(refDes, "setup_pin", cellName(k) & " from pin " & integer'image(pinSetupFrom(k)), pinSetup(k), pinSetupAt(k), 0);
        end if;
      end loop;
      summary(mHold, "hold");
      summary(mHigh, "clock_high");
      summary(mLow, "clock_low");
      summary(mPeriod, "clock_period");
      summary(mRecover, "reset_recovery");
      summary(mArWidth, "reset_width");
      if nClkGlitch > 0 then
        logMargin(refDes, "clock_glitch", "pin1", 0 ns, now, nClkGlitch);
      end if;
      if nArGlitch > 0 then
        logMargin(refDes, "reset_glitch", "AR", 0 ns, now, nArGlitch);
      end if;
    end if;

    -- the pins as the array sees them
    pinV(1) := tern(pin1);   pinV(2) := tern(pin2);   pinV(3) := tern(pin3);   pinV(4) := tern(pin4);
    pinV(5) := tern(pin5);   pinV(6) := tern(pin6);   pinV(7) := tern(pin7);   pinV(8) := tern(pin8);
    pinV(9) := tern(pin9);   pinV(10) := tern(pin10); pinV(11) := tern(pin11); pinV(13) := tern(pin13);
    pinV(14) := tern(pin14); pinV(15) := tern(pin15); pinV(16) := tern(pin16); pinV(17) := tern(pin17);
    pinV(18) := tern(pin18); pinV(19) := tern(pin19); pinV(20) := tern(pin20); pinV(21) := tern(pin21);
    pinV(22) := tern(pin22); pinV(23) := tern(pin23);

    if first then
      -- ---------------------------------------------------------- the first instant
      first := false;
      for k in 0 to 9 loop
        if initState'length >= k + 1 then
          if initState(initState'low + k) = '1' then
            qv(k) := '1';
          end if;
        end if;
      end loop;
      qFb := qv;
      buildCols(qv, colReg);
      colOut := colReg;
      colOld := colOut;
      for k in 0 to 9 loop
        if cells(k).registered and cells(k).canDrive then
          dVal(k) := evalSum(k, colReg);
          if dVal(k) /= 'X' then
            dLastGood(k) := dVal(k);
          end if;
        end if;
        if cells(k).canDrive then
          oeVal(k) := evalRow(cells(k).oeRow, colOut);
          if cells(k).registered then
            outVal(k) := pinLevel(k, qv(k));
          else
            outVal(k) := pinLevel(k, evalSum(k, colOut));
          end if;
          if oeVal(k) = '1' then
            drv(k) <= outVal(k);
          elsif oeVal(k) = 'X' then
            drv(k) <= 'X';
          else
            drv(k) <= 'Z';
          end if;
        end if;
      end loop;
      clkPrev := pinV(1);
      if clkPrev = '0' then cs := csLow; elsif clkPrev = '1' then cs := csHigh; end if;
      arPrev := evalRow(0, colReg);

    else
      -- ---------------------------------------------------------- registers: follow each D
      buildCols(qv, colReg);
      if hasReg then
        trackD;

        -- a register whose D was still changing at the last clock: take it when it settles
        if cs /= csRising then
          regChange := false;
          for k in 0 to 9 loop
            if deferred(k) then
              buildCols(qSnap, colSnap);
              s := evalSum(k, colSnap);
              if s /= 'X' then
                deferred(k) := false;
                lastInput(k, latePin, lateTime);
                note(mSetup, tEarly - now - tSu, k, "setup",
                     "D settled " & time'image(now - tEarly) & " after the clock; needs " & time'image(tSu) & " before it; last input to settle: pin " & integer'image(latePin));
                qv(k) := s;
                qFb(k) := s;
                if oeVal(k) = '1' then
                  drv(k) <= transport pinLevel(k, s) after tCoMax;
                end if;
                outVal(k) := pinLevel(k, s);
                regChange := true;
              end if;
            end if;
          end loop;
          if regChange then
            buildCols(qv, colReg);
            trackD;
          end if;
        end if;

        -- ---------------------------------------------------------- the clock, pin 1
        c := pinV(1);
        if c /= clkPrev then
          if cs = csLow and (c = '1' or c = 'X') then
            -- start of a rising edge
            if haveFall then
              note(mLow, (now - tFallLate) - tWidth, -1, "clock_low", "clock low for " & time'image(now - tFallLate) & "; needs " & time'image(tWidth));
            end if;
            if haveRise then
              note(mPeriod, (now - tLate) - tPeriodMin, -1, "clock_period", "clock period " & time'image(now - tLate) & "; needs " & time'image(tPeriodMin));
            end if;
            if haveArEnd then
              note(mRecover, (now - tArEnd) - tArRecover, -1, "reset_recovery", "asynchronous reset released " & time'image(now - tArEnd) & " before the clock; needs " & time'image(tArRecover));
              haveArEnd := false;
            end if;
            tEarly := now;
            qSnap := qv;
            sx := evalRow(spRow, colReg);
            for k in 0 to 9 loop
              if cells(k).registered and cells(k).canDrive then
                if deferred(k) then
                  deferred(k) := false;
                  logViolation(refDes, "setup", cellName(k), -(now - tEarly), "D never settled before the next clock edge");
                  qv(k) := dLastGood(k);
                  qSnap(k) := qv(k);
                end if;
                changedIn(k) := false;
                holdType(k) := false;
                mayX(k) := false;
                if arPrev = '1' then
                  atEarly(k) := '0';
                elsif sx = '1' then
                  atEarly(k) := '1';
                elsif dVal(k) /= 'X' then
                  atEarly(k) := dVal(k);
                  lastInput(k, latePin, lateTime);
                  note(mSetup, (now - dStableSince(k)) - tSu, k, "setup",
                       "D settled " & time'image(now - dStableSince(k)) & " before the clock; needs " & time'image(tSu) & "; last input to settle: pin " & integer'image(latePin));
                elsif (now - dXSince(k)) < holdClassTime and (dXSince(k) - dStableSince(k)) >= holdStableTime then
                  atEarly(k) := dLastGood(k);
                  holdType(k) := true;
                  xAtEarly(k) := dXSince(k);
                else
                  atEarly(k) := 'X';
                  deferred(k) := true;
                end if;
                holdOpen(k) := true;
                if atEarly(k) /= qv(k) then
                  mayX(k) := true;
                  if c = 'X' then
                    qFb(k) := 'X';
                  end if;
                  if oeVal(k) = '1' then
                    drv(k) <= transport 'X' after sub(tCoMin, guardTime);
                  end if;
                  outVal(k) := 'X';
                end if;
              end if;
            end loop;
            if c = 'X' then cs := csRising; end if;
          end if;

          if (cs = csLow or cs = csRising) and c = '1' then
            -- end of a rising edge: the registers have surely clocked
            tLate := now;
            haveRise := true;
            for k in 0 to 9 loop
              if cells(k).registered and cells(k).canDrive then
                if changedIn(k) then
                  note(mHold, firstChange(k) - (tLate + tHold), k, "hold",
                       "D changed inside the clock edge, " & time'image(tLate - firstChange(k)) & " before the clock was surely high");
                  holdOpen(k) := false;
                elsif holdType(k) then
                  note(mHold, xAtEarly(k) - (tLate + tHold), k, "hold",
                       "D began to change " & time'image(tLate - xAtEarly(k)) & " before the clock was surely high");
                  holdOpen(k) := false;
                end if;
                if not deferred(k) then
                  qv(k) := atEarly(k);
                  qFb(k) := qv(k);
                  if mayX(k) then
                    if oeVal(k) = '1' then
                      drv(k) <= transport pinLevel(k, qv(k)) after tCoMax;
                    end if;
                    outVal(k) := pinLevel(k, qv(k));
                  end if;
                else
                  qv(k) := 'X';
                  qFb(k) := 'X';
                end if;
              end if;
            end loop;
            cs := csHigh;

          elsif cs = csRising and c = '0' then
            nClkGlitch := nClkGlitch + 1;
            if nClkGlitch <= maxLogged then
              logViolation(refDes, "clock_glitch", "pin1", -(now - tEarly),
                           "clock pin between the low and high thresholds for " & time'image(now - tEarly) & " without reaching a high level; the registers may or may not have clocked");
            end if;
            for k in 0 to 9 loop
              if cells(k).registered and cells(k).canDrive then
                if mayX(k) then
                  qFb(k) := qv(k);
                  if oeVal(k) = '1' then
                    drv(k) <= transport pinLevel(k, qv(k)) after tCoMax;
                  end if;
                  outVal(k) := pinLevel(k, qv(k));
                end if;
                deferred(k) := false;
                holdOpen(k) := false;
              end if;
            end loop;
            tFallLate := now;
            cs := csLow;

          elsif cs = csHigh and (c = '0' or c = 'X') then
            note(mHigh, (now - tLate) - tWidth, -1, "clock_high", "clock high for " & time'image(now - tLate) & "; needs " & time'image(tWidth));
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
            nClkGlitch := nClkGlitch + 1;
            if nClkGlitch <= maxLogged then
              logViolation(refDes, "clock_glitch", "pin1", 0 ns,
                           "clock pin dipped between the thresholds while high and came back; the registers may clock a second time");
            end if;
            cs := csHigh;

          elsif cs = csUnknown then
            if c = '0' then cs := csLow; elsif c = '1' then cs := csHigh; end if;
          end if;
          clkPrev := c;
          -- the new register values are the next D inputs
          buildCols(qv, colReg);
          internalChange := true;
          trackD;
          internalChange := false;
        end if;

        -- ---------------------------------------------------------- asynchronous reset term
        arNew := evalRow(0, colReg);
        if arNew /= arPrev then
          if arNew = '1' then
            tArStart := now;
            for k in 0 to 9 loop
              if cells(k).registered and cells(k).canDrive then
                if qv(k) /= '0' then
                  if oeVal(k) = '1' then
                    drv(k) <= transport 'X' after sub(tApMin, guardTime), pinLevel(k, '0') after tApMax;
                  end if;
                  outVal(k) := pinLevel(k, '0');
                end if;
                qv(k) := '0';
                qFb(k) := '0';
                deferred(k) := false;
              end if;
            end loop;
            buildCols(qv, colReg);
            trackD;
          elsif arNew = '0' and arPrev = '1' then
            tArEnd := now;
            haveArEnd := true;
            note(mArWidth, (now - tArStart) - tArWidth, -1, "reset_width", "asynchronous reset for " & time'image(now - tArStart) & "; needs " & time'image(tArWidth));
          elsif arNew = 'X' and arPrev = '0' then
            nArGlitch := nArGlitch + 1;
            if nArGlitch <= maxLogged then
              logViolation(refDes, "reset_glitch", "AR", 0 ns, "the asynchronous reset term is undefined while its inputs change; the registers may clear");
            end if;
          end if;
          if arNew /= 'X' or arPrev /= '1' then
            arPrev := arNew;
          end if;
        end if;
      end if;

      -- ---------------------------------------------------------- outputs
      buildCols(qFb, colOut);
      anyChange := false;
      fbChanged := false;
      for cidx in 0 to 21 loop
        if colOut(cidx) /= colOld(cidx) then
          colX(cidx) := 'X';
          anyChange := true;
          colSince(cidx) := now;
          if colPin(cidx) >= 14 then
            k2 := 23 - colPin(cidx);
            if cells(k2).registered and cells(k2).canDrive then
              fbChanged := true;
            end if;
          end if;
        else
          colX(cidx) := colOut(cidx);
        end if;
      end loop;
      if anyChange then
        if fbChanged then
          tMaxD := tPdMax + tCfMax;
        else
          tMaxD := tPdMax;
        end if;
        for k in 0 to 9 loop
          if cells(k).canDrive then
            oeNew := evalRow(cells(k).oeRow, colOut);
            oeX := evalRow(cells(k).oeRow, colX);
            if cells(k).registered then
              valNew := outVal(k);
              dataEvent := false;
            else
              valNew := pinLevel(k, evalSum(k, colOut));
              valX := pinLevel(k, evalSum(k, colX));
              dataEvent := (valX = 'X') or (valNew /= outVal(k));
            end if;
            if oeVal(k) = '1' then
              if oeNew = '0' then
                drv(k) <= transport 'Z' after tErMax;
              elsif dataEvent then
                if valNew = 'X' then
                  drv(k) <= transport 'X' after sub(tPdMin, guardTime);
                elsif outVal(k) = 'X' then
                  drv(k) <= transport valNew after tMaxD;
                else
                  drv(k) <= transport 'X' after sub(tPdMin, guardTime), valNew after tMaxD;
                end if;
              end if;
            elsif oeVal(k) = '0' then
              if oeNew = '1' then
                if valNew = 'X' then
                  drv(k) <= transport 'X' after sub(tEaMin, guardTime);
                else
                  drv(k) <= transport 'X' after sub(tEaMin, guardTime), valNew after tEaMax;
                end if;
              elsif oeNew = 'X' then
                drv(k) <= transport 'X' after sub(tEaMin, guardTime);
              elsif oeX = 'X' then
                drv(k) <= transport 'X' after sub(tEaMin, guardTime), 'Z' after tErMax;
              end if;
            else
              if oeNew = '1' and valNew /= 'X' then
                drv(k) <= transport valNew after tEaMax;
              elsif oeNew = '0' then
                drv(k) <= transport 'Z' after tErMax;
              end if;
            end if;
            oeVal(k) := oeNew;
            if not cells(k).registered then
              outVal(k) := valNew;
            end if;
          end if;
        end loop;
        colOld := colOut;
      end if;
    end if;
  end process main;

end architecture sim;
