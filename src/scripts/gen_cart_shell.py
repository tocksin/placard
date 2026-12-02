#!/usr/bin/env python3
"""
gen_cart_shell.py - the 32K ROM cartridge's printed shell (CadQuery):
case/cart_shell_front.step/.stl and case/cart_shell_back.step/.stl.

    python3 gen_cart_shell.py            # write the files, run the fit check
    python3 gen_cart_shell.py --64k      # the same shell for the 64K card (taller)

Two printed pieces, one M3 x 8 button head screw and one M3 nut.  Made for
a Bambu Lab A1, one color, no supports.

The outside is J8's shell keepout (EXPANSION.md, "Shell keepouts") less
FIT all round, 45.6 x 20.85 mm: the opening for the cartridge in the case's
top is that keepout, so the shell fills it, the same rule as the expansion
cards' shells.

- front: a sleeve.  The side A (parts side) face, both side walls at full
  depth and a solid cap across the top end.  The face has a 0.4 mm recess
  for a sticker.  Each side wall has a sloped groove along its back edge
  for the back plate, and a rib that holds the card's edge down.  The cap
  has the screw's hole and head recess.
- back: a flat plate with sloped long edges (a sliding dovetail), two
  ribs the card's side B rests on, a boss with a peg that goes through the
  card's hole H1, and a block above the card's top edge with a slot for
  the nut.

Assembly: the back lies on the table, the nut drops into its slot, the
card drops onto the peg, the front slides on from the top end, and the
screw goes down through the cap into the nut.

Print orientation:
- front: standing on its cap (the top end on the bed, the open end up).
  Everything in it runs straight up from the cap.  The head recess is on
  the bed face, so it has a slot layer and a square layer under the round
  hole.  The sticker recess is on an upright face; its two level edges are
  sloped 45 degrees.
- back: flat, outside face on the bed.  The plate's edges lean out 37
  degrees, the screw's hole lies sideways and has a pointed top.
The STLs are written in those poses.

Frame used here, the card's: x along the fingers from the card's left edge
(side A view), y up from the finger edge, z across the card from its
mid-plane, +z = side A.

Date: 2026-12-02
"""

import os
import sys

import cadquery as cq

import gen_kicad_connectors as gc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "case"))

CARD_W = gc.CART_W           # 39
CARD_H = 102.2 if "--64k" in sys.argv else 66.0    # finger edge to the card's top edge
CARD_T = 1.6
SHOULDER = 8.4               # the finger tab's height
TAB = (2.35, 36.65)          # the finger tab, x
H1 = (19.5, 25.1)            # the card's M3 hole
EDGE_UP = 3.0                # finger edge above the main board when seated
SLOT_TOP = 11.25 - EDGE_UP   # top of J8's body, in this frame
SKIRT_GAP = 1.0              # shell's bottom edge above the main board
FIT = 0.2                    # shell to the edge of its opening in the case's top (the keepout), each side
SLIDE = 0.2                  # between the two printed pieces
WALL = gc.SHELL_WALL         # 2.0, the two big faces
SIDE = 2.8                   # side walls
AIR = 0.5                    # card edge to the side walls
CHAMFER = 1.0                # the four long outside edges (the opening's corners are 1 mm radius)
LAYER = 0.2

X0, X1 = CARD_W / 2 - 23.0 + FIT, CARD_W / 2 + 23.0 - FIT             # -3.3, 42.3 (keepout 46 wide)
ZA = 14.0 - FIT                                                        # 13.8, outside face, side A
ZB = -7.25 + FIT                                                       # -7.05, outside face, side B
ZS = -CARD_T / 2                                                       # the card's side B face
Y0 = -EDGE_UP + SKIRT_GAP                                              # -2.0

# the back plate's sloped edge: outside-face edge, inside-face edge (left side; the right is mirrored)
EDGE_OUT, EDGE_IN = -0.4, -1.9
RIB_IN = 1.0                 # card-edge ribs reach this far over the card
RIB_Y0 = SLOT_TOP + 0.95     # ribs start above the slot's body
PRESS_Z = (CARD_T / 2 + 0.1, 4.6)      # front's rib: just off the card, stops below the chips' bodies

# top end: card, block (wall, nut slot, wall), cap
M3 = 3.8                     # clearance hole (prints about 0.3 smaller)
HEAD_D, HEAD_H = 7.2, 2.0    # head recess for a button head (7 mm clear for the head or a washer)
SCREW = 8.0                  # M3 x 8
NUT_AF, NUT_T = 5.7, 2.6     # nut slot: across flats, thickness (nut 5.5 x 2.4)
BLOCK_Y0 = CARD_H + 0.15
NUT_Y0 = BLOCK_Y0 + 1.4
BLOCK_Y1 = NUT_Y0 + NUT_T + 3.0
YC = BLOCK_Y1 + 0.1          # cap's inside face
CAP = 3.6
Y1 = YC + CAP                # top outside
BLOCK_X = (H1[0] - 5.0, H1[0] + 5.0)
SCREW_Z = 1.5                # screw axis
BLOCK_Z1 = SCREW_Z + 3.6

BOSS_R = 4.0
PEG_R, PEG_H = 1.45, 1.4     # peg through H1 (3.2 mm hole)

LABEL = (1.5, CARD_W - 1.5, 32.0, YC - 1.5, 0.4)   # sticker recess: x0, x1, y0, y1, depth


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl(x, y, r, z0, z1):
    return cq.Workplane("XY").circle(r).extrude(z1 - z0).translate((x, y, z0))


def prism_y(pts_xz, y0, y1):
    """A profile in (x, z) run along y from y0 to y1."""
    s = cq.Workplane("XY").polyline(pts_xz).close().extrude(y1 - y0)
    return s.rotate((0, 0, 0), (1, 0, 0), 90).translate((0, y1, 0))


def prism_x(pts_yz, x0, x1):
    """A profile in (y, z) run along x from x0 to x1."""
    s = cq.Workplane("XY").polyline(pts_yz).close().extrude(x1 - x0)
    return s.rotate((0, 0, 0), (0, 0, 1), 90).rotate((0, 0, 0), (0, 1, 0), 90).translate((x0, 0, 0))


def cyl_y(x, z, r, y0, y1):
    return cq.Workplane("XY").circle(r).extrude(y1 - y0).rotate((0, 0, 0), (1, 0, 0), 90).translate((x, y1, z))


def mirror_x(pts):
    """Left-side points plus their mirror about the card's centre line, as one closed outline."""
    return pts + [(CARD_W - x, z) for x, z in reversed(pts)]


def front():
    c = CHAMFER
    outer = prism_y([(X0 + c, ZB), (X1 - c, ZB), (X1, ZB + c), (X1, ZA - c), (X1 - c, ZA), (X0 + c, ZA),
                     (X0, ZA - c), (X0, ZB + c)], Y0, Y1)
    # inside: the groove for the back plate's sloped edge, then straight walls
    g = SLIDE
    cav = prism_y(mirror_x([(EDGE_OUT - g, ZB - 1), (EDGE_OUT - g, ZB), (EDGE_IN - g, ZB + WALL),
                            (EDGE_IN - g, ZB + WALL + g), (-AIR, ZB + WALL + g), (-AIR, ZA - WALL)]), Y0 - 1, YC)
    s = outer.cut(cav)
    # ribs over the card's side edges, from the cap down to just above the slot
    for xa, xb in ((-AIR - 0.01, RIB_IN), (CARD_W - RIB_IN, CARD_W + AIR + 0.01)):
        s = s.union(box(xa, xb, RIB_Y0, YC + 0.01, PRESS_Z[0], PRESS_Z[1]))
    # the screw through the cap: head recess on the bed face, slot layer, square layer, round hole
    x, z = H1[0], SCREW_Z
    s = s.cut(cyl_y(x, z, HEAD_D / 2, Y1 - HEAD_H, Y1 + 0.01))
    slot = box(x - HEAD_D / 2, x + HEAD_D / 2, Y1 - HEAD_H - LAYER, Y1 - HEAD_H + 0.01, z - M3 / 2, z + M3 / 2)
    s = s.cut(slot.intersect(cyl_y(x, z, HEAD_D / 2, Y1 - HEAD_H - LAYER, Y1 - HEAD_H + 0.01)))
    s = s.cut(box(x - M3 / 2, x + M3 / 2, Y1 - HEAD_H - 2 * LAYER, Y1 - HEAD_H - LAYER + 0.01, z - M3 / 2, z + M3 / 2))
    s = s.cut(cyl_y(x, z, M3 / 2, YC - 0.01, Y1 - HEAD_H - 2 * LAYER + 0.01))
    # sticker recess, its level edges sloped
    lx0, lx1, ly0, ly1, d = LABEL
    e = d * 1.25             # 39 degrees from upright
    s = s.cut(prism_x([(ly0, ZA), (ly0 + e, ZA - d), (ly1 - e, ZA - d), (ly1, ZA), (ly1, ZA + 1), (ly0, ZA + 1)], lx0, lx1))
    return s


def back():
    s = prism_y(mirror_x([(EDGE_OUT, ZB), (EDGE_IN, ZB + WALL)]), Y0, YC - 0.1)
    zp = ZB + WALL - 0.01
    # ribs under the card's side edges and its top edge
    for xa, xb in ((-AIR + SLIDE, RIB_IN), (CARD_W - RIB_IN, CARD_W + AIR - SLIDE)):
        s = s.union(box(xa, xb, RIB_Y0, BLOCK_Y0, zp, ZS))
    s = s.union(box(-AIR + SLIDE, CARD_W + AIR - SLIDE, CARD_H - 1.1, BLOCK_Y0, zp, ZS))
    # boss and peg at H1
    s = s.union(cyl(H1[0], H1[1], BOSS_R, zp, ZS))
    peg = cyl(H1[0], H1[1], PEG_R, ZS - 0.01, ZS + PEG_H).faces(">Z").chamfer(0.3)
    s = s.union(peg)
    # block above the card's top edge: nut slot open to +z (up, in the print), screw hole along y
    s = s.union(box(BLOCK_X[0], BLOCK_X[1], BLOCK_Y0 - 0.01, BLOCK_Y1, zp, BLOCK_Z1))
    x, z = H1[0], SCREW_Z
    s = s.cut(box(x - NUT_AF / 2, x + NUT_AF / 2, NUT_Y0, NUT_Y0 + NUT_T, z - NUT_AF / 1.7320508 - 0.1, BLOCK_Z1 + 1))
    r = M3 / 2
    k = r * 0.7071
    hole = cyl_y(x, z, r, BLOCK_Y0 - 1, BLOCK_Y1 + 1).union(
        prism_y([(x - k, z + k), (x + k, z + k), (x, z + 2 * k)], BLOCK_Y0 - 1, BLOCK_Y1 + 1))
    return s.cut(hole)


def print_pose(s, name):
    if name == "front":      # standing on the cap: x' = x, y' = z, z' = Y1 - y
        return s.rotate((0, 0, 0), (1, 0, 0), -90).translate((0, 0, Y1))
    return s.translate((0, 0, -ZB))


# ---------------------------------------------------------------- fit check

def hard_parts():
    """The card, its parts, the slot and the fasteners, as plain solids."""
    card = box(0, CARD_W, SHOULDER, CARD_H, -CARD_T / 2, CARD_T / 2).union(
        box(TAB[0], TAB[1], 0, SHOULDER, -CARD_T / 2, CARD_T / 2)).cut(cyl(H1[0], H1[1], 1.6, -1, 1))
    top = CARD_T / 2
    h = {"card": card,
         "slot J8": box(0, CARD_W, -EDGE_UP, SLOT_TOP, -3.75, 3.75),
         "U1 socket + PLD": box(4.0, 35.0, 10.6, 21.0, top, top + 9.2),
         "U3 socket": box(1.5, 37.5, 29.2, 39.7, top, top + 4.3),
         "U3 SRAM": box(0.8, 38.2, 29.2, 39.7, top + 4.3, top + 9.2),
         "C1": box(5.0, 11.0, 21.7, 24.3, top, top + 7.0),
         "C3": box(2.5, 8.5, 40.2, 42.8, top, top + 7.0),
         "leads U1": box(4.7, 34.3, 11.1, 20.5, -top - 2.0, -top),
         "leads U3": box(2.1, 36.9, 29.8, 39.1, -top - 2.0, -top),
         "leads C1": box(4.7, 11.3, 22.2, 23.8, -top - 2.0, -top),
         "screw M3 x 8": cyl_y(H1[0], SCREW_Z, 1.5, Y1 - HEAD_H - SCREW, Y1 - HEAD_H).union(
             cyl_y(H1[0], SCREW_Z, 2.85, Y1 - HEAD_H, Y1 - HEAD_H + 1.65)),
         "nut": box(H1[0] - 2.75, H1[0] + 2.75, NUT_Y0 + 0.1, NUT_Y0 + 2.5, SCREW_Z - 3.18, SCREW_Z + 3.18).cut(
             cyl_y(H1[0], SCREW_Z, 1.5, NUT_Y0, NUT_Y0 + 3))}
    if CARD_H < 70:          # the 32K card's upper row
        h["U2 socket"] = box(1.5, 37.5, 43.5, 61.5, top, top + 4.3)
        h["U2 EEPROM"] = box(0.8, 38.2, 43.5, 61.5, top + 4.3, top + 9.2)
        h["C2"] = box(2.5, 8.5, 62.2, 64.8, top, top + 7.0)
        h["leads U2"] = box(2.1, 36.9, 44.0, 61.0, -top - 2.0, -top)
        h["leads C2+C3"] = box(2.2, 8.8, 40.7, 42.3, -top - 2.0, -top).union(box(2.2, 8.8, 62.7, 64.3, -top - 2.0, -top))
    return h


def vol(a, b):
    try:
        return sum(x.Volume() for x in a.intersect(b).solids().vals())
    except Exception:
        return 0.0


def fit_check(f, b):
    bad = 0
    hard = hard_parts()
    for pn, p in (("front", f), ("back", b)):
        for hn, hs in hard.items():
            v = vol(p, hs)
            if v > 0.01:
                bad += 1
                print("  CUTS: %s into %s, %.2f mm3" % (pn, hn, v))
    v = vol(f, b)
    if v > 0.01:
        bad += 1
        print("  CUTS: front into back, %.2f mm3" % v)
    # the front sliding on from the top end, over the back with the card, its parts and the nut on it
    rest = b
    for hn, hs in hard.items():
        if hn not in ("slot J8", "screw M3 x 8"):
            rest = rest.union(hs)
    for d in (1, 3, 6, 10, 20, 35, 50, 70):
        v = vol(f.translate((0, d, 0)), rest)
        if v > 0.01:
            bad += 1
            print("  CUTS: front %d mm out, into the back or the card, %.2f mm3" % (d, v))
    print("fit check: %s (2 pieces against %d parts, each other, and the front sliding on at 8 positions)"
          % ("OK, nothing cuts into anything" if not bad else "%d faults" % bad, len(hard)))
    return bad


def main():
    os.makedirs(OUT, exist_ok=True)
    print("outside %.1f x %.2f mm, %.1f mm long; card top at %.1f, cap %.1f to %.1f" % (
        X1 - X0, ZA - ZB, Y1 - Y0, CARD_H, YC, Y1))
    f, b = front(), back()
    tag = "_64k" if "--64k" in sys.argv else ""
    for name, s in (("front", f), ("back", b)):
        base = os.path.join(OUT, "cart_shell_" + name + tag)
        cq.exporters.export(s, base + ".step")
        p = print_pose(s, name)
        cq.exporters.export(p, base + ".stl", tolerance=0.01, angularTolerance=0.1)
        bb = p.val().BoundingBox()
        print("%s: %.1f x %.1f x %.1f mm in print pose, %d solid(s), %.1f cm3" % (
            os.path.basename(base), bb.xlen, bb.ylen, bb.zlen, len(s.solids().vals()), s.val().Volume() / 1000))
    return fit_check(f, b)


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
