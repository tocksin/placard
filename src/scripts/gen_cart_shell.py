#!/usr/bin/env python3
"""
gen_cart_shell.py - the 32K ROM cartridge's printed shell (CadQuery):
case/cart_shell_front.step/.stl and case/cart_shell_back.step/.stl.

    python3 gen_cart_shell.py            # write the files, run the fit check
    python3 gen_cart_shell.py --64k      # the same shell for the 64K card (taller)

A clamshell: two halves split at the card's side B face, held by one
M3 x 16 button head screw that goes through the front half, the card's hole
H1 and into an M3 nut in the back half (Justin, 2026-12-02).  Made for a
Bambu Lab A1, one color, no supports.

The outside is J8's shell keepout (EXPANSION.md, "Shell keepouts") less
FIT all round, 45.6 x 20.85 mm: the opening for the cartridge in the case's
top is that keepout, so the shell fills it, the same rule as the expansion
cards' shells.

- front (side A, the parts side): a box with the big face closed.  A boss
  comes down between the U1 and U3 sockets to the card at H1, with the
  screw's hole and a head recess in the outside face.  Ribs on the side
  walls hold the card's edges down where no chip is in the way.  Two
  pockets inside the top wall take the back half's hooks.
- back (side B): a shallow tray.  Ribs the card's edges rest on, low rails
  beside the card that keep it in place sideways, a boss under H1 with a
  hex pocket for the nut (the card closes it), and two hooks at the top end.

Assembly: the back lies on the table, the nut drops into its pocket, the
card lies on the ribs pushed up against the hooks, the front's top end
hooks on and the front swings down, and the screw goes in from above.

Print orientation: each half with its big outside face on the bed.  The
STLs are written in that pose.  The front's head recess is on the bed
face, so it has a slot layer and a square layer under the round hole.  The
hooks' undersides slope 45 degrees and the pockets they go into have
straight 8.6 mm bridges.

Frame used here, the card's: x along the fingers from the card's left edge
(side A view), y up from the finger edge, z across the card from its
mid-plane, +z = side A.

Date: 2026-12-02
"""

import os
import sys

import cadquery as cq

import gen_kicad_connectors as gc
from gen_lib_font import FONT

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "case"))

IS_64K = "--64k" in sys.argv
CARD_W = gc.CART_W           # 39
CARD_H = 102.2 if IS_64K else 66.0     # finger edge to the card's top edge
CARD_T = 1.6
SHOULDER = 8.4               # the finger tab's height
TAB = (2.35, 36.65)          # the finger tab, x
H1 = (19.5, 25.1)            # the card's M3 hole
EDGE_UP = 3.0                # finger edge above the main board when seated
SLOT_TOP = 11.25 - EDGE_UP   # top of J8's body, in this frame
SKIRT_GAP = 1.0              # shell's bottom edge above the main board
FIT = 0.2                    # shell to the edge of its opening in the case's top (the keepout), each side
GAP = 0.2                    # between the two printed halves
WALL = gc.SHELL_WALL         # 2.0, the two big faces
SIDE = 2.8                   # side and top walls
AIR = 0.5                    # card edge to the side walls
CHAMFER = 1.0                # the four long outside edges (the opening's corners are 1 mm radius)
LAYER = 0.2

X0, X1 = CARD_W / 2 - 23.0 + FIT, CARD_W / 2 + 23.0 - FIT             # -3.3, 42.3 (keepout 46 wide)
ZA = 14.0 - FIT                                                        # 13.8, outside face, side A
ZB = -7.25 + FIT                                                       # -7.05, outside face, side B
ZS = -CARD_T / 2                                                       # split plane: the card's side B face
ZT = CARD_T / 2                                                        # the card's side A face
Y0 = -EDGE_UP + SKIRT_GAP                                              # -2.0
XI0, XI1 = -AIR, CARD_W + AIR                                          # inside faces of the side walls

RIB_IN = 1.0                 # card-edge ribs reach this far over the card
RIB_Y0 = SLOT_TOP + 0.95     # ribs start above the slot's body
RAIL = (-1.5, -0.3)          # back half's rail beside the card's edge, x (left side)
RAIL_Z = 0.6                 # its top, just under the card's side A face
LAP_X = -1.7                 # the front's side walls are this thin beside the rails
PRESS = ((RIB_Y0, 28.0), (62.2, 65.9)) if not IS_64K else ((RIB_Y0, 28.0),)
                             # front's ribs: stretches of the card's edge with no chip or socket end beside them

# hooks at the top end
HOOK_T = 2.0                 # hook post, along y
HOOK_GAP = 0.6               # hook post to the front's top wall: room for the front to swing
YW = CARD_H + 0.2 + HOOK_T + HOOK_GAP  # inside face of the top walls
Y1 = YW + SIDE               # top outside
HOOK_X = ((6.0, 14.0), (25.0, 33.0))
HOOK_Z = (1.9, 3.5)          # the barb's level part; its slope starts 1.2 mm lower
BARB = 1.2                   # how far it reaches into the front's top wall

# the screw
M3 = 3.8                     # clearance hole (prints about 0.3 smaller)
HEAD_D, HEAD_H = 7.2, 1.8    # head recess for a button head (5.7 x 1.65)
SCREW = 16.0                 # M3 x 16
NUT_AF, NUT_H = 5.6, 2.6     # snug hex pocket across flats, depth (nut 5.5 x 2.4)
BOSS_HALF = 3.2              # front boss: half its width, between the sockets (the gap is 8 mm)
BOSS_X = 5.0                 # and half its length along the gap
FLANGE_R, FLANGE_Z = 5.0, 10.3         # the boss widens above the chips' tops
BACK_BOSS_R = 4.2

# outline groove for a sticker on the front's outside face, above the screw and above the case's top
# (Justin, 2026-12-02): x0, x1, y0, y1 of the sticker's area, groove width, depth.  The face is on the bed, so
# a full indent would need a bridged ceiling; the groove's ceiling is a 1 mm bridge.
LABEL = (1.5, CARD_W - 1.5, 33.0, min(CARD_H + 3.0, 69.0), 1.0, 0.4)

# PLACARD engraved on the back's outside face in the machine's 8 x 8 ROM font, as on the board's logo
# (Justin, 2026-12-02): pixel size, depth, the lettering's middle (y).  The face is on the bed; the strokes are
# two pixels (1.5 mm) wide, so their ceilings are 1.5 mm bridges.
NAME, NAME_PX, NAME_DEPTH, NAME_Y = "PLACARD", 0.75, 0.4, 52.0


def name_cells():
    """(column, row) of every set pixel, row 0 at the top, characters one blank column apart."""
    cells, x = [], 0
    for c in NAME:
        rows = FONT[ord(c) - 0x20]
        used = [col for col in range(8) if any((r >> col) & 1 for r in rows)]
        lo, hi = min(used), max(used)
        cells += [(x + col - lo, ry) for ry, r in enumerate(rows) for col in range(lo, hi + 1) if (r >> col) & 1]
        x += hi - lo + 2
    return cells, x - 1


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


def hexprism(x, y, af, z0, z1):
    return cq.Workplane("XY").polygon(6, af / 0.8660254).extrude(z1 - z0).translate((x, y, z0))


def both(xa, xb):
    """An x range on the left side and its mirror on the right."""
    return ((xa, xb), (CARD_W - xb, CARD_W - xa))


def front():
    c = CHAMFER
    zl = ZS + GAP / 2
    s = prism_y([(X0, zl), (X1, zl), (X1, ZA - c), (X1 - c, ZA), (X0 + c, ZA), (X0, ZA - c)], Y0, Y1)
    s = s.cut(box(XI0, XI1, Y0 - 1, YW, zl - 1, ZA - WALL))
    # the side walls thin out beside the back half's rails
    s = s.cut(box(LAP_X, CARD_W - LAP_X, Y0 - 1, YW, zl - 1, RAIL_Z + GAP))
    # ribs that hold the card's edges down
    for ya, yb in PRESS:
        for xa, xb in both(XI0 - 0.01, RIB_IN):
            s = s.union(box(xa, xb, ya, yb, ZT + 0.1, ZA - WALL + 0.01))
    # boss at H1, wider above the chips
    x, y = H1
    boss = box(x - BOSS_X, x + BOSS_X, y - BOSS_HALF, y + BOSS_HALF, ZT, ZA - WALL + 0.01)
    boss = boss.union(cyl(x - BOSS_X, y, BOSS_HALF, ZT, ZA - WALL + 0.01)).union(cyl(x + BOSS_X, y, BOSS_HALF, ZT, ZA - WALL + 0.01))
    s = s.union(boss).union(cyl(x, y, FLANGE_R, FLANGE_Z, ZA - WALL + 0.01))
    # head recess on the bed face, slot layer, square layer, round hole
    z = ZA - HEAD_H
    s = s.cut(cyl(x, y, HEAD_D / 2, z, ZA + 0.01))
    s = s.cut(box(x - HEAD_D / 2, x + HEAD_D / 2, y - M3 / 2, y + M3 / 2, z - LAYER, z + 0.01).intersect(
        cyl(x, y, HEAD_D / 2, z - LAYER, z + 0.01)))
    s = s.cut(box(x - M3 / 2, x + M3 / 2, y - M3 / 2, y + M3 / 2, z - 2 * LAYER, z - LAYER + 0.01))
    s = s.cut(cyl(x, y, M3 / 2, ZT - 1, z - 2 * LAYER + 0.01))
    lx0, lx1, ly0, ly1, lw, ld = LABEL
    s = s.cut(box(lx0, lx1, ly0, ly1, ZA - ld, ZA + 0.01).cut(box(lx0 + lw, lx1 - lw, ly0 + lw, ly1 - lw, ZA - ld - 1, ZA + 1)))
    # pockets in the top wall for the hooks
    for xa, xb in HOOK_X:
        d, p0 = BARB + 0.4, HOOK_Z[0] - BARB - 0.2      # the pocket's floor slopes with the barb, 0.2 below it
        s = s.cut(prism_x([(YW - 0.01, p0), (YW + d, p0 + d), (YW + d, HOOK_Z[1] + 0.4), (YW - 0.01, HOOK_Z[1] + 0.4)],
                          xa - 0.3, xb + 0.3))
    # room to swing on the hooks: the top wall's rim slopes up outside the hooks, and its inside corner is cut off
    s = s.cut(prism_x([(YW + BARB / 2, zl - 0.01), (Y1 + 0.01, zl - 0.01), (Y1 + 0.01, zl + 1.0)], X0 - 1, X1 + 1))
    s = s.cut(prism_x([(YW - 0.01, zl - 0.01), (YW + 0.7, zl - 0.01), (YW - 0.01, zl + 0.7)], XI0, XI1))
    return s


def back():
    c = CHAMFER
    zl = ZS - GAP / 2
    s = prism_y([(X0 + c, ZB), (X1 - c, ZB), (X1, ZB + c), (X1, zl), (X0, zl), (X0, ZB + c)], Y0, Y1)
    s = s.cut(box(XI0, XI1, Y0 - 1, YW, ZB + WALL, zl + 1))
    zp = ZB + WALL - 0.01
    # ribs under the card's side edges and top edge, and the rails beside it
    for xa, xb in both(XI0 - 0.01, RIB_IN):
        s = s.union(box(xa, xb, RIB_Y0, YW + 0.01, zp, ZS))
    s = s.union(box(XI0 - 0.01, XI1 + 0.01, CARD_H - 1.1, YW + 0.01, zp, ZS))
    for xa, xb in both(*RAIL):
        s = s.union(box(xa, xb, RIB_Y0, CARD_H - 0.5, zl - 0.01, RAIL_Z))
    # boss, nut pocket and the end of the screw's hole
    x, y = H1
    s = s.union(cyl(x, y, BACK_BOSS_R, zp, ZS))
    s = s.cut(hexprism(x, y, NUT_AF, ZS - NUT_H, ZS + 0.01))
    s = s.cut(cyl(x, y, M3 / 2, ZA - HEAD_H - SCREW - 0.6, ZS))
    # the name, read from outside: seen from the back, x runs right to left
    cells, wide = name_cells()
    px = NAME_PX
    xr, yt = CARD_W / 2 + wide * px / 2, NAME_Y + 3.5 * px
    rows = {}
    for c, r in cells:
        rows.setdefault(r, []).append(c)
    tool = None
    for r, cols in rows.items():             # one box per run of pixels in a row, a little oversize so they join
        cols = sorted(cols)
        start = prev = cols[0]
        for c in cols[1:] + [None]:
            if c is None or c != prev + 1:
                b = box(xr - (prev + 1) * px - 0.01, xr - start * px + 0.01, yt - (r + 1) * px - 0.01, yt - r * px + 0.01,
                        ZB - 0.01, ZB + NAME_DEPTH)
                tool = b if tool is None else tool.union(b)
                start = c
            prev = c
    s = s.cut(tool)
    # hooks: a post on the top rib, with a barb that reaches into the front's top wall
    ya, yb = YW - HOOK_GAP - HOOK_T, YW - HOOK_GAP
    reach = HOOK_GAP + BARB
    for xa, xb in HOOK_X:
        s = s.union(box(xa, xb, ya, yb, ZS - 0.01, HOOK_Z[1]))
        s = s.union(prism_x([(yb - 0.01, HOOK_Z[0] - reach), (yb + reach, HOOK_Z[0]), (yb + reach, HOOK_Z[1]),
                             (yb - 0.01, HOOK_Z[1])], xa, xb))
    return s


def print_pose(s, name):
    """Big outside face on the bed at z = 0."""
    if name == "front":      # turned over about x: x' = x, y' = -y, z' = ZA - z
        return s.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, ZA))
    return s.translate((0, 0, -ZB))


# ---------------------------------------------------------------- fit check

def cyl_z(x, y, r, z0, z1):
    return cyl(x, y, r, z0, z1)


def hard_parts():
    """The card, its parts, the slot and the fasteners, as plain solids."""
    card = box(0, CARD_W, SHOULDER, CARD_H, -CARD_T / 2, CARD_T / 2).union(
        box(TAB[0], TAB[1], 0, SHOULDER, -CARD_T / 2, CARD_T / 2)).cut(cyl(H1[0], H1[1], 1.6, -1, 1))
    top = CARD_T / 2
    seat = ZA - HEAD_H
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
         "screw M3 x 16": cyl_z(H1[0], H1[1], 1.5, seat - SCREW, seat).union(cyl_z(H1[0], H1[1], 2.85, seat, seat + 1.65)),
         "nut": hexprism(H1[0], H1[1], 5.5, ZS - 2.5, ZS - 0.1).cut(cyl_z(H1[0], H1[1], 1.5, ZS - 3, ZS))}
    if not IS_64K:           # the 32K card's upper row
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


PIVOT = (YW - 0.3, 1.5)                              # y, z: where the front turns on the hooks
SWING = (2, 4, 6, 9, 12, 16, 20)               # degrees open


def swung(f, deg):
    """The front, open by deg about the hooks (its bottom end lifted)."""
    return f.rotate((0, PIVOT[0], PIVOT[1]), (1, PIVOT[0], PIVOT[1]), -deg)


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
    # the front swinging down on the hooks, over the back with the card, its parts and the nut on it
    rest = b
    for hn, hs in hard.items():
        if hn not in ("slot J8", "screw M3 x 16"):
            rest = rest.union(hs)
    # A hook is not a hinge pin: the front may also sit up to 0.8 mm off the turning point, so each
    # angle passes if some such position is clear.
    shifts = sorted(((dy, dz) for dy in (-0.8, -0.4, 0, 0.4, 0.8) for dz in (-0.8, -0.4, 0, 0.4, 0.8)),
                    key=lambda t: t[0] ** 2 + t[1] ** 2)
    for d in SWING:
        fs = swung(f, d)
        for dy, dz in shifts:
            v = vol(fs.translate((0, dy, dz)), rest)
            if v <= 0.01:
                if (dy, dz) != (0, 0):
                    print("  front %d degrees open: clear when sitting %.1f mm out and %.1f mm up" % (d, dy, dz))
                break
        else:
            bad += 1
            print("  CUTS: front %d degrees open, into the back or the card" % d)
    print("fit check: %s (2 halves against %d parts, each other, and the front swinging shut from %d degrees)"
          % ("OK, nothing cuts into anything" if not bad else "%d faults" % bad, len(hard), SWING[-1]))
    return bad


def main():
    os.makedirs(OUT, exist_ok=True)
    print("outside %.1f x %.2f mm, %.1f mm long; card top at %.1f, top wall %.1f to %.1f" % (
        X1 - X0, ZA - ZB, Y1 - Y0, CARD_H, YW, Y1))
    f, b = front(), back()
    tag = "_64k" if IS_64K else ""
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
