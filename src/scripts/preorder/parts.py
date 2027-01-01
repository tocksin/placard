"""parts.py : datasheet figures used by the pre-order checks, each with its source document.

Nothing here is from memory.  Every figure was read from the maker's datasheet on
2027-01-01; the document is named in SRC and the table in the comment.  Where a datasheet
gives no figure, the entry is None and the check that needs it says so.
Times in ns, capacitance in pF, voltages in V, currents in mA (source = negative).
"""

SRC = {
    'ATF22V10C': 'Atmel ATF22V10C datasheet 0735U-PLD-7/10 (ww1.microchip.com/downloads/en/DeviceDoc/doc0735.pdf)',
    'SN74F377A': 'TI SN74F377A datasheet SDFS018D, March 1987, revised October 1993',
    'CD74HCT377': 'TI CD54/74HC377, CD54/74HCT377 datasheet SCHS184C, September 1997, revised February 2004',
    'CD74ACT273': 'TI CD54/74AC273, CD54/74ACT273 datasheet SCHS249C, November 1998, revised May 2024',
    'SN74F541': 'TI SN54F541, SN74F541 datasheet SDFS021A, January 1989, revised October 1993',
    'SN74HCT574': 'TI SN54HCT574, SN74HCT574 datasheet SCLS177H, March 1984, revised August 2024',
    'AS7C256C': 'Alliance Memory AS7C256C datasheet Rev 1.0, June 2024, and IBIS model 256Cp5 (alliancememory.com/as7c256c)',
    'AT28C256': 'Microchip AT28C256 Industrial Grade datasheet DS20006386B (2022), ww1.microchip.com',
    'ECS-100': 'ECS Inc. ECS-100 series clock oscillator datasheet (catalog page 32; copy supplied by Justin 2026-12-08)',
    'MF-RG300': 'Bourns MF-RG series PTC resettable fuse datasheet',
    'G5LE': 'Omron G5LE PCB power relay datasheet (omronfs.omron.com en-g5le.pdf)',
    'J107F': 'CIT Relay & Switch J107F datasheet',
    'ANT11': 'CIT Relay & Switch ANT series toggle switch datasheet',
    'USB4125': 'GCT USB4125 product specification and drawing (gct.co)',
    'PCBWAY': 'PCBWay standard 4-layer 1.6 mm stackup, pcbway.com/multi-layer-laminated-structure.html, read 2027-01-01',
}

# ------------------------------------------------------------------ ATF22V10C-7 (DIP)
ATF = dict(
    src='ATF22V10C',
    # AC characteristics table, -7 column; tCO 5.5 is the DIP package figure (note in table)
    tPD=(3.0, 7.5), tCO=(2.0, 5.5), tCF=(None, 2.5), tS=3.5, tH=0.0, tW=3.0,
    fmax_ext=111.0,                      # MHz, external feedback 1/(tS+tCO), DIP
    tEA=(3.0, 7.5), tER=(3.0, 7.5), tAP=(3.0, 10.0), tAW=7.0, tAR=5.0, tSP=4.5, tSPR=5.0,
    # test load: R1 300 ohm to 5 V, R2 390 ohm to GND, CL 50 pF; inputs 0 to 3 V, measured at 1.5 V
    CL_test=50.0,
    # pin capacitance table (f = 1 MHz, 25 C): CIN 5 typ 8 max, COUT 6 typ 8 max
    Cin=(5.0, 8.0), Cio=(6.0, 8.0),
    VIH=2.0, VIL=0.8, VOH=(2.4, -4.0), VOL=(0.5, 16.0), IIL=0.01, IIH=0.01,
    ICC_typ=85.0, ICC_max=130.0,         # standby, C-5/-7/-10 commercial; clocked (15 MHz) 150 max
    # absolute maximum: pins -2.0 V to +7.0 V, with the note that -2.0 V / +7.0 V hold only for
    # pulses shorter than 20 ns; DC limits are -0.6 V and VCC + 0.75 V
    abs_min_dc=-0.6, abs_min_pulse=-2.0, abs_max_pulse=7.0, abs_pulse_ns=20.0,
    # power-up reset: tPR 600 typ / 1000 max ns, VRST 3.8 typ / 4.5 max; conditions: VCC rise
    # monotonic from below 0.7 V, and "the clock must remain stable during tPR"
    tPR=(600.0, 1000.0), VRST=(3.8, 4.5),
    # typical curves, 5 V, 25 C, read from the datasheet graphs (about +-10 % reading error)
    # output source current vs output voltage (pull-up); output sink current vs output voltage
    iv_up=[(0.0, -85.0), (0.5, -75.0), (1.0, -60.0), (1.5, -50.0), (2.0, -35.0), (2.5, -22.0), (3.0, -10.0), (3.5, -2.0), (3.9, 0.0)],
    iv_dn=[(0.0, 0.0), (0.5, 40.0), (1.0, 80.0), (1.5, 100.0), (2.0, 115.0), (2.5, 121.0), (3.0, 124.0), (5.0, 125.0)],
    # "delta tPD vs output loading" and "delta tCO vs output loading" graphs: (pF, ns)
    dtPD_load=[(0.0, -1.8), (50.0, 0.0), (105.0, 2.0), (165.0, 4.0), (245.0, 6.0), (300.0, 7.4)],
    dtCO_load=[(0.0, -1.7), (50.0, 0.0), (100.0, 1.7), (150.0, 3.4), (200.0, 5.0), (250.0, 6.2), (300.0, 7.5)],
)

# ------------------------------------------------------------------ SN74F377A
F377 = dict(
    src='SN74F377A',
    pins={1: ('/CE', 'in'), 2: ('1Q', 'out'), 3: ('1D', 'in'), 4: ('2D', 'in'), 5: ('2Q', 'out'), 6: ('3Q', 'out'),
          7: ('3D', 'in'), 8: ('4D', 'in'), 9: ('4Q', 'out'), 10: ('GND', 'pwr'), 11: ('CLK', 'clk'), 12: ('5Q', 'out'),
          13: ('5D', 'in'), 14: ('6D', 'in'), 15: ('6Q', 'out'), 16: ('7Q', 'out'), 17: ('7D', 'in'), 18: ('8D', 'in'),
          19: ('8Q', 'out'), 20: ('VCC', 'pwr')},
    fmax=110.0, tW=5.0,                  # timing requirements, 4.5-5.5 V, 0-70 C (4 ns at 5 V 25 C)
    tSU_data=2.0, tSU_ce_high=2.5, tSU_ce_low=4.5, tH_data=1.0, tH_ce=0.0,
    tPLH=(4.0, 10.0), tPHL=(4.0, 10.5),  # CLK to Q, CL 50 pF, RL 500 ohm, full range (typ 6.5 / 7)
    CL_test=50.0,
    Cin=(None, None),                    # not in the datasheet
    VIH=2.0, VIL=0.8, VOH=(2.5, -1.0), VOH_typ=3.4, VOL=(0.5, 20.0), IIL=0.6, IIH=0.02,
    IOS=(-60.0, -150.0), ICC_typ=70.0, ICC_max=90.0,   # ICCL (outputs low); ICCH 55 / 72
)

# ------------------------------------------------------------------ CD74HCT377
HCT377 = dict(
    src='CD74HCT377',
    pins=dict(F377['pins']),             # same pinout: "Pinout" drawing, page 1 (E, Q0, D0 ... CP on 11)
    # "Prerequisite for switching specifications", HCT types, VCC 4.5 V: 25 C / -40..85 C / -55..125 C
    fmax=(25.0, 20.0, 16.0), tW=(20.0, 25.0, 30.0), tSU=(12.0, 15.0, 18.0), tH_data=3.0, tH_ce=5.0,
    tP=(None, 38.0, 48.0, 57.0),         # CP to Q max at CL 50 pF (no minimum given); typ 16 at 5 V, 15 pF
    tT=(15.0, 19.0, 22.0),               # output transition time max, CL 50 pF
    fmax_typ_5V_15pF=50.0,
    CL_test=50.0, Cin=(None, 10.0),
    VIH=2.0, VIL=0.8, VOH=(3.84, -4.0), VOL=(0.33, 4.0),   # -40..85 C, 4.5 V
    ICC_typ=None, ICC_max=0.08,
)

# ------------------------------------------------------------------ CD74ACT273
ACT273 = dict(
    src='CD74ACT273',
    pins={1: ('/MR', 'in'), 2: ('Q0', 'out'), 3: ('D0', 'in'), 4: ('D1', 'in'), 5: ('Q1', 'out'), 6: ('Q2', 'out'),
          7: ('D2', 'in'), 8: ('D3', 'in'), 9: ('Q3', 'out'), 10: ('GND', 'pwr'), 11: ('CP', 'clk'), 12: ('Q4', 'out'),
          13: ('D4', 'in'), 14: ('D5', 'in'), 15: ('Q5', 'out'), 16: ('Q6', 'out'), 17: ('D6', 'in'), 18: ('D7', 'in'),
          19: ('Q7', 'out'), 20: ('VCC', 'pwr')},
    # ACT types, -40..85 C: prerequisite for switching / switching characteristics
    tSU=2.0, tH=2.0, tREM=2.0, tW_mr=4.4, tW_cp=5.3, fmax=97.0, tP=(3.5, 12.3),
    input_edge_max=10.0,                 # recommended operating conditions: input rise and fall, ACT, 10 ns max
    CL_test=50.0, Cin=(None, 10.0),
    VIH=2.0, VIL=0.8, VOH=(3.8, -24.0), VOL=(0.44, 24.0),
    ICC_typ=None, ICC_max=0.08,
)

# ------------------------------------------------------------------ SN74F541
F541 = dict(
    src='SN74F541',
    pins={1: ('/OE1', 'in'), 2: ('A1', 'in'), 3: ('A2', 'in'), 4: ('A3', 'in'), 5: ('A4', 'in'), 6: ('A5', 'in'),
          7: ('A6', 'in'), 8: ('A7', 'in'), 9: ('A8', 'in'), 10: ('GND', 'pwr'), 11: ('Y8', 'out3'), 12: ('Y7', 'out3'),
          13: ('Y6', 'out3'), 14: ('Y5', 'out3'), 15: ('Y4', 'out3'), 16: ('Y3', 'out3'), 17: ('Y2', 'out3'),
          18: ('Y1', 'out3'), 19: ('/OE2', 'in'), 20: ('VCC', 'pwr')},
    tPLH=(1.5, 6.0), tPHL=(1.5, 6.0), tPZH=(2.5, 9.5), tPZL=(3.0, 9.5), tPHZ=(1.5, 6.5), tPLZ=(1.5, 6.0),
    CL_test=50.0, Cin=(None, None),
    VIH=2.0, VIL=0.8, VOH=(2.4, -3.0), VOH2=(2.0, -15.0), VOH_typ=3.3, VOL=(0.55, 64.0), IIL=0.6, IIH=0.02,
    IOS=(-100.0, -225.0), ICC_typ=62.0, ICC_max=75.0,   # outputs low; high 28 / 35; disabled 40 / 55
)

# ------------------------------------------------------------------ SN74HCT574
HCT574 = dict(
    src='SN74HCT574',
    # pin drawing on page 3 (the "Pin Functions" table printed under it in revision H is the '244's)
    pins={1: ('/OE', 'in'), 2: ('1D', 'in'), 3: ('2D', 'in'), 4: ('3D', 'in'), 5: ('4D', 'in'), 6: ('5D', 'in'),
          7: ('6D', 'in'), 8: ('7D', 'in'), 9: ('8D', 'in'), 10: ('GND', 'pwr'), 11: ('CLK', 'clk'), 12: ('8Q', 'out3'),
          13: ('7Q', 'out3'), 14: ('6Q', 'out3'), 15: ('5Q', 'out3'), 16: ('4Q', 'out3'), 17: ('3Q', 'out3'),
          18: ('2Q', 'out3'), 19: ('1Q', 'out3'), 20: ('VCC', 'pwr')},
    # SN74HCT574, 4.5 V: 25 C / -40..85 C
    fmax=(30.0, 24.0), tW=(16.0, 20.0), tSU=(20.0, 25.0), tH=5.0, tP=(None, 36.0, 45.0),
    CL_test=50.0, Cin=(3.0, 10.0),
    VIH=2.0, VIL=0.8, VOH=(3.84, -6.0), VOL=(0.33, 6.0),
    ICC_typ=None, ICC_max=0.08,
)

# ------------------------------------------------------------------ AS7C256C-15
SRAM = dict(
    src='AS7C256C',
    pins={1: ('A14', 'in'), 2: ('A12', 'in'), 3: ('A7', 'in'), 4: ('A6', 'in'), 5: ('A5', 'in'), 6: ('A4', 'in'),
          7: ('A3', 'in'), 8: ('A2', 'in'), 9: ('A1', 'in'), 10: ('A0', 'in'), 11: ('IO1', 'io'), 12: ('IO2', 'io'),
          13: ('IO3', 'io'), 14: ('VSS', 'pwr'), 15: ('IO4', 'io'), 16: ('IO5', 'io'), 17: ('IO6', 'io'),
          18: ('IO7', 'io'), 19: ('IO8', 'io'), 20: ('/CE', 'in'), 21: ('A10', 'in'), 22: ('/OE', 'in'),
          23: ('A11', 'in'), 24: ('A9', 'in'), 25: ('A8', 'in'), 26: ('A13', 'in'), 27: ('/WE', 'in'), 28: ('VCC', 'pwr')},
    # DC: VIH min 2.4 V for VCC 2.7-5.5 V (2.0 V only for 2.7-3.6 V); VIL max 0.8
    VIH=2.4, VIL=0.8, VOH=(2.4, -4.0), VOL=(0.4, 8.0),
    ICC_typ=80.0, ICC_max=140.0,
    Cin=(None, 6.0), Cio=(None, 8.0),
    # AC test conditions: inputs 0.2 V to VCC-0.2 V, 3 ns edges, reference 1.5 V, load CL 30 pF + 1 TTL
    CL_test=30.0,
    # read cycle (-15)
    tRC=15.0, tAA=15.0, tACE=15.0, tOE=7.0, tCLZ=4.0, tOLZ=0.0, tCHZ=7.0, tOHZ=7.0, tOH=3.0,
    # write cycle
    tWC=15.0, tAW=12.0, tCW=12.0, tAS=0.0, tWP=10.0, tWR=0.0, tDW=8.0, tDH=0.0, tOW=4.0, tWHZ=8.0,
    # absolute maximum pin voltage -0.5 V to VCC + 0.5 V; over/undershoot to VCC + 3 V / VSS - 3 V for under 10 ns
    over_ns=10.0, over_v=3.0,
    ibis='as7c256c_256Cp5.ibs',          # package R 53 mohm, L 7 nH, C 1.6 pF (typ)
)

# ------------------------------------------------------------------ AT28C256-15PU (cartridge EEPROM)
EEPROM = dict(
    src='AT28C256',
    # pin table, 28-lead PDIP column (same byte-wide pinout as the SRAM)
    pins={1: ('A14', 'in'), 2: ('A12', 'in'), 3: ('A7', 'in'), 4: ('A6', 'in'), 5: ('A5', 'in'), 6: ('A4', 'in'),
          7: ('A3', 'in'), 8: ('A2', 'in'), 9: ('A1', 'in'), 10: ('A0', 'in'), 11: ('IO0', 'io'), 12: ('IO1', 'io'),
          13: ('IO2', 'io'), 14: ('GND', 'pwr'), 15: ('IO3', 'io'), 16: ('IO4', 'io'), 17: ('IO5', 'io'),
          18: ('IO6', 'io'), 19: ('IO7', 'io'), 20: ('/CE', 'in'), 21: ('A10', 'in'), 22: ('/OE', 'in'),
          23: ('A11', 'in'), 24: ('A9', 'in'), 25: ('A8', 'in'), 26: ('A13', 'in'), 27: ('/WE', 'in'), 28: ('VCC', 'pwr')},
    VIH=2.0, VIL=0.8, VOH=(2.4, -0.4), VOL=(0.45, 2.1),      # table 4-2
    Cin=(4.0, 6.0), Cio=(8.0, 12.0),                         # table 4-3 (typ, max)
    tACC=150.0, tCE=150.0, tOE=(0.0, 70.0), tDF=(0.0, 50.0), tOH=0.0,   # table 6-2, -15 grade; tDF at CL 5 pF
    ICC_typ=None, ICC_max=50.0,
)

# ------------------------------------------------------------------ ECS-100A oscillator (X1)
OSC = dict(
    src='ECS-100',
    f=25.175e6, load_ttl=10, cap_rating=None,      # "output load 10 TTL"; no capacitive load figure
    sym=(40.0, 60.0), sym_at=1.4, sym_typ=(47.0, 53.0),
    tr_max=5.0, tr_levels=(0.5, 2.4),              # rise/fall 5 ns max (25 to 69.999 MHz), measured 0.5 V to 2.4 V
    VOL=(0.5, 20.0), VOH=(2.4, -1.0),              # IOH max 1.0 mA at VOH 2.4 V
    IDD_max=70.0, startup_ms=15.0,
)

# ------------------------------------------------------------------ 5 V path parts
POWER = dict(
    F1=dict(src='MF-RG300', ihold=3.0, itrip=5.1, r_min=0.038, r_max=0.065, r1_max=0.0975,
            ihold_derate={23: 3.0, 40: 2.6, 50: 2.4, 60: 2.1, 70: 1.9, 85: 1.4}),
    K1_bought=dict(src='G5LE', r_contact_max=0.100, carry=10.0),     # Omron G5LE-1 DC5 (fitted)
    K1_bom=dict(src='J107F', r_contact_max=0.050),                   # CIT J1071CS5VDC.36 (BOM at the rev-A tag)
    SW1=dict(src='ANT11', r_contact_max=0.010),
    J13=dict(src='USB4125', r_contact_max=0.040, vbus_amps=3.0),
)

# ------------------------------------------------------------------ board material
STACK = dict(
    src='PCBWAY',
    h=0.1855,        # mm, 7628 prepreg after lamination at 70 % residual copper (0.1785 at 50 %; 0.196 nominal)
    er=4.74,         # prepreg 7628 RC 46 %
    t=0.035,         # mm, outer copper 0.5 oz plated to 1 oz
    w=0.30,          # mm, every signal track on the board
)

# which datasheet entry each board part value uses
BY_VALUE = {
    'ATF22V10C-7PX': 'ATF', 'SN74F377AN': 'F377', 'CD74HCT377E': 'HCT377', 'CD74ACT273E': 'ACT273',
    'SN74F541N': 'F541', 'SN74HCT574N': 'HCT574', 'AS7C256C-15PCN': 'SRAM', 'AT28C256-15PU': 'EEPROM',
}

# PLD program in each socket (docs/architecture/CHIPS.md at the rev-A tag; src/pld/jed/README.md)
PLD_FILE = {
    'U1': 'ATF22V10_STATE', 'U2': 'ATF22V10_BRANCH', 'U3': 'ATF22V10_PC_COUNTER8', 'U4': 'ATF22V10_PC_COUNTER8',
    'U5': 'ALU_SHR', 'U6': 'ALU_SHR', 'U7': 'ATF22V10_QUAD_MUX', 'U8': 'ATF22V10_QUAD_MUX',
    'U9': 'ATF22V10_QUAD_MUX', 'U10': 'ATF22V10_QUAD_MUX', 'U11': 'ATF22V10_MEM_CTRL', 'U12': 'ATF22V10_IO_DECODE',
    'U13': 'ATF22V10_HCOUNT', 'U14': 'ATF22V10_VCOUNT', 'U15': 'ATF22V10_SYNC', 'U16': 'ATF22V10_COLORDECODER',
    'U17': 'ATF22V10_IR', 'U35': 'ATF22V10_AUDIO', 'U38': 'ATF22V10_PORT', 'U42': 'ATF22V10_PS2',
}


def microstrip(w=None, h=None, t=None, er=None):
    """Surface microstrip impedance and delay (Hammerstad and Jensen 1980, with their strip
    thickness correction).  Returns Z0 ohm, delay ps/mm, C pF/mm, L nH/mm.  Solder mask is
    not included (it lowers Z0 by about 1 to 2 ohm and adds a few percent of delay)."""
    import math
    w = STACK['w'] if w is None else w
    h = STACK['h'] if h is None else h
    t = STACK['t'] if t is None else t
    er = STACK['er'] if er is None else er
    u = w / h
    th = t / h
    # thickness corrections
    du1 = th / math.pi * math.log(1 + 4 * math.e / (th * (1 / math.tanh(math.sqrt(6.517 * u))) ** 2))
    dur = 0.5 * (1 + 1 / math.cosh(math.sqrt(er - 1))) * du1
    def z01(x):
        f = 6 + (2 * math.pi - 6) * math.exp(-(30.666 / x) ** 0.7528)
        return 376.73 / (2 * math.pi) * math.log(f / x + math.sqrt(1 + (2 / x) ** 2))
    def eeff(x):
        a = 1 + math.log((x ** 4 + (x / 52) ** 2) / (x ** 4 + 0.432)) / 49 + math.log(1 + (x / 18.1) ** 3) / 18.7
        b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
        return (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / x) ** (-a * b)
    u1, ur = u + du1, u + dur
    ee = eeff(ur) * (z01(u1) / z01(ur)) ** 2
    z0 = z01(ur) / math.sqrt(eeff(ur))
    td = math.sqrt(ee) / 0.299792458          # ps/mm
    return z0, td, td / z0, z0 * td / 1000.0


if __name__ == '__main__':
    z0, td, c, l = microstrip()
    print('0.30 mm track on the PCBWay standard stackup: Z0 %.1f ohm, %.2f ps/mm, %.3f pF/mm, %.3f nH/mm' % (z0, td, c, l))
    for h in (0.1785, 0.196):
        print('  prepreg %.4f mm: Z0 %.1f ohm' % (h, microstrip(h=h)[0]))
