#!/usr/bin/env python3
"""Write the bills of materials from the KiCad sheets (main board
kicad/*.kicad_sch, kicad/cartridge_64k/, kicad/cartridge_32k/) and the
case parts list (CASE.md), one BOM per assembly (Justin, 2026-10-25):

    docs/bom/BOM_MAIN_PCB.md/.csv   main board assembly: bare PCB + components
    docs/bom/BOM_CART_64K.md/.csv   64K cartridge assembly: PCB, components, shell, screw
    docs/bom/BOM_CART_32K.md/.csv   32K cartridge assembly: the same for the 32K board
    docs/bom/BOM_MEMORY_CARD.md/.csv  512K memory expansion card assembly: PCB, components, sockets
    docs/bom/BOM_WIFI_CARD.md/.csv    WiFi expansion card assembly: PCB, components, socket
    docs/bom/BOM_CASE.md/.csv       case assembly: the main board assembly as one line,
                                case parts, standoffs, screws and feet
    docs/bom/BOM.md                 the index: what each BOM covers and their costs

Accessories (12 V power adapter, SD card, programmer, ...) are in no BOM.

Parts with the same part number share a line.  Parts with no part number
chosen yet share a line when their description and value match, with the
part number left blank.  The Manufacturer and MPN fields come from the
sheets (gen_kicad_schematic.py, its MPN table); the descriptions and the
parts that are not on the schematic (bare PCBs, sockets, jumper shunts,
shells, screws) are added here.

    python3 src/scripts/gen_kicad_schematic.py    # after a part change
    python3 src/scripts/gen_bom.py

Date: 2026-12-04
"""
import csv
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch_lib as K  # noqa: E402

DATE = "2026-12-04"
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
KDIR = os.path.join(ROOT, "kicad")

BOARDS = [
    ("Main board", sorted(glob.glob(os.path.join(KDIR, "*.kicad_sch")))),
    ("Cartridge, 64K", [os.path.join(KDIR, "cartridge_64k", "cartridge_64k.kicad_sch")]),
    ("Cartridge, 32K", [os.path.join(KDIR, "cartridge_32k", "cartridge_32k.kicad_sch")]),
    ("Memory card, 512K", [os.path.join(KDIR, "memory_card", "memory_card.kicad_sch")]),
    ("WiFi card", [os.path.join(KDIR, "wifi_card", "wifi_card.kicad_sch")]),
]

# descriptions by value, then by symbol
DESC_VALUE = {
    "ATF22V10C-7PX": "PLD, 22V10, 7.5 ns, PDIP-24 0.3\" (programmed)",
    "ATF22V10C-10PU": "PLD, 22V10, 10 ns, PDIP-24 0.3\" (programmed)",
    "SN74F377AN": "Octal D flip-flop with enable, 74F, DIP-20",
    "CD74HCT377E": "Octal D flip-flop with enable, 74HCT, DIP-20 (line code: drives the row tint)",
    "SN74F541N": "Octal buffer, 3-state, 74F, DIP-20",
    "CD74ACT273E": "Octal D flip-flop with clear, 74ACT, DIP-20",
    "SN74HCT574N": "Octal D flip-flop, 3-state, 74HCT, DIP-20",
    "AS7C256C-15PCN": "SRAM, 32K x 8, 15 ns, PDIP-28 0.3\"",
    "AS7C4096A-12JIN": "SRAM, 512K x 8, 12 ns, SOJ-36 0.4\" (surface mount, 1.27 mm pitch)",
    "ESP32-C3-DevKitM-1-N4X": "WiFi board, ESP32-C3-MINI-1-N4X module, USB, 3.3 V regulator, two 1 x 15 pin headers fitted",
    "AT28C256-15PU": "EEPROM, 32K x 8, 150 ns, PDIP-28 0.6\" (programmed)",
    "MCP1700-3302E/TO": "3.3 V LDO regulator, 250 mA, TO-92",
    "SA15A": "TVS diode, 15 V stand-off, 500 W, DO-15 axial (across the 12 V input, after the fuse)",
    "LM2678T-5.0/NOPB": "Step-down regulator, 5 V 5 A, 260 kHz, 8-40 V in, TO-220-7 with staggered leads",
    "SB540": "Schottky diode, 5 A 40 V, DO-201AD axial",
    "TL2285OA": "Reset button: push button, two poles (DPDT), momentary, vertical, through hole, 0.1 A 30 V",
    "25.175 MHz": "Clock oscillator, 25.175 MHz, 5 V, full-size DIP-14 can",
    "PJ-102AH": "DC barrel jack, 2.0 mm center pin, 5.5 mm sleeve, 5 A, right angle, through hole (12 V in, center positive)",
    "3 A hold": "Polyfuse, 3 A hold, radial",
    "Molex 87715-9106": "Cartridge slot: card edge, 64 contacts, 1.0 mm, keyed (PCIe x4 style), vertical TH",
    "VGA": "DE-15 high-density receptacle (VGA), with mounting holes",
    "3.5 mm": "3.5 mm audio line out jack, 4 pole (TRRS), right angle, TH (a TRS plug's sleeve spans R2 and S)",
    "SD (SPI)": "SD card socket",
    "PS/2 kbd + mouse": "Stacked dual mini-DIN-6 receptacle (PS/2), right angle, shielded: mouse top, keyboard bottom",
    "SNES pad": "SNES controller socket, 7 pin",
}
DESC_LIB = {
    "placard_parts:Expansion_Slot": "Expansion slot: card edge, 64 contacts, 1.0 mm, keyed (PCIe x4 style), vertical TH, as the cartridge slot",
    "placard_std:Jumper_2_Open": "Pin header, 1 x 2, 2.54 mm (bring-up jumper)",
    "placard_std:SW_SPST": "Power on/off: SPDT on-on toggle, 5 A 28 V DC, right-angle PCB, 1/4-40 bushing",
    "placard_parts:L": "Inductor, 22 uH, 7.5 A, 12 mohm, horizontal toroid, through hole",
    "placard_std:D_Schottky": "Schottky diode, 1 A, DO-41 (black)",
    "placard_std:D": "Small-signal diode, DO-35 (glass)",
    "placard_std:LED": "Power LED, 5 mm, red diffused, through hole (on +5V)",
    "placard_std:R_Network08_US": "Resistor network, 8 bussed, SIP-9",
    "placard_std:TestPoint": "Test point, multipurpose loop, through hole (bring-up test lead clip point)",
}
# values that name the part, not a value worth its own column
NO_VALUE = {"placard_parts:Expansion_Slot",
            "placard_std:Jumper_2_Open"}

NOTES = {
    "AS7C4096A-12JIN": "The card's one surface-mount part (Justin, 2026-11-16): no 512K SRAM this fast is made in a DIP",
    "MF-RG300-0": "Part number from the footprint (Fuse_Bourns_MF-RG300)",
    "LM2678T-5.0/NOPB": "The 5 V supply, from the 12 V input; bolt its heat sink on before soldering",
    "SB540-E3/54": "D8 in series with the input (a reversed plug does nothing), D20 the regulator's catch diode",
    "EEU-FR1E471": "Low-impedance type, 25 V: the regulator's ripple current runs through these, so no general-purpose part",
    "2100LL-220-H-RC": "The regulator's output inductor",
    "TL2285OA": "Only contacts 2-3 and 4-5 are used: one pole stops the regulator, the other drains +5V through R64",
    "1N5817-TP": "Black DO-41 Schottky, so it is not mixed up with the glass 1N4148s; any 1N5817 (MCC, onsemi, Diodes Inc.)",
    "WP7113ID": "D18 with R59 (1k, about 3 mA); any 5 mm LED fits, pick the color",
    "1N4148-TAP": "Any 1N4148 (Vishay, onsemi, Diodes Inc.)",
    "Expansion slot": "Optional (Justin, 2026-10-22): fit only the slots a card will go in; the computer "
                      "runs with none.  The same connector as the cartridge slot (EXPANSION.md)",
}

# parts a builder may leave out; the cost summary gives a total without them
OPTIONAL = {("Main board", "Expansion slot")}   # (board, part number or description start)

def is_optional(name, d):
    return any(b == name and (d["mpn"] == k or d["desc"].startswith(k)) for b, k in OPTIONAL)


# ---------------------------------------------------------------- prices
# Unit price in US dollars at the line's quantity for one build, checked 2026-10-22
# (lines marked Mouser re-checked 2026-10-25 for the first parts order, hardware/order/ORDER.md).
# Mouser first, Digi-Key where Mouser has no stock (Justin).  "Mouser" = read from
# Mouser's price breaks; "est." = a typical price for the part named under
# "Priced as", not checked line by line; parts neither distributor sells name the shop.
# Key: the part number, or "description start|value" for a line with none.
PRICES = {
    "ATF22V10C-7PX": (2.99, "Mouser", ""),
    "ESP32-C3-DevKitM-1-N4X": (8.00, "est.", "Mouser 356-ESP32C3DVKTM1N4X, in stock 2026-11-21 (CA$11.52 on mouser.ca; the US price was not read)"),
    "ATF22V10C-10PU": (2.63, "Mouser", ""),
    "SN74F377AN": (1.54, "Mouser", ""),
    "CD74HCT377E": (1.29, "Mouser", ""),
    "CD74ACT273E": (2.45, "Mouser", ""),
    "SN74F541N": (1.49, "Mouser", ""),
    "AS7C256C-15PCN": (15.21, "Mouser", ""),
    "AS7C4096A-12JIN": (14.74, "Mouser", ""),      # 264 in stock, 2026-11-16
    "SN74HCT574N": (1.46, "Mouser", ""),
    "MCP1700-3302E/TO": (0.50, "Mouser", ""),
    "AT28C256-15PU": (12.38, "Mouser", ""),
    "87715-9106": (2.88, "Mouser", ""),
    "PJ-102AH": (0.83, "Mouser", "2026-12-04"),
    "LM2678T-5.0/NOPB": (8.32, "Mouser", "2026-12-04, only 11 in stock"),
    "2100LL-220-H-RC": (3.24, "Mouser", "2026-12-04"),
    "SB540-E3/54": (1.33, "Mouser", "2026-12-04"),
    "EEU-FR1E471": (0.97, "Mouser", "2026-12-04"),
    "SA15A": (0.57, "Mouser", "2026-12-04"),
    "TL2285OA": (1.13, "Mouser", "2026-12-04"),
    "FG28X7R1H103KNT06": (0.23, "Mouser", "2026-12-04"),
    "FG28X7R1H474KRT06": (0.36, "Mouser", "2026-12-04"),
    "KMDGX-6S/6S-S4N": (3.72, "Mouser", ""),
    "MF-RG300-0": (0.73, "Mouser", ""),
    "ANT11TFHQE": (4.50, "est.", "Digi-Key; Mouser has no stock"),
    "WP7113ID": (0.21, "Mouser", ""),
    "5011": (0.45, "est.", "Digi-Key (Keystone 5011, black)"),
    "5010": (0.45, "est.", "Digi-Key (Keystone 5010, red)"),
    "5012": (0.45, "est.", "Digi-Key (Keystone 5012, white)"),
    "5014": (0.45, "est.", "Digi-Key (Keystone 5014, yellow)"),
    "1N5817-TP": None,                              # by quantity, below
    "1N4148-TAP": None,                             # by quantity, below
    "M3AAA-2006J": (6.50, "est.", "Digi-Key (3M 20-way assemblies $6-7.50)"),
    "ECS-100A-251.7": (4.06, "Digi-Key", "Mouser has no stock (Justin, 2026-10-22)"),
    "Box header": (0.60, "est.", "Wurth 61202021621"),
    "SNES controller socket": (4.00, "est.", "ZedLabz right-angle SNES port (Amazon/eBay)"),
    "SD card socket": (4.56, "Mouser", "SMD, push-push (no horizontal through-hole SD socket exists)"),
    "54-00174": (0.73, "Digi-Key", "Justin, 2026-10-22"),
    "A-HDF 15 A-KG/T": (1.36, "Digi-Key", "Justin, 2026-10-22"),
    "Resistor network": (0.39, "Mouser", "Bourns 4609X-101-103LF"),
    "Ceramic capacitor, 5 mm pitch|1u": (0.57, "Mouser", "KEMET C330C105K5R5TA"),
    "Ceramic capacitor, 5 mm pitch|22u": (1.73, "Mouser", "TDK FG22X7R1E226MRT06, 25 V X7R (FG24X5R1A226MRT06 does not exist, FG24X5R1E226MRT06 is obsolete)"),
    "Ceramic capacitor, 5 mm pitch|15n C0G": (0.58, "Mouser", "TDK FG24C0G1H153JNT06 (KEMET C320C153K1G5TA non-stocked)"),
    "Electrolytic capacitor": (0.35, "est.", "Rubycon YXJ series (Digi-Key; Panasonic EEU-FR1C221 out of stock)"),
    "Pin header": (0.15, "est.", "Sullins PREC002SAAN-RC"),
    "Jumper shunt": (0.10, "est.", "Sullins QPC02SXGN-RC"),
    "IC socket, DIP-14": (0.25, "est.", "On Shore ED14DT"),
    "IC socket, DIP-20": (0.30, "est.", "On Shore ED20DT"),
    "IC socket, DIP-24 0.3": (0.40, "est.", "On Shore ED241DT"),
    "IC socket, DIP-28 0.3": (0.45, "est.", "On Shore ED281DT"),
    "IC socket, DIP-28 0.6": (0.45, "est.", "On Shore ED28DT"),
    "Resistor, 10k (/WE": (0.10, "est.", "Yageo MFR-25FBF52-10K"),
}


def tier(qty, one, ten, hundred):
    return one if qty < 10 else ten if qty < 100 else hundred


def price(d):
    """(unit, source, priced as) for a BOM line, at its quantity."""
    q = d["qty"]
    if d["mpn"] == "1N5817-TP":
        return tier(q, 0.30, 0.15, 0.07), "est.", "MCC 1N5817-TP"
    if d["mpn"] == "1N4148-TAP":
        return tier(q, 0.26, 0.11, 0.05), "Mouser", "Vishay 1N4148-TAP"
    if d["desc"].startswith("Resistor, metal film"):
        return tier(q, 0.10, 0.04, 0.02), "est.", "Yageo MFR-25FBF52 series"
    if d["desc"].startswith("Ceramic capacitor") and d["value"] == "100n":
        return tier(q, 0.23, 0.10, 0.09), "Mouser", "TDK FG28X7R1H104KNT00 (KEMET C320C104K5R5TA is $0.66 at Mouser)"
    if d["mpn"] in PRICES:
        return PRICES[d["mpn"]]
    key = d["desc"] + "|" + d["value"]
    for k, v in PRICES.items():
        if key.startswith(k) or ("|" in k and key == k):
            return v
    return None, "", ""


PLD_JOB = {"STATE": "State", "BRANCH": "Branch", "PC_COUNTER8": "PC", "ALU_SHR": "ALU", "QUAD_MUX": "Address mux",
           "MEM_CTRL": "Memory control", "IO_DECODE": "I/O decode", "HCOUNT": "H counter", "VCOUNT": "V counter",
           "SYNC": "Sync", "COLORDECODER": "Color decoder", "IR": "Instruction register", "AUDIO": "Audio slot",
           "PORT": "Shared port", "PS2": "PS/2 receiver", "CART": "Cartridge loader",
           "MEMCARD_HI": "Memory card page high and decode", "MEMCARD_LO": "Memory card page low",
           "WIFI": "WiFi card SPI port"}

# On Shore ED sockets: a 1 after the pin count marks the 0.3" version where both widths exist
SOCKET = {(14, False): "ED14DT", (20, False): "ED20DT", (24, False): "ED241DT", (28, False): "ED281DT",
          (28, True): "ED28DT"}

REF_ORDER = ["U", "X", "J", "SW", "K", "F", "D", "R", "RN", "C", "JP"]


def ref_key(r):
    m = re.match(r"([A-Z]+)(\d+)", r)
    p, n = m.group(1), int(m.group(2))
    return (REF_ORDER.index(p) if p in REF_ORDER else 99, p, n)


def ranges(refs):
    """U18, U19, U20, U22 -> U18-U20, U22"""
    refs = sorted(refs, key=ref_key)
    out = []
    for r in refs:
        p, n = ref_key(r)[1], ref_key(r)[2]
        if out and out[-1][0] == p and out[-1][2] == n - 1:
            out[-1][2] = n
        else:
            out.append([p, n, n])
    return ", ".join(f"{p}{a}" if a == b else f"{p}{a}{'-' if b > a + 1 else ', '}{p}{b}" for p, a, b in out)


def symbols(path):
    tree = K.parse(open(path).read())
    for sym in K.find(tree, "symbol"):
        lib = K.find(sym, "lib_id")
        if not lib:
            continue
        lib_id = K.uq(lib[0][1])
        if lib_id in K.POWER_SYMBOLS:
            continue
        if K.find(sym, "in_bom")[0][1] != "yes":
            continue
        props = {K.uq(p[1]): K.uq(p[2]) for p in K.find(sym, "property")}
        if props["Reference"].startswith("#"):
            continue
        yield lib_id, props


def describe(lib_id, props):
    v = props["Value"]
    if v in DESC_VALUE:
        return DESC_VALUE[v]
    if lib_id in DESC_LIB:
        return DESC_LIB[lib_id]
    fp = props.get("Footprint", "")
    if lib_id.endswith(":R_US"):
        return "Resistor, metal film 1%, 1/4 W, axial"
    if lib_id.endswith(":C_Polarized"):
        m = re.search(r"D(\d+\.?\d*)mm_P(\d+\.?\d*)mm", fp)
        return f"Electrolytic capacitor, radial {m.group(1)} mm, {m.group(2)} mm pitch"
    if lib_id.endswith(":C"):
        return "Ceramic capacitor, 5 mm pitch"
    return lib_id.split(":")[1]


def board_bom(files):
    lines = {}
    sockets = {}
    shunts = []
    for f in files:
        for lib_id, p in symbols(f):
            ref = p["Reference"]
            mpn = p.get("MPN", "")
            desc = describe(lib_id, p)
            value = "" if lib_id in NO_VALUE or p["Value"] in (mpn, "Molex " + mpn) else p["Value"]
            key = (("mpn", mpn, desc) if lib_id == "placard_parts:Expansion_Slot" else ("mpn", mpn)) if mpn else ("desc", desc, value)
            ln = lines.setdefault(key, dict(refs=[], mpn=mpn, mfr=p.get("Manufacturer", ""), desc=desc,
                                            value=value, fps=set(), jobs=[]))
            ln["refs"].append(ref)
            ln["fps"].add(p.get("Footprint", ""))
            if lib_id.startswith("placard:ATF22V10C_"):
                ln["jobs"].append((ref, PLD_JOB.get(lib_id.split("_", 1)[1], lib_id)))
            fp = p.get("Footprint", "")
            m = re.search(r"DIP-(\d+)_W(\d+\.\d+)mm", fp)     # the oscillator X1 is soldered in, no socket
            if m:
                pins = m.group(1)
                wide = m.lastindex > 1 and m.group(2) == "15.24"
                sockets.setdefault((int(pins), wide), []).append(ref)
            if "PinHeader_1x02" in fp and lib_id.endswith("Jumper_2_Open"):
                shunts.append(ref)
    out = []
    for ln in lines.values():
        note = NOTES.get(ln["mpn"]) or NOTES.get(ln["value"]) or next(
            (v for k, v in NOTES.items() if ln["desc"].startswith(k)), "")
        if ln["jobs"]:
            jobs = {}
            for ref, job in sorted(ln["jobs"], key=lambda t: ref_key(t[0])):
                jobs.setdefault(job, []).append(ref)
            note = "; ".join(f"{job} {ranges(r)}" for job, r in jobs.items())
        fps = sorted(f for f in ln["fps"] if f)
        out.append(dict(refs=sorted(ln["refs"], key=ref_key), mpn=ln["mpn"], mfr=ln["mfr"], desc=ln["desc"],
                        value=ln["value"], footprint=fps[0] if len(fps) == 1 else "", notes=note, extra=False))
    out.sort(key=lambda d: ref_key(d["refs"][0]))
    # not on the schematic
    for (pins, wide), refs in sorted(sockets.items()):
        out.append(dict(refs=sorted(refs, key=ref_key), mpn=SOCKET[(pins, wide)], mfr="On Shore",
                        desc=f"IC socket, DIP-{pins} {'0.6' if wide else '0.3'}\"", value="", footprint="",
                        notes="",
                        extra=True))
    if shunts:     # (main board only)
        out.append(dict(refs=shunts, mpn="QPC02SXGN-RC", mfr="Sullins", desc="Jumper shunt, 2.54 mm", value="", footprint="",
                        notes="Bring-up jumpers", extra=True))
    for d in out:
        d.setdefault("qty", len(d["refs"]))
    return out


def md_cell(s):
    return s.replace("|", "\\|")


# ---------------------------------------------------------------- assemblies
# Lines that are on no schematic: the bare PCBs (typical fab prices, one board),
# the cartridge shell and its screw (EXPANSION.md "Shell keepouts"), and the case
# (CASE.md "Parts" and "Cost estimate", China sheet metal, one unit).  Each:
# (qty, mpn, mfr, desc, unit price, priced as, notes)
def mech(qty, desc, unit, priced, notes="", mpn="", mfr=""):
    return dict(refs=[], qty=qty, mpn=mpn, mfr=mfr, desc=desc, value="", footprint="", notes=notes,
                extra=True, fixed=(unit, "est.", priced))


CART_SHELL_NOTE = ("45.6 x 20.85 mm outside, fills J8's opening in the case's top (CASE.md, \"Cartridge shell\"); "
                   "src/scripts/gen_cart_shell.py")
CART_SHELL_64K_NOTE = ("Same design, taller: gen_cart_shell.py --64k writes the files (not in the repository, not printed)")
PCB_LINES = {
    "Main board": [mech(1, "PCB, main board, 290 x 215 mm, 4-layer, 1.6 mm, HASL lead-free", 16.00,
                        "JLCPCB/PCBWay typical", mpn="PLC-1001 rev B", mfr="(custom PCB)"),
                   mech(1, "Heat sink, TO-220, vertical, bolt-on, 24 C/W (on U43)", 0.37, "Mouser, 2026-12-04",
                        "U43's tab is GND, so no insulator", mpn="507302B00000G", mfr="Boyd"),
                   mech(1, "M3 x 8 pan head screw and M3 nut (heat sink to U43)", 0.10, "any M3 x 8 machine screw and nut")],
    "Cartridge, 64K": [mech(1, "PCB, 64K cartridge, 39 x 102.2 mm, 4-layer, ENIG, hard-gold bevelled fingers", 4.00,
                            "JLCPCB/PCBWay typical", mpn="PLC-1003 rev A", mfr="(custom PCB)")],
    "Cartridge, 32K": [mech(1, "PCB, 32K cartridge, 39 x 66.0 mm, 4-layer, ENIG, hard-gold bevelled fingers", 3.50,
                            "JLCPCB/PCBWay typical (smaller than the 64K board)", mpn="PLC-1002 rev B",
                            mfr="(custom PCB)")],
    "Memory card, 512K": [mech(1, "PCB, 512K memory card, 72 x 42.7 mm, 4-layer, ENIG, hard-gold bevelled fingers", 4.00,
                              "JLCPCB/PCBWay typical; the board is routed (MEMCARD.md)",
                              mpn="PLC-1004 rev A", mfr="(custom PCB)")],
    "WiFi card": [mech(1, "PCB, WiFi card, 72 x 44.0 mm, 4-layer, ENIG, hard-gold bevelled fingers", 4.00,
                      "JLCPCB/PCBWay typical; the board is placed, not routed (WIFICARD.md)",
                      mpn="PLC-1005 rev A", mfr="(custom PCB)")],
}
SHELL_LINES = {
    "Memory card, 512K": [mech(1, "Memory card shell (front and back halves, case/memcard_shell_*.stl)", 3.50,
                               "3D print, not quoted", "78.6 x 24.2 x 48.2 mm outside (MEMCARD.md, \"Shell\")"),
                          mech(2, "M3 x 8 pan head screw (back half and card to the front half)", 0.10,
                               "any M3 x 8 machine screw"),
                          mech(2, "M3 hex nut, ISO 4032 (in the front half's bosses)", 0.05, "any M3 nut"),
                          mech(1, "M3 heat-set insert, M3 x 5.7, 4.0 mm hole (card screw from the case's back plate)", 0.20,
                               "any M3 x 5.7 brass heat-set insert")],
    "Cartridge, 64K": [mech(1, "Cartridge shell, 64K height (front and back halves)", 4.00,
                            "3D print, not quoted", CART_SHELL_64K_NOTE),
                       mech(1, "M3 x 16 button head screw (front half and card at H1 to the back half)", 0.10, "any M3 x 16 machine screw"),
                       mech(1, "M3 hex nut, ISO 4032 (in the back half's boss)", 0.05, "any M3 nut")],
    "Cartridge, 32K": [mech(1, "Cartridge shell, 32K height (front and back halves, case/cart_shell_*.stl)", 3.50,
                            "3D print, not quoted", CART_SHELL_NOTE),
                       mech(1, "M3 x 16 button head screw (front half and card at H1 to the back half)", 0.10, "any M3 x 16 machine screw"),
                       mech(1, "M3 hex nut, ISO 4032 (in the back half's boss)", 0.05, "any M3 nut")],
}
CASE_NOTE = "CASE.md \"Cost estimate\", 1 unit, China sheet metal, not quoted"
ACRYLIC_NOTE = "CASE.md \"Cost estimate\", 1 unit, laser-cut acrylic, not quoted"
PRINT_NOTE = "filament cost, printed by the builder or kitter (about 10-20 g PETG each)"
CASE_LINES = [
    mech(1, "Tray: 2.0 mm 5052-H32, floor with the front and right walls (two bends), black powder coat, "
            "14 countersunk M3 holes, 4 plain M3 holes at the feet", 50.00, CASE_NOTE, "case/tray.step"),
    mech(1, "Back plate: 2.0 mm 5052-H32, flat with a bottom flange (one bend), black powder coat, 3 plain M3 holes", 23.00,
         CASE_NOTE, "case/back_plate.step"),
    mech(1, "Left plate: 2.0 mm 5052-H32, flat with a bottom flange (one bend), black powder coat, 3 plain M3 holes", 23.00,
         CASE_NOTE, "case/left_plate.step"),
    mech(1, "Acrylic top: 4 mm clear cast acrylic, 295 x 220 mm, laser cut, 14 small detent slots", 30.00, ACRYLIC_NOTE,
         "case/acrylic_top.step"),
    mech(4, "Slot cover: 3D printed, one piece, PETG, black (2 snap tabs, back lip)", 1.00, PRINT_NOTE,
         "case/slot_cover.stl"),
    mech(1, "Cartridge cover: 3D printed, one piece, PETG, black (4 snap tabs)", 1.50, PRINT_NOTE,
         "case/cart_cover.stl"),
    mech(8, "M3 male-female hex standoff, 6 mm, 6 mm stud (floor to the board's underside, stud up through H1-H8)",
         0.20, "typical standoff price"),
    mech(8, "M3 female-female hex standoff, 27 mm (board top to the acrylic, on the 6 mm standoffs' studs)", 0.80,
         "typical standoff price"),
    mech(8, "M3 x 8 button head screw, black or stainless (acrylic top)", 0.15, "typical screw price"),
    mech(14, "M3 x 6 countersunk screw (up through the floor: 8 into the floor standoffs, 6 through the plates' "
             "flanges into hex nuts)", 0.15, "typical screw price"),
    mech(6, "M3 hex nut, ISO 4032 (on the plates' flanges)", 0.05, "typical nut price"),
    mech(4, "M3 x 6 button head screw, black (back plate into each expansion card's shell)", 0.15,
         "typical screw price"),
    mech(4, "Rubber foot, 16 mm across, 10 mm tall, adhesive (clears the parked covers; sticks over the floor's foot hole)", 0.40, "typical price"),
]

FILES = {"Main board": "BOM_MAIN_PCB", "Cartridge, 64K": "BOM_CART_64K", "Cartridge, 32K": "BOM_CART_32K",
         "Memory card, 512K": "BOM_MEMORY_CARD", "WiFi card": "BOM_WIFI_CARD", "Case": "BOM_CASE"}
# Board part numbers (Justin 2026-10-29): PLC-1xxx bare PCB, PLC-2xxx assembly
TITLES = {"Main board": "Main board assembly PLC-2001", "Cartridge, 64K": "64K cartridge assembly PLC-2003",
          "Cartridge, 32K": "32K cartridge assembly PLC-2002",
          "Memory card, 512K": "512K memory card assembly PLC-2004",
          "WiFi card": "WiFi card assembly PLC-2005", "Case": "Case assembly"}
SCOPE = {
    "Main board": "The main board, built: the bare PCB, every part on the schematic, and the sockets, "
                  "jumper shunts that are not drawn.  It is one line of the case assembly.",
    "Cartridge, 64K": "The 64K ROM cartridge, built: the bare PCB, its parts and sockets, and its shell and "
                      "screw.  Not released (the machine ships with the 32K cartridge); kept for a 64K development ROM.",
    "Cartridge, 32K": "The 32K ROM cartridge, built: the bare PCB, its parts and sockets, and its shell and "
                      "screw.  The machine's cartridge: it holds the released 32K ROM.",
    "Memory card, 512K": "The 512K memory expansion card ([MEMCARD.md](../architecture/MEMCARD.md)), built: the "
                        "bare PCB, its three chips and the two PLDs' sockets (the SRAM is soldered).  Optional: it goes in any expansion slot, "
                        "which needs that slot's socket fitted on the main board.  With its printed shell, the shell's screws and nuts and the insert for the case's card screw.",
    "WiFi card": "The WiFi expansion card ([WIFICARD.md](../architecture/WIFICARD.md)), built: the bare PCB, its PLD "
                 "and socket, the WiFi board (soldered in on its own pin headers) and the passives.  Optional: it goes in any "
                 "expansion slot, which needs that slot's socket fitted on the main board.  No shell yet.",
    "Case": "The computer in its case: the main board assembly ([BOM_MAIN_PCB.md](BOM_MAIN_PCB.md)) as one "
            "line, the case parts from [CASE.md](../case/CASE.md), standoffs, screws and feet.  The cartridge is its own "
            "assembly.",
}
HEADER = ["Qty", "References", "Part number", "Manufacturer", "Description", "Value", "Unit price USD",
          "Line total USD", "Price from", "Notes", "Footprint", "On schematic"]


def write_bom(name, bom, note_opt):
    """docs/<file>.md and .csv for one assembly; returns (total, total without optional, estimated lines)."""
    total = opt = 0.0
    for d in bom:
        d["unit"], d["src"], d["as"] = d["fixed"] if "fixed" in d else price(d)
        total += (d["unit"] or 0) * d["qty"]
        if is_optional(name, d):
            opt += (d["unit"] or 0) * d["qty"]
    est = sum(1 for d in bom if d["src"] == "est.")
    parts = sum(d["qty"] for d in bom if not d["extra"])
    md = [f"# Bill of materials: {TITLES[name] if name == 'WiFi card' else TITLES[name][0].lower() + TITLES[name][1:]}\n", f"Date: {DATE}\n", SCOPE[name], "",
          f"{len(bom)} lines" + (f", {parts} parts on the schematic" if parts else "") + ".  "
          f"Cost: **${total:,.2f}** for one assembly at these quantities"
          + (f", **${total - opt:,.2f}** without the optional parts ({note_opt})" if opt else "")
          + f".  {est} lines are estimates (*est.*).  Written by `src/scripts/gen_bom.py`; the same list is in "
          f"[{FILES[name]}.csv]({FILES[name]}.csv).  The other BOMs are listed in [BOM.md](BOM.md).\n",
          "| Qty | References | Part number | Manufacturer | Description | Value | Unit $ | Total $ | "
          "Price from | Notes |",
          "|--:|---|---|---|---|---|--:|--:|---|---|"]
    rows = []
    for d in bom:
        if is_optional(name, d) and not d["notes"].startswith("Optional"):
            d["notes"] = ("Optional (Justin, 2026-10-22).  " + d["notes"]).strip()
        refs = ranges(d["refs"]) if d["refs"] else ""
        note = ("Not on the schematic.  " if d["extra"] and name != "Case" else "") + d["notes"]
        u = d["unit"]
        src = d["src"] + (f": {d['as']}" if d["as"] else "")
        cells = [str(d["qty"]), refs, d["mpn"], d["mfr"], d["desc"], d["value"],
                 f"{u:.2f}" if u is not None else "", f"{u * d['qty']:.2f}" if u is not None else "", src]
        md.append("| " + " | ".join(md_cell(c) for c in cells + [note.strip()]) + " |")
        rows.append([d["qty"], " ".join(d["refs"]), d["mpn"], d["mfr"], d["desc"], d["value"], cells[6], cells[7],
                     src, d["notes"], d["footprint"], "no" if d["extra"] else "yes"])
    with open(os.path.join(ROOT, "docs", "bom", FILES[name] + ".md"), "w") as f:
        f.write("\n".join(md) + "\n")
    with open(os.path.join(ROOT, "docs", "bom", FILES[name] + ".csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)
    print(f"{FILES[name]}: {len(bom)} lines, ${total:,.2f}")
    return total, total - opt, est


def main():
    totals = {}
    for name, files in BOARDS:
        bom = PCB_LINES[name] + board_bom(files) + SHELL_LINES.get(name, [])
        totals[name] = write_bom(name, bom, "expansion slot sockets J9-J12")
    main_full, main_base, _ = totals["Main board"]
    case = [mech(1, "Main board assembly (BOM_MAIN_PCB.md)", main_base, "BOM_MAIN_PCB.md total without the "
                 "optional expansion slot sockets", "Add $%.2f with J9-J12 fitted" % (main_full - main_base),
                 mpn="PLC-2001", mfr="(assembly)")]
    totals["Case"] = write_bom("Case", case + CASE_LINES, "")
    for old in ("BOM.csv",):
        path = os.path.join(ROOT, "docs", "bom", old)
        if os.path.exists(path):
            os.remove(path)
    md = [f"# Bills of materials\n", f"Date: {DATE}\n",
          "One BOM per assembly (Justin, 2026-10-25).  The case assembly takes the built main board as one",
          "line; each cartridge assembly is complete with its shell and screw.  Accessories",
          "(12 V power adapter, SD card, programmer, controllers, keyboard and mouse) are in no BOM.\n",
          "| Assembly | BOM | Contents | Cost | Without optional parts | Lines estimated |",
          "|---|---|---|--:|--:|--:|"]
    contents = {"Main board": "Bare PCB, components, sockets", "Cartridge, 64K": "Bare PCB, components, sockets, "
                "shell, screw", "Cartridge, 32K": "Same, 32K board",
                "Memory card, 512K": "Bare PCB, components, sockets, shell, screws (optional card)",
                "WiFi card": "Bare PCB, PLD and socket, WiFi board, passives (optional card)", "Case": "Main board assembly, tray and plates, "
                "acrylic, printed covers, standoffs, screws, feet"}
    for name in ("Main board", "Cartridge, 64K", "Cartridge, 32K", "Memory card, 512K", "WiFi card", "Case"):
        t, b, est = totals[name]
        f = FILES[name]
        md.append(f"| {TITLES[name]} | [{f}.md]({f}.md), [.csv]({f}.csv) | {contents[name]} | ${t:,.2f} | "
                  f"${b:,.2f} | {est} |")
    md += ["",
           f"A complete machine is the case assembly plus the 32K cartridge: **${totals['Case'][0] + totals['Cartridge, 32K'][0]:,.2f}**"
           f" (the 64K cartridge is not released; the case total already holds the main board without its optional slot",
           "sockets).  Prices are single-unit Mouser (Digi-Key where Mouser has none) for components and",
           "rough single-unit estimates for PCBs, shells and case parts; shipping, tax and tariffs are not",
           "included.  Stock moves, so recheck before ordering.",
           "",
           "Parts with the same part number share a line; where no part number is chosen the column is",
           "blank and parts with the same description and value share the line.  Lines marked \"not on the",
           "schematic\" are bare PCBs, sockets, shunts, shells and screws that KiCad's BOM export leaves out.",
           "The net tie NT1 and the cartridges' edge fingers (their J1) are copper on the PCB, so they are",
           "not listed.  Every PLD is an ATF22V10C-7PX ([CHIPS.md](../architecture/CHIPS.md#pld-speed-grades)); the notes",
           "give each PLD's job.",
           "",
           "Written by `src/scripts/gen_bom.py` from the KiCad sheets (part numbers are the Manufacturer and",
           "MPN fields set by `gen_kicad_schematic.py`) and the case parts in CASE.md.  Rerun both after a",
           "part change.", ""]
    with open(os.path.join(ROOT, "docs", "bom", "BOM.md"), "w") as f:
        f.write("\n".join(md))


if __name__ == "__main__":
    main()
