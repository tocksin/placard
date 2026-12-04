#!/usr/bin/env python3
"""
gen_bringup_boards.py - a board picture for each step of docs/hardware/BRINGUP.md

For every "### Step N" (and the expansion slots section) this draws the
main board from kicad/placard.kicad_pcb, seen from the component side as
in the layout, with

    orange   the parts that step's "Parts for this step" table fits
    blue     a socket that step fits and leaves empty (its chip comes in a
             later step); it stays pale blue until the chip goes in
    red      the chips a step takes out (REMOVED; no step does now)
    gray     what earlier steps fitted
    outline  what comes later
    green    the temporary straps, drawn from pin to pin, from the step
             that puts them in until the step that takes them out

A step with straps also gets a close-up of the sockets that hold them
(stepNN_straps.png): every pin numbered, each strap between its two pins
and the test lead clip points.  The straps come from the "- **Sn**, in
Un (...): ... pin a ... to pin b ... Out at step m." lines of the guide.

Probe points: every pin a step tells you to measure or touch is marked
with a magenta dot on that step's board picture, and the step gets a
close-up (stepNN_probes.png) of each part it probes: the part the same
way up as on the board, every pin numbered, the pins to probe in magenta
with the signal's name.  Only spots a probe reaches from the top of the
board are used (Justin, 2026-12-03): chip and socket pins, the leads of
resistors, diodes and the polyfuse, the switch terminals, the test point
loops and bare pads.  The pins of the relay, the electrolytic capacitors,
the oscillator and the connectors are under their bodies and can only be
reached from the bottom, so --check refuses them (BOTTOM_ONLY).  A pin
labelled 'pin 1 ...' is not a probe point: it shows which way round a
part goes, in the close-up only.  They come from the PROBES table below, which
follows the guide's readings tables: keep the two in step (--check
verifies that every pin exists on the board and that the guide shows
every close-up).

The parts are read from the Ref column of each step's table in
BRINGUP.md ("U7-U10 sockets", "R14, R17", ...), so the pictures follow the
guide: rerun this after the tables or the layout change.  Straps, test
leads and cartridge parts aren't on the main board and are skipped; the
cartridge gets its own picture (kicad/cartridge_32k) at the step that
builds it.  A Ref the board doesn't have is reported and the run fails.

    python3 gen_bringup_boards.py            all pictures
    python3 gen_bringup_boards.py --check    only check the Refs

Images go to docs/hardware/bringup_boards/.  KiCad isn't needed: the
board file is read as text and never written.

Date: 2026-12-04
"""

import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
DOC = os.path.join(ROOT, 'docs', 'hardware', 'BRINGUP.md')
BOARD = os.path.join(ROOT, 'kicad', 'placard.kicad_pcb')
CART = os.path.join(ROOT, 'kicad', 'cartridge_32k', 'cartridge_32k.kicad_pcb')
OUT = os.path.join(ROOT, 'docs', 'hardware', 'bringup_boards')

# chips a step takes out again (they go back in with the step that lists them)
REMOVED = {}
NOT_PARTS = ('H', 'LOGO', 'NT')          # mounting holes, logo, net ties: nothing to fit

TOKEN = re.compile(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+')


def parse(text):
    stack = [[]]
    for m in TOKEN.finditer(text):
        t = m.group()
        if t == '(':
            node = []
            stack[-1].append(node)
            stack.append(node)
        elif t == ')':
            stack.pop()
        elif t[0] == '"':
            stack[-1].append(t[1:-1])
        else:
            stack[-1].append(t)
    return stack[0][0]


def kids(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def layer_of(node):
    k = kids(node, 'layer')
    return k[0][1] if k else ''


def xy(node, key):
    k = kids(node, key)[0]
    return float(k[1]), float(k[2])


class Part:
    def __init__(self, ref, x, y, rot):
        self.ref, self.x, self.y, self.rot = ref, x, y, rot
        self.pts = []                    # courtyard points, board mm
        self.pads = {}                   # pad number -> (x, y), board mm
        self.circle = None               # (cx, cy, r) for a round courtyard

    def place(self, px, py):
        a = math.radians(self.rot)
        return (self.x + px * math.cos(a) + py * math.sin(a),
                self.y - px * math.sin(a) + py * math.cos(a))

    def box(self):
        if self.circle and not self.pts:
            cx, cy, r = self.circle
            return cx - r, cy - r, cx + r, cy + r
        xs = [p[0] for p in self.pts]
        ys = [p[1] for p in self.pts]
        return min(xs), min(ys), max(xs), max(ys)


def read_board(path):
    """the footprints (courtyard outline) and the board edge"""
    b = parse(open(path).read())
    parts = {}
    for f in kids(b, 'footprint'):
        ref = [p[2] for p in kids(f, 'property') if p[1] == 'Reference'][0]
        at = kids(f, 'at')[0]
        p = Part(ref, float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0)
        for layer in ('F.CrtYd', 'B.CrtYd', 'F.Fab'):
            for g in f:
                if not isinstance(g, list) or layer_of(g) != layer:
                    continue
                if g[0] in ('fp_line', 'fp_rect'):
                    (x1, y1), (x2, y2) = xy(g, 'start'), xy(g, 'end')
                    corners = [(x1, y1), (x2, y2)] if g[0] == 'fp_line' else \
                        [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
                    p.pts += [p.place(*c) for c in corners]
                elif g[0] == 'fp_poly':
                    for q in kids(kids(g, 'pts')[0], 'xy'):
                        p.pts.append(p.place(float(q[1]), float(q[2])))
                elif g[0] == 'fp_circle':
                    (cx, cy), (ex, ey) = xy(g, 'center'), xy(g, 'end')
                    gx, gy = p.place(cx, cy)
                    p.circle = (gx, gy, math.hypot(ex - cx, ey - cy))
            if p.pts or p.circle:
                break
        for pad in kids(f, 'pad'):
            px, py = xy(pad, 'at')
            p.pads.setdefault(pad[1], p.place(px, py))
        if p.pts or p.circle:
            parts[ref] = p
    edge = []
    for g in b:
        if not isinstance(g, list) or layer_of(g) != 'Edge.Cuts':
            continue
        if g[0] == 'gr_line':
            edge.append(('line', xy(g, 'start'), xy(g, 'end')))
        elif g[0] == 'gr_rect':
            (x1, y1), (x2, y2) = xy(g, 'start'), xy(g, 'end')
            c = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
            edge += [('line', c[k], c[(k + 1) % 4]) for k in range(4)]
        elif g[0] == 'gr_arc':
            edge.append(('arc', xy(g, 'start'), xy(g, 'mid'), xy(g, 'end')))
    return parts, edge


REF = re.compile(r'\b([A-Z]+)(\d+)(?:\s*-\s*([A-Z]+)?(\d+))?')


def cell_refs(cell):
    """the main-board reference designators a Ref cell names"""
    cell = cell.strip()
    if cell.startswith('cartridge') or cell.startswith('('):
        return []
    out = []
    for m in REF.finditer(cell):
        pre, lo, pre2, hi = m.group(1), int(m.group(2)), m.group(3), m.group(4)
        if pre == 'S':                    # a temporary strap, not a board part
            continue
        hi = int(hi) if hi and (pre2 in (None, pre)) else lo
        out += ['%s%d' % (pre, n) for n in range(lo, hi + 1)]
    return out


def read_steps():
    """[(key, title, [refs])] from the parts tables of BRINGUP.md; key is the
    step number or 'expansion'"""
    steps = []
    cur = None
    in_table = False
    for line in open(DOC).read().split('\n'):
        m = re.match(r'### Step (\d+): (.*)', line)
        if m:
            cur = [int(m.group(1)), m.group(2), [], set()]
            steps.append(cur)
            in_table = False
            continue
        if line.startswith('## Expansion slots'):
            cur = ['expansion', 'expansion slots', [], set()]
            steps.append(cur)
            in_table = False
            continue
        if line.startswith('## ') or line.startswith('### '):
            cur = None
            continue
        if cur is None:
            continue
        if line.startswith('| Ref |'):
            in_table = True
            continue
        if in_table:
            if not line.startswith('|'):
                in_table = False
                continue
            if set(line) <= set('|- '):
                continue
            cell = line.split('|')[1]
            for r in cell_refs(cell):
                if r not in cur[2]:
                    cur[2].append(r)
                if 'socket' not in cell:
                    cur[3].add(r)            # the part itself, not only its socket
    # a socket whose chip isn't in the same step's table is fitted empty
    return [(key, title, refs, [r for r in refs if r[0] == 'U' and r not in full])
            for key, title, refs, full in steps]


STRAP = re.compile(r'- \*\*(S\d+)\*\*, in (U\d+)[^:]*:(.*?)pin (\d+).*?to pin (\d+).*?Out at step (\d+)', re.S)
LEAD = re.compile(r"\*\*(Ground|Power) lead:\*\* clip it to strap (S\d+)'s lead at (U\d+)'s pin (\d+)")


def read_straps():
    """[dict(name, ref, a, b, kind, first, out)] and the test lead clip
    points [(step, 'Ground'|'Power', ref, pin)] from the guide's text"""
    text = open(DOC).read()
    straps, leads = [], []
    for sec in re.split(r'\n(?=### Step \d+:)', text):
        m = re.match(r'### Step (\d+):', sec)
        if not m:
            continue
        step = int(m.group(1))
        sec = re.split(r'\n## ', sec)[0]
        for name, ref, how, a, b, out in STRAP.findall(sec):
            straps.append(dict(name=name, ref=ref, a=a, b=b, first=step, out=int(out),
                               kind='wire link' if 'wire' in how else '10k'))
        for which, name, ref, pin in LEAD.findall(sec):
            leads.append((step, which, ref, pin))
    return straps, leads


def arc_points(s, m, e, n=24):
    """points along the arc through start, mid, end"""
    (x1, y1), (x2, y2), (x3, y3) = s, m, e
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    if abs(d) < 1e-9:
        return [s, e]
    ux = ((x1 * x1 + y1 * y1) * (y2 - y3) + (x2 * x2 + y2 * y2) * (y3 - y1) + (x3 * x3 + y3 * y3) * (y1 - y2)) / d
    uy = ((x1 * x1 + y1 * y1) * (x3 - x2) + (x2 * x2 + y2 * y2) * (x1 - x3) + (x3 * x3 + y3 * y3) * (x2 - x1)) / d
    r = math.hypot(x1 - ux, y1 - uy)
    a1, a2, a3 = (math.atan2(p[1] - uy, p[0] - ux) for p in (s, m, e))
    tau = 2 * math.pi
    sweep = (a3 - a1) % tau
    if (a2 - a1) % tau > sweep:
        sweep -= tau
    return [(ux + r * math.cos(a1 + sweep * k / n), uy + r * math.sin(a1 + sweep * k / n))
            for k in range(n + 1)]


STYLE = {
    'now':   dict(fc='#ff9d1c', ec='#8a3d00', lw=1.6, z=4),
    'out':   dict(fc='#ff6b6b', ec='#8a0000', lw=1.6, z=4),
    'socket': dict(fc='#4aa3ff', ec='#0b3d91', lw=1.6, z=4),
    'empty': dict(fc='#d5e8ff', ec='#5b86c4', lw=0.8, z=2),
    'done':  dict(fc='#b9bec6', ec='#6c727c', lw=0.6, z=2),
    'later': dict(fc='#ffffff', ec='#c3c7ce', lw=0.6, z=1),
}


STRAP_COL = '#0a8f3c'

PROBE_COL = '#d6007a'


def _seq(pins, names):
    return list(zip([str(p) for p in pins], names))


PC_PINS = (15, 22, 21, 16, 20, 17, 19, 18)          # PC PLD Q0..Q7
_PC_HIGH = _seq(PC_PINS, ['Q0 = A8', 'Q1 = A9', 'Q2 = A10', 'Q3 = A11', 'Q4 = A12', 'Q5 = A13',
                          'Q6 = A14', 'Q7 = A15'])
_STAGE = [('U4', _seq(PC_PINS, ['Q0', 'Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7']))]

# parts whose pins are under the body: no probe reaches them from the top of the board
BOTTOM_ONLY_PREFIX = ('K', 'X', 'J')
BOTTOM_ONLY = {'C41', 'C44', 'SW2', 'D18'}


def is_mark(label):
    """an orientation mark in the close-up, not a probe point"""
    return label.startswith('pin 1')


# step -> [(ref, [(pad, signal)])]: the pins that step's text and tables name
PROBES = {
    1: [('F1', [('1', 'VBUS'), ('2', 'VFUSE')]),
        ('SW1', [('1', 'VFUSE'), ('2', 'VON')]),
        ('D7', [('1', 'VFUSE (band)')]),
        ('D8', [('1', 'KCOIL (band)')]),
        ('R64', [('1', 'K1 NO')]),
        ('TP1', [('1', 'GND')]),
        ('TP3', [('1', '+5V')])],
    2: [('X1', [('1', 'pin 1 (square pad)')]),
        ('U15', [('1', 'CLK'), ('12', 'GND'), ('24', '+5 V')])],
    3: [('U15', [('14', 'H0'), ('15', 'H1'), ('16', 'H2'), ('9', 'CLK_E')])],
    4: [('U13', _seq(range(14, 21), ['H3', 'H4', 'H5', 'H6', 'H7', 'H8', 'H9']))],
    5: [('U14', _seq((14, 23, 22, 15, 16, 21, 20, 17, 18, 19),
                     ['V0', 'V1', 'V2', 'V3', 'V4', 'V5', 'V6', 'V7', 'V8', 'V9']))],
    6: [('U16', _seq(range(2, 12), ['D0', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7', 'MODE0', 'MODE1']) +
         _seq((15, 16, 21, 22, 18, 17, 20, 19),
              ['RED1', 'RED2', 'RED3', 'BLU2', 'BLU3', 'GRN1', 'GRN2', 'GRN3']))],
    7: [('U7', _seq(range(20, 24), ['A0', 'A1', 'A8', 'A9'])),
        ('U8', _seq(range(20, 24), ['A2', 'A3', 'A10', 'A11'])),
        ('U9', _seq(range(20, 24), ['A4', 'A5', 'A12', 'A13'])),
        ('U10', _seq(range(20, 24), ['A6', 'A7', 'A14', 'A15']))],
    8: [('U15', [('11', 'RUN'), ('20', '/WE')]),
        ('U16', [('10', 'MODE0'), ('11', 'MODE1')])],
    9: [('U2', [('15', '/PIX_LD')])],
    10: [('U12', [('15', '/CE_HI')])],
    11: [('U35', [('23', 'BLANK_RD'), ('22', '/MODE_LD')])],
    12: [('U15', [('19', 'PIXEL_ENABLE'), ('20', '/WE'), ('10', 'RW')]),
         ('U11', [('18', '/RAM_OE'), ('17', 'RUN'), ('19', '/ROM_OE'), ('14', 'RW')]),
         ('U25', _seq((2, 5, 6, 9, 12, 15, 16, 19), ['Q0', 'Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7'])),
         ('TP1', [('1', 'GND')])],
    13: [('U17', _seq(range(14, 22), ['I0', 'I1', 'I2', 'I3', 'I4', 'I5', 'I6', 'I7'])),
         ('U1', [('18', 'Q0'), ('15', 'PC_ENABLE'), ('14', '/LOAD_INSTR'), ('19', '/LOAD_IMM'),
                 ('22', '/LOAD_AC'), ('20', '/LOAD_X'), ('21', '/LOAD_Y'), ('23', 'R/W'),
                 ('16', 'X_ENABLE'), ('17', 'Y_ENABLE')]),
         ('U2', [('19', 'STALL'), ('16', '/SRC_EN'), ('21', 'LOAD_PC_LOW'), ('22', 'LOAD_PC_HIGH'),
                 ('23', 'BRANCH_BLOCK'), ('18', 'ALU_DONE')]),
         ('U35', [('21', '/AC_SEL')])],
    14: [('U3', _seq(PC_PINS, ['Q0', 'Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7']))],
    15: [('U4', _PC_HIGH)],
    16: [('U18', [('1', '/E'), ('11', 'CLK'), ('20', '+5 V'), ('10', 'GND')]),
         ('U26', [('1', '/OE1'), ('19', '/OE2'), ('20', '+5 V'), ('10', 'GND')])],
    17: _STAGE, 18: _STAGE, 19: _STAGE, 20: _STAGE,
    21: _STAGE + [('U3', [('18', 'Q7'), ('19', 'Q6'), ('17', 'Q5'), ('20', 'Q4'), ('16', 'Q3'),
                          ('21', 'Q2')])],
    23: [('U38', [('20', 'SCK'), ('19', 'MOSI'), ('18', '/CS'), ('17', 'DATA hold'), ('16', 'K0'),
                  ('13', 'MISO'), ('11', 'RXCLK')]),
         ('U42', [('1', 'RXCLK'), ('14', 'inhibit')]),
         ('R49', [('2', 'mouse CLK')]),
         ('R55', [('2', 'keyboard CLK')]),
         ('U40', [('3', '+3.3 V')])],
    24: [('U36', _seq(range(12, 20), ['Q7', 'Q6', 'Q5', 'Q4', 'Q3', 'Q2', 'Q1', 'Q0']))],
}



# ---------------------------------------------------------------- readings
# What each probed pin should read, drawn beside it in the close-up so the
# close-up is the one picture needed while probing.  The ranges come from the
# guide itself: the "| Pin | Frequency | ... |" tables of each step are read
# and matched to PROBES by pin number and signal name; READ_MORE adds the
# readings a step gives in its text.  --check fails when a probed pin has no
# reading, or a READ_MORE range is not in that step's text.
HIGH, LOW, SUPPLY, GND0 = '3.5 to 5.25 V', '0 to 0.4 V', '4.75 to 5.25 V', '0 to 0.05 V'
TOGGLING = ['toggling: 50 Hz or more', '0.5 to 4.5 V']
STAGE_AT = {17: 1, 18: 2, 19: 3, 20: 4, 21: 7}       # step -> the test stage the PC stops in
NO_READING = 'no reading'                            # a point to touch or clip to, or a picture check

# step -> {(ref, pin): [lines]}
READ_MORE = {
    1: {('F1', '1'): [SUPPLY], ('F1', '2'): [SUPPLY], ('SW1', '1'): [SUPPLY], ('D7', '1'): [SUPPLY],
        ('SW1', '2'): ['on: ' + SUPPLY, 'off: 0 to 0.1 V'],
        ('D8', '1'): ['SW2 up: 0 to 0.1 V', 'SW2 held: ' + SUPPLY],
        ('TP3', '1'): ['on: ' + SUPPLY, 'SW2 held or off: 0 to 0.1 V'],
        ('R64', '1'): [NO_READING], ('TP1', '1'): ['black lead']},
    2: {('U15', '1'): ['1.4 to 3.35 V', '24.92 to 25.43 MHz'], ('U15', '12'): [GND0], ('U15', '24'): [SUPPLY]},
    6: dict([(('U16', str(n)), ['touch']) for n in range(2, 12)] +
            [(('U16', str(n)), ['grounded: ' + LOW, 'at power: 28.48 to 29.06 kHz, 2.55 to 3.95 V'])
             for n in range(15, 23)]),
    7: dict([((u, str(n)), TOGGLING) for u in ('U9', 'U10') for n in range(20, 24)] +      # A4-A7, A12-A15
            [(('U8', str(n)), TOGGLING) for n in range(20, 24)] +                          # A2, A3, A10, A11
            [(('U7', '23'), TOGGLING),                                                     # A9
             (('U7', '20'), [LOW + ' or', HIGH]), (('U7', '21'), [LOW + ' or', HIGH]),     # A0, A1
             (('U7', '22'), [LOW + ' or', HIGH]),                                          # A8
             (('U10', '21'), [LOW + ' or', HIGH])]),                                       # A7
    8: {('U16', '10'): ['touch'], ('U16', '11'): ['touch']},
    9: {('U2', '15'): ['2.341 to 2.389 MHz', '3.15 to 4.8 V']},
    10: {('U12', '15'): [NO_READING, '(the screen is the check)']},
    12: {('U15', '10'): ['touch (ground lead)'], ('U11', '14'): ['same net as U15 pin 10'],
         ('U15', '20'): [SUPPLY, 'JP2 on, RW low: 22.58 to 23.04 MHz, 1.9 to 3.1 V'],
         ('TP1', '1'): ['ground lead']},
    21: dict([(('U3', '18'), ['a failed test: ' + HIGH])] +
             [(('U3', str(pin)), ['failed test number, bit %d' % n])       # PC low = x80 + 4 x number
              for n, pin in enumerate((21, 16, 20, 17, 19))]),
    23: {('U38', '20'): [HIGH], ('U38', '19'): [HIGH], ('U38', '18'): [LOW], ('U38', '17'): [HIGH],
         ('U38', '16'): [LOW], ('U38', '13'): [NO_READING], ('U38', '11'): [LOW], ('U42', '1'): [LOW],
         ('U42', '14'): [NO_READING, '(scope check)'], ('R49', '2'): [LOW], ('R55', '2'): [LOW],
         ('U40', '3'): ['3.2 to 3.4 V']},
}


def _expand(text):
    """'Q0, Q2-Q4' -> {'Q0', 'Q2', 'Q3', 'Q4'}; '14, 16-21' -> {'14', '16', ...}"""
    out = set()
    for a, n0, n1 in re.findall(r'(/?[A-Za-z_]*)(\d+)-/?[A-Za-z_]*(\d+)', text):
        lo, hi = sorted((int(n0), int(n1)))
        out |= {'%s%d' % (a, n) for n in range(lo, hi + 1)}
    return out | set(re.findall(r'[/+]?[A-Za-z0-9_.]+(?: V\b)?', text))


def step_sections(doc):
    """step number -> that step's text"""
    parts = re.split(r'^### Step (\d+):', doc, flags=re.M)
    out = {}
    for n, body in zip(parts[1::2], parts[2::2]):
        out[int(n)] = re.split(r'^## ', body, flags=re.M)[0]
    return out


def table_rows(text):
    """the reading tables of one step: [(first cell, {column name: cell})]"""
    rows, head = [], None
    for line in text.split('\n'):
        if not line.startswith('|'):
            head = None
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if head is None:
            head = cells if cells[0] in ('Pin', 'DAC pin') else []
        elif head and not set(line) <= set('|-: '):
            rows.append((cells[0], dict(zip(head[1:], cells[1:]))))
    return rows


def _lines(cols):
    """one table row's cells -> the lines drawn beside the pin"""
    out = []
    for name, cell in cols.items():
        cell = re.sub(r'\s*\(.*?\)', '', cell).strip()
        if name == 'Duty' or cell in ('', '0'):
            continue
        if name.startswith('With T'):
            cell = 'tone: ' + cell
        elif name == 'Silent':
            cell = 'silent: ' + cell
        out.append(cell)
    return out


def read_readings(doc):
    """step -> {(ref, pin): [lines]} for every probed pin that has a reading"""
    sections = step_sections(doc)
    out = {}
    for step, plist in PROBES.items():
        got = dict(READ_MORE.get(step, {}))
        rows = table_rows(sections.get(step, ''))
        if step in STAGE_AT:
            for n, pin in enumerate(PC_PINS):
                got.setdefault(('U4', str(pin)), [HIGH if STAGE_AT[step] >> n & 1 else LOW])
        for ref, pins in plist:
            for pin, name in pins:
                if is_mark(name) or (ref, pin) in got:
                    continue
                for first, cols in rows:
                    refs = set(re.findall(r'\b[UR]\d+\b', first))
                    m = re.search(r'\bpins? ([\d, -]+)', first)
                    if refs and ref not in refs:
                        continue
                    if not m or pin not in _expand(m.group(1)):
                        continue
                    base = name.split(' = ')[0]
                    rest = first[:m.start()] + first[m.end():]
                    if base not in _expand(rest) and \
                            not re.search(r'(?<![\w/])' + re.escape(base) + r'(?!\w)', rest):
                        continue
                    got[(ref, pin)] = _lines(cols)
                    break
        out[step] = got
    return out


def check_readings(doc):
    """every probed pin has a reading, and each range READ_MORE gives is in its step's text"""
    bad = []
    sections = step_sections(doc)
    reads = read_readings(doc)
    for step, plist in sorted(PROBES.items()):
        text = re.sub(r'\s+', ' ', sections.get(step, ''))
        for (ref, pin), lines in reads[step].items():
            if len(lines) > 2:            # the name and two lines are all that fit beside one pin
                bad.append('step %d: %s pin %s has more than two lines of reading' % (step, ref, pin))
        for ref, pins in plist:
            for pin, name in pins:
                if not is_mark(name) and not reads[step].get((ref, pin)):
                    bad.append('step %d: no reading for %s pin %s (%s)' % (step, ref, pin, name))
        for (ref, pin), lines in READ_MORE.get(step, {}).items():
            for rng in re.findall(r'[\d.]+ to [\d.]+ (?:V|MHz|kHz|Hz)', ' '.join(lines)):
                if rng not in text:
                    bad.append('step %d: %s pin %s reads "%s", which is not in the step\'s text'
                               % (step, ref, pin, rng))
    return bad


def draw(parts, edge, state, title, path, scale=1.0, legend=True, straps=(), probes=()):
    """state: ref -> 'now' | 'socket' | 'empty' | 'out' | 'done' (anything
    else is 'later'); straps: the ones in place during this step"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle, Circle, Patch

    xs, ys = [], []
    for e in edge:
        for p in e[1:]:
            xs.append(p[0])
            ys.append(p[1])
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    for p in parts.values():                 # connectors overhang the edge
        b = p.box()
        x0, y0, x1, y1 = min(x0, b[0]), min(y0, b[1]), max(x1, b[2]), max(y1, b[3])
    w, h = x1 - x0, y1 - y0
    k = 0.055 * scale                        # inches per mm
    fig = plt.figure(figsize=(w * k + 0.3, h * k + 0.9))
    ax = fig.add_axes([0.01, 0.01, 0.98, 1 - 0.75 / (h * k + 0.9)])
    ax.set_xlim(x0 - 2, x1 + 2)
    ax.set_ylim(y1 + 2, y0 - 2)
    ax.set_aspect('equal')
    ax.axis('off')
    for e in edge:
        pts = [e[1], e[2]] if e[0] == 'line' else arc_points(*e[1:])
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color='#1f5e2e', lw=1.8, zorder=5,
                solid_capstyle='round')
    fs = 6.5 * scale
    for ref, p in sorted(parts.items()):
        if ref.startswith(NOT_PARTS):
            if p.circle:
                ax.add_patch(Circle(p.circle[:2], p.circle[2] * 0.55, fc='none', ec='#c3c7ce',
                                    lw=0.6, zorder=1))
            continue
        st = STYLE[state.get(ref, 'later')]
        bx0, by0, bx1, by1 = p.box()
        if p.circle and not p.pts:
            ax.add_patch(Circle(p.circle[:2], p.circle[2], fc=st['fc'], ec=st['ec'], lw=st['lw'],
                                zorder=st['z']))
        else:
            ax.add_patch(Rectangle((bx0, by0), bx1 - bx0, by1 - by0, fc=st['fc'], ec=st['ec'],
                                   lw=st['lw'], zorder=st['z']))
        s = state.get(ref, 'later')
        bw, bh = bx1 - bx0, by1 - by0
        big = max(bw, bh) >= 9
        hot = s in ('now', 'out', 'socket')
        if hot or big:
            col = '#000000' if hot else ('#4a4f57' if s in ('done', 'empty') else '#a6abb3')
            rot = 90 if bh > bw * 1.3 else 0
            size = fs if (max(bw, bh) >= 5.5 or not hot) else fs * 0.8
            has_strap = any(t['ref'] == ref for t in straps)
            ax.text((bx0 + bx1) / 2, (by0 + by1) / 2 + (0 if rot or not has_strap else 0),
                    ref + (' socket' if s == 'socket' else ''), ha='center', va='center',
                    rotation=rot, fontsize=size, color=col, zorder=6,
                    fontweight='bold' if hot else 'normal', clip_on=False)
    for t in straps:
        p = parts[t['ref']]
        (ax1, ay1), (ax2, ay2) = p.pads[t['a']], p.pads[t['b']]
        pts = strap_path(p, t)
        ax.plot([q[0] for q in pts], [q[1] for q in pts], color=STRAP_COL, lw=2.2, zorder=7,
                solid_capstyle='round', solid_joinstyle='round')
        ax.plot([ax1, ax2], [ay1, ay2], 'o', color=STRAP_COL, ms=4.5, zorder=7)
    for ref in sorted(set(t['ref'] for t in straps)):
        # one label per socket, outside it, on the side nearer its straps
        mine = [t for t in straps if t['ref'] == ref]
        p = parts[ref]
        bx0, by0, bx1, by1 = p.box()
        ys = [p.pads[t[k]][1] for t in mine for k in ('a', 'b')]
        above = sum(ys) / len(ys) <= (by0 + by1) / 2
        gap = 1.6 + 1.5 * len(mine)
        ax.text((bx0 + bx1) / 2, (by0 - gap) if above else (by1 + gap),
                '\n'.join('%s %s: pin %s to %s' % (t['name'], t['kind'], t['a'], t['b'])
                          for t in mine),
                ha='center', va='center', fontsize=fs, color=STRAP_COL, fontweight='bold',
                zorder=8, bbox=dict(fc='white', ec=STRAP_COL, lw=0.6, pad=1.5))
    for ref, pins in probes:
        for num, label in pins:
            if is_mark(label):
                continue
            px, py = parts[ref].pads[num]
            ax.plot([px], [py], 'o', color=PROBE_COL, ms=6, mec='white', mew=0.7, zorder=9)
    fig.text(0.012, 1 - 0.30 / (h * k + 0.9), title, fontsize=12 * min(1.0, scale * 1.0) + 1,
             fontweight='bold', va='center')
    if legend:
        hs = [Patch(fc=STYLE['now']['fc'], ec=STYLE['now']['ec'], label='fit in this step')]
        if 'socket' in state.values():
            hs.append(Patch(fc=STYLE['socket']['fc'], ec=STYLE['socket']['ec'],
                            label='fit the socket only'))
        if 'out' in state.values():
            hs.append(Patch(fc=STYLE['out']['fc'], ec=STYLE['out']['ec'], label='take out'))
        if 'empty' in state.values():
            hs.append(Patch(fc=STYLE['empty']['fc'], ec=STYLE['empty']['ec'], label='empty socket'))
        if straps:
            from matplotlib.lines import Line2D
            hs.append(Line2D([0], [0], color=STRAP_COL, lw=2.2, marker='o', ms=4, label='strap'))
        if probes:
            from matplotlib.lines import Line2D
            hs.append(Line2D([0], [0], color=PROBE_COL, lw=0, marker='o', ms=5, label='probe here'))
        if 'done' in state.values():
            hs.append(Patch(fc=STYLE['done']['fc'], ec=STYLE['done']['ec'], label='already fitted'))
        hs.append(Patch(fc=STYLE['later']['fc'], ec=STYLE['later']['ec'], label='later'))
        fig.legend(handles=hs, loc='upper right', ncol=len(hs), frameon=False, fontsize=9,
                   bbox_to_anchor=(0.995, 1 - 0.08 / (h * k + 0.9)), handlelength=1.4,
                   columnspacing=1.2)
    fig.savefig(path, dpi=110)
    plt.close(fig)
    print('wrote', os.path.relpath(path, ROOT))


STRAP_CLEAR = 1.3        # mm: a strap drawn nearer than this to a pin it doesn't join looks connected
STRAP_SIDE = 2.3         # mm: how far a strap steps in from its pin row to pass the pins between its ends


def strap_path(p, t):
    """the points of strap t's line on part p: straight from pin to pin, unless that
    passes over (or brushes) a pin the strap does not connect to.  Then it leaves each
    pin square to its row: a strap along one row steps in STRAP_SIDE toward the middle
    of the socket and runs past the pins between its ends; a strap from one row to the
    other runs down the middle of the socket."""
    (x1, y1), (x2, y2) = p.pads[t['a']], p.pads[t['b']]
    if not strap_crosses(p, t, [(x1, y1), (x2, y2)]):
        return [(x1, y1), (x2, y2)]
    b = p.box()
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    if b[3] - b[1] > b[2] - b[0]:                     # pin rows run down the page
        same = abs(x1 - x2) < 0.1
        run = x1 + math.copysign(STRAP_SIDE, cx - x1) if same else cx
        corners = [(x1, y1), (run, y1), (run, y2), (x2, y2)]
    else:
        same = abs(y1 - y2) < 0.1
        run = y1 + math.copysign(STRAP_SIDE, cy - y1) if same else cy
        corners = [(x1, y1), (x1, run), (x2, run), (x2, y2)]
    return round_corners(corners, 1.0)


def round_corners(pts, r):
    """the polyline pts with each corner replaced by an arc of radius r"""
    out = [pts[0]]
    for a, c, b in zip(pts, pts[1:], pts[2:]):
        la, lb = math.hypot(a[0] - c[0], a[1] - c[1]), math.hypot(b[0] - c[0], b[1] - c[1])
        k = min(r, la / 2, lb / 2)
        pa = (c[0] + (a[0] - c[0]) * k / la, c[1] + (a[1] - c[1]) * k / la)
        pb = (c[0] + (b[0] - c[0]) * k / lb, c[1] + (b[1] - c[1]) * k / lb)
        for i in range(9):                            # a quadratic curve from pa to pb, pulled to c
            u = i / 8
            out.append(((1 - u) ** 2 * pa[0] + 2 * u * (1 - u) * c[0] + u * u * pb[0],
                        (1 - u) ** 2 * pa[1] + 2 * u * (1 - u) * c[1] + u * u * pb[1]))
    return out + [pts[-1]]


def strap_crosses(p, t, pts):
    """the pins of p, other than the strap's own two, that the line pts passes over"""
    hit = []
    for num, (x, y) in p.pads.items():
        if num in (t['a'], t['b']):
            continue
        for (ax_, ay_), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax_, by - ay_
            L2 = dx * dx + dy * dy
            u = 0 if not L2 else max(0.0, min(1.0, ((x - ax_) * dx + (y - ay_) * dy) / L2))
            if math.hypot(x - ax_ - u * dx, y - ay_ - u * dy) < STRAP_CLEAR:
                hit.append(num)
                break
    return hit


def closeup(parts, straps, leads, step, path):
    """the sockets that get straps in this step, enlarged, in the same
    orientation as the board picture: every pin numbered, the straps and
    the test lead clip points"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle, Circle

    refs = []
    for t in straps:
        if t['ref'] not in refs:
            refs.append(t['ref'])
    refs.sort(key=lambda r: parts[r].box()[0])
    k = 0.2                                   # inches per mm
    boxes = [parts[r].box() for r in refs]
    widths = [b[2] - b[0] + (22 if b[3] - b[1] > b[2] - b[0] else 8) for b in boxes]
    height = max(b[3] - b[1] for b in boxes) + 20
    fig = plt.figure(figsize=(sum(widths) * k, height * k + 0.5))
    left = 0.0
    for r, b, w in zip(refs, boxes, widths):
        p = parts[r]
        ax = fig.add_axes([left / sum(widths), 0, w / sum(widths), height * k / (height * k + 0.5)])
        left += w
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        ax.set_xlim(cx - w / 2, cx + w / 2)
        ax.set_ylim(cy + height / 2, cy - height / 2)
        ax.set_aspect('equal')
        ax.axis('off')
        ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc=STYLE['empty']['fc'],
                               ec=STYLE['empty']['ec'], lw=1.2))
        if (b[3] - b[1]) > (b[2] - b[0]):
            ax.text(cx, b[3] + 3, "%s socket" % r, ha='center', va='center', fontsize=11,
                    color='#3b5f93')
        else:
            ax.text(cx, b[3] + 6.5, "%s socket" % r, ha='center', va='center', fontsize=11,
                    color='#3b5f93')
        used = {}
        for t in straps:
            if t['ref'] == r:
                used[t['a']] = used[t['b']] = t
        for num, (x, y) in p.pads.items():
            hot = num in used
            if num == '1':
                ax.add_patch(Rectangle((x - 0.8, y - 0.8), 1.6, 1.6, fc=STRAP_COL if hot else 'white',
                                       ec='#333333', lw=1, zorder=3))
            else:
                ax.add_patch(Circle((x, y), 0.8, fc=STRAP_COL if hot else 'white', ec='#333333',
                                    lw=1, zorder=3))
            # the number goes on the outside of the pin row
            vert = (b[3] - b[1]) > (b[2] - b[0])
            if vert:
                dx, dy = (-2.6 if x < cx else 2.6), 0
            else:
                dx, dy = 0, (-2.6 if y < cy else 2.6)
            ax.text(x + dx, y + dy, num, ha='center', va='center', fontsize=9,
                    fontweight='bold' if hot else 'normal', color='#000000' if hot else '#555555')
        for nth, t in enumerate(straps):
            if t['ref'] != r:
                continue
            pts = strap_path(p, t)
            # a white edge under each strap, so where two cross one is seen to pass over
            # the other, not to join it
            dense = []                                # the edge stops short of the strap's own pins
            for q0, q1 in zip(pts, pts[1:]):
                n = max(1, int(math.hypot(q1[0] - q0[0], q1[1] - q0[1]) / 0.2))
                dense += [(q0[0] + (q1[0] - q0[0]) * i / n, q0[1] + (q1[1] - q0[1]) * i / n) for i in range(n)]
            dense = [q for q in dense if min(math.hypot(q[0] - e[0], q[1] - e[1])
                                             for e in (pts[0], pts[-1])) > 1.2]
            ax.plot([q[0] for q in dense], [q[1] for q in dense], color='white', lw=8,
                    zorder=4 + 0.01 * nth, solid_capstyle='butt', solid_joinstyle='round')
            ax.plot([q[0] for q in pts], [q[1] for q in pts], color=STRAP_COL, lw=4, zorder=4 + 0.01 * nth,
                    solid_capstyle='round', solid_joinstyle='round')
            mid = max(zip(pts, pts[1:]),                          # the label sits on the long run
                      key=lambda q: math.hypot(q[1][0] - q[0][0], q[1][1] - q[0][1]))
            mx, my = (mid[0][0] + mid[1][0]) / 2, (mid[0][1] + mid[1][1]) / 2
            ax.text(mx, my, '%s\n%s' % (t['name'], t['kind']), ha='center', va='center', fontsize=9,
                    fontweight='bold', color=STRAP_COL, zorder=5,
                    bbox=dict(fc='white', ec=STRAP_COL, lw=1, pad=2))
        for _, which, ref, pin in leads:
            if ref != r:
                continue
            x, y = p.pads[pin]
            vert = (b[3] - b[1]) > (b[2] - b[0])
            if vert:
                tx, ty, ha = (x - 9 if x < cx else x + 9), y, ('right' if x < cx else 'left')
            else:
                tx, ty, ha = x, (y - 6.5 if y < cy else y + 6.5), 'center'
            ax.annotate('%s lead\nclips here' % which.lower(), xy=(x, y), xytext=(tx, ty), ha=ha,
                        va='center', fontsize=9, color='#b00020', fontweight='bold', zorder=6,
                        arrowprops=dict(arrowstyle='->', color='#b00020', lw=1.2))
    fig.text(0.01, 1 - 0.25 / (height * k + 0.5),
             'Step %d straps (same way up as the board picture; pin 1 is the square pad)' % step,
             fontsize=11, fontweight='bold', va='center')
    fig.savefig(path, dpi=110)
    plt.close(fig)
    print('wrote', os.path.relpath(path, ROOT))


def probe_closeup(parts, probes, step, path, reads=None):
    """every part this step probes, enlarged, the same way up as on the
    board: all pins numbered, the probed ones in magenta with their signal
    and, from reads {(ref, pin): [lines]}, what the pin should read"""
    reads = reads or {}
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle, Circle

    k = 0.2                                   # inches per mm
    NAME = 0.5                                # mm of label per character, at the font used
    panels = []
    for ref, pins in probes:
        p = parts[ref]
        b = p.box()
        w, h = b[2] - b[0], b[3] - b[1]
        many = len(p.pads) >= 8
        vert = h > w                          # pin rows down the sides
        longest = max(len(n) for _, n in pins) + 3
        # a reading's lines are drawn smaller than the name: 0.8 of a name character each
        longest = max([longest] + [len(t) * 0.8 + 1 for pin, _ in pins for t in reads.get((ref, pin), [])])
        if many and vert:
            mx, my = longest * NAME + 2, 2
        elif many:
            mx, my = 3, longest * NAME + 2
        else:
            mx, my = longest * NAME + 2, 4
        panels.append((ref, pins, p, b, vert, many, w + 2 * mx, h + 2 * my))
    rows, cur, curw = [], [], 0
    for pan in panels:                        # pack the panels into rows
        if cur and curw + pan[6] > 150:
            rows.append(cur)
            cur, curw = [], 0
        cur.append(pan)
        curw += pan[6]
    rows.append(cur)
    total_w = max(sum(pan[6] for pan in row) for row in rows)
    row_h = [max(pan[7] for pan in row) for row in rows]
    total_h = sum(row_h)
    head = 0.45
    fig = plt.figure(figsize=(max(total_w * k, 7.5), total_h * k + head))
    fw, fh = fig.get_size_inches()
    y_top = total_h * k
    for row, rh in zip(rows, row_h):
        left = 0.0
        y_top -= rh * k
        for ref, pins, p, b, vert, many, pw, ph in row:
            ax = fig.add_axes([left * k / fw, y_top / fh, pw * k / fw, rh * k / fh])
            left += pw
            cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            ax.set_xlim(cx - pw / 2, cx + pw / 2)
            ax.set_ylim(cy + rh / 2, cy - rh / 2)
            ax.set_aspect('equal')
            ax.axis('off')
            ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc='#eef1f5',
                                   ec='#6c727c', lw=1.2))
            if many:                      # the name goes between the pin rows
                ax.text(cx, cy, ref, ha='center', va='center', fontsize=12, fontweight='bold',
                        color='#333333', rotation=90 if vert else 0)
            else:
                ax.text(cx, b[1] - 2.0, ref, ha='center', va='center', fontsize=11,
                        fontweight='bold', color='#333333')
            hot = dict(pins)
            r = 0.85 if many else 1.0
            for num, (x, y) in p.pads.items():
                if not num:
                    continue
                on = num in hot
                mark = on and is_mark(hot[num])
                col = STYLE['now']['ec'] if mark else PROBE_COL
                fc = (STYLE['now']['fc'] if mark else PROBE_COL) if on else 'white'
                if num == '1':
                    ax.add_patch(Rectangle((x - r, y - r), 2 * r, 2 * r, fc=fc, ec='#333333', lw=1,
                                           zorder=3))
                else:
                    ax.add_patch(Circle((x, y), r, fc=fc, ec='#333333', lw=1, zorder=3))
                if many and vert:
                    side = -1 if x < cx else 1
                    tx, ty, ha, va = x + side * 2.0, y, ('right' if side < 0 else 'left'), 'center'
                    rot = 0
                elif many:
                    side = -1 if y < cy else 1
                    tx, ty, ha, va = x, y + side * 2.0, 'center', ('bottom' if side < 0 else 'top')
                    rot = 90
                else:
                    side = -1 if x < cx - 0.01 else 1     # outside the outline
                    tx, ty, ha, va = (b[0] - 1.0 if side < 0 else b[2] + 1.0), y, \
                        ('right' if side < 0 else 'left'), 'center'
                    rot = 0
                if on:
                    label = ('%s  %s' % (hot[num], num)) if (ha == 'right' and many) else \
                        ('%s  %s' % (num, hot[num])) if many else hot[num]
                    lines = [] if mark else reads.get((ref, num), [])
                    if not lines:
                        ax.text(tx, ty, label, ha=ha, va=va, rotation=rot, fontsize=9, fontweight='bold',
                                color=col, zorder=5)
                    else:
                        # the name, then what to read, stacked across the pin row's direction
                        # so each pin's block stays beside its own pin
                        n = len(lines)
                        pitch = 0.82                      # mm between text lines: three fit one pin pitch
                        for i, t in enumerate([label] + lines):
                            off = (i - n / 2) * pitch
                            if many and not vert:         # rotated text: lines step along x
                                px, py = tx + off, ty
                            else:
                                px, py = tx, ty + off
                            ax.text(px, py, t, ha=ha, va=va, rotation=rot, fontsize=9 if i == 0 else 8,
                                    fontweight='bold' if i == 0 else 'normal',
                                    color=col if i == 0 else '#222222', zorder=5)
                elif many:
                    ax.text(tx, ty, num, ha=ha, va=va, rotation=rot, fontsize=8, color='#777777')
    fig.text(0.01, 1 - 0.22 / fh,
             'Step %d: where to probe and what to read (same way up as the board picture; '
             'pin 1 is the square pad)' % step,
             fontsize=11, fontweight='bold', va='center')
    fig.savefig(path, dpi=110)
    plt.close(fig)
    print('wrote', os.path.relpath(path, ROOT))


def main(argv):
    steps = read_steps()
    parts, edge = read_board(BOARD)
    bad = False
    listed = set()
    for key, title, refs, _ in steps:
        miss = [r for r in refs if r not in parts]
        if miss:
            bad = True
            print('step %s: not on the board: %s' % (key, ', '.join(miss)))
        listed |= set(refs)
    never = sorted(r for r in parts if r not in listed and not r.startswith(NOT_PARTS))
    if never:
        print('on the board but in no step: %s' % ', '.join(never))
    doc = open(DOC).read()
    for step, plist in sorted(PROBES.items()):
        for ref, pins in plist:
            p = parts.get(ref)
            miss = [n for n, _ in pins if p is None or n not in p.pads]
            if miss:
                bad = True
                print('step %d probes: no pin %s on %s' % (step, ', '.join(miss), ref))
            if (ref.startswith(BOTTOM_ONLY_PREFIX) or ref in BOTTOM_ONLY) and \
                    not all(is_mark(n) for _, n in pins):
                bad = True
                print('step %d probes: %s can only be reached from the bottom of the board' % (step, ref))
        if 'bringup_boards/step%02d_probes.png' % step not in doc:
            bad = True
            print('step %d: the guide does not show step%02d_probes.png' % (step, step))
    for msg in check_readings(doc):
        bad = True
        print(msg)
    if bad:
        return 1
    reads = read_readings(doc)
    if '--check' in argv:
        return 0
    straps, leads = read_straps()
    for t in straps:
        p = parts.get(t['ref'])
        if p is None or t['a'] not in p.pads or t['b'] not in p.pads:
            print('strap %s: no such pins on %s' % (t['name'], t['ref']))
            return 1
        over = strap_crosses(p, t, strap_path(p, t))
        if over:
            print('strap %s is drawn over pin %s of %s, which it does not connect to'
                  % (t['name'], ', '.join(over), t['ref']))
            return 1
    os.makedirs(OUT, exist_ok=True)
    done, empty = set(), set()
    for key, title, refs, sockets in steps:
        out = REMOVED.get(key, [])
        state = {r: 'done' for r in done}
        state.update({r: 'empty' for r in empty})
        state.update({r: 'out' for r in out})
        state.update({r: 'now' for r in refs})
        state.update({r: 'socket' for r in sockets})
        if key == 'expansion':
            draw(parts, edge, state, 'Expansion slots (optional)', os.path.join(OUT, 'expansion_board.png'))
        else:
            here = [t for t in straps if t['first'] <= key < t['out']]
            draw(parts, edge, state, 'Step %d: %s' % (key, title),
                 os.path.join(OUT, 'step%02d_board.png' % key), straps=here,
                 probes=PROBES.get(key, ()))
            if key in PROBES:
                probe_closeup(parts, PROBES[key], key, os.path.join(OUT, 'step%02d_probes.png' % key),
                              reads=reads.get(key))
            new = [t for t in straps if t['first'] == key]
            if new:
                closeup(parts, new, [l for l in leads if l[0] == key], key,
                        os.path.join(OUT, 'step%02d_straps.png' % key))
        done |= set(refs) - set(sockets)
        empty = (empty | set(sockets)) - (set(refs) - set(sockets))
        done -= set(out)
    cparts, cedge = read_board(CART)
    # J1 is the card edge itself, nothing to fit
    draw(cparts, cedge, {r: 'now' for r in cparts if r != 'J1'}, '32K cartridge',
         os.path.join(OUT, 'cartridge_32k_board.png'), scale=1.6, legend=False)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
