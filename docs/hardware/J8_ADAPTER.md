# Rev A cartridge slot adapter

**Status: design for review, 2026-12-09. Nothing has been ordered, printed or built.**

The rev A main board's J8 footprint does not take the Molex 87715-9106 connector (see
[RELEASES.md](RELEASES.md)). This adapter puts the connector on a rev A board without loose
hand wiring: a small board carries the connector on the correct footprint, and 64 straight
wires join it to the holes the main board already has.

It is only for rev A boards. Rev B has the corrected footprint.

![How the adapter goes together](images/j8_adapter_assembly.png)

## The parts

| Part | What it is | Files |
|---|---|---|
| Adapter board | 41.5 x 20.1 mm, 2 layers, 1.6 mm | `kicad/j8_adapter_2layer/` (schematic, board, footprint, symbol) |
| Printed spacer | 41.5 x 20.1 x 4 mm | made by `src/scripts/gen_j8_adapter_spacer.py` |
| Connector | Molex 87715-9106, the one in the main board's parts list | |
| Pins | 64 x Mill-Max 3128-1-00-15-00-00-08-0 (0.51 mm round, 1.17 mm shoulder, 2.54 mm and 6.35 mm ends) | spacer version `j8_adapter_spacer_pins` |
| or wires | 64 pieces of 0.5 mm (24 AWG) tinned copper wire, about 12 mm each | spacer versions `j8_adapter_spacer`, `j8_adapter_spacer_holes` |

The board and its schematic are written by `src/scripts/gen_kicad_j8_adapter.py` (run it with
KiCad 9's python). The same contact of the connector goes to the same contact of the main
board, all 64 of them, so the adapter also fits an expansion slot (J9 to J12), which has the
same wrong footprint.

## Why the connector is 10 mm to one side

The right and the wrong hole patterns cannot share one piece of board: laid over each other
they make a full 1.0 mm grid of holes with no room for pads. So the connector sits 10 mm from
the main board's holes, toward the B side, and 5.6 mm higher (the spacer plus the adapter
board). A cartridge therefore stands 10 mm back and 5.6 mm higher than it will on rev B. That
is fine on the bench and does not line up with the case.

## The board

![Adapter board copper](images/j8_adapter_copper.png)

- The B-side contacts run on the top layer and the A-side contacts on the bottom layer. One
  pattern repeats every 2 mm, with two tracks in each gap between holes. No vias.
- Ground is poured on both sides wherever no track runs. Seven of the eight ground contacts
  (1, 11, 21 and 31 on each side) also get their own 0.15 mm track like a signal; B11 has no
  track (its path would cross the key-gap peg hole) and is reached by the pour. The two +5 V
  contacts (A2, B2) are joined on the top layer.
- Tracks are 0.15 mm with 0.15 mm gaps, 0.35 mm from every hole. Each signal is 8.6 to 13.2 mm
  long on the adapter, plus about 7 mm of wire.
- Checks run with KiCad 9.0.8: design rule check 0 errors and 0 warnings, electrical rule
  check 0, schematic and board agree, nothing unconnected.

Sources of the dimensions:

- Connector footprint: the project library footprint, drawn from Molex drawing SD-87715-207
  rev J4.
- Wire hole pattern: J8's pads in the board file at git tag `rev-A` (rows 1.0 and 2.9 mm from
  the axis, odd contacts on the outer rows, 0.65 mm holes, 0.95 mm pads).
- Connector height 11.25 mm max, tails 2.54 +0.25/-0.10 mm, pegs 4.40 +/- 0.20 mm below the
  housing and 2.15 mm across: the same Molex drawing, sheets 1 and 4.

## The spacer

Printed flat with the main-board face on the bed. No supports.

- One through window, 34.6 x 7.3 mm, lets the 64 wires pass with 0.5 mm to spare each side.
- The space under the connector is open, from the board's outer edge to a rib beside the pin
  field, so the main board under it can be reached for modifications. The spacer supports the
  adapter board at the two ends of the connector and along that rib. One blind pocket in the
  end leg clears the connector's end peg.
- One corner is cut away round resistor R13 on the main board.
- The spacer does not hold each wire by itself. Holes or ribs between wires 1 mm apart would
  be far thinner than 1.2 mm, so the holes in the two boards do that job.
- A second version, `j8_adapter_spacer_holes`, has a hole with a guide cone for each wire in
  place of the window, so each wire is steered into the main board's hole. Its walls between
  holes are 0.9 to 1.05 mm, a little under the usual 1.2 mm. Print `wire_hole_test_strip`
  first (holes drawn 0.8 to 1.2 mm, smallest at the cut corner) and set `HOLE_D` in the script
  to the size the wire passes through snugly.
- The pin version, `j8_adapter_spacer_pins`, is for Mill-Max 3128-1 pins (Justin's choice,
  2026-12-09; sizes from Mill-Max's catalog page "Male PCB pins", Active and in stock at
  Digi-Key on that day). Each pin's shoulder sits against the underside of the adapter board
  in a recess 0.7 mm deep over the whole pin field, and each long end passes a hole with a
  guide cone. The short end stands 0.9 mm above the adapter board and the long end 1.3 mm
  below the main board. Mill-Max asks for a 0.61 mm hole at least; the boards' holes are
  drawn 0.65 mm and a finished one has not been measured.
- `j8_adapter_spacer_pins_used` is the pin version with holes only for the 43 contacts that
  carry a net on rev A's J8 (33 signals, 8 grounds, 2 for +5 V). The 21 spare contacts get no
  hole and no pin. A hole with fewer than two holes beside it prints tighter than one in a
  group (six PLA prints on 2026-12-21: grouped holes good, the lone ones closed), so the
  script draws those wider: 1.4 mm with no hole within 2.2 mm (B12, B27, B31) and 1.3 mm
  with one (A11, B16, B21). Printed in PLA on 2026-12-22: every one of the
  43 holes took its pin, and the pins dropped into the adapter and the main board.
- Material: PETG is the suggestion, for the heat of soldering next to it (not tested).

Print checks (results in the delivery folder): watertight, no overhangs, no islands, no narrow
gaps, fit check against the wires, tails, pegs and R13. There are no fasteners.

## Assembly

1. Solder the connector to the adapter board. Trim nothing: the tails and pegs fit the spacer.
2. Lay the spacer on the main board over J8, the pocket side up and the cut corner over R13.
3. Lay the adapter board on the spacer, connector up, the A1 marks at the same end as J8's
   contact 1.
4. Push one wire through each corner hole of the wire pattern, down through the main board.
   The three parts are now lined up. Solder those four on top.
5. Push in the other 60 wires and solder them on top of the adapter board.
6. Turn the board over, solder all 64 under the main board, and trim them.
7. Trim the wires on top of the adapter nearly flush. A cartridge in its printed shell reaches
   over these joints.

With pins and `j8_adapter_spacer_pins`:

1. Solder the connector to the adapter board.
2. Lay the adapter board upside down, resting on the connector. Drop a pin, short end down,
   into each of the 64 holes of the wire pattern. Each stands on its shoulder.
3. Lower the spacer over the pins, recess side down. The cones steer each pin into its hole.
   The shoulders are now held between the board and the spacer.
4. Hold the two together, turn them over, and solder the 64 short ends on top of the adapter.
5. Set the long ends into J8's holes on the main board, the cut corner over R13, and solder
   them underneath.

The spacer is the only loose part. Once the first wires are in it cannot move: the wires pass
through it and the connector's end peg stands in its pocket.

## Why two layers

The board was first drawn with four layers, the inner two as ground planes. The signal tracks
were already all on the top and bottom with no vias, so the board was redone on two layers and
the four-layer project was removed (2026-12-11). What was given up is the solid ground plane
under every signal. The tracks are 9 to 13 mm long, which is short next to the main board's own
tracks, so this is expected to matter little, but it has not been measured.

## Checked against JLCPCB

Limits from JLCPCB's capabilities page (jlcpcb.com/capabilities/pcb-capabilities, read
2026-12-09), 1 oz copper:

| Item | Board | JLCPCB, two layers |
|---|---|---|
| Track width and gap | 0.15 / 0.15 mm | 0.10 / 0.10 |
| Ring round a plated hole | 0.25 mm | 0.18 least, 0.25 recommended |
| Plated hole to track | 0.35 mm or more | 0.28 least, 0.35 recommended |
| Unplated hole to track | 0.35 mm or more | 0.20 |
| Copper to board edge | 1.0 mm pours, 1.3 mm pads | 0.20 |
| Plated hole size | 0.65 and 0.70 mm | 0.15 to 6.3, tolerance +0.13 / -0.08 |
| Silkscreen text | 1.2 mm high, 0.18 line | 1.0 high, 0.15 line |

The ring was 0.15 mm at first (rev A's pad size), which is under JLCPCB's two-layer minimum.
It is now their recommended 0.25 mm, and every hole is their recommended 0.35 mm from the
nearest track; the turns in the tracks were moved 0.05 mm to make room. With JLCPCB's hole
tolerance the 0.65 mm pin holes finish between 0.57 and 0.78 mm; the pin is 0.51 +/- 0.05 mm.

## What is not known yet

- Whether cartridge read timing has margin for the extra 15 to 20 mm of path. Video read
  timing on rev A is already tight. A cartridge that works through the adapter is a real
  result; one that fails does not prove the same fault on rev B.
- Whether a 0.5 mm wire or pin drops through the 0.65 mm holes easily. The first few will
  show it.
- The printed size of the spacer's pin holes (drawn 1.1 mm; a first PLA print drawn 1.0 mm came out about 0.6 mm with 3 or 4 of 64 holes closed). Print `wire_hole_test_strip` and
  try a pin first.
- The printed spacer's fit. It has not been printed.
- The cartridge shell: with the cartridge 5.6 mm higher, the shell should clear R13 and the
  wire joints if they are trimmed, but this has not been checked against the shell model.
- +5 V reaches the cartridge through two 0.15 mm tracks about 10 mm long, about 0.02 ohm
  together by calculation. A cartridge's current was not measured.
