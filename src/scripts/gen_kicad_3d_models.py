#!/usr/bin/env python3
"""
gen_kicad_3d_models.py - make the 3D models (STEP) for the main board's
connectors, switches and polyfuse, in kicad/lib/placard.3dshapes/.

    pip install cadquery
    python3 gen_kicad_connectors.py      # footprints first: the pins come from their pads
    python3 gen_kicad_3d_models.py

Each footprint in kicad/lib/placard.pretty names its model as
${KIPRJMOD}/lib/placard.3dshapes/<footprint>.step with no offset or
rotation, so every model here is drawn in its footprint's own coordinates
(x right, y = -footprint y, z up from the board's top face).  The pins are
put on the footprint's pads (read from the .kicad_mod file), so they line up
by construction.

| Model | Part | Source |
|---|---|---|
| Molex_87715-9106_PCIe_x4_Vertical | cartridge slot J8 | generated: 39 x 7.5 x 11.25 mm body (PCIe x4 vertical), key after contact 11 |
| Molex_87715-9106_Expansion_Slot | expansion slots J9-J12 | generated: the J8 model, shifted with the footprint |
| PS2_Kycon_KMDGX-6S-6S-S4N | stacked PS/2 J5 | generated: 14 x 20 x 28.3 mm shield (Kycon drawing rev B10), mouse (green) top, keyboard (purple) bottom |
| Jack_3.5mm_Tensility_54-00174_Horizontal | audio line out J6 | generated: 6.6 x 12.3 x 5 mm body, 5 mm barrel 2.5 mm past the face |
| SW_Toggle_CIT_ANT11TFHQE | power switch SW1 | generated from CIT's ANT catalog (option H): bracket, body, 1/4-40 bushing and lever |
| SD_Hirose_DM1AA_SF_PEJ82 | SD socket J4 | generated: 28.4 x 30.9 mm from KiCad's footprint outline, 2.8 mm high, card opening at the +y end |
| Fuse_Bourns_MF-RG300 | polyfuse F1 | generated: 7.1 x 3.0 mm disc, 11 mm high, seated 3 mm up |
| SNES_Pad_Socket_Horizontal | SNES ports J2, J3 | generated from photos and measurements: 42.8 x 16 x 21 mm incl. pins (16 above the board), flange, pin blocks, bent pins |
| SW_Tactile_SPST_Angled_PTS645Vx58-2LFS | reset button SW2 | KiCad's own model, copied |
| DSUB-15-HD_Female_Horizontal_Assmann_A-HDF15A-KG | VGA J7 | generated from Assmann's drawing ASS 4897 CO: 30.81 x 12.55 mm flange at the board edge, D shell and screwlocks past it |
| USB_C_Receptacle_GCT_USB4125_6P_HandSolder | USB-C J13 | KiCad's USB4125 model, copied |
| Relay_SPDT_CIT_J107 | reset relay K1 | generated: 15.4 x 19.0 x 15.5 mm sealed box, 1.0 mm standoff (CIT J107 drawing) |

The generated models are drawn from typical dimensions for each part (the
makers' drawings could not be fetched), close enough to check fit and
clearances in KiCad's 3D viewer and the case; replace one with the maker's
STEP file of the same name if it is wanted exact.  KiCad's models are CC-BY-SA
4.0 with the KiCad libraries' exception (designs using them are unaffected).

Date: 2026-12-17
"""

import math
import os
import re
import shutil

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.normpath(os.path.join(HERE, "..", "..", "kicad", "lib"))
PRETTY = os.path.join(LIB, "placard.pretty")
OUT = os.path.join(LIB, "placard.3dshapes")
STOCK3D = os.environ.get("KICAD7_3DMODEL_DIR", "/usr/share/kicad/3dmodels")

BLACK = (0.12, 0.12, 0.12)
GREY = (0.35, 0.35, 0.37)
METAL = (0.78, 0.78, 0.80)
TIN = (0.85, 0.85, 0.85)
GOLD = (0.86, 0.70, 0.30)
GREEN = (0.25, 0.62, 0.30)
PURPLE = (0.50, 0.32, 0.72)
PTC = (0.92, 0.76, 0.22)

PIN_DOWN = 3.0               # leads stand 3 mm out of the board's back (1.6 mm board + 1.4)


# --------------------------------------------------------------- geometry
# All sizes in footprint coordinates: x right, y down the footprint drawing, z up.

def box(x0, y0, x1, y1, z0, z1):
    return (cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0)
            .translate(((x0 + x1) / 2, -(y0 + y1) / 2, (z0 + z1) / 2)))


def cyl_z(x, y, d, z0, z1):
    return cq.Workplane("XY").circle(d / 2).extrude(z1 - z0).translate((x, -y, z0))


def cyl_y(x, z, d, y0, y1):
    """A cylinder along footprint y from y0 to y1 (y0 < y1), axis at height z."""
    return (cq.Workplane("XZ").circle(d / 2).extrude(y1 - y0)
            .translate((x, -y0, z)))


def pads(name):
    """The footprint's through-hole pads: (number, x, y, drill w, drill h, plated)."""
    with open(os.path.join(PRETTY, name + ".kicad_mod")) as fh:
        s = fh.read()
    out = []
    for m in re.finditer(r'\(pad "([^"]*)" (thru_hole|np_thru_hole|smd) \w+ \(at (\S+) (\S+?)(?: \S+)?\) '
                         r'\(size (\S+) (\S+)\)(?: \(drill (oval )?(\S+?)(?: (\S+?))?\))?', s):
        num, kind, x, y, sw, sh, oval, dw, dh = m.groups()
        if kind == "smd":
            out.append((num, float(x), float(y), float(sw), float(sh), "smd"))
        else:
            dw = float(dw)
            out.append((num, float(x), float(y), dw, float(dh) if dh else dw, kind == "thru_hole"))
    return out


def pins(name, top, want=None, flat=False):
    """A lead in each plated hole (want: pad numbers to use), from PIN_DOWN under
    the board up to z = top.  Round holes get round leads, slots flat ones."""
    shapes = []
    for num, x, y, w, h, plated in pads(name):
        if plated is not True or (want and num not in want):
            continue
        if w == h and not flat:
            shapes.append(cyl_z(x, y, max(0.4, w * 0.6), -PIN_DOWN, top))
        else:
            tw, th = (w * 0.6, h * 0.35) if flat and w == h else (w * 0.5, h * 0.8)
            shapes.append(box(x - tw / 2, y - th / 2, x + tw / 2, y + th / 2, -PIN_DOWN, top))
    return shapes


def pegs(name, depth=1.6):
    """A plastic peg in each non-plated hole."""
    return [cyl_z(x, y, w * 0.92, -depth, 0.01) for num, x, y, w, h, plated in pads(name) if plated is False]


def save(name, parts):
    """parts = [(label, color, [workplanes])] -> kicad/lib/placard.3dshapes/<name>.step"""
    assy = cq.Assembly(name=re.sub(r"\W", "_", name))
    for label, color, shapes in parts:
        solids = [o for s in shapes for o in s.vals()]
        if solids:
            # one solid per color where the pieces touch (KiCad drops the color of
            # a compound holding several solids that touch)
            shape = solids[0].fuse(*solids[1:]).clean() if len(solids) > 1 else solids[0]
            assy.add(shape, name=label, color=cq.Color(*color))
    path = os.path.join(OUT, name + ".step")
    assy.export(path, exportType="STEP")
    print("wrote", os.path.relpath(path, LIB))


# --------------------------------------------------------------- the parts

def cart_slot(name="Molex_87715-9106_PCIe_x4_Vertical", x0=0.0):
    # Molex 87715-9106: PCIe x4 vertical, 39 x 7.5 mm body, 11.25 mm high; contacts 1.0 mm,
    # key between contacts 11 and 12 (x 10..12); the card slot is 1.8 mm wide.
    # x0: contact 1 from the footprint origin (the expansion slots' footprint is offset)
    from gen_kicad_connectors import SLOT_BODY
    body = box(x0 + SLOT_BODY[0], -3.75, x0 + SLOT_BODY[1], 3.75, 0, 11.25)
    body = body.cut(box(x0 - 0.7, -0.9, x0 + 10.75, 0.9, 2.0, 11.3)).cut(box(x0 + 12.55, -0.9, x0 + 33.7, 0.9, 2.0, 11.3))
    contacts = []
    for n in range(1, 33):
        x = x0 + (n - 1 if n <= 11 else n + 1)
        contacts += [box(x - 0.25, -0.95, x + 0.25, -0.8, 4.0, 9.0), box(x - 0.25, 0.8, x + 0.25, 0.95, 4.0, 9.0)]
    save(name, [("housing", BLACK, [body] + pegs(name)), ("contacts", GOLD, contacts + pins(name, 1.0))])


def exp_slot():
    # the expansion slots J9-J12 use the cartridge's connector (2026-10-30), offset like their footprint
    from gen_kicad_connectors import EXP_OFS
    cart_slot("Molex_87715-9106_Expansion_Slot", EXP_OFS)


def ps2_stacked():
    # Kycon KMDGX-6S/6S-S4N: stacked mini-DIN 6, right angle, shielded, front face on the
    # board edge; port A (mouse, green) on top, B (keyboard, purple) below.  Outline from
    # Kycon's drawing rev B10: 14.0 wide, 20.0 deep, 28.3 high, socket axes 6.5 and 21.7 mm up;
    # the socket faces are a sketch
    name = "PS2_Kycon_KMDGX-6S-6S-S4N"
    zb, zt = 6.5, 21.7
    shield = box(-7.0, 0.0, 7.0, 20.0, 0, 28.3)
    inserts = []
    for z, color in ((zt, GREEN), (zb, PURPLE)):
        shield = shield.cut(cyl_y(0, z, 9.6, -0.6, 9.0))
        ins = cyl_y(0, z, 9.6, 1.0, 9.0)
        ins = ins.cut(cyl_y(0, z, 7.0, 0.9, 6.0))
        ins = ins.union(cyl_y(0, z, 4.5, 1.6, 6.0)).union(box(-0.9, 0.9, 0.9, 6.0, z - 4.0, z - 2.4))
        for px, pz in ((-1.3, 1.2), (1.3, 1.2), (-2.4, -0.4), (2.4, -0.4), (-1.0, -1.6), (1.0, -1.6)):
            ins = ins.cut(cyl_y(px, z + pz, 0.8, 1.5, 3.0))
        inserts.append((color, ins))
    pegs_ = [cyl_z(0, 4.7, 2.1, -1.6, 0.01)]
    save(name, [("shield", METAL, [shield] + pins(name, 1.0, want={"SH"}, flat=True)),
                ("mouse", GREEN, [inserts[0][1]]), ("keyboard", PURPLE, [inserts[1][1]]),
                ("pins", TIN, pins(name, 1.0, want={"A%d" % n for n in range(1, 7)} | {"B%d" % n for n in range(1, 7)})),
                ("peg", BLACK, pegs_)])


def audio_jack():
    # Tensility 54-00174: 6.6 x 12.3 mm body behind the face, 5 mm high, 5 mm barrel
    # standing 2.5 mm past the face, 3.6 mm plug hole on the axis
    name = "Jack_3.5mm_Tensility_54-00174_Horizontal"
    z = 2.5
    body = box(-3.3, 0, 3.3, 12.3, 0, 5.0).union(cyl_y(0, z, 5.0, -2.5, 0.01))
    body = body.cut(cyl_y(0, z, 3.6, -2.6, 10.0))
    save(name, [("body", BLACK, [body] + pegs(name, 1.2)), ("pins", TIN, pins(name, 2.0))])


def stadium(x0, x1, z0, z1, y0, y1, rc):
    """A prism from footprint y0 to y1 whose face (x0..x1, z0..z1) is the SNES plug
    outline: a round end at +x, a flat end with rc corners at -x."""
    r = (z1 - z0) / 2
    zc = (z0 + z1) / 2
    flat = (cq.Workplane("XZ").center((x0 + x1 - r) / 2, zc).rect(x1 - r - x0, z1 - z0)
            .extrude(y1 - y0).edges("|Y and <X").fillet(rc))
    return flat.union(cyl_y(x1 - r, zc, 2 * r, 0, y1 - y0)).translate((0, -y0, 0))


def snes():
    # SNES controller port, PCB mount, right angle, as Justin's photos of the
    # replacement part: grey body with a flange round the plug opening, two pin
    # blocks in the opening (3 holes at the round end, 4 at the flat end), a ribbed
    # top, and 7 pins that leave the back wall,
    # run back over a slotted ledge and bend down into the board.  Envelope
    # 42.8 x 16 x 21 mm including pins (Justin measured the shell just under 43 x 16):
    # 42.8 along the edge, 16 deep, 16 high above the board + 5 mm of pin below
    # Which end is which (Justin's first build 2026-12-17 and his photos): seen from
    # above with the opening toward you, the round end (3 pins) is on the left and
    # the flat end (4 pins) on the right, so in the footprint (opening at -y) the
    # round end is at -x and the flat end at +x.  stadium() draws its round end at
    # +x, so the three outline prisms are mirrored in x here.
    name = "SNES_Pad_Socket_Horizontal"
    flange = stadium(-21.4, 21.4, 0, 16.0, -0.5, 2.0, 3.0).mirror("YZ")
    body = stadium(-20.4, 20.4, 0.6, 15.2, 2.0, 12.0, 2.5).mirror("YZ")
    xs = [x for num, x, y, w, h, plated in pads(name) if plated is True]
    ledge = box(min(xs) - 1.5, 12.0, max(xs) + 1.5, 15.5, 0.6, 5.5)
    for x in xs:
        ledge = ledge.cut(box(x - 0.7, 12.5, x + 0.7, 15.6, 0.5, 5.6))
    ribs = [box(x - 0.6, 2.5, x + 0.6, 11.5, 15.2, 15.6) for x in (-13.0, 13.0)]
    shell = flange.union(body)
    shell = shell.cut(stadium(-18.9, 18.9, 3.0, 13.0, -0.6, 9.0, 1.5).mirror("YZ"))
    blocks = []
    # the plug's holes line up with the pins: 3 at the round end (-x), 4 at the flat end
    for group in (sorted(xs)[:3], sorted(xs)[3:]):
        blk = box(group[0] - 2.0, 1.5, group[-1] + 2.0, 9.0, 5.5, 10.5)
        for x in group:
            blk = blk.cut(cyl_y(x, 8.0, 2.4, 1.4, 7.5))
        blocks.append(blk)
    shell = shell.union(ledge)
    for p in ribs + blocks:
        shell = shell.union(p)
    zp = 3.5
    leads = []
    for num, x, y, w, h, plated in pads(name):
        if plated is True:
            # 1 mm pins (Justin)
            leads.append(cyl_y(x, zp, 1.0, 11.0, y).union(cyl_z(x, y, 1.0, -5.0, zp))
                         .union(cq.Workplane("XY").sphere(0.5).translate((x, -y, zp))))
    save(name, [("body", (0.52, 0.52, 0.54), [shell]), ("pins", TIN, leads)])


def toggle():
    # CIT ANT11TFHQE (ANT catalog, terminal option H): right-angle PCB toggle; the bracket is
    # the plate on the body's front face, 2.5 mm inside the board edge, with two legs 5.08 mm
    # apart; 1/4-40 bushing (7.11 mm) and lever out over the edge; three terminals 12.7 mm
    # behind the bracket
    name = "SW_Toggle_CIT_ANT11TFHQE"
    z = 5.2
    y0 = 2.5                                  # the bracket legs (the footprint's MP pads)
    bracket = box(-7.0, y0 - 0.25, 7.0, y0 + 0.25, 0, 11.5).cut(cyl_y(0, z, 6.4, y0 - 0.35, y0 + 0.35))
    bushing = cyl_y(0, z, 6.35, y0 - 7.11, y0 - 0.24)
    lever = (cq.Workplane("XZ").circle(1.5).workplane(offset=8.0).circle(1.1).loft()
             .translate((0, 7.11 - y0 + 8.0, z)))        # 8 mm out from the bushing's end
    body = box(-6.35, y0 + 0.25, 6.35, y0 + 0.25 + 8.89, z - 4.2, z + 4.2)
    save(name, [("bracket", METAL, [bracket, bushing] + pins(name, 0.8, want={"MP"}, flat=True)),
                ("lever", TIN, [lever]),
                ("body", BLACK, [body]),
                ("lugs", TIN, pins(name, z - 3.0, want={"1", "2", "3"}, flat=True))])


def vga():
    # Assmann WSW A-HDF 15 A-KG/T (drawing ASS 4897 CO rev 15): flange 30.81 x 12.55 mm with its
    # face at the board edge (footprint y = 0), D shell 16.33 x 7.9 mm standing 5.8 mm past it,
    # two 4-40 screwlocks (4.75 mm hex, 4.8 mm long) 24.99 mm apart, housing back to 16.1 mm.
    # The shell's height above the board (6.3 mm to its middle) is scaled off the drawing.
    name = "DSUB-15-HD_Female_Horizontal_Assmann_A-HDF15A-KG"
    z = 6.3
    flange = box(-15.405, 0.0, 15.405, 0.8, 0, 12.55)
    shell = box(-8.165, -5.8, 8.165, 0.0, z - 3.95, z + 3.95).edges("|Y").fillet(2.0)
    locks = [cq.Workplane("XZ").polygon(6, 4.75 / math.cos(math.pi / 6)).extrude(4.8).translate((x, 4.8, z))
             for x in (-12.495, 12.495)]
    housing = box(-15.405, 0.8, 15.405, 16.1, 0, 10.5)
    save(name, [("shell", METAL, [flange, shell] + locks + pins(name, 1.0, want={"0"})),
                ("body", BLACK, [housing]),
                ("pins", TIN, pins(name, 1.0, want={str(n) for n in range(1, 16)}))])


def sd_socket():
    # Hirose DM1AA-SF-PEJ(82): KiCad's footprint outline (silk box 28.4 x 30.9 mm),
    # 2.8 mm high (typical), metal cover; the card goes in at the +y end, contact
    # tails at -y, shield tabs (12, 13) up the sides
    name = "SD_Hirose_DM1AA_SF_PEJ82"
    outline = [(-14.2, -14.0), (14.2, -14.0), (14.2, 15.45), (-14.2, 15.45)]
    pts = [(x, -y) for x, y in outline]
    base = cq.Workplane("XY").polyline(pts).close().extrude(2.5)
    base = base.cut(box(-12.6, 3.0, 12.6, 15.55, 0.4, 2.51))
    cover = cq.Workplane("XY").polyline(pts).close().extrude(0.3).translate((0, 0, 2.5))
    tails = []
    for num, x, y, w, h, kind in pads(name):
        if kind == "smd":
            tw, th = (w * 0.7, h * 0.8)
            if num in ("12", "13"):
                tails.append(box(x - tw / 2, y - th / 2, x + tw / 2, y + th / 2, 0, 2.8))
            elif num in ("1", "2", "3", "4", "5", "6", "7", "8", "9"):
                tails.append(box(x - tw / 2, y - th / 2, x + tw / 2, -14.0, 0, 0.15))
            else:
                tails.append(box(x - tw / 2, y - th / 2, -14.2, y + th / 2, 0, 0.15))
    save(name, [("body", BLACK, [base] + pegs(name, 1.5)), ("cover", METAL, [cover] + tails)])


def fuse():
    # Bourns MF-RG300: radial PPTC disc 7.1 mm wide, 3.0 mm thick, seated on its leads
    # 3 mm above the board, 11 mm high (KiCad's footprint outline)
    name = "Fuse_Bourns_MF-RG300"
    body = box(-1.0, -0.9, 6.1, 2.1, 3.0, 14.0).edges("|Y").fillet(1.4).edges().fillet(0.6)
    save(name, [("body", PTC, [body]), ("leads", TIN, pins(name, 5.0))])


def relay():
    # CIT J107: 15.4 x 19.0 mm box, 15.5 mm high, standing 1.0 mm off the board on its
    # pins; the end of the body is 1.3 mm past COM (datasheet "Dimensions")
    name = "Relay_SPDT_CIT_J107"
    body = box(-7.7, -1.3, 7.7, 17.7, 1.0, 16.5).edges("|Z").fillet(0.5)
    save(name, [("body", BLACK, [body]), ("pins", TIN, pins(name, 1.5, flat=True))])


def push_dpdt():
    # E-Switch LC2259OANP (drawing P020100): body 12.0 x 6.6 mm, 8.3 mm tall, front face at x 0; the
    # plunger on an axis 3.7 mm over the board reaches 10.0 mm out (-x): a 2.8 mm square tip, and
    # 4.8 mm across for the first 6.0 mm
    name = "SW_Push_DPDT_Angled_E-Switch_LC2259"
    body = box(0.0, -3.3, 12.0, 3.3, 0.0, 8.3).edges("|Z").fillet(0.4)
    stem = box(-10.0, -1.4, 0.0, 1.4, 2.3, 5.1)
    collar = cq.Workplane("YZ").workplane(offset=-6.0).center(0, 3.7).circle(2.4).extrude(6.0)
    save(name, [("body", BLACK, [body]), ("plunger", GREY, [stem, collar]), ("pins", TIN, pins(name, 2.8))])


def okx_t5():
    # Murata OKX-T/5-D12: a small board standing on edge, 22.9 mm long and 10.2 mm tall, its parts on the
    # side away from the pins (7.1 mm thick overall, the pin row 1.3 mm from the back face)
    name = "Converter_DCDC_Murata_OKX-T5_SIP5"
    board = box(-21.6, -0.3, 1.3, 1.3, 1.5, 10.2)
    parts = box(-20.5, -5.8, 0.3, -0.3, 2.5, 9.5)
    save(name, [("board", GREEN, [board]), ("parts", BLACK, [parts]), ("pins", TIN, pins(name, 1.5))])


def copy_stock(stock, name):
    """KiCad's own model for a footprint, copied into the project under the footprint's name."""
    shutil.copyfile(os.path.join(STOCK3D, stock + ".step"), os.path.join(OUT, name + ".step"))
    print("copied", stock, "->", name)


def main():
    os.makedirs(OUT, exist_ok=True)
    cart_slot()
    exp_slot()
    ps2_stacked()
    audio_jack()
    snes()
    toggle()
    sd_socket()
    fuse()
    relay()
    push_dpdt()
    okx_t5()
    copy_stock("Button_Switch_THT.3dshapes/SW_Tactile_SPST_Angled_PTS645Vx58-2LFS",
               "SW_Tactile_SPST_Angled_PTS645Vx58-2LFS")
    vga()
    copy_stock("Connector_USB.3dshapes/USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal",
               "USB_C_Receptacle_GCT_USB4125_6P_HandSolder")


if __name__ == "__main__":
    main()
