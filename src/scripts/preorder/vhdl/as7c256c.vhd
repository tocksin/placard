-- as7c256c.vhd : Alliance AS7C256C-15 32K x 8 static RAM, with its datasheet timing
-- (Alliance AS7C256C v1.x, -15 column).  Reads give 'X' until the access times are met,
-- and a write is checked for pulse width, address and data setup and hold.
--
-- Pins: A0..A14 = 10 9 8 7 6 5 4 3 25 24 21 23 2 26 1; I/O0..7 = 11 12 13 15 16 17 18 19;
--       20 /CE, 22 /OE, 27 /WE.
-- Contents at the start: initFile (one decimal byte per line, from address 0), or a
-- pseudo-random pattern from seed when initFile is empty.
--
-- Assumption (not in the datasheet): data is valid tAA after the end of a write when the
-- outputs are already enabled.  The board never does that.
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;
use std.textio.all;
use work.simtiming.all;

entity as7c256c is
  generic (
    refDes    : string := "U?";
    initFile  : string := "";
    seed      : natural := 1;
    tAA       : time := 15 ns;
    tACE      : time := 15 ns;
    tOE       : time := 7 ns;
    tOH       : time := 3 ns;
    tCLZ      : time := 4 ns;
    tOLZ      : time := 0 ns;
    tCHZ      : time := 7 ns;
    tOHZ      : time := 7 ns;
    tOW       : time := 4 ns;
    tWHZ      : time := 8 ns;
    tWP       : time := 10 ns;
    tCW       : time := 12 ns;
    tAW       : time := 12 ns;
    tAS       : time := 0 ns;
    tWR       : time := 0 ns;
    tDW       : time := 8 ns;
    tDH       : time := 0 ns;
    maxLogged : natural := 40
  );
  port (
    pin1, pin2, pin3, pin4, pin5, pin6, pin7, pin8, pin9, pin10 : in std_logic;
    pin21, pin23, pin24, pin25, pin26 : in std_logic;
    pin20, pin22, pin27 : in std_logic;
    pin11, pin12, pin13, pin15, pin16, pin17, pin18, pin19 : in std_logic;
    pin11Drive, pin12Drive, pin13Drive, pin15Drive, pin16Drive, pin17Drive, pin18Drive, pin19Drive : out std_logic
  );
end entity as7c256c;

architecture sim of as7c256c is
  signal adr : std_logic_vector(14 downto 0);
  signal din : std_logic_vector(7 downto 0);
  signal dq  : std_logic_vector(7 downto 0) := (others => 'Z');
begin
  adr <= (14 => pin1, 13 => pin26, 12 => pin2, 11 => pin23, 10 => pin21, 9 => pin24, 8 => pin25,
          7 => pin3, 6 => pin4, 5 => pin5, 4 => pin6, 3 => pin7, 2 => pin8, 1 => pin9, 0 => pin10);
  din <= (7 => pin19, 6 => pin18, 5 => pin17, 4 => pin16, 3 => pin15, 2 => pin13, 1 => pin12, 0 => pin11);
  pin11Drive <= dq(0);
  pin12Drive <= dq(1);
  pin13Drive <= dq(2);
  pin15Drive <= dq(3);
  pin16Drive <= dq(4);
  pin17Drive <= dq(5);
  pin18Drive <= dq(6);
  pin19Drive <= dq(7);

  main : process (adr, din, pin20, pin22, pin27, simDone)
    type memT is array (0 to 32767) of integer range -1 to 255;
    type marginT is record
      worst : time;
      at    : time;
      count : natural;
      bad   : natural;
    end record;
    constant noMargin : marginT := (time'high, 0 ns, 0, 0);

    variable mem        : memT;
    variable first      : boolean := true;
    variable summarized : boolean := false;
    variable ce, oe, we : std_ulogic;
    variable cePrev, oePrev, wePrev : std_ulogic := 'U';
    variable rd, wr     : std_ulogic;
    variable rdPrev, wrPrev : std_ulogic := '0';
    variable rdSolid    : std_ulogic := '0';
    variable av, avPrev : std_ulogic_vector(14 downto 0) := (others => 'U');
    variable dv, dvPrev : std_ulogic_vector(7 downto 0) := (others => 'U');
    variable addrKnown, dataKnown : boolean := false;
    variable addrInt, dataInt, dLastGood : integer := 0;
    variable changedAddr, changedData : boolean;
    variable tAddrStable, tDataStable, tDataXSince : time := 0 ns;
    variable tCeLow, tOeLow, tWeHigh, tWeLow : time := 0 ns;   -- surely at the active level since
    variable tCeMay, tOeMay, tWeMay : time := 0 ns;   -- may be at the active level since
    variable tOffDone   : time := 0 ns;
    variable tOn, tValid, tOff : time;
    variable value      : integer;
    -- write
    variable inWrite    : boolean := false;
    variable wrSure     : boolean := false;
    variable endOpen    : boolean := false;     -- between "may have ended" and "has ended"
    variable tWrMay, tWrSure, tWrEndMay, tWrEndSure : time := 0 ns;
    variable wrAddr     : integer := 0;
    variable deferred   : boolean := false;
    variable holdType   : boolean := false;
    variable dataChgInEnd, addrChgInWr, addrChgInEnd : boolean := false;
    variable tDataChg, tAddrChg : time := 0 ns;
    variable dataHoldOpen, addrHoldOpen : boolean := false;
    variable mWP, mCW, mAW, mAS, mWR, mDW, mDH : marginT := noMargin;
    variable nGlitch, nAddrInWr : natural := 0;
    variable l          : line;
    file f              : text;
    variable status     : file_open_status;
    variable n, r       : integer;

    function hex4(a : integer) return string is
      constant digits : string(1 to 16) := "0123456789ABCDEF";
      variable s : string(1 to 4);
      variable x : integer := a;
    begin
      for i in 4 downto 1 loop
        s(i) := digits(1 + (x mod 16));
        x := x / 16;
      end loop;
      return s;
    end function;

    procedure note(mm : inout marginT; margin : in time; check : in string; detail : in string) is
    begin
      mm.count := mm.count + 1;
      logEvent(refDes, check, "write", margin, 0 ns);
      if margin < mm.worst then
        mm.worst := margin;
        mm.at := now;
      end if;
      if margin < 0 ns then
        mm.bad := mm.bad + 1;
        if mm.bad <= maxLogged then
          logViolation(refDes, check, "write", margin, detail);
        end if;
      end if;
    end procedure;

    procedure summary(mm : in marginT; check : in string) is
    begin
      if mm.count > 0 then
        logMargin(refDes, check, "write", mm.worst, mm.at, mm.bad);
      end if;
    end procedure;

    -- 'X' at tx, then the byte at tv (absolute times); value < 0 leaves it 'X'
    procedure driveWord(tx : in time; tv : in time; val : in integer) is
      variable dx, dt : time;
      variable b : std_ulogic;
    begin
      dx := sub(tx, now);
      dt := sub(tv, now);
      for i in 0 to 7 loop
        if val < 0 then
          dq(i) <= transport 'X' after dx;
        else
          if (val / (2 ** i)) mod 2 = 1 then b := '1'; else b := '0'; end if;
          if dt <= dx then
            dq(i) <= transport b after dt;
          else
            dq(i) <= transport 'X' after dx, b after dt;
          end if;
        end if;
      end loop;
    end procedure;

    impure function cell return integer is
    begin
      if addrKnown then
        return mem(addrInt);
      end if;
      return -1;
    end function;

  begin
    if simDone and not summarized then
      summarized := true;
      summary(mWP, "write_pulse");
      summary(mCW, "write_enable_time");
      summary(mAW, "addr_to_write_end");
      summary(mAS, "addr_setup");
      summary(mWR, "addr_hold");
      summary(mDW, "data_setup");
      summary(mDH, "data_hold");
      if nGlitch > 0 then
        logMargin(refDes, "write_glitch", "write", 0 ns, now, nGlitch);
      end if;
      if nAddrInWr > 0 then
        logMargin(refDes, "addr_in_write", "write", 0 ns, now, nAddrInWr);
      end if;
    end if;

    if first then
      if initFile'length > 0 then
        file_open(status, f, initFile, read_mode);
        assert status = open_ok report "cannot open " & initFile severity failure;
        n := 0;
        mem := (others => -1);
        while not endfile(f) and n < 32768 loop
          readline(f, l);
          read(l, r);
          mem(n) := r;
          n := n + 1;
        end loop;
        file_close(f);
      else
        r := seed * 7919 + 12345;
        for i in 0 to 32767 loop
          r := (r * 1103 + 12345) mod 1048576;
          mem(i) := (r / 64) mod 256;
        end loop;
      end if;
    end if;

    -- ------------------------------------------------------------ sample the pins
    ce := tern(pin20);
    oe := tern(pin22);
    we := tern(pin27);
    for i in 14 downto 0 loop
      av(i) := tern(adr(i));
    end loop;
    for i in 7 downto 0 loop
      dv(i) := tern(din(i));
    end loop;
    changedAddr := av /= avPrev;
    changedData := dv /= dvPrev;
    if changedAddr then
      addrKnown := true;
      addrInt := 0;
      for i in 14 downto 0 loop
        if av(i) = 'X' then
          addrKnown := false;
        elsif av(i) = '1' then
          addrInt := addrInt + 2 ** i;
        end if;
      end loop;
      if addrKnown then
        tAddrStable := now;
      end if;
    end if;
    if changedData then
      if dataKnown then
        tDataXSince := now;
      end if;
      dataKnown := true;
      dataInt := 0;
      for i in 7 downto 0 loop
        if dv(i) = 'X' then
          dataKnown := false;
        elsif dv(i) = '1' then
          dataInt := dataInt + 2 ** i;
        end if;
      end loop;
      if dataKnown then
        tDataStable := now;
      end if;
    end if;
    if ce /= cePrev then
      if ce = '0' then tCeLow := now; end if;
      if cePrev = '1' then tCeMay := now; end if;
    end if;
    if oe /= oePrev then
      if oe = '0' then tOeLow := now; end if;
      if oePrev = '1' then tOeMay := now; end if;
    end if;
    if we /= wePrev then
      if we = '1' then tWeHigh := now; end if;
      if we = '0' then tWeLow := now; end if;
      if wePrev = '0' then tWeMay := now; end if;
    end if;

    if ce = '1' or oe = '1' or we = '0' then
      rd := '0';
    elsif ce = '0' and oe = '0' and we = '1' then
      rd := '1';
    else
      rd := 'X';
    end if;
    if ce = '1' or we = '1' then
      wr := '0';
    elsif ce = '0' and we = '0' then
      wr := '1';
    else
      wr := 'X';
    end if;

    -- ------------------------------------------------------------ writing
    if not first then
      if changedAddr and inWrite then
        if endOpen then
          if not addrChgInEnd then addrChgInEnd := true; tAddrChg := now; end if;
        elsif not addrChgInWr then
          addrChgInWr := true;
          tAddrChg := now;
        end if;
      elsif changedAddr and addrHoldOpen then
        note(mWR, (now - tWrEndSure) - tWR, "addr_hold", "address changed " & time'image(now - tWrEndSure) & " after the end of the write; needs " & time'image(tWR));
        addrHoldOpen := false;
      end if;
      if changedData then
        if deferred and dataKnown then
          deferred := false;
          mem(wrAddr) := dataInt;
          logWrite(refDes, wrAddr, dataInt);
          note(mDW, (tWrEndMay - now) - tDW, "data_setup",
               "data settled " & time'image(now - tWrEndMay) & " after the write may have ended; needs " & time'image(tDW) & " before it; address x" & hex4(wrAddr));
        elsif endOpen then
          if not dataChgInEnd then dataChgInEnd := true; tDataChg := now; end if;
        elsif dataHoldOpen then
          note(mDH, (now - tWrEndSure) - tDH, "data_hold", "data changed " & time'image(now - tWrEndSure) & " after the end of the write; needs " & time'image(tDH));
          dataHoldOpen := false;
        end if;
      end if;

      if wr /= wrPrev then
        if wrPrev = '0' then
          -- the write may have begun
          inWrite := true;
          wrSure := false;
          endOpen := false;
          addrChgInWr := false;
          addrChgInEnd := false;
          dataChgInEnd := false;
          tWrMay := now;
          addrHoldOpen := false;
          dataHoldOpen := false;
          if addrKnown then
            note(mAS, (now - tAddrStable) - tAS, "addr_setup", "address settled " & time'image(now - tAddrStable) & " before the write began; needs " & time'image(tAS));
          else
            note(mAS, -1 ns, "addr_setup", "address still changing when the write began");
          end if;
        end if;
        if wr = '1' then
          tWrSure := now;
          wrSure := true;
          endOpen := false;
        end if;
        if wrPrev = '1' then
          -- the write may have ended: this is where the chip takes the data
          endOpen := true;
          tWrEndMay := now;
          note(mWP, (now - tWeLow) - tWP, "write_pulse", "/WE surely low for " & time'image(now - tWeLow) & "; needs " & time'image(tWP));
          note(mCW, (now - tCeLow) - tCW, "write_enable_time", "/CE surely low for " & time'image(now - tCeLow) & " at the end of the write; needs " & time'image(tCW));
          if addrKnown and not addrChgInWr then
            note(mAW, (now - tAddrStable) - tAW, "addr_to_write_end", "address settled " & time'image(now - tAddrStable) & " before the end of the write; needs " & time'image(tAW) & "; address x" & hex4(addrInt));
            wrAddr := addrInt;
            if dataKnown then
              note(mDW, (now - tDataStable) - tDW, "data_setup", "data settled " & time'image(now - tDataStable) & " before the end of the write; needs " & time'image(tDW) & "; address x" & hex4(addrInt));
              mem(wrAddr) := dataInt;
              logWrite(refDes, wrAddr, dataInt);
              dLastGood := dataInt;
              holdType := false;
            elsif (now - tDataXSince) < holdClassTime and (tDataXSince - tDataStable) >= holdStableTime then
              holdType := true;
              mem(wrAddr) := dLastGood;
              logWrite(refDes, wrAddr, dLastGood);
            else
              deferred := true;
            end if;
          else
            nAddrInWr := nAddrInWr + 1;
            if nAddrInWr <= maxLogged then
              logViolation(refDes, "addr_in_write", "write", -(now - tAddrChg), "address changed while /WE and /CE were low; other cells may be written");
            end if;
          end if;
        end if;
        if wr = '0' then
          if wrSure then
            tWrEndSure := now;
            if addrChgInEnd then
              note(mWR, tAddrChg - now - tWR, "addr_hold", "address changed " & time'image(now - tAddrChg) & " before /WE was surely high");
            else
              addrHoldOpen := true;
            end if;
            if dataChgInEnd then
              note(mDH, tDataChg - now - tDH, "data_hold", "data changed " & time'image(now - tDataChg) & " before /WE was surely high");
            elsif holdType then
              note(mDH, tDataXSince - now - tDH, "data_hold", "data began to change " & time'image(now - tDataXSince) & " before /WE was surely high");
            else
              dataHoldOpen := true;
            end if;
          elsif now >= settleTime then
            nGlitch := nGlitch + 1;
            if nGlitch <= maxLogged then
              logViolation(refDes, "write_glitch", "write", -(now - tWrMay), "/WE (with /CE low) was between the thresholds for " & time'image(now - tWrMay) & " without reaching a low level; a cell may be written");
            end if;
          end if;
          inWrite := false;
          wrSure := false;
          endOpen := false;
          holdType := false;
        end if;
      end if;
    end if;

    -- ------------------------------------------------------------ reading
    tValid := maximum(maximum(tAddrStable + tAA, tCeLow + tACE), maximum(tOeLow + tOE, tWeHigh + tAA));
    if tWeHigh = 0 ns then
      tValid := maximum(maximum(tAddrStable + tAA, tCeLow + tACE), tOeLow + tOE);
    end if;
    tOn := maximum(maximum(tCeMay + tCLZ, tOeMay + tOLZ), tWeMay + tOW);
    if tWeMay = 0 ns then
      tOn := maximum(tCeMay + tCLZ, tOeMay + tOLZ);
    end if;
    if first then
      first := false;
      if rd = '1' then
        value := cell;
        for i in 0 to 7 loop
          if value < 0 then
            dq(i) <= 'X';
          elsif (value / (2 ** i)) mod 2 = 1 then
            dq(i) <= '1';
          else
            dq(i) <= '0';
          end if;
        end loop;
        rdSolid := '1';
      elsif rd = 'X' then
        dq <= (others => 'X');
      end if;
    else
      if rd /= rdPrev then
        if rd = '1' then
          if rdSolid = '0' then
            driveWord(maximum(tOn - guardTime, now), tValid, cell);
          else
            driveWord(now, tValid, cell);             -- an enable wavered: the access starts again
          end if;
          rdSolid := '1';
        elsif rd = 'X' then
          if rdSolid = '0' then
            driveWord(maximum(tOn - guardTime, now), 0 ns, -1);
          end if;
        else
          if we = '0' then tOff := tWHZ; else tOff := maximum(tCHZ, tOHZ); end if;
          tOffDone := now + tOff;
          dq <= transport (others => 'Z') after tOff;
          rdSolid := '0';
        end if;
      elsif changedAddr then
        if rd = '1' then
          driveWord(now + sub(tOH, guardTime), tValid, cell);
        elsif rd = 'X' and rdSolid = '1' then
          driveWord(now + sub(tOH, guardTime), 0 ns, -1);
        elsif rd = '0' and now + sub(tOH, guardTime) < tOffDone then
          for i in 0 to 7 loop
            dq(i) <= transport 'X' after sub(tOH, guardTime), 'Z' after tOffDone - now;
          end loop;
        end if;
      end if;
    end if;

    cePrev := ce;
    oePrev := oe;
    wePrev := we;
    rdPrev := rd;
    wrPrev := wr;
    avPrev := av;
    dvPrev := dv;
  end process main;
end architecture sim;
