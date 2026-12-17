# Board releases

Date: 2026-12-17

Board revisions use letters from A (skipping I, O, Q, S, X, Z). The letter is
in each board's title block, on its silkscreen ("PLC-100x REV n"), in the
schematic title blocks and on the bare-PCB line of the BOMs.

## Rev A (ordered 2026-11-06)

Git tag `rev-A` on main commit `e4799a7` (merge of PR #262). Everything in
that commit is the design as ordered: board files, schematics, BOMs and the
fab outputs in `kicad/fab/`.

| Board | Part numbers | Board file | Ordered | Gerber zip (SHA-1) |
|---|---|---|---|---|
| Main board | PCB PLC-1001, assembly PLC-2001 | `kicad/placard.kicad_pcb` | yes | `placard_main_gerbers.zip` `4f975d66142b251a5e752421ac863c41b1a99c54` |
| ROM cartridge, 32K | PCB PLC-1002, assembly PLC-2002 | `kicad/cartridge_32k/cartridge_32k.kicad_pcb` | yes | `placard_cart32k_gerbers.zip` `1ab318145ab561f18fc52649f5f901d40ca46b22` |
| ROM cartridge, 64K | PCB PLC-1003, assembly PLC-2003 | `kicad/cartridge_64k/cartridge_64k.kicad_pcb` | no | `placard_cart64k_gerbers.zip` `3a4db973e88f1fcec0a51de96483cc8b9bb62aff` |

- The Gerber files in each zip are byte-identical to `kicad/fab/<board>/gerber/`
  at the tag (checked 2026-11-06). The zips themselves are git-ignored; copies
  are in the project files (`hardware/fab/`) and on the release page for the
  `rev-A` tag.
- ODB++ zips (SHA-1): main `c0547a759e20bd6f33d692bedb2824b61b626e7f`,
  32K cart `2addf5afebe522911c20f4392b9e1f20df460a44`.
- Main board: kicad-cli 9.0.8, teardrops refilled, DRC with schematic parity
  0 violations, 0 unconnected, 0 parity issues. 32K cart: DRC 0/0/0
  (2026-10-29 export).
- The 64K cart was not ordered. It stays at rev A until it is ordered.
- Found on the first build (2026-12-03), main board: the power switch SW1's
  two bracket holes are in the wrong place (7.0 mm from the terminal row and
  12.7 mm apart; the part has them 12.7 mm from the row and 5.08 mm apart),
  so the bracket legs hang 2.7 mm outside the board edge. The three
  terminals fit and hold the switch. There is no ON/OFF marking (ON is the
  lever toward the back edge) and X1's pin 1 is marked only by the square
  pad and the outline's one square corner. [BRINGUP.md](BRINGUP.md) steps 1
  and 2 say what to do.
- Found on the first build (2026-12-04), main board: the VGA connector J7
  (Assmann A-HDF 15 A-KG/T) is slightly larger than its footprint, which was
  KiCad's generic high-density D-sub. Assmann's drawing ASS 4897 CO has the
  three pin rows 2.54 mm apart (footprint: 1.98 mm), 3.4 mm board-lock
  holes (footprint: 3.2 mm) and the board locks 11.43 mm behind the flange
  face (footprint: 4.94 mm from the board edge). On rev A the front and
  back rows of pins need bending about 0.5 mm toward the middle row to go
  in, and by the drawing the flange stands about 6.5 mm outside the board
  edge. [BRINGUP.md](BRINGUP.md) step 5 says what to do.
- Found on the first build (2026-12-17), main board: the SNES sockets J2
  and J3 only fit upside down. The footprint's pin spacing is right (it
  was measured on the part), but its two pin groups are swapped end for
  end: the 4-pin group at the flat end of the plug outline is where the
  3-pin group at the round end belongs. On rev A the sockets go on the
  bottom of the board with their pins soldered on top; the wiring is then
  right. [BRINGUP.md](BRINGUP.md) step 23 says what to do.

## Rev B (working)

From 2026-11-06 every change to the main board or the 32K cart is rev B. The
working board files, schematics and BOMs on main already say rev B. The fab
files in `kicad/fab/main/` and `kicad/fab/cart32k/` are still the rev A
outputs; regenerate them before ordering rev B.

### Changes since rev A

- 160-read lines (2026-11-17, [HIRES.md](../video/HIRES.md)): mode byte bit 7
  is 160 reads per line instead of blank line.  Main board nets: new T2
  (Sync PLD pin 21 to H counter pin 6 and audio slot PLD pin 16); /P0 to
  Sync pin 4 instead of 21; V4 off the Sync PLD; LC7 to audio slot PLD
  pin 21 instead of H counter pin 6; /AC_SEL from IR PLD pin 22 instead of
  audio slot PLD pin 21; I1 off the audio slot PLD.  PLDs from
  `src/pld/rev_b/`: Sync 13, H counter 09, audio slot 06, IR 02, color
  decoder 09.  VSYNC moves to lines 508-509.  The schematic sheets (video
  timing, control) and `schematics/placard_main.pdf` have the new nets; the
  board file is not yet changed.  A rev A board can be hand-modified to
  match: [REVB_MOD.md](REVB_MOD.md).
- First-build fixes (2026-12-03), footprints in `kicad/lib/placard.pretty`
  only; the board file is not yet changed (Update Footprints from Library
  for SW1 and X1, then move and reroute SW1):
  - SW1 `SW_Toggle_CIT_ANT11TFHQE` redrawn from CIT's ANT catalog (terminal
    option H): bracket legs 5.08 mm apart, 2.5 mm inside the board edge;
    terminals 12.7 mm behind them, so 15.2 mm from the edge (rev A: 10 mm).
    The switch sits 5.2 mm further in; with SW1 where it is now its
    terminals land on F1, so F1 has to move. The bushing still reaches
    4.6 mm past the edge.
  - SW1 silkscreen: ON beside the switch on the terminal 3 side (toward the
    back edge), OFF on the terminal 1 side.
  - X1 `Oscillator_DIP-14`: a heavy corner mark outside the outline at
    pin 1, visible with the can soldered in.
  - J7 (2026-12-04): new footprint
    `DSUB-15-HD_Female_Horizontal_Assmann_A-HDF15A-KG`, drawn from Assmann's
    drawing ASS 4897 CO, replaces KiCad's generic one in the library, the
    video-out schematic sheet and the BOM: rows 2.54 mm apart at 8.89, 11.43
    and 13.97 mm from the flange face, 3.4 mm board-lock holes on the middle
    row, flange face at the board edge. Its origin is the middle of the
    flange face, not pin 1. On the board: Update PCB from Schematic swaps
    the footprint; then J7 has to sit with its origin on the back edge,
    which puts its pins about 7 mm further in than now, and its nine nets
    need rerouting. The case back wall's VGA opening was drawn for the
    flange at the board edge, so it fits rev B as it is; it has not been
    rechecked against a rev A board, where the flange stands outside the
    edge.
  - Clip points for the bring-up test leads (2026-12-04): on the first
    build the strap resistors pulled out of U23's socket when the test
    leads were clipped to them (BRINGUP.md steps 6 and 8). New on the power
    sheet and in the BOM: TP4 (Keystone 5012, white) through R65 10k to
    GND, and TP5 (Keystone 5014, yellow) through R66 10k to +5V. On the
    board: Update PCB from Schematic brings in the four parts; place the
    two loops where a lead clipped to them reaches U16 and U15, with each
    resistor beside its loop. BRINGUP.md still shows the rev A way (leads
    clipped to straps S1 and S2); once the board has TP4 and TP5, steps 6,
    8 and 11 change to clip onto them and strap S2 goes away.
- 12 V input with an on-board 5 V regulator, and a two-pole reset button
  in place of the relay (2026-12-04).  On the first build the board drew
  1.0 A with 11 PLDs in and lost 0.9 V of a 5 V USB supply: 0.74 V in the
  cable, 0.17 V on the board (polyfuse 0.08, relay contact 0.08, switch
  0.01), which left 4.1 V and a blank screen.  A full board has 20 PLDs
  and draws more still, so 5 V in cannot work with these parts.  Rev B takes 12 V and makes
  its own 5 V, sensed on the board:
  - J13 is a 12 V barrel jack (Same Sky PJ-102AH, 2.0 mm center pin,
    center positive) in place of the USB-C receptacle; R1 and R2 (the CC
    resistors) are gone, and R1's number now goes to U43's trim resistor.  Polyfuse F1 and TVS D7 are gone (2026-12-05): the wall adapter
    limits its own current below the fuse's trip point, U43 limits a
    short on +5V, and they were the lowest-voltage parts on the input
    (16 V and 17 V; the capacitors are 25 V).  There is no
    reverse-polarity diode (2026-12-05, dropped to save its heat and
    drop): a center-negative adapter would damage U43 and the input
    capacitors, so mark the jack center positive on the silkscreen and
    the case.  D8 is not used.  SW1 stays and now switches 12 V
    at about half the current.
  - U43 is a ready-made step-down module, Murata OKX-T/5-D12P-C (SIP-5,
    5 A, 93 %, 8.3 to 13.8 V in, 15 V absolute maximum), chosen
    2026-12-05 because the LM2678T-5.0 with its inductor, catch diode,
    boost capacitor and heat sink did not fit the power corner.  R1
    (1.47k 1 %) from its TRIM pin to GND sets 5.0 V.  C48 (10 uF 50 V
    ceramic) sits at its input pins, C41 (470 uF 25 V) is bulk for the
    adapter's cable, and C49 (470 uF) is on +5V.  The adapter must be a
    regulated 12 V one: an unregulated transformer wart can rise past
    15 V with no load and kill the module.  C41 was the 220 uF bulk
    capacitor on +5V.
  - Reset: relay K1 and its diode are gone.  SW2 is a two-pole push button
    (E-Switch LC2259OANP, right angle, its plunger out of the left
    edge).  Pressed, it closes contacts 1-2 and 4-5 (read from the
    maker's contact diagram; check with a meter when it arrives).
    Until 2026-12-10 it was the LC2255OANP, which went out of stock at
    Digi-Key (14 weeks); the LC2259OANP is the same kind of switch in a
    smaller body with its own hole pattern (see below).  One pole grounds
    U43's ON/OFF pin, the other drains +5V through R64 (now 68 ohm) to
    under the 0.7 V the PLDs need for a clean power-up reset.  After
    release the module waits about 6 ms before its output rises, past the
    contact bounce.
  - Cost: the main board BOM goes from $200.99 to $209.19 (then $208.94
    with JP2 gone).  The power
    adapter (12 V 3 A, 2.1 mm plug, center positive, such as CUI
    SWI36-12-N-P5) replaces the USB-C supply and cable at about the same
    price; it is in no BOM.
  - Done: power sheet, `schematics/placard_main.pdf`, library symbols and
    footprints (`BarrelJack_CUI_PJ-102AH_Horizontal`,
    `CP_Radial_D10.0mm_P5.00mm`, `C_Disc_D7.5mm_W5.0mm_P5.00mm`, and the
    project's own `SW_Push_DPDT_Angled_E-Switch_LC2259`, drawn from
    E-Switch drawing P020100 (frame-leg holes on both diagonals, since
    the drawing doesn't say which one the legs use), and `Converter_DCDC_Murata_OKX-T5_SIP5`, drawn from
    the recommended footprint in Murata's data sheet), BOM.
  - Board: the power corner is laid out (old USB-C, F1, R1, R2, K1, D7,
    D8, SW2 and C41 parts and tracks removed; SW1 on its corrected
    footprint; jack J13 on the back edge with "12 V DC / CENTER +" on the
    silk; U43 standing on the slot 4 side; TP3 moved to (72, 70); SW2's
    plunger 45 mm from the back edge, 3 mm past the case's left wall;
    slot 4 kept).  The new pads have teardrops.  Design rule check is
    clean in the corner.
  - Not done: the J7 and X1 footprint fixes, placing TP4, TP5, R65 and R66,
    and the 160-read line mode nets on the board.  The case: the back
    wall's USB-C opening becomes a round one for the jack, and the left
    wall's reset hole moves from 37.75 to 45 mm from the back edge and
    to the new plunger height (3.7 mm over the board).  BRINGUP.md is still the rev A guide.
  - To check before ordering: the PJ-102AH's 2.0 mm pin and 5 A rating
    are from memory, not read from its datasheet; the plug size above
    follows from the jack's pin.  The module's lifecycle status is not
    confirmed (Mouser had 1,279 and Digi-Key about 2,000 on 2026-12-05).
    The board's capacitance on +5V (about 700 uF, all electrolytic) is
    under the module's 3000 uF limit for capacitors of 10 mohm ESR or more.
- JP2 removed (Justin, 2026-12-07): the RUN-to-+5 V bring-up jumper was
  never used (bring-up never puts its shunt on, and a boot card in slot 1
  drives RUN itself).  Gone from the power sheet, the board (with its
  12 mm RUN stub track) and the BOM; JP1 and R4 stay.  Main board BOM
  $208.94.
- Cartridge slot J8 and expansion slots J9-J12 (found on the first
  build, 2026-12-08): the Molex 87715-9106 does not fit the rev A
  footprint.  The footprint had been drawn from the general PCIe
  pattern, not from Molex's drawing SD-87715-207: pin rows 1.0 and
  2.9 mm from the axis (the part: 1.25 and 3.25 mm), odd contacts in
  the outer rows (the part: odd inner, even outer), and 1.6 mm peg
  holes at the two ends (the part: two 2.15 mm pegs, 2.35 mm holes, one
  in the key gap 1.65 mm past contact 11 and one 1.8 mm past contact
  32).  The pins cannot be bent to fit, so a rev A board cannot take
  the connector directly.  Both library footprints
  (`Molex_87715-9106_PCIe_x4_Vertical`, `Molex_87715-9106_Expansion_Slot`)
  and their 3D models are redrawn from the drawing, 0.70 mm holes; pad
  names, contact 1 position and the shell keepouts are unchanged.  The
  board file is not yet changed: Update Footprints from Library for J8
  and J9-J12, then every one of their tracks has to be rerouted to the
  moved holes, and nothing may cross the new peg hole in each key gap.
  The cartridge's own edge fingers are not affected.
- PS/2 socket J5 (found by checking the footprint against Kycon's
  drawing KMDGX-6S/6S-S4N rev B10, 2026-12-08, before the part was
  fitted): the rev A footprint does not match the part.  It had no
  source.  Rev A has the pin rows 4.6, 6.6, 9.6 and 11.6 mm behind the
  front face (the part: 8.50 and 11.00 mm for the lower socket, 15.50
  and 18.00 mm for the upper), 0.9 mm pin holes (the part: 1.10 mm),
  shield holes 2.0 mm at 3.0 and 10.0 mm (the part: 2.30 mm at 5.50 and
  15.50 mm), one hole on the axis at 7.6 mm (the part: 4.70 mm), a body
  13 mm deep (the part: 20.0 mm), and the clock and power pins in each
  other's places.  A rev A board cannot take the connector directly.
  The library footprint `PS2_Kycon_KMDGX-6S-6S-S4N` and its 3D model
  are redrawn from the drawing; pad names are unchanged (A = upper
  socket = mouse, B = lower socket = keyboard; Kycon's own drawing
  calls the lower socket A).  The board file is not yet changed: Update
  Footprints from Library for J5, give it the 7 mm more depth, and
  reroute its tracks.
- Audio jack J6: footprint checked against Tensility's drawing 54-00174
  rev A on 2026-12-08, no change needed.
- Rev B power parts checked against the makers' data sheets on
  2026-12-08: barrel jack J13 (Same Sky PJ-102AH data sheet rev 1.05,
  "Recommended PCB Layout, Top View") and the 5 V module U43 (Murata
  MDC_OKX-T/5-D12 Series.A03, "Recommended footprint (viewed from
  top)") match their footprints, no change.  Reset button SW2 (E-Switch
  LC series catalog page, LC 2255 "P.C. MOUNTING"): hole positions
  match; holes widened from 1.2 to the 1.30 mm the page asks for.  The
  board file still has the 1.2 mm holes: Update Footprints from Library
  for SW2.
- Reset button SW2 changed to the E-Switch LC2259OANP (2026-12-10):
  the LC2255OANP went out of stock at Digi-Key with a 14 week lead
  time.  The LC2259OANP is the same two-pole momentary right-angle
  button (0.3 A 30 V) but does not fit the LC2255's holes.  New library
  footprint `SW_Push_DPDT_Angled_E-Switch_LC2259` and 3D model, drawn
  from E-Switch drawing P020100 rev C ("Recommend P.C.B. holes"): six
  0.9 mm contact holes at 2.5 mm pitch in two rows 2.5 mm apart, and
  1.35 mm frame-leg holes 4.2 mm apart across and 11.4 mm apart along
  (on both diagonals, since the drawing does not say which one the legs
  use).  The body is 12.0 x 6.6 mm and 8.3 mm tall; the plunger reaches
  10.0 mm past it (the LC2255: 13.0 mm) on an axis 3.7 mm over the
  board.  The old footprint and model are removed.  Schematic, BOM and
  board are changed: on the board SW2 sits 3 mm nearer the left edge
  (its front face 4.5 mm in), so the plunger tip is where it was, 5.5 mm
  outside the board and 45 mm from the back edge; its two tracks are
  rerouted and the "Reset" and R64 labels moved.  Design rule check: no
  new items.  Main board BOM $208.90.  The paragraph above about the
  LC2255's holes no longer applies.
- SD socket J4: footprint (KiCad's own for the Hirose DM1AA-SF-PEJ(82))
  checked against Hirose drawing EDC3-153736-02 sheet 1, "PCB layout
  (Mounting side)", on 2026-12-08.  The two 1.3 mm holes, the nine
  contact pads and the four shell pads agree.  The three switch pads
  (card detect, write protect, common) were 0.5 mm nearer the socket
  than the drawing has them; moved out to the drawing's position in the
  library.  The board file is not yet changed: Update Footprints from
  Library for J4.
- SNES sockets J2 and J3 (found on the first build, 2026-12-17): the
  library footprint `SNES_Pad_Socket_Horizontal` and its 3D model now
  have the flat end's pins 1-4 at +x and the round end's pins 5-7 at -x
  (rev A had them the other way round), so the socket sits on top of the
  board.  Pitch, gap, hole size and the row's distance from the edge are
  unchanged, and so are the pad names.  There is no maker's drawing for
  this replacement part: the pins were measured on the part, which end
  is which comes from the rev A fit and from photos of the part, and
  pin 1 (+5 V) at the flat end is the usual SNES numbering, not checked
  on the part.  The board file is not yet changed: Update Footprints
  from Library for J2 and J3, then reroute their seven tracks each to
  the moved pads (the sockets themselves stay where they are).
- Planned, not yet in the schematic or on the board (Justin, 2026-12-07):
  the eight data bus series resistors R5-R12 (47 ohm) become two SIP-8
  packs of four isolated resistors each (for example Bourns
  4608X-102-470LF; the isolated kind, each resistor on its own two pins,
  not the bussed kind used for pull-ups).  Chosen for the look of the
  board.  The part number is not yet confirmed active and in stock.
- Line code register U23: open (found 2026-12-07).  The CD74HCT377E
  cannot clock at 25.175 MHz on the rev A board, so rev A boards fit an
  SN74F377AN there, with a weaker row tint ([VIDEO.md](../video/VIDEO.md),
  "Row tint").  What rev B uses is to be decided once the whole rev A
  board works.
- Early clock and clock shape: open (found 2026-12-06, not yet
  in the schematic or on the board).  On the first rev A board CLK_E at
  U11 pin 1 crossed its threshold three times per cycle (it read
  75 MHz), /RAM_OE came out 5 ns wide instead of about 20, and the
  screen was blank from bring-up step 12.  CLK at the far end of the
  506 mm delay track was clean (25.2 MHz, 15 ns edges).
  - Cause, as far as a simple line simulation and the scope agree: the
    delay track ends in the whole CLK network (19 pins and its tracks,
    a few hundred pF), which sends each edge back inverted.  It reaches
    the taps at the oscillator end (U11 pin 1, Sync PLD pin 9) 6.6 ns
    later.  Tried on the board 2026-12-07: 47 ohm in series with a
    capacitor from CLK to GND at U18 changed nothing at U11 pin 1.  In
    the simulation a resistor in series at X1 cleans the taps but
    starves CLK.  So a termination is not the fix, and a tap at the
    oscillator end of a delay track cannot be used as a clock.
  - Wiring U11 pin 1 to CLK did not work either (2026-12-07): CLK has
    15 ns edges and, near NT2, a bump in each low half.  What works on
    the rev A board is in the PLDs alone: memory control revision 11
    (no clock in /RAM_OE and /ROM_OE) and Sync revision 14 (/WE from
    CLK only), at the cost of a few ns of two chips driving the bus at
    some hand-overs and of the /WE hold margin
    ([TIMING.md](../timing/TIMING.md)).
  - Rev B: not decided.  Either keep those two PLD revisions and drop
    the delay track and the CLK_E net, or give the board a clock that
    is square at every chip (a clock buffer, shorter branches) and an
    early clock from its own driver.  The rev B Sync file (revision 13)
    still has the CLK_E term.
  - Kept from 2026-12-07: clock tracks are 0.30 mm on the top or bottom
    layer over an unbroken plane, which is 48 to 50 ohm on PCBWay's
    standard 1.6 mm 4-layer stackup (7628 prepreg, 0.17 to 0.19 mm
    after pressing, dielectric constant 4.74).  The stackup in
    `kicad/placard.kicad_pcb` (0.48 mm to the plane, dielectric
    constant 4.5) is not what the fab builds; set it to that.
