"""nets.py : the board's netlist with a role for every chip pin (driver, receiver, clock ...),
taken from the board file, the datasheet pin tables in parts.py and the compiled PLD files.

Roles: out (always driving), out3 (three-state), io (drives and reads), in, clk (edge
triggered input), async (input read by a PLD asynchronous-reset term), conn (connector),
passive, pwr, nc.
"""
import os, re, collections
import cfg
import brd, parts, netgeom
from jed import Jed

HERE = os.path.dirname(os.path.abspath(__file__))
JEDDIR = os.environ.get('JEDDIR', os.path.join(HERE, 'jed_reva'))
POWER_NETS = ('GND', '+5V', 'GNDA', '+3V3')

_jed = {}


def jed_of(ref, table=None):
    f = (parts.PLD_FILE if table is None else table).get(ref)
    if f is None:
        return None
    if f not in _jed:
        _jed[f] = Jed(os.path.join(JEDDIR, f + '.jed'))
    return _jed[f]


def pld_roles(j):
    """role of each pin of one programmed 22V10"""
    r = {12: ('GND', 'pwr'), 24: ('VCC', 'pwr')}
    read = set()
    for pin, c in j.cells.items():
        if c['oe'] is None:
            continue
        for t in c['terms']:
            read |= {p for p, _ in t}
        if c['oe']:
            read |= {p for p, _ in c['oe']}
    asyn = {p for p, _ in (j.ar or ())}
    for t in (j.sp,):
        if t:
            read |= {p for p, _ in t}
    regs = any(c['s1'] == 0 and c['oe'] is not None for c in j.cells.values())
    for pin in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13):
        if pin == 1 and regs:
            role = 'clk'
        elif pin in asyn:
            role = 'async'
        elif pin in read:
            role = 'in'
        else:
            role = 'nc'
        r[pin] = ('I%d' % pin, role)
    for pin, c in j.cells.items():
        if c['oe'] is None:
            role = 'async' if pin in asyn else ('in' if pin in read else 'nc')
        elif c['oe'] == ():
            role = 'out'
        else:
            # a three-state output whose pin level is also read (combinatorial cell) is io
            role = 'io' if (c['s1'] == 1 and pin in read) else 'out3'
        r[pin] = ('IO%d' % pin, role)
    return r


class PGeom:
    """a net's copper graph with the board prefix put on its pad names"""

    def __init__(self, g, prefix):
        self.g, self.prefix = g, prefix
        self.pad_nodes = {prefix + k: v for k, v in g.pad_nodes.items()}
        for a in ('edges', 'via_nodes', 'nvias', 'total', 'by_layer', 'unrouted'):
            setattr(self, a, getattr(g, a))

    def path(self, a, b):
        n = len(self.prefix)
        return self.g.path(a[n:], b[n:])


class Netlist:
    """pcb: board file.  pld_file: {ref: compiled PLD name} (default parts.PLD_FILE, the main board).
    prefix: put in front of every ref, pad and signal-net name (used for the cartridge, 'cart.')."""

    def __init__(self, pcb, pld_file=None, prefix=''):
        self.B = B = brd.Board(pcb)
        self.prefix = prefix
        self.pld_file = parts.PLD_FILE if pld_file is None else pld_file
        self.pins = collections.defaultdict(list)     # net name -> [pin dict]
        self.chip = {}                                # ref -> dict(value, kind, pins{num: pin dict})
        qn = lambda n: n if (not n or n in POWER_NETS) else prefix + n
        for ref0, fp in B.fps.items():
            ref = prefix + ref0
            val = fp['value']
            kind = parts.BY_VALUE.get(val)
            table = None
            if kind == 'ATF':
                j = jed_of(ref0, self.pld_file)
                table = pld_roles(j) if j else None
            elif kind:
                table = getattr(parts, kind)['pins']
            self.chip[ref] = dict(ref=ref, value=val, kind=kind, pins={}, jed=self.pld_file.get(ref0) if kind == 'ATF' else None)
            for p in B.pads:
                if p['ref'] != ref0:
                    continue
                num = p['num']
                name, role = '', 'passive'
                if table is not None and num.isdigit() and int(num) in table:
                    name, role = table[int(num)]
                elif ref0.startswith('X') and kind is None and val.upper().endswith('MHZ'):
                    role = {'8': 'out', '14': 'pwr', '7': 'pwr'}.get(num, 'nc')
                    name = 'OUT' if num == '8' else ''
                elif re.match(r'J\d', ref0):
                    role = 'conn'
                elif p['netname'] in POWER_NETS:
                    role = 'pwr'
                d = dict(ref=ref, num=num, pad='%s-%s' % (ref, num), net=qn(p['netname']), name=name, role=role,
                         kind=kind, value=val, x=p['x'], y=p['y'])
                self.chip[ref]['pins'][num] = d
                if p['netname']:
                    self.pins[qn(p['netname'])].append(d)

    def signal_nets(self):
        out = []
        for n, ps in self.pins.items():
            if n in POWER_NETS or 'unconnected-' in n:
                continue
            if any(p['role'] in ('out', 'out3', 'io', 'in', 'clk', 'async') for p in ps):
                out.append(n)
        return sorted(out)

    def drivers(self, net):
        return [p for p in self.pins[net] if p['role'] in ('out', 'out3', 'io')]

    def receivers(self, net):
        return [p for p in self.pins[net] if p['role'] in ('in', 'clk', 'async', 'io')]

    def geom(self, net):
        if not self.prefix:
            return netgeom.get(self.B, net)
        return PGeom(netgeom.get(self.B, net[len(self.prefix):]), self.prefix)


def pin_cap(p, which='max'):
    """(pF, sourced?) input or output capacitance of a chip pin from its datasheet.
    Where the datasheet has no figure (74F parts) 5 pF typ / 8 pF max is assumed and flagged."""
    k = p['kind']
    i = 0 if which == 'typ' else 1
    if k is None:
        return 0.0, True
    d = getattr(parts, k)
    key = 'Cio' if (p['role'] in ('out', 'out3', 'io') and 'Cio' in d) else 'Cin'
    c = d[key][i]
    if c is None:
        c = d[key][1 - i]
    if c is None:
        return (5.0 if which == 'typ' else 8.0), False
    return c, True


# assumptions that are not from a datasheet, kept in one place
SOCKET_PF = 1.0      # machined DIP socket contact (assumed)
VIA_PF = 0.5         # 0.8 / 0.4 mm via through two planes (assumed)
CONN_PF = 1.5        # empty card-edge connector contact (assumed)


def net_cap(nl, net, which='max'):
    """capacitance of a net in pF: track, vias, pins (datasheet), sockets and connector contacts."""
    g = nl.geom(net)
    z0, td, cpm, lpm = parts.microstrip()
    c_track = g.total * cpm
    c_via = g.nvias * VIA_PF
    c_pin = 0.0
    c_sock = 0.0
    unsourced = 0
    for p in nl.pins[net]:
        if p['kind']:
            c, ok = pin_cap(p, which)
            c_pin += c
            c_sock += SOCKET_PF
            unsourced += (not ok)
        elif p['role'] == 'conn':
            c_sock += CONN_PF
    return dict(track=c_track, via=c_via, pin=c_pin, sock=c_sock, total=c_track + c_via + c_pin + c_sock,
                mm=g.total, unsourced=unsourced)


if __name__ == '__main__':
    import sys
    nl = Netlist(sys.argv[1] if len(sys.argv) > 1 else cfg.MAIN_PCB)
    sn = nl.signal_nets()
    print(len(sn), 'signal nets')
    nodrv = [n for n in sn if not nl.drivers(n) and not any(p['role'] == 'conn' for p in nl.pins[n])]
    print('nets with receivers but no chip driver and no connector:', nodrv)
    multi = [n for n in sn if len([p for p in nl.drivers(n) if p['role'] == 'out']) > 1]
    print('nets with more than one always-on driver:', multi)
