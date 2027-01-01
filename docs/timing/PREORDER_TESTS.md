# Pre-order tests on the rev A board

Date: 2027-01-01

Rev A was ordered after a timing analysis that passed every path
([TIMING.md](TIMING.md), smallest margin +0.75 ns).  The real board then
showed a clock fault, a register that never loaded, video flicker, wrong
footprints and a lossy 5 V path.  This document answers one question: which
tests, run on the layout, the compiled PLD files and the datasheets alone,
would have shown those faults before the order?

The tests are scripts in [src/scripts/preorder](../../src/scripts/preorder/README.md).
They read the boards at the `rev-A` tag and the compiled PLD files of commit
4025608, which are the files that were ordered.  Part limits were read from
the makers' datasheets on 2027-01-01 and are listed with their source
documents in `parts.py`.

Everything here is **calculated** unless it says measured.  Nothing in the
design was changed: every PLD change mentioned is a simulation-only what-if.

"Blind" below means the test applies a generic rule and flags the fault
without being told where to look.  All of these tests were chosen knowing
what went wrong, so blind does not mean anyone would have thought to run
them.  The findings nobody had seen before are the better evidence.

## Faults seen on the board

| Fault (measured on the board, December 2026) | Test | What the test reports on the files as ordered | Caught |
|---|---|---|---|
| Clock tap at U11 pin 1 crosses the threshold three times a cycle; blank screen at bring-up step 12 | Clock load rule; clock waveform in SPICE | 16 chip inputs and 1.43 m of track, 289 to 334 pF, on an oscillator rated for 10 TTL loads with 1 mA of guaranteed high drive.  Simulation: 3 pulses per clock at U11 pin 1 with a weak or typical oscillator, more than one in every corner | Blind |
| Clock edges slow at the far ends (triangle, about 15 ns) | Same | The oscillator would need 110 to 127 mA to keep its own 5 ns edge.  Simulated clock pins spend 8 to 9 ns between 0.8 and 2.0 V | Blind |
| U23 (CD74HCT377E) never loads; SN74F377AN works | Clock limit per chip | Guaranteed 20 MHz and a 25 ns pulse over temperature (25 MHz, 20 ns at 25 °C) against 25.175 MHz and a 19.9 ns half period | Blind |
| Video flicker once the CPU runs; about 1 ns of setup at U22 | Whole-board timing simulation | Video read margin as ordered: +6.2 ns by the pre-order method, −11.8 ns with typical parts, −28.9 ns worst case.  With the fix PLDs: +1.1 ns typical with the CPU stalled, −1.4 ns running | Blind that the read is too slow; the near-zero figure came after the fact |
| Footprints wrong: SW1, J5, J8, J9 to J12, J2/J3, J7, and J4's switch pads | Footprint source audit | 7 connector-type footprints say "preliminary" or "from photos" in their own description; 5 of them are wrong ones (SW1, J5, J8, J9 to J12, J2/J3), K1 and J6 turned out right.  J7 shows only as a generic stock pattern; J4 names a source | Partly: 5 of 7.  J7 and J4 need the maker's drawing beside the footprint |
| 5 V path loses 0.17 V per amp | Power path resistance | The whole supply current runs through three 0.3 mm tracks, 83 mm in all: 0.11 to 0.15 ohm (copper thickness assumed).  IPC-2221 gives such a track about 78 °C of rise at the 2.47 A typical draw | Blind |
| RUN floats until R4 is fitted | Floating inputs per build step | RUN has no driver and only R4 to hold it from step 3 on | Blind |
| J8 adapter boards arrived with no silkscreen text | Fab file compare | Text items on the back silkscreen 1 to 0, on the front 2 to 0, between commits 0edba91 and 113edf7 | Blind |
| J8 adapter soldered in upside down | Which-way-fits | The hole pattern maps onto itself on the other face; all 64 pins find a hole, 54 on a different net | Blind |
| Clock buffer mod with four 33 ohm resistors overshoots to 7.9 V (PLD absolute maximum 7.0 V) | The mod simulated on the rev A tracks | Peaks 6.2 to 7.4 V with four resistors, 5.0 to 5.8 V with two, slow edges with one.  It picks two resistors, as the bench did, but reads 0.5 to 1.7 V low | Partly: right order, wrong size |

## Findings the bench has not reached

The CPU has not yet run a program on the real board, so none of these is
measured.  They run from most to least certain.

1. **An add or subtract interrupted by a video read loads a wrong result.**
   The Branch PLD holds ALU_DONE through a video read, so the result clock
   comes straight after the read.  During the read the source buffer was off
   the bus, so the whole path, budgeted at 62.0 ns over two clocks in
   [ALU_TIMING.md](ALU_TIMING.md), has one clock of 39.7 ns.  Margin −26.6 ns
   as ordered and −34.5 ns with the fix PLDs by the pre-order method itself;
   −26.9 and −32.5 ns with typical parts.  The test program goes wrong in 4
   or 5 of 8 clock line-ups, each time right after an add or subtract.
   A what-if that drops the hold term (`ALU_DONE & PIXEL_ENABLE`) makes all
   8 line-ups follow the emulator, at the cost of one more clock per
   interrupted add.  The what-if has not been compiled in WinCUPL.
2. **Register loads and logic operations are too slow through the 47 ohm
   bus resistors R5 to R12.**  Since memory control r11 the memory holds the
   bus until the source buffer's enable arrives, so the source starts late:
   −4.2 ns by the pre-order method, −11 to −16 ns typical (as ordered: +2.8
   and −6.2 ns).  A hand sum with typical values gives −7 to +5 ns.  The size
   rests on how fast the bus recovers through 47 ohm: 10 to 24 ns simulated,
   8 to 18 ns by hand, not measured.  Bench check: scope both ends of R5 on
   an instruction that takes AC as its source.
3. **The other CPU paths have nothing to spare** with typical parts: opcode
   fetch −1.2 ns, branch −5.2, store −0.5, memory read 0.0, operand fetch
   +0.7.  The typical model is good to about 4 ns either way.
4. **The buffered clock gets a ledge on its falling edge** once every chip
   and the cartridge are fitted (two 33 ohm resistors): a 4 to 5 ns step near
   1.0 to 1.6 V at U15 pin 1, U22 pin 11 and U14 pin 1, with a rebound of
   about 1 ns above 1.5 V.  The model reads low on overshoot and the J8
   adapter's extra length is not in it.
5. **End of a RAM write**, worst case only: address and data may change 10 ns
   before /WE is surely high at U31 (15 ns with the clock as ordered).
   Typical parts pass.
6. **RAM inputs have no guaranteed high-level margin**: the AS7C256C needs
   2.4 V at 5 V and its drivers guarantee 2.4 V.  Measured levels are about
   3.7 V, so this is a paper finding.
7. **Supply current against the fuse**: 2.47 A typical and 3.63 A maximum
   from the datasheets; the MF-RG300 holds 3.0 A at 23 °C and 2.6 A at 40 °C.

## Simulation against the bench

Video read times are counted from PIXEL_ENABLE at U15 pin 19, with the
clock-gating fix PLDs and the CPU stalled.  Scope readings come from photos
and carry about 2 ns either way.

| Quantity | Simulated | Measured |
|---|---|---|
| Clock tap at U11 pin 1, as ordered | 3 pulses per clock | 3 threshold crossings per cycle |
| PIXEL_ENABLE ledge | 4.2 to 5.0 ns | about 5 ns near 1.3 to 1.5 V |
| /RAM_OE low at U11 pin 18 | 8.3 ns after PIXEL_ENABLE is valid | 12 ns after it starts to move |
| Data valid at U22 | 22.5 to 29.9 ns after | 20 to 35 ns after |
| Setup margin at U22, CPU stalled | +1.1 ns | about 1 ns (7 Dec), 2 to 5 ns (18 Dec) |
| Setup margin at U22, CPU running | −1.4 ns | flicker much worse with the CPU running |
| Setup margin at U22, two-clock read | +38 ns | no flicker seen |
| Buffer mod, four 33 ohm: peak at U15, U3, U1 pin 1, U18 pin 11 | 6.2, 6.8, 6.8, 6.6 V typical, up to 7.4 V | 7.92, 7.0, 6.96, 6.72 V |
| Buffer mod, two 33 ohm | 5.0 to 5.8 V, edges 4 to 7 ns | 5.68 V, about 7 ns |
| 5 V path | 0.11 to 0.15 ohm in the tracks alone | 0.17 ohm through tracks, fuse, switch and relay |
| Setup margin at U22, CPU stalled, worst-case mode | −29.9 ns | about 1 ns, as above |

The last row shows the limit of the worst-case mode.  It stacks every delay
at its limit at once and takes each threshold at its far end, so it is a
bound and not a forecast.  The typical mode is the one that tracks the
bench, and its typical delays are assumptions.

![The clock as ordered, simulated at each pin](preorder/clock_as_ordered.png)

The clock as ordered, with the chips fitted at bring-up step 12.  The three
pins on the early clock tap cross the thresholds several times per cycle.

![PIXEL_ENABLE edges simulated from the tracks](preorder/pixel_enable.png)

PIXEL_ENABLE stalls between the thresholds for about 5 ns.  The dotted line
is the same output into its datasheet test load, which is what the pre-order
method assumed.

![The clock buffer mod simulated on the rev A tracks](preorder/clock_buffer_mod.png)

The clock buffer mod with a typical buffer.  With every chip fitted the
falling edge gets a step near 1 V.

## Margin by path

Smallest setup margin in ns of each kind of path over eight line-ups of the
video read against the CPU, cartridge fitted, running the test program.
Ideal is the pre-order method (datasheet maximum, ideal wires and clock).
Typical uses mid-range delays and the real signal shapes.  Worst is the full
minimum to maximum range with the 0.8 and 2.0 V thresholds.  "Fix" is memory
control r11 with Sync r14.  "Two-clock" adds the two-clock video read test
files.  "Bench" is the two-clock set on the buffered clock (two 33 ohm
resistors); its worst case takes the clock as clean.

| Path | As ordered: ideal | typical | worst | Fix: ideal | typical | worst | Two-clock: ideal | typical | worst | Bench: typical | worst |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Add/sub result clock, source D (after a video read) | −26.6 | −26.9 | −62.3 | −34.5 | −32.2 | −73.3 | −34.5 | −32.2 | −73.3 | −32.5 | −69.0 |
| Load/logic op into a register, source D (after a video read) | +2.8 | −5.8 | −32.0 | −4.2 | −11.2 | −43.0 | −4.2 | −11.2 | −43.0 | −11.5 | −38.5 |
| Load/logic op into a register, source AC (after a video read) | +2.8 | −5.7 | −32.4 | −4.2 | −11.0 | −42.9 | −4.2 | −11.0 | −42.9 | −11.3 | −38.5 |
| Add/sub result clock, source AC (after a video read) | −3.9 | −5.7 | −32.3 | −11.9 | −11.2 | −42.9 | −11.9 | −11.2 | −42.9 | −11.5 | −38.5 |
| Load/logic op into a register, source AC | +3.3 | −6.2 | −29.8 | −3.8 | −15.0 | −40.3 | −3.8 | −15.0 | −40.3 | −15.7 | −38.8 |
| Load/logic op into a register, source D | +11.3 | −5.9 | −29.2 | −3.8 | −13.6 | −39.7 | −3.8 | −13.6 | −39.7 | −14.2 | −38.2 |
| Add/sub result clock, source D | +6.4 | +12.6 | −22.6 | +5.2 | +7.1 | −33.6 | +5.2 | +7.1 | −33.6 | +6.5 | −29.3 |
| Opcode fetch (after a video read) | +2.8 | −14.2 | −30.1 | +3.2 | −0.5 | −32.9 | +3.2 | −0.5 | −32.9 | −0.1 | −28.1 |
| Branch: PC load (after a video read) | +9.2 | +0.1 | −22.7 | +1.4 | −5.2 | −32.4 | +1.4 | −5.2 | −32.4 | −4.7 | −27.7 |
| Video read: data into the pixel buffer | +6.2 | −11.8 | −28.9 | +6.3 | −1.4 | −31.8 | +46.0 | +38.3 | +7.9 | +38.2 | +13.1 |
| Operand fetch (after a video read) | +2.3 | −10.6 | −28.3 | +2.3 | +3.1 | −31.1 | +2.3 | +3.1 | −31.1 | +0.7 | −27.7 |
| Memory read into D (after a video read) | +2.3 | −10.6 | −28.3 | +2.3 | +2.7 | −31.1 | +2.3 | +2.4 | −31.1 | +0.0 | −27.7 |
| Opcode fetch | +2.8 | −14.2 | −30.1 | +3.6 | −1.2 | −30.4 | +3.6 | −1.2 | −30.4 | −1.2 | −28.4 |
| Store, source AC (after a video read) | +6.7 | −2.2 | −29.8 | +3.4 | +2.1 | −24.0 | +3.4 | +2.1 | −24.0 | +2.5 | −18.9 |
| Store, source D (after a video read) | +6.7 | −2.2 | −29.6 | +3.4 | +2.4 | −23.9 | +3.4 | +2.4 | −23.9 | +2.7 | −18.8 |
| Memory read into D | +4.7 | −10.6 | −28.3 | +1.3 | +0.6 | −28.3 | +1.3 | +0.6 | −28.3 | +0.1 | −25.2 |
| Operand fetch | +4.7 | −10.6 | −28.3 | +5.9 | +5.2 | −22.6 | +5.9 | +5.2 | −22.6 | +2.3 | −22.0 |
| Branch: PC load | +11.4 | +0.1 | −18.4 | +1.8 | −5.4 | −28.0 | +1.8 | −5.4 | −28.0 | −5.2 | −26.2 |
| Store, source AC | +6.7 | −3.5 | −27.1 | +3.4 | −0.1 | −21.4 | +3.4 | −0.1 | −21.4 | −0.5 | −19.1 |
| Store, source D | +6.7 | −3.5 | −25.3 | +3.4 | −0.1 | −19.6 | +3.4 | −0.1 | −19.6 | −0.5 | −17.3 |
| Video read clock: register hold enables and state | +2.3 | +9.1 | −11.8 | +2.3 | +9.1 | −11.8 | +2.3 | +9.1 | −11.8 | +7.4 | −8.3 |
| Add/sub wait clock, source D | +3.2 | +8.1 | −5.7 | +3.2 | +8.1 | −5.7 | +3.2 | +8.1 | −5.7 | +7.4 | −4.2 |
| Add/sub wait clock, source AC | +3.2 | +8.1 | −5.7 | +3.2 | +8.1 | −5.7 | +3.2 | +8.1 | −5.7 | +7.4 | −4.2 |
| Add/sub result clock, source AC | +6.4 | +15.3 | +4.1 | +6.4 | +15.3 | −3.2 | +6.4 | +15.3 | −3.2 | +14.3 | +0.9 |
| Add/sub wait clock, source D (after a video read) | +20.1 | +24.5 | +9.6 | +20.1 | +24.5 | +9.6 | +28.1 | +30.5 | +20.3 | +30.0 | +24.9 |
| Add/sub wait clock, source AC (after a video read) | +20.1 | +24.5 | +9.6 | +20.1 | +24.5 | +9.6 | +28.1 | +30.5 | +20.3 | +30.0 | +24.9 |

## Pass or fail against the emulator

The 60-instruction test program, eight line-ups each, video RAM random or
cleared.  "Clean" means it follows the emulator and logs no late data.

| Build | Mode | Follow the emulator (random / cleared) | Clean | Smallest margin, ns |
|---|---|---|---|---|
| As ordered | ideal | 4 / 3 of 8 | 4 / 3 | +1.3 |
| As ordered | typical | 0 / 0 | 0 | −21.5 |
| Fix | ideal | 5 / 4 | 0 | −19.4 |
| Fix | typical | 4 / 4 | 0 | −15.0 |
| Two-clock | ideal | 4 / 1 | 0 | −19.6 |
| Two-clock | typical | 1 / 1 | 0 | −15.0 |
| Fix + what-if | ideal | 8 / 8 | 0 | −4.2 |
| Fix + what-if | typical | 8 / 8 | 0 | −15.0 |
| Two-clock + what-if | ideal | 8 / 8 | 0 | −4.2 |
| Two-clock + what-if | typical | 8 / 8 | 0 | −15.0 |
| Bench (two-clock, buffered clock) | typical | 1 / 1 | 0 | −15.7 |
| Bench + what-if | typical | 8 / 8 | 0 | −15.7 |

Every failure is directly after an add or subtract.  With the what-if the
program follows the emulator everywhere, but register data still arrives up
to 15.7 ns late in the log.  The models let a late register catch its data,
so that is not a pass.

## Limits and assumptions

- Typical delays are assumed: the middle of each chip's range and 0.75 of
  the RAM's maxima.  Typical results carry about 4 ns either way.
- The oscillator and the ACT245 buffer have no vendor model.  Their outputs
  are bracketed weak, typical and strong from datasheet DC points.  Only the
  RAM has a vendor IBIS model.
- Socket, via and connector capacitance, 10 nH per hand-wired lead of the
  buffer mod, and copper 35 to 45 um thick are assumed values.
- The fix and two-clock builds run on the clock net as ordered unless a
  result says buffered.  By the 0.8 and 2.0 V thresholds the simulated
  buffered clock re-enters the band, and those runs stop following the
  emulator; the buffered worst case therefore takes the clock as clean.
- After the first violation in a run, later figures in that run are less
  reliable.
- The test program is 60 instructions, not the ROM.  PS/2, audio, ports and
  expansion cards are not simulated.
- Bus overlap at hand-overs is 4 to 8 ns with typical parts.  The worst-case
  mode reports up to 42 ns between two memories; that figure has not been
  examined.

## A gate for the next board order

Proposed, for Justin to set.  The 5 ns figure comes from the typical model's
4 ns either way.

1. Every clocked chip's guaranteed clock limit is above 25.175 MHz with its
   pulse width met, and no clock net is read as a level.
2. Every flag on load, logic levels and supply current has a written reason.
3. The oscillator drives one buffer input and nothing else.
4. Clock simulation: one threshold crossing per edge at every clock pin in
   the weak and strong corners, with no step between 0.8 and 2.0 V.
5. Timing simulation, typical mode: the test program follows the emulator in
   8 of 8 line-ups with no late data, and every path has at least 5 ns to
   spare.
6. Timing simulation, worst case: every miss is listed and fixed or explained.
7. Footprint audit: no connector-type footprint is unverified, and each stock
   footprint was drawn for the exact part number.
8. Which-way-fits: every part that fits more than one way is keyed, or marked
   on both boards.
9. Fab file compare against the last fab files: every difference on every
   layer is accounted for.
10. Power path: under 0.1 V lost from the input connector to the farthest
    chip at maximum current.
11. Floating inputs: none at any bring-up step.
