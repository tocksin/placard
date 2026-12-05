#!/usr/bin/env python3
"""
gen_kicad_stock_footprints.py - copy the KiCad stock footprints the boards use
(capacitors, diodes, LED, pin header, oscillator, TO-92, SIP resistor network,
mounting holes, net tie, and the memory card's SOJ-36) into kicad/lib/placard.pretty, and their 3D models,
plus the models of the DIP socket and resistor footprints that
gen_kicad_kit_footprints.py makes, into kicad/lib/placard.3dshapes.  With every
part in the project library, KiCad finds them on any PC and DRC has nothing to
report as missing or different from its library.

    python3 gen_kicad_stock_footprints.py

The copies are KiCad 9.0.6's own files (KiCad 9 format, the version the boards
were made in), unchanged except that each model line points at the copy in
${PLACARD_LIB}/placard.3dshapes/<footprint>.step.  PLACARD_LIB is a text
variable in each .kicad_pro (main board ${KIPRJMOD}/lib, cartridges
${KIPRJMOD}/../lib), because these footprints sit on the cartridges too and
KIPRJMOD alone points at a different folder in each project.  The boards' copies of these
footprints match KiCad 9.0.6, not 7.  Source: KICAD9_FOOTPRINT_DIR and
KICAD9_3DMODEL_DIR if set (a KiCad 9 install), otherwise KiCad's GitLab
libraries at tag 9.0.6.  KiCad's libraries are CC-BY-SA 4.0 with an exception
for designs that use them.

DERIVED footprints are stock ones with one change, written under their own
name: D_DO-41_SOD81_P7.62mm_Horizontal_Pad1.6 is KiCad's DO-41 at 7.62 mm
with the DO-35's 1.6 mm pads and a 1.0 mm drill (2026-10-28, the 1N5817
Schottkys), so it drops onto the DO-35 places on the routed board with the
same copper.

SILK_FIX edits a copy's silkscreen where KiCad's own footprint breaks the
board's silk-to-pad rule (PCBWay, 0.15 mm): LED_D5.0mm's body circle (r 2.5)
passes 0.09 mm from pad 1's square corner, so it is drawn at r 2.6 (0.19 mm).

SILK_ADD adds silkscreen to a copy: Oscillator_DIP-14 gets a heavy corner mark
outside the outline at pin 1 (2026-12-03, from the first build: KiCad's outline
marks pin 1 only by its one square corner, which the can covers).

Run gen_kicad_kit_footprints.py first (its footprints name the socket models).

Date: 2026-12-05
"""

import os
import re
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.normpath(os.path.join(HERE, "..", "..", "kicad", "lib"))
OUT = os.path.join(LIB, "placard.pretty")
OUT3D = os.path.join(LIB, "placard.3dshapes")
MODELS = "${PLACARD_LIB}/placard.3dshapes"   # PLACARD_LIB: text variable in each .kicad_pro
TAG = "9.0.6"
FP_DIR = os.environ.get("KICAD9_FOOTPRINT_DIR")
MODEL_DIR = os.environ.get("KICAD9_3DMODEL_DIR")
FP_URL = "https://gitlab.com/kicad/libraries/kicad-footprints/-/raw/%s/%s.pretty/%s.kicad_mod"
MODEL_URL = "https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/%s/%s.3dshapes/%s.step"

# (KiCad library, footprint) for every stock footprint on the main board and cartridges
STOCK = [("Capacitor_THT", "C_Disc_D5.0mm_W2.5mm_P5.00mm"), ("Capacitor_THT", "CP_Radial_D6.3mm_P2.50mm"),
         ("Capacitor_THT", "CP_Radial_D8.0mm_P3.50mm"),
         ("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical"),
         ("Diode_THT", "D_DO-15_P10.16mm_Horizontal"), ("Diode_THT", "D_DO-35_SOD27_P7.62mm_Horizontal"),
         ("LED_THT", "LED_D5.0mm"), ("MountingHole", "MountingHole_3.2mm_M3"),
         ("MountingHole", "MountingHole_3.2mm_M3_Pad_Via"), ("NetTie", "NetTie-2_THT_Pad0.3mm"),
         ("Oscillator", "Oscillator_DIP-14"), ("Package_SO", "SOJ-36_10.16x23.495mm_P1.27mm"),      # the memory card's SRAM (2026-11-16)
         ("Package_TO_SOT_THT", "TO-92_Inline"),
         ("Resistor_THT", "R_Array_SIP9"), ("TestPoint", "TestPoint_Keystone_5010-5014_Multipurpose"),
         # the rev B power input (2026-12-05): 12 V jack, the regulator module's capacitors
         ("Connector_BarrelJack", "BarrelJack_CUI_PJ-102AH_Horizontal"),
         ("Capacitor_THT", "CP_Radial_D10.0mm_P5.00mm"), ("Capacitor_THT", "C_Disc_D7.5mm_W5.0mm_P5.00mm")]

# stock footprints whose model KiCad 9.0.6 names but doesn't ship: the model line is dropped
NO_MODEL = {"TestPoint_Keystone_5010-5014_Multipurpose", "BarrelJack_CUI_PJ-102AH_Horizontal"}

# (KiCad library, stock footprint, placard name, pad size, drill): stock footprint, pads changed
DERIVED = [("Diode_THT", "D_DO-41_SOD81_P7.62mm_Horizontal", "D_DO-41_SOD81_P7.62mm_Horizontal_Pad1.6", 1.6, 1.0)]

# placard footprint (gen_kicad_kit_footprints.py) -> the KiCad model it shows
KIT_MODELS = {"DIP-%s_Socket_Puller" % d: ("Package_DIP", "DIP-%s_Socket" % d)
              for d in ("14_W7.62mm", "20_W7.62mm", "24_W7.62mm", "28_W7.62mm", "28_W15.24mm")}
KIT_MODELS["R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal_Value"] = \
    ("Resistor_THT", "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal")


# footprint -> [(KiCad's text, replacement)] on the silkscreen (see the docstring)
SILK_FIX = {
    "LED_D5.0mm": [("(end 3.77 0)\n\t\t(stroke\n\t\t\t(width 0.12)",
                    "(end 3.87 0)\n\t\t(stroke\n\t\t\t(width 0.12)")],
    # the jack's front face sits on the board's back edge (y 13.7): its silk stops 0.4 mm inside it
    "BarrelJack_CUI_PJ-102AH_Horizontal": [("(start -4.6 13.8)\n\t\t(end -4.6 -0.8)", "(start -4.6 13.3)\n\t\t(end -4.6 -0.8)"),
                                           ("(start 4.6 4.8)\n\t\t(end 4.6 13.8)", "(start 4.6 4.8)\n\t\t(end 4.6 13.3)"),
                                           ("(start 4.6 13.8)\n\t\t(end -4.6 13.8)", "(start 4.6 13.3)\n\t\t(end -4.6 13.3)")],
}


def silk_line(x1, y1, x2, y2, w):
    return ('\t(fp_line\n\t\t(start %g %g)\n\t\t(end %g %g)\n\t\t(stroke\n\t\t\t(width %g)\n'
            '\t\t\t(type solid)\n\t\t)\n\t\t(layer "F.SilkS")\n\t)\n' % (x1, y1, x2, y2, w))


# footprint -> silkscreen added before its first pad (see the docstring)
SILK_ADD = {
    # pin 1 corner mark, outside the can's outline (x -2.83, y 2.64) so it shows with X1 soldered in
    "Oscillator_DIP-14": silk_line(-3.4, 0.4, -3.4, 3.2, 0.3) + silk_line(-3.4, 3.2, -0.6, 3.2, 0.3),
}


def fetch(local_dir, sub, name, url):
    if local_dir:
        with open(os.path.join(local_dir, sub, name), "rb") as fh:
            return fh.read()
    with urllib.request.urlopen(url) as r:
        return r.read()


def drop_model(s):
    """Cut the footprint's (model ...) block, matching its parentheses."""
    i = s.index("(model ")
    depth = 0
    for j in range(i, len(s)):
        depth += {"(": 1, ")": -1}.get(s[j], 0)
        if depth == 0:
            break
    k = s.rfind("\n", 0, i)
    return s[:k] + s[j + 1:]


def model(lib, stock, name):
    data = fetch(MODEL_DIR, lib + ".3dshapes", stock + ".step", MODEL_URL % (TAG, lib, stock))
    with open(os.path.join(OUT3D, name + ".step"), "wb") as fh:
        fh.write(data)
    print("wrote", name + ".step")


def main():
    for lib, name in STOCK:
        s = fetch(FP_DIR, lib + ".pretty", name + ".kicad_mod", FP_URL % (TAG, lib, name)).decode()
        m = re.search(r'\(model "\$\{KICAD9_3DMODEL_DIR\}/([^/]+)\.3dshapes/([^"]+)\.step"', s)
        if m and name in NO_MODEL:
            s = drop_model(s)
        elif m:
            model(m.group(1), m.group(2), name)
            s = s.replace(m.group(0), '(model "%s/%s.step"' % (MODELS, name))
        assert "KICAD9_3DMODEL_DIR" not in s, name
        for old, new in SILK_FIX.get(name, []):
            assert s.count(old) == 1, name
            s = s.replace(old, new)
        if name in SILK_ADD:
            i = s.index("\t(pad ")
            s = s[:i] + SILK_ADD[name] + s[i:]
        with open(os.path.join(OUT, name + ".kicad_mod"), "w", newline="\n") as fh:
            fh.write(s)
        print("wrote", name)
    for lib, stock, name, size, drill in DERIVED:
        s = fetch(FP_DIR, lib + ".pretty", stock + ".kicad_mod", FP_URL % (TAG, lib, stock)).decode()
        s = s.replace('(footprint "%s"' % stock, '(footprint "%s"' % name, 1)
        s, n = re.subn(r'\(size [0-9.]+ [0-9.]+\)(\s*)\(drill [0-9.]+\)',
                       lambda m: "(size %g %g)%s(drill %g)" % (size, size, m.group(1), drill), s)
        assert n == 2, name
        m = re.search(r'\(model "\$\{KICAD9_3DMODEL_DIR\}/([^/]+)\.3dshapes/([^"]+)\.step"', s)
        model(m.group(1), m.group(2), name)
        s = s.replace(m.group(0), '(model "%s/%s.step"' % (MODELS, name))
        with open(os.path.join(OUT, name + ".kicad_mod"), "w", newline="\n") as fh:
            fh.write(s)
        print("wrote", name)
    for name, (lib, stock) in KIT_MODELS.items():
        with open(os.path.join(OUT, name + ".kicad_mod")) as fh:
            assert '(model "%s/%s.step"' % (MODELS, name) in fh.read(), name
        model(lib, stock, name)


if __name__ == "__main__":
    main()
