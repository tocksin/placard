#!/usr/bin/env python3
"""Printed spacer for the rev A cartridge slot adapter (kicad/j8_adapter_2layer/, gen_kicad_j8_adapter.py).

It sits between the main board and the adapter board: it sets the 4 mm gap, takes the push when a
cartridge goes in (at the two ends of the connector and along its pin side; the space under the
connector is open), and guides the 64 pins or wires.  Bambu A1, no supports.

Print orientation: flat, the face that touches the MAIN BOARD on the bed (z = 0); the face that
touches the adapter board is up (z = 4).  Every recess opens upward, so nothing overhangs.

Coordinates are the slot's own (A1 at x 0, A row at +y, as in the board files).  Sizes of the
connector's tails and pegs are from Molex SD-87715-207 rev J4 (tail 2.54 +0.25/-0.10, peg 4.40
+/- 0.20 below the housing, peg 2.15 mm); R13's place is from the rev A board file.

  pip install cadquery;  python3 src/scripts/gen_j8_adapter_spacer.py OUTDIR
"""
import math
import os
import sys

import cadquery as cq

H = 4.0                       # gap between the boards
X_MIN, X_MAX, Y_MIN, Y_MAX = -4.0, 37.5, -15.1, 5.0    # the adapter board's outline
D = -10.0                     # connector axis
WX0, WX1 = -0.8, 33.8         # windows and trenches along the contacts (x 0 to 33)
PIN_WIN = ((-3.65, 3.65),)     # one through window for the four rows of wires (rows at 1.0 and 2.9 mm each side)
OPEN_Y1 = D + 3.85            # the opening under the connector ends here (outer tail row is at D + 3.25)
PEGS = ((11.65, D), (34.8, D))
PEG_D, PEG_DEPTH = 2.8, 3.4   # pegs reach at most 3.0 mm under the board; 0.6 mm floor is left
R13 = (9.8, -11.25)           # main board resistor R13 lies under this corner: x below, y below are cut away
CH = 0.3


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def wedge(x0, x1, y_edge, into, z_edge, up):
    """A 45 degree cut along x at the edge (y_edge, z_edge): 'into' is +1/-1 toward the solid in y,
    'up' is +1 when the edge is on the top face and -1 on the bed face."""
    pts = [(y_edge - into * 0.01, z_edge + up * 0.01), (y_edge + into * CH, z_edge + up * 0.01),
           (y_edge - into * 0.01, z_edge - up * CH)]
    return cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0).translate((x0, 0, 0))


HOLE_D = 1.1                  # drawn size of a pin or wire hole; prints about 0.4 mm smaller (drawn 1.0 printed about 0.6 mm in PLA, 2026-12-09)
CONE_D = 1.7                  # mouth of the 45 degree guide cone on the adapter side
FOOT = 0.2                    # 45 degree chamfer on the bed side, so first-layer squish does not close the hole
# Pin version: Mill-Max 3128-1-00-15-00-00-08-0 (catalog page "Male PCB pins": 0.51 mm both ends, shoulder
# 1.17 x 0.51 mm, 2.54 mm one side of the shoulder and 6.35 mm the other).  The shoulder sits against the
# underside of the adapter board, in a shallow recess over the whole pin field.
PIN_D, SHOULDER_D, SHOULDER_T, PIN_SHORT, PIN_LONG = 0.51, 1.17, 0.51, 2.54, 6.35
RECESS = 0.7                  # depth of the recess for the shoulders
BOARD_T = 1.6
PIN_CONE_D = 1.4              # guide cone mouth in the recess floor: stays inside the recess at the edge rows
# A hole with few holes beside it prints tighter than one in a group (six prints 2026-12-21: at drawn 1.1 the
# grouped holes were good, the four that stand alone or nearly alone were closed).  Those are drawn wider.
NEAR = 2.2                    # holes closer than this count as neighbors (the pattern's nearest spacings are 2.0 and 2.15)
LONE_D = {0: 1.4, 1: 1.3}     # drawn size by number of neighbors; two or more get HOLE_D (cone mouth stays PIN_CONE_D)


# Contacts that carry a net on rev A's J8 (the J8 table in gen_kicad_j8_adapter.py, read from the rev A
# board file): 33 signals, 8 grounds, 2 for +5 V.  The other 21 are spares.
USED = {"A": (1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 13, 14, 15, 16, 17, 18, 19, 21, 22, 24, 25, 27, 29, 30, 31, 32),
        "B": (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 16, 21, 22, 27, 31)}


def wire_xy(used_only=False):
    """The 64 rev A holes: contact n at x n-1 (n+1 after the key), odd contacts 2.9 mm out, even 1.0 mm,
    A row at +y and B row at -y.  used_only=True leaves out the 21 spare contacts."""
    for n in range(1, 33):
        x = n - 1 if n <= 11 else n + 1
        y = 2.9 if n % 2 else 1.0
        if not used_only or n in USED["A"]:
            yield x, y
        if not used_only or n in USED["B"]:
            yield x, -y


def sized_holes(used_only=False):
    """Each hole with its drawn size: wider where it has fewer than two neighbors within NEAR."""
    pts = list(wire_xy(used_only))
    for x, y in pts:
        n = sum(1 for q in pts if q != (x, y) and math.hypot(q[0] - x, q[1] - y) < NEAR)
        yield x, y, LONE_D.get(n, HOLE_D)


def wire_hole(x, y, d=None, h=H, over=0.5, cone=None):
    """One guided hole as a solid to cut away: cone on top, straight bore, small chamfer at the bed."""
    d = d or HOLE_D
    cone = cone or CONE_D
    c = (cone - d) / 2
    top = [(d / 2, h - c), (cone / 2, h)] if c > 0.01 else []       # no cone when the bore is as wide as its mouth
    prof = [(0, -0.5), (d / 2 + FOOT + 0.5, -0.5), (d / 2, FOOT)] + top + [(max(cone, d) / 2, h + over), (0, h + over)]
    return cq.Workplane("XZ").polyline(prof).close().revolve(360, (0, 0, 0), (0, 1, 0)).translate((x, y, 0))


def build(holes=False, pins=False, used_only=False):
    """holes=False: one open window for the wires.  holes=True: a guided hole for each wire (walls between
    holes are 0.9 to 1.05 mm, under the usual 1.2 mm, by Justin's choice 2026-12-09).  pins=True: the same
    holes for 3128-1 pins, under a recess that clears their shoulders."""
    s = box(X_MIN, X_MAX, Y_MIN, Y_MAX, 0, H)
    s = s.cut(box(X_MIN - 1, R13[0], Y_MIN - 1, R13[1], -1, H + 1))
    if pins:
        for y0, y1 in PIN_WIN:
            s = s.cut(box(WX0, WX1, y0, y1, H - RECESS, H + 1))
        for x, y, d in sized_holes(used_only):
            s = s.cut(wire_hole(x, y, d, h=H - RECESS, over=0.1, cone=PIN_CONE_D))
    elif holes:
        for x, y in wire_xy():
            s = s.cut(wire_hole(x, y))
    else:
        for y0, y1 in PIN_WIN:
            s = s.cut(box(WX0, WX1, y0, y1, -1, H + 1))
    # open under the connector (Justin 2026-12-09: keep that space clear for modifications): one through
    # opening from the board's outer edge to the rib beside the pin field.  Support is left at the two ends
    # of the connector and along its pin side.
    s = s.cut(box(WX0, WX1, Y_MIN - 1, OPEN_Y1, -1, H + 1))
    x, y = PEGS[1]
    s = s.cut(cq.Workplane("XY").circle(PEG_D / 2).extrude(PEG_DEPTH + 1).translate((x, y, H - PEG_DEPTH)))
    s = s.cut(wedge(WX0, WX1, OPEN_Y1, 1, H, 1))      # chamfer beside the connector's solder joints
    return s


STRIP_SIZES = (0.8, 0.9, 1.0, 1.1, 1.2)


def build_strip():
    """Test strip: three holes of each drawn size at the real 2 mm pitch and row spacing, smallest at the
    end with the cut corner.  Push the wire through each group to pick HOLE_D."""
    L = 6 * len(STRIP_SIZES) + 2
    s = box(0, L, 0, 6, 0, H)
    s = s.cut(cq.Workplane("XY").polyline([(-1, -1), (2, -1), (-1, 2)]).close().extrude(H + 2).translate((0, 0, -1)))
    for i, d in enumerate(STRIP_SIZES):
        x0 = 3 + 6 * i
        for dx, y in ((0, 2.05), (2, 2.05), (1, 3.95)):
            s = s.cut(wire_hole(x0 + dx, y, d))
    return s


def fit_check():
    """Every wire, solder tail, peg and R13 against the solid, with the clearance each one gets."""
    rows = []
    def gap(lo, hi, v):
        return min(v - lo, hi - v)
    worst = min(gap(y0, y1, s * y) - 0.255 for y0, y1 in PIN_WIN for y in (1.0, 2.9) for s in (1, -1))
    rows.append(("wires (0.51 mm) to the window sides", worst))
    rows.append(("wall beside the window, less the 1.2 mm least width", Y_MAX - PIN_WIN[0][1] - 1.2))
    rows.append(("wires to the window ends", min(0 - WX0, WX1 - 33) - 0.255))
    rows.append(("connector pads (1.0 mm) to the chamfered top of the rib", OPEN_Y1 - (D + 3.25) - 0.5 + CH))
    rows.append(("rib between the pin field and the opening, less 1.2 mm", PIN_WIN[0][0] - OPEN_Y1 - 1.2))
    rows.append(("end legs: narrower one, less 2 mm", min(WX0 - X_MIN, X_MAX - WX1) - 2.0))
    rows.append(("wall round the end peg pocket to the board end, less 1.2 mm", X_MAX - (PEGS[1][0] + PEG_D / 2) - 1.2))
    rows.append(("peg pocket radius less the peg (2.15 mm)", PEG_D / 2 - 2.15 / 2))
    rows.append(("peg pocket depth less the longest peg (3.0 mm under the board)", PEG_DEPTH - 3.0))
    rows.append(("R13 body (2.5 mm, centre y -13.1) to the cut edge", R13[1] - (-13.1 + 1.25)))
    rows.append(("R13 pad at x 8.58 (1.6 mm) to the cut edge", R13[0] - (8.58 + 0.8)))
    rows.append(("pin version: shoulder (1.17 mm) to the recess sides", PIN_WIN[0][1] - 2.9 - SHOULDER_D / 2))
    rows.append(("pin version: shoulder to the recess ends", min(0 - WX0, WX1 - 33) - SHOULDER_D / 2))
    rows.append(("pin version: recess depth less the shoulder (0.51 mm)", RECESS - SHOULDER_T))
    lone = [(x, y, d) for x, y, d in sized_holes(True) if d != HOLE_D]
    pts = list(wire_xy(True))
    rows.append(("pin version, used holes: wall beside a widened hole, less 0.7 mm",
                 min(math.hypot(q[0] - x, q[1] - y) - d / 2 - HOLE_D / 2 for x, y, d in lone for q in pts if q != (x, y)) - 0.7))
    rows.append(("pin version: short end out of the top of the adapter board", PIN_SHORT - BOARD_T))
    rows.append(("pin version: long end out of the bottom of the main board", PIN_LONG - (H - SHOULDER_T) - BOARD_T))
    ok = True
    for name, v in rows:
        flag = "OK" if v >= 0.1 else "TOO TIGHT"
        ok &= v >= 0.1
        print("  %-66s %5.2f mm  %s" % (name, v, flag))
    return ok


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    part = build()
    cq.exporters.export(part, os.path.join(out, "j8_adapter_spacer.stl"), tolerance=0.01, angularTolerance=0.1)
    cq.exporters.export(part, os.path.join(out, "j8_adapter_spacer.step"))
    for name, p in (("j8_adapter_spacer_holes", build(holes=True)), ("j8_adapter_spacer_pins", build(pins=True)),
                    ("j8_adapter_spacer_pins_used", build(pins=True, used_only=True)),
                    ("wire_hole_test_strip", build_strip())):
        cq.exporters.export(p, os.path.join(out, name + ".stl"), tolerance=0.01, angularTolerance=0.1)
        cq.exporters.export(p, os.path.join(out, name + ".step"))
    bb = part.val().BoundingBox()
    print("spacer %.2f x %.2f x %.2f mm, volume %.0f mm3" % (bb.xlen, bb.ylen, bb.zlen, part.val().Volume()))
    print("fit check:")
    sys.exit(0 if fit_check() else 1)
