# Placard programmer (proposal)

Date: 2026-12-02

A small home-built programmer for the two kinds of chip a Placard
builder has to program: the ATF22V10C PLDs and the cartridge's AT28C256
EEPROM.  One ZIF socket takes both.  It plugs into a computer over USB,
for example the Raspberry Pi of
[PLD_PROGRAMMER.md](PLD_PROGRAMMER.md), and would be driven by the same
`pld_program.py` script through a second back end.

**Status: circuit proposal for review.**  Nothing is drawn in KiCad,
built or tried.  No firmware exists.  Only some of the part numbers below have
been checked at a distributor.  The
PLD programming sequence is known only from other people's programmers
(see [Where the method comes from](#where-the-method-comes-from)), so
the design is unproven until a real chip verifies.

## Why build one

A PLD needs a programmer that happens to support it.  The common
TL866A / TL866CS does not support the ATF22V10C; an XGecu T48 or
TL866II Plus does, at about $60.  A builder who already owns an Arduino
Mega could build this for the price of a socket and a few parts.

## Parts of the design

| Block | What | Why |
|---|---|---|
| Arduino Mega 2560 | The controller, USB to the computer, +5 V from USB | Enough 5 V pins to give every socket pin its own: no shift registers |
| 28-pin universal ZIF socket | Wide-slot type that takes 0.3 inch and 0.6 inch chips | One socket for both chips |
| Two +5 V switches | P-channel MOSFET each | Socket power is off except while a chip is being worked on |
| 12 V supply | MC34063 step-up from +5 V, fixed by two resistors | The PLD's programming voltage; through-hole, no module, no trimmer |
| 12 V switch | P-channel MOSFET with a small N-channel driver | Puts 12 V on the PLD's EDIT pin only when asked |
| One Schottky diode | In the Mega's line to socket pin 4 | Keeps the 12 V away from the Mega |

Everything is through-hole and sits on a board that plugs onto the
Mega.

## One socket for both chips

The EEPROM fills the socket.  The PLD sits at the end **away** from the
lever, so its pin 12 (GND) lands on socket pin 14, which is the
EEPROM's GND as well.  Ground is then common and hard-wired.  PLD pin
n is socket pin n + 2.

Two socket pins need more than a plain Mega pin:

- **Socket pin 26** is the PLD's +5 V (its pin 24) and the EEPROM's
  A13.  It is driven by a P-channel MOSFET from +5 V with a pull-down
  resistor, and by nothing else.  MOSFET on is +5 V: the PLD's supply,
  or A13 high.  MOSFET off is 0 V through the resistor: PLD power off,
  or A13 low.  One part does both jobs.
- **Socket pin 4** is the PLD's EDIT pin (its pin 2), which takes the
  12 V, and the EEPROM's A6.  The Mega drives it through a Schottky
  diode, with a pull-down resistor on the socket side: pin high gives
  about 4.7 V, pin low gives 0 V through the resistor.  The 12 V switch
  connects to the socket side, so when it is on the diode blocks and
  the Mega never sees more than its own 5 V.

Socket pin 28 is the EEPROM's +5 V, through the second switch.  The PLD
does not reach it.  Every other socket pin goes straight to a Mega pin
and is an ordinary 5 V signal for both chips.

### Pin map

| Socket | AT28C256 | ATF22V10C (pin) | Programming use on the PLD | Mega |
|--:|---|---|---|---|
| 1 | A14 | | | D22 |
| 2 | A12 | | | D23 |
| 3 | A7 | 1 | not used, held low | D24 |
| 4 | A6 | 2 | EDIT: 12 V while programming | D25 through the diode; 12 V switch |
| 5 | A5 | 3 | P/V | D26 |
| 6 | A4 | 4 | RA0 | D27 |
| 7 | A3 | 5 | RA1 | D28 |
| 8 | A2 | 6 | RA2 | D29 |
| 9 | A1 | 7 | RA3 | D30 |
| 10 | A0 | 8 | RA4 | D31 |
| 11 | I/O0 | 9 | RA5 | D32 |
| 12 | I/O1 | 10 | SCLK | D33 |
| 13 | I/O2 | 11 | SDIN | D34 |
| 14 | GND | 12 | GND | GND |
| 15 | I/O3 | 13 | STB | D35 |
| 16 | I/O4 | 14 | SDOUT (read by the Mega) | D36 |
| 17 | I/O5 | 15 | not used, held low | D37 |
| 18 | I/O6 | 16 | not used, held low | D38 |
| 19 | I/O7 | 17 | not used, held low | D39 |
| 20 | /CE | 18 | not used, held low | D40 |
| 21 | A10 | 19 | not used, held low | D41 |
| 22 | /OE | 20 | not used, held low | D42 |
| 23 | A11 | 21 | not used, held low | D43 |
| 24 | A9 | 22 | not used, held low | D44 |
| 25 | A8 | 23 | not used, held low | D45 |
| 26 | A13 | 24 | +5 V | +5 V switch 1 (D47) |
| 27 | /WE | | | D46 |
| 28 | +5 V | | | +5 V switch 2 (D48) |

D49 turns the 12 V switch on.  A0 reads the 12 V rail through a
divider, so the firmware can refuse to program when the voltage is
wrong.  The switches are off while the Mega is in reset (their gates
are pulled to the off level by resistors), so a chip can be put in or
taken out safely whenever nothing is running.

## Circuit values

Starting values, to be checked when the schematic is drawn.

**+5 V switches (two).**  Logic-level P-channel MOSFET, source to +5 V,
drain to the socket pin, gate to the Mega pin with 10 k to +5 V (off at
reset).  The PLD draws on the order of 100 mA, so the MOSFET needs
about 1 ohm or less at a 4.5 V gate drive to keep the drop near 0.1 V.
Pull-down on socket pin 26: 10 k.  100 nF from socket pins 26 and 28 to
GND at the socket.

**12 V supply.**  MC34063 step-up, +5 V in, 12 V out at up to 50 mA:
timing capacitor 470 pF, current sense 1 ohm, inductor 220 uH,
1N5819 diode, 180 ohm driver resistor, 100 uF on the output, feedback
1.2 k to GND and 10 k + 330 ohm to the output (12.0 V).  It runs
whenever the board has power.

**12 V switch.**  The same P-channel MOSFET, source to 12 V, drain to
socket pin 4, gate pulled to 12 V by 10 k and pulled low by a 2N7000
whose gate is D49 with 100 k to GND (off at reset).

**Socket pin 4.**  BAT85 from D25 (anode) to the socket (cathode),
10 k from the socket pin to GND.

**12 V sense.**  22 k and 10 k divider to A0 (12 V reads 3.75 V).

Which voltage the ATF22V10C wants on EDIT is not settled: the older
Afterburner notes say 10 to 10.5 V for Atmel parts, its newer firmware
and minipro's chip entry both use 12 V.  12 V is the starting point;
the feedback resistors set it, so it is a two-resistor change.

## Candidate parts

Checked at Digi-Key on 2026-12-02 where the last column says so.
Every part number must be confirmed active and in stock before the
schematic carries it.

| Part | Candidate | Qty | Checked |
|---|---|--:|---|
| Controller | Arduino Mega 2560 Rev3 (A000067) | 1 | not yet |
| ZIF socket, 28-pin, 0.3 to 0.6 inch | 3M Textool 228-1277-00-0602J, see below | 1 | active, 72 in stock, $31.28 |
| P-channel MOSFET, logic level, TO-92 | Microchip VP3203N3-G | 3 | active, 804 in stock, $1.85; rated at a 4.5 V gate drive |
| N-channel MOSFET, TO-92 | 2N7000 | 1 | not yet |
| Step-up controller, DIP-8 | STMicroelectronics MC34063ABN | 1 | active, 3,716 in stock, $1.15 |
| Inductor 220 uH, at least 0.4 A | radial or axial | 1 | not yet |
| Schottky diode, 1 A | 1N5819 | 1 | not yet |
| Schottky diode, small signal | BAT85 | 1 | not yet |
| Capacitors | 470 pF, 100 nF x 3, 100 uF 25 V x 2 | | not yet |
| Resistors | 1 ohm, 180 ohm, 330 ohm, 1.2 k, 10 k x 6, 22 k, 100 k | | not yet |
| Pin headers for the Mega | 2 x 18 and single rows | | not yet |

**The socket.**  One socket for both chips needs the wide-slot
"universal" kind, whose contacts take a 0.3 inch chip as well as a
0.6 inch one.  3M's Textool Universal DIP sockets are that kind: their
data sheet (TS-0392) says the extra wide contact zone takes DIPs with
0.300 to 0.600 inch between rows.  The data sheet lists these, all
active at Digi-Key on 2026-12-02:

| Positions | Part number | In stock | Price | Body length |
|--:|---|--:|--:|--:|
| 28 | 228-1277-00-0602J | 72 | $31.28 | 50.5 mm |
| 28 | 228-1371-00-0602J | 35 | $44.68 | 50.5 mm |
| 40 | 240-1280-00-0602J | 142 | $35.95 | 65.8 mm |

The 28-pin one is the choice: every position is used and it is the
cheapest.  A 40-pin one would work the same with 12 positions left
unconnected.  Its tails are two rows 0.600 inch apart at 0.100 inch
pitch, so on the board it is an ordinary wide 28-pin DIP footprint
under a body 22.9 mm wide, with the lever past one end.

Two things to know:

- Digi-Key's own table lists these as "0.6 inch row spacing".  That is
  the spacing of the tails on the board, not the chips it takes.
- The data sheet's ordering table calls 228-1371 the "socket" and
  228-1277 the "mating receptacle", and lists tail codes 09, 19, 29 and
  39 but not the 00 that the stocked part carries.  Which of the two
  has the lever, and the tail length of the 00 version, is to be
  confirmed from the part's own drawing before the footprint is drawn.

The Aries 28-6554-10 ($17.67) and the Aries 526 series (28-526-10,
$13.26) are cheaper but take 0.6 inch chips only.

## Firmware and software

Not written.

- **EEPROM.**  Byte or 64-byte page writes with /WE pulses, the
  AT28C256's software data protection unlock before writing, read-back
  verify.  Straightforward.
- **PLD.**  Erase, write each fuse row, write the user signature and
  the power-down fuse, read back and compare.  This is the fiddly part
  and the one that can only be proven on a chip.
- **On the computer.**  `pld_program.py` gains a back end that sends
  the JED file's fuses or the ROM image over the Mega's serial port, so
  the commands stay the same (`pld_program.py U15`).

## Where the method comes from

Atmel never published the ATF22V10C programming method for hobby use.
What is known comes from GALBLAST (Manfred Winterhoff), ATFblast (Bruce
Abbott) and the Arduino programmer
[Afterburner](https://github.com/ole00/afterburner), which builds on
both and lists the ATF22V10C.  Afterburner's current board is made for
about 30 chip types (digital potentiometer, shift register, voltage
calibration).  This proposal keeps only what one PLD type needs and
adds the EEPROM.

Afterburner's repository carries no license, so none of its code is
copied here: the firmware has to be written fresh from the published
descriptions of the method.

## Open points

- Confirm from 3M's drawing which of 228-1277 and 228-1371 is the
  lever socket, and its tail length.
- Confirm the remaining part numbers at a distributor.
- EDIT voltage: 12 V or 10.5 V.
- Whether the Mega's USB supply holds +5 V within the PLD's limits
  while it is powered through the switch.
- The schematic, the board, the firmware, the script back end, and then
  the test on a real chip, cross-checked with a T48.
