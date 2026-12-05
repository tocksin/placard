#!/usr/bin/env python3
"""
gen_kicad_parts.py - make kicad/lib/placard_parts.kicad_sym, the project's
symbols for the parts KiCad's own libraries do not have: the AS7C256C SRAM,
the memory card's AS7C4096A SRAM, the WiFi card's ESP32-C3-DevKitM-1 board,
the expansion slot, the ROM cartridge slot, the SNES pad socket, the
stacked dual PS/2 socket, the USB-C power input (rev A) and the rev B power
input's parts (12 V barrel jack, LM2678T regulator, inductor, two-pole reset
button).  They are drawn like the PLD symbols (gen_kicad_symbols.py): pins
grouped by bus and function, not by number.

    python3 gen_kicad_parts.py               writes kicad/lib/placard_parts.kicad_sym
    python3 gen_kicad_parts.py out.kicad_sym

The other parts come from KiCad's libraries (kicad/README.md lists which).
Rerunning this overwrites the library, so make changes here, not in KiCad's
symbol editor.  The pinouts are from CHIPS.md, EXPANSION.md and IO.md.

Date: 2026-12-04
"""

import os
import sys

from gen_kicad_symbols import ROOT, SEP, fmt, pin, prop, symbol, write_lib

OUT = os.path.join(ROOT, "kicad", "lib", "placard_parts.kicad_sym")


def bus(prefix, nums, kind, start=0):
    """[(pin, prefix0, kind), (pin, prefix1, kind), ...]"""
    return [(n, "%s%d" % (prefix, i + start), kind) for i, n in enumerate(nums)]


def sram():
    # AS7C256C, 32K x 8, 300 mil DIP-28 (the JEDEC 62256 pinout)
    a = bus("A", [10, 9, 8, 7, 6, 5, 4, 3, 25, 24, 21, 23, 2, 26, 1], "input")
    dq = bus("DQ", [11, 12, 13, 15, 16, 17, 18, 19], "tri_state")
    ctl = [(20, "/CE", "input"), (22, "/OE", "input"), (27, "/WE", "input")]
    return symbol("AS7C256C", [(a + [None] + ctl, dq)], "AS7C256C-15PCN",
                  "32K x 8 SRAM, 15 ns, 5 V, 300 mil DIP-28 (62256 pinout)",
                  "SRAM RAM 32K 62256 Placard",
                  footprint="placard:DIP-28_W7.62mm_Socket_Puller",
                  datasheet="~",
                  vcc=(28, "VCC"), gnd=(14, "GND"))


def sram_512k():
    # AS7C4096A, 512K x 8, 12 ns, 400 mil SOJ-36 (the memory card, MEMCARD.md): the JEDEC center-power
    # pinout, from the datasheet's pin figure (v1.3).  The datasheet calls the data pins I/O1-I/O8.
    a = bus("A", [1, 2, 3, 4, 5, 14, 15, 16, 17, 18, 20, 21, 22, 23, 24, 32, 33, 34, 35], "input")
    dq = bus("DQ", [7, 8, 11, 12, 25, 26, 29, 30], "tri_state")
    ctl = [(6, "/CE", "input"), (31, "/OE", "input"), (13, "/WE", "input")]
    nc = [(19, "NC", "no_connect"), (36, "NC", "no_connect")]
    return symbol("AS7C4096A", [(a + [None] + ctl, dq + [None] + nc)], "AS7C4096A-12JIN",
                  "512K x 8 SRAM, 12 ns, 5 V, 400 mil SOJ-36 (center power)",
                  "SRAM RAM 512K 4M SOJ Placard",
                  footprint="placard:SOJ-36_10.16x23.495mm_P1.27mm",
                  datasheet="~",
                  vcc=[(9, "VCC"), (27, "VCC")], gnd=[(10, "GND"), (28, "GND")], stack_passive=True)


def wifi_module():
    # Espressif ESP32-C3-DevKitM-1 (the WiFi card, WIFICARD.md): a board on two 15-pin headers 22.86 mm
    # apart.  Pins 1-15 are its header J1 and pins 16-30 its header J3, pin 16 = J3 pin 1, across from
    # pin 1 at the antenna end (the board's user guide, "Header Block").  IO2, IO8 and IO9 are the
    # chip's strapping pins and stay free; 18 and 19 are its USB lines.
    b = "bidirectional"
    gap = [None] * 6                 # room for a divider between two lines on the card's sheet
    left = [(24, "IO6", "input")] + gap + [(23, "IO7", "input")] + gap + [(11, "IO10", "input")] + gap + [
            (7, "RST", "input"), None, None,
            (25, "IO5", "output"), (26, "IO4", "output")]
    free = [(4, "IO2", b), (5, "IO3", b), (9, "IO0", b), (10, "IO1", b), (17, "TX", b), (18, "RX", b),
            (20, "IO9", b), (21, "IO8", b), (28, "IO18", b), (29, "IO19", b)]
    right = free + [None, [(2, "3V3", "passive"), (3, "3V3", "passive")], None,
                    [(1, "GND_ANT", "passive"), (16, "GND_ANT", "passive")]]     # beside the antenna: left open
    return symbol("ESP32-C3-DevKitM-1", [(left, right)], "ESP32-C3-DevKitM-1-N4X",
                  "Espressif ESP32-C3-DevKitM-1 WiFi board, 2 x 15 pins, rows 22.86 mm apart (pins 16-30 = its J3)",
                  "WiFi ESP32 module Placard",
                  footprint="placard:ESP32-C3-DevKitM-1",
                  datasheet="~",
                  vcc=[(13, "5V"), (14, "5V")],
                  gnd=[(n, "GND") for n in (6, 8, 12, 15, 19, 22, 27, 30)], stack_passive=True)


def edge(side, nums):
    return ["%s%d" % (side, n) for n in nums]


def expansion_slot():
    # Molex 87715-9106, 2 x 32, the cartridge's connector (2026-10-30; 2 x 20 card edge before).
    # The contacts the cartridge drives (its data, STALL_OUT, RUN, /CART) are not connected here, and an
    # expansion card's outputs land on the cartridge slot's spares, so neither harms the other's slot.
    # Odd contacts are the outer rows of the footprint, even ones the inner rows: the extra grounds are
    # inside and as many signals as the cartridge's pinout allows are outside (Justin, 2026-10-30;
    # EXPANSION.md, "Expansion slot pinout").
    p = "passive"
    d = [("A23", "D0"), ("B13", "D1"), ("B15", "D2"), ("B17", "D3"),
         ("B19", "D4"), ("B23", "D5"), ("B25", "D6"), ("B29", "D7")]
    sd = [("B12", "BT1"), ("B14", "BT2"), ("B8", "BT3"), ("B28", "BT5")]   # boot contacts (slot 1)
    a = [("A22", "A0"), ("A19", "A1"), ("A17", "A2"), ("A15", "A3"), ("A14", "A4"), ("B9", "A5"),
         ("B7", "A6"), ("A4", "A7"), ("A8", "A8"), ("A9", "A9"), ("A18", "A10"), ("A13", "A11"),
         ("B3", "A12"), ("A6", "A13"), ("A3", "A14"), ("A5", "A15")]
    sel = [("A16", "/EXP")]
    ctl = [("B16", "RW"), ("A20", "LOAD_IMM"), ("B24", "/WE"), ("B4", "CLK"), ("B20", "/RESET"),
           ("A7", "PIXEL_ENABLE"), ("A26", "/HSYNC"), ("A28", "/VSYNC")]
    nc = [("B5", "NC"), ("B6", "NC"), ("B10", "NC"), ("B22", "NC"), ("B27", "NC"),
          ("A24", "NC"), ("A25", "NC"), ("A27", "NC"), ("A29", "NC"), ("A30", "NC"), ("A32", "NC")]
    e = lambda l, k=p: [(n, s, k) for n, s in l]
    gnd = [(n, "GND") for n in ["A1", "B1", "A11", "B11", "A21", "B21", "A31", "B31",
                                "A12", "B18", "B26", "B30", "B32"]]
    return symbol("Expansion_Slot", [(e(d) + [None] + e(ctl) + [None] + e(sd),
                                      e(a) + [None] + e(sel) + [None] + [e(nc, "no_connect")] + [None] + e([("A10", "Q0")]))],
                  "87715-9106", "Expansion slot: Molex 87715-9106, 64 contacts, 1.0 mm, keyed (EXPANSION.md)",
                  "card edge slot expansion Placard", footprint="", datasheet="~",
                  vcc=[("A2", "+5V"), ("B2", "+5V")], gnd=gnd, ref="J", pin_len=2 * 2.54)


def cartridge_slot():
    # Molex 87715-9106, 2 x 32 keyed card edge, the ROM cartridge pinout (EXPANSION.md)
    p = "passive"
    # contacts follow the chip pins on the cartridge (2026-10-26: the cartridge boards are autorouted
    # with this order; each side's signals leave the fingers in the order of the pins they go to)
    a = [("A22", "A0"), ("A19", "A1"), ("A17", "A2"), ("A15", "A3"), ("A14", "A4"),
         ("B9", "A5"), ("B7", "A6"), ("A4", "A7"), ("A8", "A8"), ("A9", "A9"),
         ("A18", "A10"), ("A13", "A11"), ("B3", "A12"), ("A6", "A13"), ("A3", "A14")]
    ce = [("A5", "/CE_LO"), ("B16", "/CE_HI"), ("A16", "/ROM_OE"), None, ("B10", "/CART")]
    d = [("A24", "D0"), ("A27", "D1"), ("A29", "D2"), ("A32", "D3"),
         ("A30", "D4"), ("B27", "D5"), ("A25", "D6"), ("B22", "D7")]
    ld = [("B4", "CLK"), None, ("A7", "PIXEL_ENABLE"), None, ("B8", "PC_ENABLE"), None, ("B12", "STALL_IN"),
          None, ("B5", "STALL_OUT"), None, ("B6", "RUN")]     # a row apart, so their labels line up
    used = {x[0] for x in a + d + ld + ce if x}
    spare = [(s + str(n), "spare") for n in range(3, 33) for s in "AB"
             if s + str(n) not in used and n not in (11, 21, 31)]
    e = lambda l: [(x[0], x[1], p) if x else None for x in l]
    gnd = [(n, "GND") for n in ["A1", "B1", "A11", "B11", "A21", "B21", "A31", "B31"]]
    return symbol("Cartridge_Slot", [(e(a) + [None] + e(ce), e(d) + [None] + e(ld)), (e(spare[:11]), e(spare[11:]))],
                  "87715-9106", "ROM cartridge slot: Molex 87715-9106, 2 x 32 contact, 1.0 mm keyed card-edge socket (EXPANSION.md)",
                  "card edge slot cartridge ROM Placard", footprint="", datasheet="~",
                  vcc=[("A2", "+5V"), ("B2", "+5V")], gnd=gnd, ref="J", pin_len=2 * 2.54)


def snes_socket():
    # SNES controller socket, 7 pins (IO.md, J2 and J3)
    p = "passive"
    sig = [(2, "CLOCK", p), (3, "LATCH", p), (4, "DATA", p), None,
           (5, "nc", "no_connect"), (6, "nc", "no_connect")]
    return symbol("SNES_Pad_Socket", [(sig, [])], "SNES pad socket",
                  "SNES controller socket, 7 pins: 1 +5 V, 2 CLOCK, 3 LATCH, 4 DATA, 5-6 not used, 7 GND",
                  "SNES pad controller socket Placard", footprint="", datasheet="~",
                  vcc=(1, "+5V"), gnd=(7, "GND"), ref="J", min_w=4 * 2.54)


def ps2_dual():
    # Kycon KMDGX-6S/6S-S4N: two mini-DIN 6 sockets stacked, PS/2 mouse on top (A),
    # PS/2 keyboard below (B), as on a PC (IO.md, J5).  Each socket: 1 DATA,
    # 2 nc, 3 GND, 4 +5 V, 5 CLK, 6 nc.  The two DATA lines are joined on the board.
    p = "passive"
    nc = lambda n: (n, "nc", "no_connect")
    # keyboard pins above the mouse pins, so the wires from the board reach them without crossing
    left = [("B5", "KCLK", p), ("B1", "KDATA", p), None, ("A1", "MDATA", p), ("A5", "MCLK", p)]
    right = [nc("B6"), nc("B2"), None, nc("A2"), nc("A6")]
    return symbol("PS2_Dual_Stacked", [(left, right)], "KMDGX-6S/6S-S4N",
                  "Stacked dual mini-DIN 6 (PS/2), right angle, shielded: top A = mouse, bottom B = keyboard; "
                  "each 1 DATA, 3 GND, 4 +5 V, 5 CLK",
                  "PS/2 mini-DIN stacked dual keyboard mouse Placard", footprint="", datasheet="~",
                  vcc=[("A4", "+5V"), ("B4", "+5V")], gnd=[("A3", "GND"), ("B3", "GND"), ("SH", "SHIELD")],
                  ref="J", min_w=4 * 2.54)


def usb_c_power():
    # USB-C receptacle, power only (6 contacts), the board's 5 V input.  A 5.1k
    # resistor from each CC pin to GND asks the charger for 5 V.
    p = "passive"
    right = [[("A9", "VBUS", p), ("B9", "VBUS", p)], None,
             ("A5", "CC1", p), ("B5", "CC2", p), None,
             [("A12", "GND", p), ("B12", "GND", p)], ("S1", "SHIELD", p)]
    return symbol("USB_C_Power", [([], right)], "USB4125-GF-A",
                  "USB-C receptacle, power only (6P): VBUS, CC1, CC2, GND, shield; 5.1k from CC1 and CC2 to GND for 5 V",
                  "USB C type-C power receptacle Placard",
                  footprint="placard:USB_C_Receptacle_GCT_USB4125_6P_HandSolder",
                  datasheet="~", vcc=None, gnd=None, ref="J", min_w=4 * 2.54, pin_len=2 * 2.54)


def barrel_jack():
    # Same Sky (CUI) PJ-102AH, 2.0 mm center pin, 5.5 mm sleeve, 5 A: the rev B 12 V input.
    # Pin 1 is the center pin (positive), 2 the sleeve, 3 the sleeve's switch contact.
    p = "passive"
    right = [(1, "TIP", p), None, (2, "SLEEVE", p), (3, "SWITCH", p)]
    return symbol("Barrel_Jack_Power", [([], right)], "PJ-102AH",
                  "DC barrel jack, 2.0 mm pin, 5.5 mm sleeve, 5 A, through-hole: 1 center pin (positive), 2 sleeve, 3 switch",
                  "barrel jack DC power input 12V Placard",
                  footprint="placard:BarrelJack_CUI_PJ-102AH_Horizontal",
                  datasheet="~", vcc=None, gnd=None, ref="J", min_w=6 * 2.54)


def lm2678():
    # TI LM2678T-5.0/NOPB, 5 V 5 A 260 kHz step-down regulator, TO-220-7 with staggered leads (NDZ0007B):
    # 1 switch output, 2 input, 3 boost capacitor, 4 ground, 5 not connected, 6 feedback, 7 ON/OFF
    # (off below 0.8 V, has its own pull-up, never above 6 V).  Power flows left to right.
    left = [(5, "NC", "no_connect"), None, (2, "VIN", "power_in"), None, (7, "ON/OFF", "passive")]
    right = [(6, "FB", "input"), None, (1, "SW", "power_out"), None, (3, "CB", "passive")]
    return symbol("LM2678T", [(left, right)], "LM2678T-5.0/NOPB",
                  "5 V 5 A 260 kHz step-down regulator, 8-40 V in, TO-220-7 staggered leads "
                  "(1 SW, 2 VIN, 3 CB, 4 GND, 5 NC, 6 FB, 7 ON/OFF)",
                  "buck step-down switching regulator 5V 5A LM2678 Placard",
                  footprint="placard:TO-220-7_P2.54x5.08mm_StaggerOdd_Lead3.08mm_Vertical", datasheet="~",
                  vcc=None, gnd=(4, "GND"), min_w=10 * 2.54)


def raw_symbol(sym, ref, value, desc, keywords, footprint, graphics, pins, ref_at, value_at, flags=""):
    """A symbol drawn by hand: graphics and pins are ready-made text."""
    s = ['  (symbol "%s"%s (in_bom yes) (on_board yes)\n' % (sym, flags)]
    s.append(prop("Reference", ref, ref_at[0], ref_at[1], "(font (size 1.524 1.524) bold) (justify left)"))
    s.append(prop("Value", value, value_at[0], value_at[1], "(font (size 1.27 1.27)) (justify left)"))
    s.append(prop("Footprint", footprint, 0, 0, "(font (size 1.27 1.27)) hide"))
    s.append(prop("Datasheet", "~", 0, 0, "(font (size 1.27 1.27)) hide"))
    s.append(prop("ki_keywords", keywords, 0, 0, "(font (size 1.27 1.27)) hide"))
    s.append(prop("ki_description", desc, 0, 0, "(font (size 1.27 1.27)) hide"))
    s.append('    (symbol "%s_0_1"\n%s    )\n' % (sym, graphics))
    s.append('    (symbol "%s_1_1"\n%s    )\n  )\n' % (sym, pins))
    return "".join(s)


STROKE = "(stroke (width 0.254) (type default))\n        (fill (type none))"


def line(pts, kind="default"):
    return ('      (polyline\n        (pts %s)\n        (stroke (width 0.254) (type %s))\n        (fill (type none))\n      )\n'
            % (" ".join("(xy %s %s)" % (fmt(x), fmt(y)) for x, y in pts), kind))


def circle(x, y, r):
    return '      (circle (center %s %s) (radius %s)\n        %s\n      )\n' % (fmt(x), fmt(y), fmt(r), STROKE)


def inductor():
    # drawn as KiCad's Device:L: four half turns between pin 1 (top) and pin 2 (bottom)
    g = "".join('      (arc (start 0 %s) (mid 0.635 %s) (end 0 %s)\n        %s\n      )\n'
                % (fmt(y), fmt(y + 0.635), fmt(y + 1.27), STROKE) for y in (-2.54, -1.27, 0, 1.27))
    pins = pin("passive", 0, 3.81, 270, "1", 1, length=1.27) + pin("passive", 0, -3.81, 90, "2", 2, length=1.27)
    return raw_symbol("L", "L", "L", "Inductor", "inductor choke coil Placard", "", g, pins,
                      (1.905, 1.27), (1.905, -1.27), flags=" (pin_numbers hide) (pin_names (offset 0) hide)")


def push_dpdt():
    # Two-pole push button with changeover contacts, drawn released.  The pin numbers are the
    # E-Switch TL2285's terminals (drawing Q228500): pole A = 1, 2, 3 and pole B = 4, 5, 6;
    # pressing closes 2-3 and 4-5.  The board uses only those four pins.
    g = ""
    for y, (com, no, nc) in ((5.08, (2, 3, 1)), (-5.08, (5, 4, 6))):
        g += circle(-4.572, y, 0.508) + circle(4.572, y + 2.54, 0.508) + circle(4.572, y - 2.54, 0.508)
        g += line([(-4.064, y), (4.3, y - 1.6)])                      # the lever rests on the lower contact
    g += line([(0, 8.89), (0, -5.9)], "dash")                          # the two poles move together
    g += line([(-1.905, 8.89), (1.905, 8.89)])                         # the button cap
    pins = ""
    for y, (com, no, nc) in ((5.08, (2, 3, 1)), (-5.08, (5, 4, 6))):
        pins += pin("passive", -7.62, y, 0, "COM", com, length=2.54)
        pins += pin("passive", 7.62, y + 2.54, 180, "NO", no, length=2.54)
        pins += pin("passive", 7.62, y - 2.54, 180, "NC", nc, length=2.54)
    return raw_symbol("SW_Push_DPDT", "SW", "SW_Push_DPDT",
                      "Push button, two poles, changeover contacts, momentary (pressed: 2-3 and 4-5 closed)",
                      "switch push button DPDT momentary reset Placard",
                      "placard:SW_Push_DPDT_E-Switch_TL2285", g, pins,
                      (-7.62, 12.7), (-7.62, 10.795), flags=" (pin_names (offset 0) hide)")


def mcp1700():
    # MCP1700-3302E/TO, 3.3 V LDO, TO-92: drawn with the input on the left, the
    # output on the right and GND at the bottom, so the power flows left to right
    return symbol("MCP1700_TO92", [([None, (2, "VI", "power_in"), None], [None, (3, "VO", "power_out"), None])], "MCP1700-3302E/TO",
                  "3.3 V 250 mA low-quiescent LDO regulator, TO-92 (pin 1 GND, 2 VI, 3 VO)",
                  "LDO regulator 3.3V MCP1700 Placard",
                  footprint="placard:TO-92_Inline", datasheet="~",
                  vcc=None, gnd=(1, "GND"), min_w=8 * 2.54)


def oscillator():
    # 25.175 MHz full-can oscillator, DIP-14 footprint (pin 1 NC, 7 GND, 8 OUT, 14 VCC),
    # drawn large enough for its pin names
    return symbol("Oscillator_DIP14", [([None] * 5, [None, None, (8, "OUT", "output"), None, None])], "25.175 MHz",
                  "Crystal oscillator, full can, DIP-14 footprint: 1 NC, 7 GND, 8 OUT, 14 VCC",
                  "oscillator clock DIP-14 Placard",
                  footprint="placard:Oscillator_DIP-14", datasheet="~",
                  vcc=(14, "VCC"), gnd=(7, "GND"), ref="X", min_w=8 * 2.54)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else OUT
    write_lib(out, [sram(), sram_512k(), wifi_module(), expansion_slot(), cartridge_slot(), snes_socket(), ps2_dual(), mcp1700(),
                    oscillator(), usb_c_power(), barrel_jack(), lm2678(), inductor(), push_dpdt()])


if __name__ == "__main__":
    main()
