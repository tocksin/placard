# Board releases

Date: 2026-12-04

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
