#!/usr/bin/env python3
"""
gen_kicad_connectors.py - make the main board's connector and switch
footprints that KiCad's libraries do not have, in kicad/lib/placard.pretty/.

    python3 gen_kicad_connectors.py

PRELIMINARY: these footprints are drawn from typical dimensions for each
part family, not from the manufacturers' drawings, so the board outline
and placement (gen_kicad_pcb.py) can be worked out.  Each one's body
outline (F.Fab), courtyard and pad numbers are right for planning; check
the hole positions and sizes against the datasheet before ordering boards.

Orientation: an edge connector's opening faces up (-y), so at rotation 0
it sits on the back edge (the top of the layout drawing) with its front
face on the line y = 0 of the footprint.  The slots stand up (+z) and
have no edge.

| Footprint | Part | Pads (as the symbol) |
|---|---|---|
| Molex_87715-9106_PCIe_x4_Vertical | cartridge slot J8 (+ cartridge shell keepout) | A1-A32, B1-B32, 1.0 mm, key after 11 |
| Molex_87715-9106_Expansion_Slot | expansion slots J9-J12: the cartridge's connector, offset 7.63 mm so the card keepout stays where the 2 x 20 slot had it (+ card shell keepout) | A1-A32, B1-B32, 1.0 mm, key after 11 |
| PS2_Kycon_KMDGX-6S-6S-S4N | stacked PS/2 J5 (pads from Kycon's drawing rev B10) | A1-A6 (upper socket), B1-B6 (lower socket), SH |
| SNES_Pad_Socket_Horizontal | SNES pad ports J2, J3 (pins measured: 4 + 3, 4 mm, 6.5 mm gap; flat end 1-4 at +x) | 1-7 |
| SW_Toggle_CIT_ANT11TFHQE | power switch SW1 (pads from CIT's ANT catalog, option H; ON/OFF on the silkscreen) | 1 on throw, 2 common, 3 unused throw, MP bracket legs |
| DSUB-15-HD_Female_Horizontal_Assmann_A-HDF15A-KG | VGA J7 (pads from Assmann's drawing ASS 4897 CO; rows 2.54 mm apart) | 1-15, 0 the two board locks |
| Jack_3.5mm_Tensility_54-00174_Horizontal | audio line out jack J6 | T (two legs), R1, R2, S |
| USB_C_Receptacle_GCT_USB4125_6P_HandSolder | USB-C power J13 | A5 A9 A12 B5 B9 B12, S1 |
| SW_Push_DPDT_Angled_E-Switch_LC2259 | rev B reset button SW2 (E-Switch LC2259OANP, right angle, two poles; plunger out the board's left edge) | 1-3 pole A, 4-6 pole B as the maker's drawing (P020100); pressed closes 1-2 and 4-5; MP frame legs (both diagonals) |
| Relay_SPDT_CIT_J107 | reset relay K1 (Omron G5LE-1 DC5 now; drawn for the CIT J107 first, same pads) | 1 COM, 2/5 coil, 3 NO, 4 NC (as the G5LE) |

Copies of KiCad's own footprints, unchanged but for the 3D model path (and,
for J4, the silk stopped inside the board edge where it overhangs it):
SD_Hirose_DM1AA_SF_PEJ82 (J4; its pads renamed to the SD_Card symbol's pins: SW 10,
WP 11, shield SH 12 front / 13 back, CP left without a pin), Fuse_Bourns_MF-RG300 (F1),
SW_Tactile_SPST_Angled_PTS645Vx58-2LFS (SW2).

3D models: every footprint here names its model as
${KIPRJMOD}/lib/placard.3dshapes/<footprint>.step, in the repo, so the main
board shows them whatever KiCad version or 3D library is installed.
gen_kicad_3d_models.py makes them (generated from the drawings, or copies of
KiCad's own models); run it after this script.

The USB-C footprint is KiCad's own GCT USB4125 one (true to GCT's drawing)
with its six SMD pads lengthened 1.5 mm out the back of the body, so a
soldering iron has room to touch each pad beside the contact.

The two card slots' courtyards are the keepout of the shell that encloses
the card (shell_box(), from the constants above it), so DRC's courtyard
check keeps other parts and neighbouring shells out; the same box is drawn
on User.Eco1 with a label.

Silkscreen: the body outline in silk is cut back around the pads and holes
(SILK_PAD_GAP) and stops SILK_EDGE_GAP inside the board edge on an edge
connector, so DRC's silk-over-mask and silk-to-edge checks pass.

Date: 2026-12-17
"""

import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "kicad", "lib", "placard.pretty"))
STOCK = os.environ.get("KICAD7_FOOTPRINT_DIR", "/usr/share/kicad/footprints")
# 3D models live in the repo (kicad/lib/placard.3dshapes, made by gen_kicad_3d_models.py)
# so the board shows them whatever KiCad version or 3D library path is installed
MODELS = "${KIPRJMOD}/lib/placard.3dshapes"


def model(name):
    """The footprint's 3D model: kicad/lib/placard.3dshapes/<name>.step, drawn in
    the footprint's own coordinates, so no offset or rotation."""
    return ('  (model "%s/%s.step"\n    (offset (xyz 0 0 0))\n    (scale (xyz 1 1 1))\n'
            '    (rotate (xyz 0 0 0))\n  )\n' % (MODELS, name))


def f(v):
    return ("%.4f" % v).rstrip("0").rstrip(".")


def line(x1, y1, x2, y2, layer, w):
    return '  (fp_line (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (layer "%s"))\n' % (
        f(x1), f(y1), f(x2), f(y2), f(w), layer)


def rect(x0, y0, x1, y1, layer, w):
    return (line(x0, y0, x1, y0, layer, w) + line(x1, y0, x1, y1, layer, w) +
            line(x1, y1, x0, y1, layer, w) + line(x0, y1, x0, y0, layer, w))


def hole(x, y, d):
    return ('  (pad "" np_thru_hole circle (at %s %s) (size %s %s) (drill %s) (layers "*.Cu" "*.Mask"))\n'
            % (f(x), f(y), f(d), f(d), f(d)))


def pad(num, x, y, size, drill, shape=None):
    shape = shape or ("rect" if num in ("1", "A1") else "circle")
    return ('  (pad "%s" thru_hole %s (at %s %s) (size %s %s) (drill %s) (layers "*.Cu" "*.Mask"))\n'
            % (num, shape, f(x), f(y), f(size), f(size), f(drill)))


# Silkscreen is kept off the pads and holes and inside the board edge: each silk
# line is cut back to SILK_PAD_GAP from any pad or hole (stroke edge to copper
# or hole edge) and, on an edge connector, to SILK_EDGE_GAP inside the board
# edge; leftover pieces shorter than SILK_MIN_LEN are dropped.
SILK_PAD_GAP = 0.2
SILK_EDGE_GAP = 0.2
SILK_MIN_LEN = 0.25


def keepouts(items):
    """Pads and holes in footprint text -> circles (x, y, r) and boxes (x0, y0, x1, y1).
    Generated pads are never rotated."""
    circ, boxes = [], []
    for m in re.finditer(r'\(pad "[^"]*" \w+ (\w+) \(at (\S+) (\S+)\) \(size (\S+) (\S+)\)', items):
        shape, x, y, w, h = m.group(1), *map(float, m.groups()[1:])
        if shape == "circle":
            circ.append((x, y, w / 2))
        elif shape == "oval":
            r = min(w, h) / 2
            dx, dy = (w / 2 - r, 0) if w > h else (0, h / 2 - r)
            circ += [(x - dx, y - dy, r), (x + dx, y + dy, r)]
            boxes.append((x - dx - (r if dy else 0), y - dy - (r if dx else 0),
                          x + dx + (r if dy else 0), y + dy + (r if dx else 0)))
        else:
            boxes.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))
    return circ, boxes


def silk_line(x1, y1, x2, y2, w, items, edge=None):
    """An axis-aligned F.SilkS line, cut back from the pads and holes in items
    (and from the board edge at y = edge), as fp_lines."""
    vert = x1 == x2
    a, b = (y1, y2) if vert else (x1, x2)
    c = x1 if vert else y1                  # the fixed coordinate
    lo, hi = min(a, b), max(a, b)
    d = w / 2 + SILK_PAD_GAP
    cuts = []
    circ, boxes = keepouts(items)
    for x, y, r in circ:
        along, across = (y, x) if vert else (x, y)
        if abs(c - across) < r + d:
            h = ((r + d) ** 2 - (c - across) ** 2) ** 0.5
            cuts.append((along - h, along + h))
    for bx0, by0, bx1, by1 in boxes:
        (s0, s1), (t0, t1) = ((by0, by1), (bx0, bx1)) if vert else ((bx0, bx1), (by0, by1))
        if t0 - d < c < t1 + d:
            cuts.append((s0 - d, s1 + d))
    if edge is not None:
        e = edge + SILK_EDGE_GAP + w / 2
        if vert:
            cuts.append((-1e9, e))
        elif c < e:
            return ""
    keep = [(lo, hi)]
    for c0, c1 in cuts:
        keep = [p for k0, k1 in keep for p in ((k0, min(k1, c0)), (max(k0, c1), k1)) if p[1] > p[0]]
    if a > b:                               # keep the line's own direction
        keep = [(k1, k0) for k0, k1 in reversed(keep)]
    s = ""
    for k0, k1 in keep:
        if abs(k1 - k0) >= SILK_MIN_LEN:
            s += line(x1, k0, x1, k1, "F.SilkS", w) if vert else line(k0, y1, k1, y1, "F.SilkS", w)
    return s


def silk_rect(x0, y0, x1, y1, w, items, edge=None):
    return "".join(silk_line(*p, w, items, edge) for p in
                   ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)))


def text(kind, val, x, y, layer, size=1.0, hide=False, angle=0):
    return ('  (fp_text %s "%s" (at %s %s%s) (layer "%s")%s\n    (effects (font (size %s %s) (thickness %s)))\n  )\n'
            % (kind, val, f(x), f(y), " %s" % f(angle) if angle else "", layer, " hide" if hide else "",
               f(size), f(size), f(size * 0.15)))


def footprint(name, descr, body, pads, edge=None, extra="", crtyd=None, checked=False):
    """body = (x0, y0, x1, y1) of the part on the board (F.Fab, silk, courtyard).
    edge = y of the front face for an edge connector (drawn on Dwgs.User).
    crtyd = (x0, y0, x1, y1) of a courtyard larger than the body (a card's shell).
    checked = the pads are from the manufacturer's drawing, so no PRELIMINARY note."""
    x0, y0, x1, y1 = body
    s = '(footprint "%s" (version 20221018) (generator pcbnew)\n  (layer "F.Cu")\n' % name
    s += '  (descr "%s (Placard, gen_kicad_connectors.py%s)")\n' % (
        descr, "" if checked else "; PRELIMINARY, check the datasheet")
    s += '  (tags "%s")\n  (attr through_hole)\n' % name.replace("_", " ")
    s += text("reference", "REF**", (x0 + x1) / 2, y1 + 1.5, "F.SilkS")
    s += text("value", name, (x0 + x1) / 2, y1 + 3.0, "F.Fab")
    s += text("user", "${REFERENCE}", (x0 + x1) / 2, (y0 + y1) / 2, "F.Fab", size=2.0)
    s += rect(x0, y0, x1, y1, "F.Fab", 0.1)
    s += silk_rect(x0 - 0.12, y0 - 0.12, x1 + 0.12, y1 + 0.12, 0.12, extra + "".join(pads), edge)
    s += rect(*(crtyd or (x0 - 0.5, y0 - 0.5, x1 + 0.5, y1 + 0.5)), "F.CrtYd", 0.05)
    if edge is not None:
        s += line(x0 - 2, edge, x1 + 2, edge, "Dwgs.User", 0.1)
        s += text("user", "PCB edge", (x0 + x1) / 2, edge + 1.2, "Dwgs.User", size=0.8)
    s += extra + "".join(pads) + model(name) + ")\n"
    with open(os.path.join(OUT, name + ".kicad_mod"), "w", newline="\n") as fh:
        fh.write(s)
    print("wrote", name)


# Shell keepouts (EXPANSION.md "Shell keepouts").  Cartridges and expansion
# cards are enclosed in shells whose edges come down to the main board, so
# nothing else may stand inside a shell's outline.  Across the slot (y, mm
# from the card's mid-plane, +y = side A, the card's component side):
CARD_PCB = 1.6               # card thickness (both slots take 1.57 mm)
CARD_PARTS = 9.2             # socketed 28-pin DIP, the tallest part: socket seat 4.3 + PDIP 4.83 max (AT28C256 28P6)
EXP_PARTS = 12.55            # expansion card: a right-angle VGA (DE-15) at its outer end, flange 12.55 mm from the card face
CARD_LEADS = 2.0             # trimmed through-hole leads on side B
SHELL_AIR = 0.5              # gap inside the shell, each side (1.0 over the chips)
SHELL_WALL = 2.0             # shell wall (2 mm printed or moulded)
MARGIN = 1.0                 # shell placement tolerance on the main board
CART_W = 39.0                # cartridge card width = the J8 body (39 mm): chips lie horizontally (gen_kicad_cart_pcb.py)
EXP_W = 72.0                 # expansion card width (Justin, 2026-10-30: kept from the 2 x 20 slot, room for chips)
EXP_OFS = 24.13 - 16.5       # the Molex contacts from the footprint origin: the card's centre stays at x 24.13,
                             # where the 2 x 20 slot (2026-10-22 to 10-30) had it, so J9-J12 need not move


def shell_box(mid, card_w, slot_half, parts=CARD_PARTS):
    """Outline of the shell around a vertical card slot, plus MARGIN: the slot's
    courtyard, so KiCad's courtyard check keeps every other part, and the
    neighbouring slots' shells, out of it (tracks, vias and pours may run under
    the shell).  mid = x of the card's centre, slot_half = half the slot body's
    width (the shell's skirt goes round it), parts = tallest part on side A."""
    ya = CARD_PCB / 2 + parts + 2 * SHELL_AIR + SHELL_WALL + MARGIN
    yb = max(CARD_PCB / 2 + CARD_LEADS, slot_half) + SHELL_AIR + SHELL_WALL + MARGIN
    hx = card_w / 2 + SHELL_AIR + SHELL_WALL + MARGIN
    return mid - hx, -yb, mid + hx, ya


def shell_drawing(box, label):
    """The shell keepout drawn on User.Eco1 (beside the puller room boxes), with a label."""
    x0, y0, x1, y1 = box
    return (rect(x0, y0, x1, y1, "Eco1.User", 0.15) +
            text("user", "%s shell keepout (side A parts this way)" % label, (x0 + x1) / 2, y1 - 1.5,
                 "Eco1.User", size=1.2))


# Molex 87715-9106 hole pattern, from Molex sales drawing SD-87715-207 sheet 2 (2026-12-08; the
# rev A footprint was drawn from the general PCIe pattern and did not fit the part: rows at
# 1.0 / 2.9 mm, odd contacts outer, 1.6 mm pegs at the ends).  Contacts at 1.0 mm, A1 at x = 0,
# A11 at 10, A12 at 13.  ODD contacts are in the inner rows, 1.25 mm from the axis, EVEN in the
# outer rows, 3.25 mm.  Holes 0.70 mm.  Two 2.15 mm pegs on the axis, 2.35 mm holes: in the key
# gap 1.65 mm past contact 11, and 23.15 mm further on (1.8 mm past contact 32).  The housing
# is 39 mm long, 14.5 mm from its contact 1 end to the key.
SLOT_INNER, SLOT_OUTER = 1.25, 3.25
SLOT_DRILL, SLOT_PAD = 0.70, 1.0
SLOT_PEGS = (11.65, 34.80)
SLOT_PEG_DRILL = 2.35
SLOT_BODY = (11.65 - 14.5, 11.65 - 14.5 + 39.0)


def slot_pads(ofs=0.0):
    pads = []
    for n in range(1, 33):
        x = ofs + (n - 1 if n <= 11 else n + 1)
        y = SLOT_INNER if n % 2 else SLOT_OUTER
        pads.append(pad("B%d" % n, x, -y, SLOT_PAD, SLOT_DRILL))
        pads.append(pad("A%d" % n, x, y, SLOT_PAD, SLOT_DRILL))
    pegs = "".join(hole(ofs + x, 0, SLOT_PEG_DRILL) for x in SLOT_PEGS)
    return pads, pegs


def cart_slot():
    # PCIe x4 vertical through-hole: 32 contacts a side at 1.0 mm, key between 11 and 12, 39 mm body.
    pads, extra = slot_pads()
    box = shell_box(16.5, CART_W, 3.75)      # card centred on the contacts; body 7.5 mm wide
    extra += shell_drawing(box, "cartridge")
    footprint("Molex_87715-9106_PCIe_x4_Vertical",
              "Molex 87715-9106 card edge slot, PCIe x4 style, 64 contacts, 1.0 mm, vertical, through hole "
              "(hole pattern from Molex SD-87715-207)",
              (SLOT_BODY[0], -3.75, SLOT_BODY[1], 3.75), pads, extra=extra, crtyd=box, checked=True)


def card_edge():
    # The cartridge's own fingers, the mate of J8: KiCad's Connector_PCBEdge:BUS_PCIexpress_x4
    # contact pattern (1.0 mm, key between 11 and 12, A1 and B31 short), but with the A row on
    # F.Cu: the cartridge's parts are on side A, the side J8's A row faces (shell keepout).
    # No Edge.Cuts here: gen_kicad_cart_pcb.py draws the whole card outline, tab and key included.
    # Origin = contact 1, card edge at y = +3.45 (KiCad's card), the card body toward -y.
    name = "Card_Edge_87715-9106"
    s = '(footprint "%s" (version 20221018) (generator pcbnew)\n  (layer "F.Cu")\n' % name
    s += ('  (descr "Cartridge card edge fingers for Molex 87715-9106 (PCIe x4 style), 64 contacts, 1.0 mm, '
          '1.57 mm card, A row on F.Cu (Placard, gen_kicad_connectors.py, from KiCad BUS_PCIexpress_x4)")\n')
    s += '  (tags "card edge fingers PCIe x4")\n  (attr exclude_from_pos_files exclude_from_bom)\n'
    s += text("reference", "REF**", 16.5, -4.0, "F.SilkS", hide=True)
    s += text("value", name, 16.5, -6.0, "F.Fab")
    s += text("user", "A row (side A, parts) on F.Cu, B row on B.Cu; edge at y = 3.45", 16.5, -4.0, "Cmts.User", size=0.5)
    s += text("user", "key", 11.5, -1.0, "F.Fab", size=0.8)
    s += rect(-0.65, -2.4, 33.65, 3.45, "F.CrtYd", 0.05)
    for n in range(1, 33):
        x = n - 1 if n <= 11 else n + 1
        for row, layers in (("A", '"F.Cu" "F.Mask"'), ("B", '"B.Cu" "B.Mask"')):
            short = (row, n) in (("A", 1), ("B", 31))
            y, h = (-0.55, 3.2) if short else (0.0, 4.3)
            s += ('  (pad "%s%d" connect rect (at %s %s) (size 0.7 %s) (layers %s))\n'
                  % (row, n, f(x), f(y), f(h), layers))
    s += ")\n"
    with open(os.path.join(OUT, name + ".kicad_mod"), "w", newline="\n") as fh:
        fh.write(s)
    print("wrote", name)


def exp_slot():
    # Expansion slot (2026-10-30): the cartridge's Molex 87715-9106 (slot_pads()), shifted by
    # EXP_OFS so the 72 mm card and its shell keepout stay where the 2 x 20 slot's were
    pads, extra = slot_pads(EXP_OFS)
    box = shell_box(EXP_OFS + 16.5, EXP_W, 3.75, EXP_PARTS)
    extra += shell_drawing(box, "expansion card")
    footprint("Molex_87715-9106_Expansion_Slot",
              "Expansion slot: Molex 87715-9106 card edge slot, PCIe x4 style, 64 contacts, 1.0 mm, vertical, "
              "through hole, offset for the expansion card keepout (hole pattern from Molex SD-87715-207)",
              (EXP_OFS + SLOT_BODY[0], -3.75, EXP_OFS + SLOT_BODY[1], 3.75), pads, extra=extra, crtyd=box, checked=True)


def slot(num, x, y, w, h):
    """A plated slot w x h (mm), pad 0.6 mm larger all round."""
    return ('  (pad "%s" thru_hole oval (at %s %s) (size %s %s) (drill oval %s %s) (layers "*.Cu" "*.Mask"))\n'
            % (num, f(x), f(y), f(w + 0.6), f(h + 0.6), f(w), f(h)))


def audio_jack():
    # Tensility 54-00174, 4-pole (TRRS) 3.5 mm jack, right angle, from its drawing (rev A, 2020-05-07;
    # "P.C.B Layout", checked again against the drawing 2026-12-08, taken as seen from the top):
    # body 6.6 x 12.3 mm behind the face, 1.5 x 0.8 mm slots, two 1.2 mm pegs on the axis.
    # Drawing pins: 4 tip (two legs), 3 ring 1, 2 ring 2, 1 sleeve; here named as the symbol.
    pads = [slot("T", -3.3, 3.5, 0.8, 1.5), slot("T", 3.3, 3.5, 0.8, 1.5),
            slot("R1", -2.85, 11.5, 0.8, 1.5), slot("R2", 2.85, 11.5, 0.8, 1.5),
            slot("S", 0.0, 12.3, 1.5, 0.8)]
    extra = hole(0.0, 2.0, 1.2) + hole(0.0, 9.0, 1.2)
    footprint("Jack_3.5mm_Tensility_54-00174_Horizontal",
              "Tensility 54-00174 3.5 mm TRRS jack, right angle, through hole, opening over the edge; "
              "pads from Tensility's drawing 54-00174 rev A",
              (-3.3, -2.5, 3.3, 12.9), pads, edge=0.0, extra=extra, checked=True)


def ps2_stacked():
    # Kycon KMDGX-6S/6S-S4N, stacked dual mini-DIN 6, right angle, from Kycon's drawing
    # KMDGX-6S/6S-S4N rev B10 ("Recommended PCB Layout (Bottom View)", read 2026-12-08), mirrored
    # here to the top view.  From the front face: lower socket rows at 8.50 and 11.00 mm, upper
    # socket rows at 15.50 and 18.00 mm; pins 2.60 and 6.80 mm apart; 12 holes 1.10 mm; five
    # 2.30 mm holes: four shield legs 13.50 mm apart at 5.50 and 15.50 mm and one on the axis
    # at 4.70 mm.  Body 14.0 wide, 20.0 deep, 28.3 high; socket axes 6.5 and 21.7 mm above the
    # board.  Kycon numbers the contacts 1 2 3 5 6 8 and calls the LOWER socket A; the pads
    # here keep the project's names: A = upper socket (mouse), B = lower (keyboard), numbered
    # 1-6 as a mini-DIN 6 (Kycon 5 = 4, 6 = 5, 8 = 6; that numbering is the usual one for the
    # 6-pin socket and is not on Kycon's drawing).  Not from the drawing: the front face is
    # put on the board edge, and the axis hole is left unplated.
    pads = []
    for port, y0 in (("B", 8.5), ("A", 15.5)):
        for n, x, dy in [(3, -3.4, 0.0), (1, -1.3, 0.0), (2, 1.3, 0.0), (4, 3.4, 0.0),
                         (5, -3.4, 2.5), (6, 3.4, 2.5)]:
            num = "%s%d" % (port, n)
            pads.append(pad(num, x, y0 + dy, 1.7, 1.1, "rect" if num == "A1" else "circle"))
    for x in (-6.75, 6.75):
        pads.append(pad("SH", x, 5.5, 3.3, 2.3, "circle"))
        pads.append(pad("SH", x, 15.5, 3.3, 2.3, "circle"))
    footprint("PS2_Kycon_KMDGX-6S-6S-S4N",
              "Kycon KMDGX-6S/6S-S4N stacked dual mini-DIN 6 (PS/2), right angle, shielded: A upper socket, "
              "B lower socket, pads numbered 1-6 (Kycon's 5, 6, 8 are 4, 5, 6); pads from Kycon's drawing rev B10",
              (-7.0, 0.0, 7.0, 20.0), pads, edge=0.0, extra=hole(0, 4.7, 2.3), checked=True)


# SNES pad port pins, measured by Justin on the part (2026-11-02, no maker's drawing
# exists for this replacement part): two groups, 4 mm apart in a group with 6.5 mm
# from pin 4 to pin 5, 1 mm pins; no locating pegs.
# Which end is which (Justin, first build, 2026-12-17: the rev A footprint took the
# part only upside down; and his photos of the part): with the part on top of the
# board and seen from above with its opening toward you, the round end of the plug
# outline and its 3 pins are on the LEFT and the flat end and its 4 pins on the
# RIGHT.  The footprint's opening is toward -y, so the flat end's pins 1-4 are at +x
# and the round end's pins 5-7 at -x.  Rev A had the two ends swapped.
# NOT VERIFIED on the part: that pin 1 (+5 V) is the outermost pin of the flat end
# (the usual SNES numbering, no drawing to check it against).
SNES_PITCH = 4.0
SNES_GAP = 6.5
SNES_HALF = 21.4        # shell just under 43 mm long (Justin), 16 mm high


def snes_pin_x(n):
    """x of SNES port pin n (1-7), the row centred on the footprint origin: pin 1 at
    +x (flat end), pin 7 at -x (round end)."""
    x0 = (5 * SNES_PITCH + SNES_GAP) / 2
    return x0 - (n - 1) * SNES_PITCH - (SNES_GAP - SNES_PITCH if n > 4 else 0)


def snes():
    # PCB-mount SNES controller port (replacement part), right angle: 7 pins in a row
    # behind the body.  Shell 42.8 mm along the edge (Justin measured just under 43) x
    # 16 mm deep (reference part 42 x 16 x 21 mm including pins; 21 is the height,
    # 16 above the board + 5 of pin below)
    # 1 mm pins (Justin): 1.3 mm drill, 2.0 mm pad (0.35 mm ring)
    pads = [pad(str(n), snes_pin_x(n), 14.0, 2.0, 1.3) for n in range(1, 8)]
    extra = text("user", "ROUND END", -15.0, 9.0, "F.Fab", size=0.8)
    extra += text("user", "FLAT END", 15.0, 9.0, "F.Fab", size=0.8)
    footprint("SNES_Pad_Socket_Horizontal",
              "SNES controller port, PCB mount, right angle, 7 pins (4 + 3, 4 mm pitch, 6.5 mm gap), "
              "flat end pins 1-4 at +x, round end pins 5-7 at -x; pins measured on the part, "
              "no maker's drawing; pin 1 at the flat end is the usual numbering, not verified",
              (-SNES_HALF, -0.5, SNES_HALF, 15.5), pads, edge=0.0, extra=extra, checked=True)


def toggle():
    # CIT ANT series, terminal option H (horizontal mount, right angle PC pins), single pole,
    # from CIT's ANT catalog (rev C, 2/2024, "Terminal Options"): three terminals in a row at
    # 4.70 mm; the support bracket is the plate on the body's front face, 12.70 mm ahead of the
    # terminal row, with two legs 5.08 mm apart; five 1.85 mm holes.  Body 12.70 mm wide.
    # The first footprint (rev A board) had the legs 7.0 mm ahead of the terminals and 12.7 mm
    # apart, so on rev A the terminals fit and the legs hang 2.7 mm outside the board edge.
    # The legs sit TOGGLE_LEG inside the edge (pad copper 1.1 mm from it), so the bracket plate
    # and the start of the bushing are over the board and the bushing still reaches out past
    # the edge (7.11 mm long, 4.6 mm of it outside).
    # ON/OFF (2026-12-03): the catalog's switch function table gives 2-1 closed with the lever
    # toward terminal 3, and SW1 switches between 1 and 2, so ON is on the terminal 3 side.
    ty = TOGGLE_LEG + 12.7
    pads = [pad(str(n), (n - 2) * 4.7, ty, 2.5, 1.6, "oval" if n != 1 else "rect") for n in (1, 2, 3)]
    pads += [pad("MP", -2.54, TOGGLE_LEG, 2.8, 1.85), pad("MP", 2.54, TOGGLE_LEG, 2.8, 1.85)]
    extra = text("user", "ON", 8.9, 7.5, "F.SilkS", size=1.2, angle=90)
    extra += text("user", "OFF", -8.9, 7.5, "F.SilkS", size=1.2, angle=90)
    footprint("SW_Toggle_CIT_ANT11TFHQE",
              "CIT ANT11TFHQE toggle switch, SPDT, right angle PCB, 1/4-40 bushing over the edge; "
              "pads from CIT's ANT catalog, terminal option H",
              (-7.0, TOGGLE_LEG - 7.11, 7.0, ty + 2.0), pads, edge=0.0, extra=extra, checked=True)


# the power switch's bracket legs, mm inside the board edge
TOGGLE_LEG = 2.5


def vga():
    # Assmann WSW A-HDF 15 A-KG/T (drawing ASS 4897 CO rev 15, "P.C.B layout pattern, 15 position
    # female"): three rows of five 1.0 mm holes at 2.29 mm, the middle row shifted 1.145 mm, rows
    # 2.54 mm apart (the 1.98 mm in the drawing is the row pitch at the mating face, not at the
    # board); two 3.4 mm board-lock holes 24.99 mm apart in line with the middle row, 11.43 mm
    # behind the flange face, so the rows are 8.89, 11.43 and 13.97 mm behind it.  Body 30.81 mm
    # wide; its back end (16.1 mm) is scaled off the drawing.  Seen from above with the flange
    # toward the bottom, pins 1-5 are the back row and the middle row sits to the right, as on
    # KiCad's own DE-15 footprints.
    # The first footprint (rev A board) was KiCad's generic DSUB-15-HD ..._P2.29x1.98mm_EdgePin
    # Offset3.03mm_Housed_MountingHolesOffset4.94mm: rows 1.98 mm apart, 3.2 mm lock holes 4.94 mm
    # from the edge.  On rev A the outer rows need bending 0.56 mm inward and the flange stands
    # 6.49 mm outside the board edge.
    half = VGA_LOCKS / 2
    pads = [pad(str(n), -4.315 + 2.29 * (n - 1), 13.97, 1.6, 1.0) for n in range(1, 6)]
    pads += [pad(str(n), -5.46 + 2.29 * (n - 6), 11.43, 1.6, 1.0) for n in range(6, 11)]
    pads += [pad(str(n), -4.315 + 2.29 * (n - 11), 8.89, 1.6, 1.0) for n in range(11, 16)]
    pads += [pad("0", -half, 11.43, 4.4, 3.4), pad("0", half, 11.43, 4.4, 3.4)]
    footprint(VGA_NAME,
              "Assmann WSW A-HDF 15 A-KG/T, DE-15 high-density receptacle (VGA), right angle, board locks "
              "and 4-40 screwlocks, flange at the board edge; pads from Assmann's drawing ASS 4897 CO",
              (-15.405, 0.0, 15.405, 16.1), pads, edge=0.0, checked=True)


VGA_NAME = "DSUB-15-HD_Female_Horizontal_Assmann_A-HDF15A-KG"
VGA_LOCKS = 24.99            # between the two board-lock holes


def pushbutton():
    # right-angle PCB pushbutton, snap-in: 3 pins at 4.7 mm, 2 snap-in legs
    pads = [pad(str(n), (n - 2) * 4.7, 9.0, 2.2, 1.4) for n in (1, 2, 3)]
    pads += [pad("MP", -5.5, 3.0, 2.6, 1.8), pad("MP", 5.5, 3.0, 2.6, 1.8)]
    footprint("SW_Push_CK_E112SD1A3QE",
              "C&K E112SD1A3QE pushbutton, SPDT momentary, right angle PCB, snap-in, plunger over the edge",
              (-6.5, -7.0, 6.5, 11.0), pads, edge=0.0)


def relay():
    # CIT J107 (datasheet "Schematics & PC Layouts", bottom view): COM 2.0 mm past the
    # coil pins, coil pins 12.0 mm apart, NO/NC 12.2 mm on; holes 1.3 mm, COM 1.4 mm.
    # Same pin pattern and numbering as KiCad's Relay_SPDT_Omron-G5LE-1 (NC, pad 4,
    # on the same side as coil pad 5).  Body 15.4 x 19.0 mm, its end 1.3 mm past COM.
    pads = [pad("1", 0, 0, 2.6, 1.4), pad("2", -6.0, 2.0, 2.5, 1.3), pad("3", -6.0, 14.2, 2.5, 1.3),
            pad("4", 6.0, 14.2, 2.5, 1.3), pad("5", 6.0, 2.0, 2.5, 1.3)]
    footprint("Relay_SPDT_CIT_J107",
              "CIT J107 relay, SPDT, 15.4 x 19.0 mm, pins as the Omron G5LE (1 COM, 2/5 coil, 3 NO, 4 NC)",
              (-7.7, -1.3, 7.7, 17.7), pads)


def push_dpdt():
    # E-Switch LC2259OANP (drawing P020100 rev C), right-angle push button, DPDT momentary.  Drawn with
    # the plunger pointing -x and the body's front face at x 0.  "Recommend P.C.B. holes": six 0.9 mm
    # holes for the contacts (0.6 x 0.4 mm terminals) in two rows 2.5 mm apart at 2.5 mm pitch, and two
    # 1.35 mm holes for the frame legs, 4.2 mm apart across and 5.7 + 5.7 mm along, the middle
    # contacts halfway between them.  The legs are 0.6 mm thick at the two ends of the 12.0 mm body
    # (side view), so their centers are 0.3 and 11.7 mm behind the front face and the contacts are
    # 3.5, 6.0 and 8.5 mm behind it.  The legs sit on one diagonal, which the drawing does not tie to
    # the plunger, so both diagonals get a hole.  Side view: terminals 4, 5, 6 with 6 next to the
    # plunger; front view: 6 on the left, 3 on the right, so 1-3 are the +y row.  Contact diagram:
    # released, 2-3 and 5-6 are closed; pressed, 1-2 and 4-5.  Body 12.0 x 6.6 mm, 8.3 mm tall; the
    # plunger reaches 10.0 mm past the front face, its last 4.0 mm a 2.8 mm square tip, behind that
    # 4.8 mm across, on an axis 3.7 mm over the board (4.6 mm under the top).
    # Until 2026-12-10 SW2 was the LC2255OANP (drawing P020101: 3.2 mm pitch, rows 3.0 mm apart, legs
    # 6.0 mm apart, plunger 13.0 mm); it went out of stock, and its footprint does not take this part.
    xs = {3: 3.5, 2: 6.0, 1: 8.5}
    pads = [pad(str(n), x, 1.25, 1.6, 0.9) for n, x in xs.items()]
    pads += [pad(str(n + 3), x, -1.25, 1.6, 0.9) for n, x in xs.items()]
    pads += [pad("MP", x, y, 2.1, 1.35) for x in (0.3, 11.7) for y in (-2.1, 2.1)]
    plunger = rect(-10.0, -1.4, 0.0, 1.4, "F.Fab", 0.1) + rect(-6.0, -2.4, 0.0, 2.4, "F.Fab", 0.1)
    footprint("SW_Push_DPDT_Angled_E-Switch_LC2259",
              "E-Switch LC2259 push button, DPDT momentary, right angle, body 12.0 x 6.6 mm, plunger 10.0 mm past the front face (x 0)",
              (0.0, -3.3, 12.0, 3.3), pads, extra=plunger, crtyd=(-10.25, -3.95, 12.65, 3.95), checked=True)


def okx_t5():
    # Murata OKX-T/5-D12 step-down module (data sheet MDC_OKX-T/5-D12 Series.A02, "Recommended footprint
    # (viewed from top)"): five 0.64 mm square pins in one row, pin 1 at the right, 2 and 3 at 2.54 and
    # 5.08 mm, 4 and 5 at 17.78 and 20.32 mm; holes 0.94 mm (1.0 here); outline 23.37 x 7.62 mm with the
    # pin row 1.52 mm from its edge and from the pin 1 end.  The module stands 10.2 mm tall.
    xs = {1: 0.0, 2: -2.54, 3: -5.08, 4: -17.78, 5: -20.32}
    pads = [pad(str(n), x, 0, 1.6, 1.0) for n, x in xs.items()]
    footprint("Converter_DCDC_Murata_OKX-T5_SIP5",
              "Murata OKX-T/5-D12 5 A step-down module, SIP-5 (1 VOUT, 2 TRIM, 3 GND, 4 VIN, 5 ON/OFF), 23.4 x 7.6 mm, 10.2 mm tall",
              (-21.85, -6.1, 1.52, 1.52), pads, checked=True)


def usb_c(extend=1.5):
    # KiCad's USB4125 footprint with the SMD pads lengthened toward -y (out the
    # back of the body); each pad's inner end stays where GCT draws it
    stock = "USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal"
    name = "USB_C_Receptacle_GCT_USB4125_6P_HandSolder"
    with open(os.path.join(STOCK, "Connector_USB.pretty", stock + ".kicad_mod")) as fh:
        s = fh.read()

    def longer(m):
        x, y, rot, w, h = m.group(2), float(m.group(3)), m.group(4) or "", m.group(5), float(m.group(6))
        return '(pad "%s" smd roundrect (at %s %s%s) (size %s %s)' % (
            m.group(1), x, f(y - extend / 2), rot, w, f(h + extend))
    s = re.sub(r'\(pad "(\w+)" smd roundrect \(at (\S+) (\S+)( \d+)?\) \(size (\S+) (\S+)\)', longer, s)
    s = s.replace('(footprint "%s"' % stock, '(footprint "%s"' % name)
    s = s.replace('(fp_text value "%s"' % stock, '(fp_text value "%s"' % name)
    s = s.replace('(descr "USB Type C Receptacle', '(descr "Placard, gen_kicad_connectors.py: SMD pads %s mm longer for hand soldering. USB Type C Receptacle' % f(extend))
    s = s.replace('(at 0 -5.1 unlocked) (layer "F.SilkS")', '(at 0 %s unlocked) (layer "F.SilkS")' % f(-5.1 - extend))
    s = s.replace("(fp_rect (start -5.37 -4.35)", "(fp_rect (start -5.37 %s)" % f(-4.35 - extend))
    s = re.sub(r" \(tstamp [0-9a-f-]+\)", "", s)
    s = re.sub(r'  \(model "[^"]+"', '  (model "%s/%s.step"' % (MODELS, name), s)
    with open(os.path.join(OUT, name + ".kicad_mod"), "w") as fh:
        fh.write(s)
    print("wrote", name)


def trim_silk_past(s, edge):
    """Cut the F.SilkS lines of footprint text s back to SILK_EDGE_GAP short of
    y = edge, the board edge as the part sits on the main board (the part's
    front hangs over it, toward +y)."""
    out = []
    for ln in s.split("\n"):
        m = re.match(r'(\s*)\(fp_line \(start ([-\d.]+) ([-\d.]+)\) \(end ([-\d.]+) ([-\d.]+)\)( \(layer "F.SilkS"\) \(width ([\d.]+)\)\))$', ln)
        if m:
            x1, y1, x2, y2, w = (float(v) for v in m.group(2, 3, 4, 5, 7))
            lim = edge - SILK_EDGE_GAP - w / 2
            if y1 > lim and y2 > lim:
                continue
            if y1 > lim:
                x1, y1 = x1 + (x2 - x1) * (lim - y1) / (y2 - y1), lim
                ln = '%s(fp_line (start %s %s) (end %s %s)%s' % (m.group(1), f(x1), f(y1), m.group(4), m.group(5), m.group(6))
            elif y2 > lim:
                x2, y2 = x2 + (x1 - x2) * (lim - y2) / (y1 - y2), lim
                ln = '%s(fp_line (start %s %s) (end %s %s)%s' % (m.group(1), m.group(2), m.group(3), f(x2), f(y2), m.group(6))
        out.append(ln)
    return "\n".join(out)


def stock(lib, name, note, edge=None, rename=None, move=None):
    """A copy of one of KiCad's own footprints, unchanged except that its 3D model is
    the copy in kicad/lib/placard.3dshapes (KiCad's own model, or a generated one
    where KiCad's library names a model it does not have), and, given edge, its
    silk stops inside the board edge at y = edge (trim_silk_past).  rename maps
    (pad name, pad y) to a new name, so the pads match the symbol's pin numbers.
    move maps a pad's "x y" (after renaming) to a corrected "x y", for a stock pad
    that the maker's drawing puts somewhere else."""
    with open(os.path.join(STOCK, lib + ".pretty", name + ".kicad_mod")) as fh:
        s = fh.read()
    s = re.sub(r" \(tstamp [0-9a-f-]+\)", "", s)
    for (old, y), new in (rename or {}).items():
        s, n = re.subn(r'\(pad "%s" (\w+ \w+ \(at \S+ %s\))' % (re.escape(old), re.escape(y)),
                       r'(pad "%s" \1' % new, s)
        assert n in (1, 2), (old, y)
    for old, new in (move or {}).items():
        assert s.count("(at %s)" % old) == 1, old
        s = s.replace("(at %s)" % old, "(at %s)" % new)
    if edge is not None:
        s = trim_silk_past(s, edge)
        note += ", silk stopped %s mm inside the board edge at y = %s" % (f(SILK_EDGE_GAP), f(edge))
    s = s.replace('(descr "', '(descr "Placard, gen_kicad_connectors.py: KiCad %s:%s with %s. ' % (lib, name, note), 1)
    s = re.sub(r'  \(model "[^"]+"', '  (model "%s/%s.step"' % (MODELS, name), s)
    assert MODELS in s
    with open(os.path.join(OUT, name + ".kicad_mod"), "w") as fh:
        fh.write(s)
    print("wrote", name)


def wifi_module():
    # Espressif ESP32-C3-DevKitM-1 (the WiFi card's module, WIFICARD.md), soldered in on its own pin
    # headers.  From its dimension drawing (DIMENSION_ESP32-C3-DEVKITM-1_V1_20200915AA): 25.40 x
    # 38.91 mm, two rows of 15 pins at 2.54 mm, 22.86 mm apart.  Pads 1-15 are the board's J1 and
    # 16-30 its J3 (pad 16 = J3 pin 1, across from pad 1); the antenna is at the pin 1 end (up, -y)
    # and the USB socket at the pin 15 end.  The drawing's text gives no distance from the board's
    # end to pin 1: the outline is drawn with the pins centred along the board, so check the outline's
    # ends against a board before a shell or a neighbour relies on them.
    pads = [pad(str(n + 1), 0.0, 2.54 * n, 1.7, 1.0) for n in range(15)]
    pads += [pad(str(n + 16), 22.86, 2.54 * n, 1.7, 1.0) for n in range(15)]
    over = (38.91 - 35.56) / 2
    body = (-1.27, -over, 24.13, 35.56 + over)
    extra = line(-1.27, ANT_END, 24.13, ANT_END, "Dwgs.User", 0.1)
    extra += text("user", "antenna: no copper", 11.43, ANT_END - 2.2, "Dwgs.User", size=0.8)
    extra += text("user", "USB", 11.43, 35.56, "F.Fab", size=0.8)
    footprint("ESP32-C3-DevKitM-1",
              "Espressif ESP32-C3-DevKitM-1 board on its two 1 x 15 pin headers, rows 22.86 mm apart",
              body, pads, extra=extra)


# the antenna end of the WiFi module: from the board's end to this y of its footprint no copper
# (gen_kicad_wificard_pcb.py draws the keepout)
ANT_END = 6.0


def main():
    cart_slot()
    card_edge()
    exp_slot()
    ps2_stacked()
    snes()
    toggle()
    audio_jack()
    usb_c()
    relay()
    push_dpdt()
    okx_t5()
    wifi_module()
    # J4 (Hirose DM1AA-SF-PEJ(82); the Kyocera 5638 went obsolete 2026-10-25) sits with
    # its card opening 15.45 mm past its origin on the left board edge
    stock("Connector_Card", "SD_Hirose_DM1AA_SF_PEJ82", "a generated 3D model (KiCad has none) and its "
          "pads renamed to the SD_Card symbol's pins (SW 10, WP 11, SH 12/13), switch pads moved 0.5 mm out to Hirose drawing EDC3-153736-02", edge=15.45,
          rename={("SW", "8"): "10", ("WP", "5.4"): "11", ("SH", "10.45"): "12", ("SH", "-8.2"): "13"},
          # Checked 2026-12-08 against Hirose drawing EDC3-153736-02 sheet 1, "PCB layout (Mounting
          # side)": the two 1.3 mm holes, the nine 1.1 x 2 contact pads and the four 2 x 2 shell pads
          # agree.  The three switch pads (2 x 1) end 1.2 mm from the hole line in the drawing, so
          # their centers are 2.2 mm from it (x -14.1); KiCad's footprint has them 0.5 mm nearer.
          move={"-13.6 -3.55": "-14.1 -3.55", "-13.6 8": "-14.1 8", "-13.6 5.4": "-14.1 5.4"})
    stock("Fuse", "Fuse_Bourns_MF-RG300", "a generated 3D model (KiCad has none)")
    stock("Button_Switch_THT", "SW_Tactile_SPST_Angled_PTS645Vx58-2LFS", "KiCad's 3D model, copied into the project")
    vga()


if __name__ == "__main__":
    main()
