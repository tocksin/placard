-- at28c256.vhd : AT28C256-15 32K x 8 EEPROM, read side only, with its datasheet timing
-- (Microchip DS20006386: tACC 150 ns, tCE 150 ns, tOE 0 to 70 ns, tDF 0 to 50 ns, tOH 0).
-- /WE is not modelled (the cartridge ties it to +5 V).  Same pin numbers as the RAM.
--
-- Date: 2027-01-01

library ieee;
use ieee.std_logic_1164.all;
use std.textio.all;
use work.simtiming.all;

entity at28c256 is
  generic (
    refDes   : string := "U?";
    initFile : string := "";
    tACC     : time := 150 ns;
    tCE      : time := 150 ns;
    tOEMax   : time := 70 ns;
    tDFMax   : time := 50 ns
  );
  port (
    pin1, pin2, pin3, pin4, pin5, pin6, pin7, pin8, pin9, pin10 : in std_logic;
    pin21, pin23, pin24, pin25, pin26 : in std_logic;
    pin20, pin22, pin27 : in std_logic;
    pin11, pin12, pin13, pin15, pin16, pin17, pin18, pin19 : in std_logic;
    pin11Drive, pin12Drive, pin13Drive, pin15Drive, pin16Drive, pin17Drive, pin18Drive, pin19Drive : out std_logic
  );
end entity at28c256;

architecture sim of at28c256 is
  signal adr : std_logic_vector(14 downto 0);
  signal dq  : std_logic_vector(7 downto 0) := (others => 'Z');
begin
  adr <= (14 => pin1, 13 => pin26, 12 => pin2, 11 => pin23, 10 => pin21, 9 => pin24, 8 => pin25,
          7 => pin3, 6 => pin4, 5 => pin5, 4 => pin6, 3 => pin7, 2 => pin8, 1 => pin9, 0 => pin10);
  pin11Drive <= dq(0);
  pin12Drive <= dq(1);
  pin13Drive <= dq(2);
  pin15Drive <= dq(3);
  pin16Drive <= dq(4);
  pin17Drive <= dq(5);
  pin18Drive <= dq(6);
  pin19Drive <= dq(7);

  main : process (adr, pin20, pin22)
    type memT is array (0 to 32767) of integer range -1 to 255;
    variable mem        : memT := (others => 255);
    variable first      : boolean := true;
    variable ce, oe     : std_ulogic;
    variable cePrev, oePrev : std_ulogic := 'U';
    variable rd         : std_ulogic;
    variable rdPrev     : std_ulogic := '0';
    variable rdSolid    : std_ulogic := '0';
    variable av, avPrev : std_ulogic_vector(14 downto 0) := (others => 'U');
    variable addrKnown  : boolean := false;
    variable addrInt    : integer := 0;
    variable changedAddr : boolean;
    variable tAddrStable, tCeLow, tOeLow, tOffDone : time := 0 ns;
    variable tValid     : time;
    variable value      : integer;
    variable l          : line;
    file f              : text;
    variable status     : file_open_status;
    variable n, r       : integer;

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
  begin
    if first and initFile'length > 0 then
      file_open(status, f, initFile, read_mode);
      assert status = open_ok report "cannot open " & initFile severity failure;
      n := 0;
      while not endfile(f) and n < 32768 loop
        readline(f, l);
        read(l, r);
        mem(n) := r;
        n := n + 1;
      end loop;
      file_close(f);
    end if;
    ce := tern(pin20);
    oe := tern(pin22);
    for i in 14 downto 0 loop
      av(i) := tern(adr(i));
    end loop;
    changedAddr := av /= avPrev;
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
      if addrKnown then tAddrStable := now; end if;
    end if;
    if ce /= cePrev and ce = '0' then tCeLow := now; end if;
    if oe /= oePrev and oe = '0' then tOeLow := now; end if;
    if ce = '1' or oe = '1' then
      rd := '0';
    elsif ce = '0' and oe = '0' then
      rd := '1';
    else
      rd := 'X';
    end if;
    tValid := maximum(maximum(tAddrStable + tACC, tCeLow + tCE), tOeLow + tOEMax);
    if addrKnown then value := mem(addrInt); else value := -1; end if;
    if first then
      first := false;
      if rd = '1' then
        driveWord(now, now, value);
        rdSolid := '1';
      elsif rd = 'X' then
        dq <= (others => 'X');
      end if;
    elsif rd /= rdPrev then
      if rd = '1' then
        driveWord(now, tValid, value);
        rdSolid := '1';
      elsif rd = 'X' then
        if rdSolid = '0' then
          driveWord(now, 0 ns, -1);
        end if;
      else
        tOffDone := now + tDFMax;
        dq <= transport (others => 'Z') after tDFMax;
        rdSolid := '0';
      end if;
    elsif changedAddr then
      if rd = '1' then
        driveWord(now, tValid, value);
      elsif rd = 'X' and rdSolid = '1' then
        driveWord(now, 0 ns, -1);
      elsif rd = '0' and now < tOffDone then
        for i in 0 to 7 loop
          dq(i) <= transport 'X' after 0 ns, 'Z' after tOffDone - now;
        end loop;
      end if;
    end if;
    cePrev := ce;
    oePrev := oe;
    rdPrev := rd;
    avPrev := av;
  end process main;
end architecture sim;
