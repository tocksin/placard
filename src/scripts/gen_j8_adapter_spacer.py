#!/usr/bin/env python3
"""Printed spacer for the rev A cartridge slot adapter (kicad/j8_adapter/, gen_kicad_j8_adapter.py).

It sits between the main board and the adapter board: it sets the 4 mm gap, takes the push when a
cartridge goes in, and leaves one window for the 64 wires.  Bambu A1, no supports.

Print orientation: flat, the face that touches the MAIN BOARD on the bed (z = 0); the face that
touches the adapter board is up (z = 4).  Every recess opens upward, so nothing overhangs.

Coordinates are the slot's own (A1 at x 0, A row at +y, as in the board files).  Sizes of the
connector's tails and pegs are from Molex SD-87715-207 rev J4 (tail 2.54 +0.25/-0.10, peg 4.40
+/- 0.20 below the housing, peg 2.15 mm); R13's place is from the rev A board file.

  pip install cadquery;  python3 src/scripts/gen_j8_adapter_spacer.py OUTDIR
"""
import os
import sys

import cadquery as cq

H = 4.0                       # gap between the boards
X_MIN, X_MAX, Y_MIN, Y_MAX = -4.0, 37.5, -15.1, 5.0    # the adapter board's outline
D = -10.0                     # connector axis
WX0, WX1 = -0.8, 33.8         # windows and trenches along the contacts (x 0 to 33)
PIN_WIN = ((-3.65, 3.65),)     # one through window for the four rows of wires (rows at 1.0 and 2.9 mm each side)
TRENCH = ((D + 0.6, D + 3.85), (D - 3.85, D - 0.6))     # room for the connector's solder tails
TRENCH_DEPTH = 2.0            # tails stand at most 1.2 mm under a 1.6 mm board, plus solder
PEGS = ((11.65, D), (34.8, D))
PEG_D, PEG_DEPTH = 2.9, 3.4   # pegs reach at most 3.0 mm under the board; 0.6 mm floor is left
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


def build():
    s = box(X_MIN, X_MAX, Y_MIN, Y_MAX, 0, H)
    s = s.cut(box(X_MIN - 1, R13[0], Y_MIN - 1, R13[1], -1, H + 1))
    for y0, y1 in PIN_WIN:
        s = s.cut(box(WX0, WX1, y0, y1, -1, H + 1))
    for y0, y1 in TRENCH:
        s = s.cut(box(WX0, WX1, y0, y1, H - TRENCH_DEPTH, H + 1))
    for x, y in PEGS:
        s = s.cut(cq.Workplane("XY").circle(PEG_D / 2).extrude(PEG_DEPTH + 1).translate((x, y, H - PEG_DEPTH)))
    # chamfers on the top edges beside the connector's solder joints
    for (y0, y1) in TRENCH:
        s = s.cut(wedge(WX0, WX1, y0, -1, H, 1)).cut(wedge(WX0, WX1, y1, 1, H, 1))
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
    tails = min(gap(y0, y1, D + s * r) - 0.5 for (y0, y1), s in zip(TRENCH, (1, -1)) for r in (1.25, 3.25))
    rows.append(("connector pads (1.0 mm) to the chamfered top of the trench sides", tails + CH))
    rows.append(("trench depth less the longest tail (1.19 mm)", TRENCH_DEPTH - 1.19))
    rows.append(("peg pocket radius less the peg (2.15 mm)", PEG_D / 2 - 2.15 / 2))
    rows.append(("peg pocket depth less the longest peg (3.0 mm under the board)", PEG_DEPTH - 3.0))
    rows.append(("R13 body (2.5 mm, centre y -13.1) to the cut edge", R13[1] - (-13.1 + 1.25)))
    rows.append(("R13 pad at x 8.58 (1.6 mm) to the cut edge", R13[0] - (8.58 + 0.8)))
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
    bb = part.val().BoundingBox()
    print("spacer %.2f x %.2f x %.2f mm, volume %.0f mm3" % (bb.xlen, bb.ylen, bb.zlen, part.val().Volume()))
    print("fit check:")
    sys.exit(0 if fit_check() else 1)
