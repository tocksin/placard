#!/usr/bin/env python3
"""Rev A cartridge slot adapter (kicad/j8_adapter_2layer/): schematic, footprint, symbol and routed board.

Rev A's J8 footprint does not take the Molex 87715-9106 (RELEASES.md).  This small 2-layer board
carries the connector on the checked library footprint, 10 mm to one side of a copy of the rev A
hole pattern, and joins each contact to its own hole.  Sixty-four straight 0.5 mm wires go from
those holes down into the main board's J8 holes, through a printed spacer (gen_j8_adapter_spacer.py).

Sources: connector footprint = kicad/lib/placard.pretty (Molex SD-87715-207 rev J4); wire pin
pattern = J8's pads in the board file at git tag rev-A (positions, 0.65 mm drill; the pad here is wider than rev A's 0.95 mm, see RING).

Run with KiCad 9's python (pcbnew):  python3 src/scripts/gen_kicad_j8_adapter.py
"""
import json
import os
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
KDIR = os.path.join(HERE, "..", "..", "kicad")
LAYERS = int(os.environ.get("J8_LAYERS", "2"))     # the board is two layers; J8_LAYERS=4 writes the removed four-layer
                                                   # version (inner ground planes) into kicad/j8_adapter/ again
PROJ = "j8_adapter" if LAYERS == 4 else "j8_adapter_2layer"
PDIR = os.path.join(KDIR, PROJ)
LIB = "j8_adapter"        # the footprint and symbol library keep this name in both projects
DATE = "2026-12-09"
NS = uuid.UUID("6f1d5b46-2c59-4d0b-9a57-6a8a2b7d9e10")

D = -10.0                 # connector axis, mm from the wire pin pattern's axis (toward the B side)
X_MIN, X_MAX = -4.0, 37.5  # board outline in the slot's own coordinates (A1 at x 0, A row at +y)
Y_MIN, Y_MAX = -15.1, 5.0
OX, OY = 100.0, 100.0      # where the pattern's origin sits on the KiCad page
TRACK = 0.15
# Copper ring round every plated hole.  JLCPCB (capabilities page, 2026-12-09): two-layer 1 oz at least
# 0.18 mm, 0.25 recommended; multilayer at least 0.15, 0.20 recommended.  0.25 is used on both versions.
RING = float(os.environ.get("J8_RING", "0.25"))

# J8's nets on the rev A main board, by contact (rev-A board file).  None = spare contact.
J8 = {"A1": "GND", "A2": "+5V", "A3": "ADDR14", "A4": "ADDR7", "A5": "ADDR15", "A6": "ADDR13",
      "A7": "PIXEL_ENABLE", "A8": "ADDR8", "A9": "ADDR9", "A11": "GND", "A13": "ADDR11", "A14": "ADDR4",
      "A15": "ADDR3", "A16": "~{ROM_OE}", "A17": "ADDR2", "A18": "ADDR10", "A19": "ADDR1", "A21": "GND",
      "A22": "ADDR0", "A24": "DATABUS0", "A25": "DATABUS6", "A27": "DATABUS1", "A29": "DATABUS2",
      "A30": "DATABUS4", "A31": "GND", "A32": "DATABUS3",
      "B1": "GND", "B2": "+5V", "B3": "ADDR12", "B4": "CLK", "B5": "STALL_OUT", "B6": "RUN", "B7": "ADDR6",
      "B8": "PC_ENABLE", "B9": "ADDR5", "B10": "~{CART}", "B11": "GND", "B12": "STALL_IN",
      "B16": "~{CE_HI}", "B21": "GND", "B22": "DATABUS7", "B27": "DATABUS5", "B31": "GND"}
CONTACTS = [s + str(n) for s in "AB" for n in range(1, 33)]


def net_of(c):
    return J8.get(c) or "SPARE_" + c


def cx(n):
    """x of contact n: 1.0 mm pitch, the key takes two places after contact 11."""
    return n - 1 if n <= 11 else n + 1


def u(*k):
    return str(uuid.uuid5(NS, "/".join(str(i) for i in k)))


# ------------------------------------------------------------------ footprint and symbol
def pin_xy(c):
    """Rev A hole of a contact (the wrong pattern, copied on purpose): odd contacts on the outer rows."""
    side, n = c[0], int(c[1:])
    y = 2.9 if n % 2 else 1.0
    return cx(n), y if side == "A" else -y


def slot_xy(c):
    """The connector's own hole (Molex drawing): odd contacts on the inner rows."""
    side, n = c[0], int(c[1:])
    y = 1.25 if n % 2 else 3.25
    return cx(n), D + (y if side == "A" else -y)


def write_footprint():
    os.makedirs(os.path.join(PDIR, LIB + ".pretty"), exist_ok=True)
    name = "RevA_J8_Wire_Pins"
    o = ['(footprint "%s" (version 20221018) (generator gen_kicad_j8_adapter)' % name, '  (layer "F.Cu")',
         '  (descr "Copy of the rev A main board J8 hole pattern (git tag rev-A: rows 1.0 and 2.9 mm from the axis, '
         'odd contacts outer, 0.65 mm holes). Not a part: 64 straight 0.5 mm wires to the main board. '
         '(Placard, gen_kicad_j8_adapter.py)")',
         '  (attr through_hole exclude_from_pos_files)',
         '  (fp_text reference "REF**" (at 16.5 5.6) (layer "F.SilkS") hide (effects (font (size 1 1) (thickness 0.15))))',
         '  (fp_text value "%s" (at 16.5 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))' % name]
    for a, b in (((-0.9, -3.8), (33.9, -3.8)), ((33.9, -3.8), (33.9, 3.8)), ((33.9, 3.8), (-0.9, 3.8)), ((-0.9, 3.8), (-0.9, -3.8))):
        o.append('  (fp_line (start %g %g) (end %g %g) (stroke (width 0.1) (type solid)) (layer "F.Fab"))' % (a + b))
    for c in CONTACTS:
        x, y = pin_xy(c)
        shape = "rect" if c == "A1" else "circle"
        o.append('  (pad "%s" thru_hole %s (at %g %g) (size %g %g) (drill 0.65) (layers "*.Cu" "*.Mask"))' % (c, shape, x, y, 0.65 + 2 * RING, 0.65 + 2 * RING))
    o.append(")")
    open(os.path.join(PDIR, LIB + ".pretty", name + ".kicad_mod"), "w").write("\n".join(o) + "\n")


ROWS = {}      # contact -> row index on the schematic (A1 at the top, a gap, then B1)
for i, c in enumerate(CONTACTS):
    ROWS[c] = i + (2 if c[0] == "B" else 0)
ROW0 = 33      # rows above the symbol's origin


def symbol_text(prefix=""):
    top, bot = (ROW0 + 1) * 2.54, (ROW0 - 66) * 2.54
    o = ['(symbol "%sSlot_64" (pin_numbers hide) (pin_names (offset 1.016)) (in_bom yes) (on_board yes)' % prefix,
         '  (property "Reference" "J" (at -7.62 %g 0) (effects (font (size 2.54 2.54) bold) (justify left bottom)))' % (top + 1),
         '  (property "Value" "Slot_64" (at -7.62 %g 0) (effects (font (size 1.8 1.8)) (justify left top)))' % (bot - 1),
         '  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
         '  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
         '  (property "ki_description" "64-contact card edge slot, contacts in order A1-A32, B1-B32" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
         '  (symbol "Slot_64_0_1" (rectangle (start -7.62 %g) (end 2.54 %g) (stroke (width 0.254) (type default)) (fill (type background))))' % (top, bot),
         '  (symbol "Slot_64_1_1"']
    for c in CONTACTS:
        y = (ROW0 - ROWS[c]) * 2.54
        o.append('    (pin passive line (at 7.62 %g 180) (length 5.08) (name "%s" (effects (font (size 1.8 1.8)))) '
                 '(number "%s" (effects (font (size 1.27 1.27)))))' % (y, c, c))
    o += ["  )", ")"]
    return "\n".join(o)


def write_symbol_lib():
    open(os.path.join(PDIR, LIB + ".kicad_sym"), "w").write(
        "(kicad_symbol_lib (version 20220914) (generator gen_kicad_j8_adapter)\n" + symbol_text() + "\n)\n")
    open(os.path.join(PDIR, "sym-lib-table"), "w").write(
        '(sym_lib_table\n  (lib (name "j8_adapter")(type "KiCad")(uri "${KIPRJMOD}/j8_adapter.kicad_sym")(options "")'
        '(descr "Rev A cartridge slot adapter"))\n)\n')
    open(os.path.join(PDIR, "fp-lib-table"), "w").write(
        '(fp_lib_table\n  (lib (name "placard")(type "KiCad")(uri "${KIPRJMOD}/../lib/placard.pretty")(options "")'
        '(descr "Placard project footprints"))\n'
        '  (lib (name "j8_adapter")(type "KiCad")(uri "${KIPRJMOD}/j8_adapter.pretty")(options "")'
        '(descr "Rev A cartridge slot adapter"))\n)\n')


# ------------------------------------------------------------------ schematic
PARTS = {  # ref: (x, mirrored, value, footprint, extra fields)
    "J1": (104.14, False, "87715-9106", "placard:Molex_87715-9106_PCIe_x4_Vertical",
           {"Manufacturer": "Molex", "MPN": "87715-9106"}),
    "J2": (294.64, True, "64 wire pins to main board J8", "j8_adapter:RevA_J8_Wire_Pins",
           {"Manufacturer": "any", "MPN": "0.5 mm (24 AWG) tinned copper wire, 64 pieces 12 mm"}),
}
SY = 152.4       # y of the symbols' origin on the A3 sheet
ROOT = u("root")


def row_y(c):
    return round(SY - (ROW0 - ROWS[c]) * 2.54, 2)


def write_schematic():
    o = ['(kicad_sch (version 20230121) (generator eeschema)', '  (uuid %s)' % ROOT, '  (paper "A3")',
         '  (title_block (title "Placard: rev A cartridge slot adapter") (date "%s") (rev "A") (company "Placard computer") '
         '(comment 1 "Generated by src/scripts/gen_kicad_j8_adapter.py") '
         '(comment 2 "Every contact of the slot goes to the same contact of the main board\'s J8 holes") '
         '(comment 3 "Only for rev A main boards, whose J8 footprint does not take the connector"))' % DATE,
         "  (lib_symbols", "    " + symbol_text("j8_adapter:").replace("\n", "\n    "), "  )"]
    xa, xb = PARTS["J1"][0] + 7.62, PARTS["J2"][0] - 7.62
    rails = {"GND": 215.9, "+5V": 231.14}
    for c in CONTACTS:
        y, net = row_y(c), net_of(c)
        xs = [xa] + ([rails[net]] if net in rails else []) + [xb]
        for i, (p, q) in enumerate(zip(xs, xs[1:])):
            o.append('  (wire (pts (xy %g %g) (xy %g %g)) (stroke (width 0) (type default)) (uuid %s))' % (p, y, q, y, u("w", c, i)))
        o.append('  (label "%s" (at %g %g 0) (fields_autoplaced) (effects (font (size 1.8 1.8)) (justify left bottom)) (uuid %s))'
                 % (net, xa + 5.08, y, u("l", c)))
        if net in rails:
            o.append('  (junction (at %g %g) (diameter 0) (color 0 0 0 0) (uuid %s))' % (rails[net], y, u("j", c)))
    for net, x in rails.items():
        ys = [row_y(c) for c in CONTACTS if net_of(c) == net]
        ys = sorted(ys)
        for p, q in zip(ys, ys[1:]):
            o.append('  (wire (pts (xy %g %g) (xy %g %g)) (stroke (width 0) (type default)) (uuid %s))' % (x, p, x, q, u("rail", net, p)))
    for s, x, y, size in (
            ("Rev A cartridge slot adapter", 104.14, 38, 5),
            ("J1 is the real connector, on the footprint checked against the Molex drawing.", 104.14, 46, 2.5),
            ("J2 is a copy of the rev A board's J8 holes. A straight wire in each hole goes down to the main board.", 104.14, 51, 2.5),
            ("The contacts with no signal on J8 (SPARE_...) are joined through too, so the adapter also fits an expansion slot.", 104.14, 56, 2.5)):
        o.append('  (text "%s" (at %g %g 0) (effects (font (size %g %g)%s) (justify left bottom)) (uuid %s))'
                 % (s, x, y, size, size, " bold" if size > 4 else "", u("t", s)))
    for ref, (x, mir, value, fp, extra) in PARTS.items():
        top, bot = SY - (ROW0 + 1) * 2.54, SY + (66 - ROW0) * 2.54
        tx = x - 7.62 if not mir else x - 2.54
        o.append('  (symbol (lib_id "j8_adapter:Slot_64") (at %g %g 0)%s (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid %s)'
                 % (x, SY, " (mirror y)" if mir else "", u("sym", ref)))
        o.append('    (property "Reference" "%s" (at %g %g 0) (effects (font (size 2.54 2.54) bold) (justify left bottom)))' % (ref, tx, top - 1))
        o.append('    (property "Value" "%s" (at %g %g 0) (effects (font (size 1.8 1.8)) (justify left top)))' % (value, tx, bot + 1))
        o.append('    (property "Footprint" "%s" (at %g %g 0) (effects (font (size 1.27 1.27)) hide))' % (fp, x, SY))
        o.append('    (property "Datasheet" "~" (at %g %g 0) (effects (font (size 1.27 1.27)) hide))' % (x, SY))
        for k, v in extra.items():
            o.append('    (property "%s" "%s" (at %g %g 0) (effects (font (size 1.27 1.27)) hide))' % (k, v, x, SY))
        for c in CONTACTS:
            o.append('    (pin "%s" (uuid %s))' % (c, u("pin", ref, c)))
        o.append('    (instances (project "%s" (path "/%s" (reference "%s") (unit 1))))' % (PROJ, ROOT, ref))
        o.append("  )")
    o += ['  (sheet_instances (path "/" (page "1")))', ")"]
    open(os.path.join(PDIR, PROJ + ".kicad_sch"), "w").write("\n".join(o) + "\n")


# ------------------------------------------------------------------ routes
A_START, A2_START = 1.30, 1.50     # where the two B.Cu tracks of a column turn, mm below the pattern's axis
S1, S2 = 0.35, 0.55                # the same for the F.Cu pair below the connector's first row
Y_OUT = -3.7                       # tracks leave the wire pin pattern here
C_AE, C_AO, C_BO, C_BE = D + 3.25, D + 1.25, D - 1.25, D - 3.25


def routes():
    """(layer, net, [points]) for every contact that is not ground.  One pattern repeats every 2 mm:
    the A contacts run on the bottom, the B contacts on top, two tracks in each gap between holes."""
    out = []
    for n in range(1, 33):
        x = cx(n)
        a, b = "A%d" % n, "B%d" % n
        if n % 2:                  # odd contact: x is even, this is its own column
            x0 = x
            pa = [(x0, 2.9), (x0 - 0.15, 2.3), (x0 - 0.15, -A2_START), (x0 + 0.85, -A2_START - 1), (x0 + 0.85, Y_OUT),
                  (x0, Y_OUT - 0.85), (x0, C_AO)]
            pb = [(x0, -2.9), (x0, Y_OUT), (x0 - 0.15, Y_OUT - 0.15), (x0 - 0.15, C_AE - S2), (x0 + 0.85, C_AE - S2 - 1),
                  (x0 + 0.85, C_AO - 0.7), (x0, C_AO - 1.55), (x0, C_BO)]
        else:                      # even contact: it shares the column on its left
            x0 = x - 1
            pa = [(x, 1.0), (x0 + 0.15, 0.15), (x0 + 0.15, -A_START), (x0 + 1.15, -A_START - 1), (x0 + 1.15, Y_OUT - 0.5),
                  (x, Y_OUT - 0.65), (x, C_AE)]
            pb = [(x, -1.0), (x, Y_OUT), (x0 + 0.15, Y_OUT - 0.85), (x0 + 0.15, C_AE - S1), (x0 + 1.15, C_AE - S1 - 1),
                  (x0 + 1.15, C_AO - 0.7)]
            if n == 12:            # bows round the connector's peg hole in the key gap
                pb[-1] = (x0 + 1.15, C_AO - 0.55)
                pb += [(x + 0.32, C_AO - 0.8), (x + 0.32, C_BO + 0.65), (x, C_BO + 0.3), (x, C_BE)]
            else:
                pb += [(x0 + 1.15, C_AO - 1.2), (x, C_AO - 1.35), (x, C_BE)]
        if net_of(a) != "GND" or LAYERS == 2:      # four layers: ground goes through the two planes
            out.append(("B.Cu", net_of(a), pa))
        if net_of(b) != "GND" or (LAYERS == 2 and n != 11):   # B11's path would cross the key-gap peg hole;
            out.append(("F.Cu", net_of(b), pb))                # it is ground and the pours reach it
    return out


# ------------------------------------------------------------------ project file and board
def write_project():
    pro = {"board": {"design_settings": {
               "defaults": {"zones": {"min_clearance": 0.2}},
               "rules": {"min_clearance": 0.15, "min_connection": 0.15, "min_copper_edge_clearance": 0.3,
                         "min_hole_clearance": 0.35, "min_hole_to_hole": 0.5, "min_through_hole_diameter": 0.3,
                         "min_track_width": 0.15, "min_via_annular_width": 0.15, "min_via_diameter": 0.6,
                         "min_silk_clearance": 0.15, "min_text_height": 0.8, "min_text_thickness": 0.12,
                         "solder_mask_to_copper_clearance": 0.0, "max_error": 0.005},
               # J2 is a hole pattern, not a part, so it has no courtyard (the cartridge shell does reach over it)
               "rule_severities": {"missing_courtyard": "ignore",
                                   # J1 is the library footprint with wider pads (RING), on purpose
                                   "lib_footprint_mismatch": "ignore"},
               "track_widths": [0.0, 0.15], "via_dimensions": [{"diameter": 0.0, "drill": 0.0}]}},
           "meta": {"filename": PROJ + ".kicad_pro", "version": 1},
           "net_settings": {"classes": [{"name": "Default", "clearance": 0.15, "track_width": 0.15, "via_diameter": 0.6,
                                         "via_drill": 0.3, "bus_width": 12, "wire_width": 6, "line_style": 0,
                                         "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2,
                                         "microvia_diameter": 0.3, "microvia_drill": 0.1,
                                         "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}],
                            "meta": {"version": 3}},
           "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []}, "sheets": [[ROOT, "Root"]], "text_variables": {}}
    json.dump(pro, open(os.path.join(PDIR, PROJ + ".kicad_pro"), "w"), indent=2)


def write_board():
    import pcbnew
    mm = pcbnew.FromMM
    P = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
    path = os.path.join(PDIR, PROJ + ".kicad_pcb")
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(LAYERS)
    b.GetDesignSettings().SetBoardThickness(mm(1.6))
    tb = b.GetTitleBlock()
    tb.SetTitle("PLACARD rev A cartridge slot adapter"); tb.SetDate(DATE); tb.SetRevision("A"); tb.SetCompany("Placard computer")
    tb.SetComment(0, "Generated by src/scripts/gen_kicad_j8_adapter.py")
    nets = {}
    for c in CONTACTS:
        n = net_of(c)
        if n not in nets:
            nets[n] = pcbnew.NETINFO_ITEM(b, "/" + n); b.Add(nets[n])   # local labels on the root sheet
    io = pcbnew.PCB_IO_KICAD_SEXPR()
    for ref, (lib, name, at) in {"J1": (os.path.join(KDIR, "lib", "placard.pretty"), "Molex_87715-9106_PCIe_x4_Vertical", (0, D)),
                                 "J2": (os.path.join(PDIR, LIB + ".pretty"), "RevA_J8_Wire_Pins", (0, 0))}.items():
        fp = io.FootprintLoad(lib, name)
        fp.SetReference(ref); fp.SetValue(PARTS[ref][2])
        fp.SetFPID(pcbnew.LIB_ID(PARTS[ref][3].split(":")[0], name))
        fp.SetPath(pcbnew.KIID_PATH("/" + u("sym", ref)))
        fp.SetPosition(P(*at))
        for pad in fp.Pads():
            if pad.GetNumber():
                pad.SetNet(nets[net_of(pad.GetNumber())])
                d = pcbnew.ToMM(pad.GetDrillSize().x) + 2 * RING     # the library pad is 1.0 on a 0.70 hole
                pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(mm(d), mm(d)))
        b.Add(fp)
    for a, c in (((X_MIN, Y_MIN), (X_MAX, Y_MIN)), ((X_MAX, Y_MIN), (X_MAX, Y_MAX)), ((X_MAX, Y_MAX), (X_MIN, Y_MAX)), ((X_MIN, Y_MAX), (X_MIN, Y_MIN))):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(*a)); s.SetEnd(P(*c))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)
    for layer, net, pts in routes():
        for p, q in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b); t.SetStart(P(*p)); t.SetEnd(P(*q)); t.SetWidth(mm(TRACK))
            t.SetLayer(b.GetLayerID(layer)); t.SetNet(nets[net]); b.Add(t)
    t = pcbnew.PCB_TRACK(b); t.SetStart(P(1, 1.0)); t.SetEnd(P(1, -1.0)); t.SetWidth(mm(0.4))   # A2 to B2, both +5V
    t.SetLayer(pcbnew.F_Cu); t.SetNet(nets["+5V"]); b.Add(t)
    for layer in (("In1.Cu", "In2.Cu") if LAYERS == 4 else ("F.Cu", "B.Cu")):
        z = pcbnew.ZONE(b); z.SetLayer(b.GetLayerID(layer)); z.SetNet(nets["GND"]); z.SetZoneName("GND " + layer)
        o = z.Outline(); o.NewOutline()
        e = 1.0 if LAYERS == 2 else 0.5      # copper to board edge: 1 mm on outer layers, 0.5 mm for inner planes
        for x, y in ((X_MIN + e, Y_MIN + e), (X_MAX - e, Y_MIN + e), (X_MAX - e, Y_MAX - e), (X_MIN + e, Y_MAX - e)):
            o.Append(mm(OX + x), mm(OY + y))
        z.SetLocalClearance(mm(0.35))   # also keeps the planes 0.35 mm off the peg holes; z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        b.Add(z)
    import math
    for hx in (11.65, 34.8):          # keep the planes off the connector's peg holes (2.35 mm, unplated)
        z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(False)
        z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET()
        for l in ((pcbnew.In1_Cu, pcbnew.In2_Cu) if LAYERS == 4 else (pcbnew.F_Cu, pcbnew.B_Cu)):
            ls.AddLayer(l)
        z.SetLayerSet(ls)
        z.SetZoneName("peg hole, no plane")
        o = z.Outline(); o.NewOutline()
        for i in range(24):
            o.Append(mm(OX + hx + 1.65 * math.cos(i * math.pi / 12)), mm(OY + D + 1.65 * math.sin(i * math.pi / 12)))
        b.Add(z)
    for s, x, y, layer, h, mirror in (("PLACARD J8 ADAPTER  REV A BOARDS ONLY", 16.5, -4.85, pcbnew.F_SilkS, 1.2, False),
                                      ("A1", -2.4, 2.9, pcbnew.F_SilkS, 1.2, False),
                                      ("THIS SIDE TO MAIN BOARD", 16.5, -4.85, pcbnew.B_SilkS, 1.2, True)):
        t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h))); t.SetTextThickness(mm(0.18))   # JLCPCB: text 1.0 mm high and 0.15 mm line at least; this is above both; t.SetMirrored(mirror); b.Add(t)
    for fp in b.GetFootprints():
        fp.Reference().SetVisible(False)
    pcbnew.SaveBoard(path, b)
    write_project()
    b = pcbnew.LoadBoard(path)
    ds = b.GetDesignSettings()      # the python loader does not read the project's rules: give the filler the same ones
    ds.m_HoleClearance, ds.m_MinClearance, ds.m_CopperEdgeClearance = mm(0.35), mm(0.15), mm(0.3)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(path, b)
    write_project()
    print("wrote", path, len(b.GetTracks()), "track segments")


if __name__ == "__main__":
    os.makedirs(PDIR, exist_ok=True)
    write_footprint()
    write_symbol_lib()
    write_schematic()
    write_project()
    write_board()
