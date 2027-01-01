"""spice.py : build an ngspice circuit of one net (or nets joined by series resistors or a
net tie) from the real track layout, run it, and measure what every receiver pin sees.

Tracks are LC ladders (8 mm sections) with the impedance and delay of the PCBWay stackup
(parts.microstrip).  Drivers are table models:
  ATF22V10C  typical output curves from its datasheet graphs (pull-up stops near 3.9 V)
  AS7C256C   the maker's IBIS model (typ / min / max tables)
  74F377, 74F541  two-point curves built from the datasheet's typical VOH, VOL and IOS
  oscillator no curve exists: a resistive CMOS stage, bracketed weak / mid / strong
Everything that is not from a datasheet is an argument with its default named ASSUMED.
"""
import os, subprocess, tempfile, math, collections, re
import cfg
import numpy as np
import parts, nets, ibis

Z0, TD, CPM, LPM = parts.microstrip()
RPM = 1.64e-3 * 2        # ohm/mm: 0.30 mm x 35 um copper, doubled for skin effect near 100 MHz (ASSUMED factor)
SECTION = 8.0            # mm per LC section
L_PKG = 7e-9             # DIP lead + socket inductance (ASSUMED; the SRAM's IBIS file gives 7 nH for its DIP-28)
T_EDGE = {'ATF': 1.5e-9, 'F377': 2.0e-9, 'F541': 2.0e-9, 'OSC': 2.0e-9,   # internal switching time (ASSUMED)
          'HCT377': 3.0e-9, 'HCT574': 3.0e-9, 'ACT273': 1.5e-9, 'ACT245': 1.5e-9}
# CMOS outputs without a maker's model: resistive stage (pull-up ohm, pull-down ohm).  weak = the datasheet's
# guaranteed VOH / VOL at rated current; typ and strong are ASSUMED (no typical curves in the datasheets).
CMOS_R = {'HCT377': {'weak': (165.0, 82.0), 'typ': (60.0, 35.0), 'strong': (30.0, 20.0)},
          'HCT574': {'weak': (110.0, 55.0), 'typ': (45.0, 28.0), 'strong': (25.0, 16.0)},
          'ACT273': {'weak': (29.0, 18.0), 'typ': (15.0, 10.0), 'strong': (8.0, 6.0)},
          # SN74ACT245 (TI SCAS452H): VOH min 3.76 V at -24 mA (4.5 V), 3.85 V at -75 mA (5.5 V); VOL max 0.44 V at 24 mA,
          # 1.65 V at 75 mA: weak = those limits (22 to 31 ohm up, 18 to 22 ohm down); typ and strong ASSUMED
          'ACT245': {'weak': (26.0, 20.0), 'typ': (13.0, 9.0), 'strong': (8.0, 6.0)}}
IBIS_FILE = cfg.SRAM_IBIS

_ibis = {}


def sram_ibis(model):
    if model not in _ibis:
        _ibis[model] = ibis.read_model(IBIS_FILE, model)
    return _ibis[model]


def pwl(expr, pts):
    return 'pwl(%s, %s)' % (expr, ', '.join('%.4g,%.5g' % (v, i) for v, i in pts))


# ---------------------------------------------------------------- driver curves: (Vout, mA into the pin when driving)
def curves(kind, corner='typ'):
    """returns (pull-up points [(Vout, A sourced)], pull-down points [(Vout, A sunk)], c_comp F)"""
    k = {'typ': 1.0, 'weak': 0.7, 'strong': 1.3}[corner]
    if kind == 'ATF':
        up = [(-2.0, 0.105)] + [(v, -i / 1000.0) for v, i in parts.ATF['iv_up']] + [(8.0, 0.0)]
        dn = [(-2.0, -0.160), (0.0, 0.0)] + [(v, i / 1000.0) for v, i in parts.ATF['iv_dn'][1:]] + [(8.0, 0.125)]
        return [(v, i * k) for v, i in up], [(v, i * k) for v, i in dn], parts.ATF['Cio'][0] * 1e-12
    if kind in ('F377', 'F541'):
        d = getattr(parts, kind)
        ios = {'typ': math.sqrt(d['IOS'][0] * d['IOS'][1]), 'weak': -d['IOS'][0], 'strong': -d['IOS'][1]}[corner]
        ios = abs(ios) / 1000.0
        voh = 3.5                                            # open-circuit high level (typ VOH 3.4 / 3.3 V at light load)
        up = [(-2.0, ios * (voh + 2) / voh), (0.0, ios), (voh, 0.0), (8.0, 0.0)]
        vol, iol = (0.3, 0.020) if kind == 'F377' else (0.42, 0.064)      # typical VOL at rated current
        r = (vol - 0.15) / iol
        lim = 6 * iol
        dn = [(-2.0, -2.15 / r * 0.2), (0.15, 0.0), (0.15 + lim * r, lim), (8.0, lim * 1.1)]
        return up, [(v, i * k) for v, i in dn], 5e-12
    if kind == 'SRAM':
        m = sram_ibis('DQBUF')
        col = {'typ': 1, 'weak': 2, 'strong': 3}[corner]
        vcc = 5.0
        pu = sorted([(vcc - t[0], -t[col]) for t in m['tables']['pullup'] if t[col] is not None])
        pd = sorted([(t[0], t[col]) for t in m['tables']['pulldown'] if t[col] is not None])
        pu = [p for p in pu if -2.5 <= p[0] <= 8]
        pd = [p for p in pd if -2.5 <= p[0] <= 8]
        return pu, pd, m['c_comp'][0]
    if kind in CMOS_R:
        rup, rdn = CMOS_R[kind][corner]
        up = [(-2.0, 7.0 / rup), (5.0, 0.0), (8.0, -3.0 / rup)]
        dn = [(-2.0, -2.0 / rdn), (0.0, 0.0), (8.0, 8.0 / rdn)]
        return up, dn, 5e-12
    if kind == 'OSC':
        rup, rdn = {'weak': (100.0, 50.0), 'typ': (50.0, 25.0), 'strong': (25.0, 12.0)}[corner]
        up = [(-2.0, 7.0 / rup), (5.0, 0.0), (8.0, -3.0 / rup)]
        dn = [(-2.0, -2.0 / rdn), (0.0, 0.0), (8.0, 8.0 / rdn)]
        return up, dn, 5e-12
    raise KeyError(kind)


class Ckt:
    def __init__(self, title):
        self.l = ['* ' + title, 'Vcc vcc 0 5', '.model dclamp d(is=1e-13 rs=6 n=1.05 cjo=0)',
                  '.model dschot d(is=1e-8 rs=8 n=1.05 cjo=0)']
        self.k = 0
        self.probes = collections.OrderedDict()

    def uid(self, p='x'):
        self.k += 1
        return '%s%d' % (p, self.k)

    def add(self, s):
        self.l.append(s)

    def line(self, a, b, length):
        """a track piece as an LC ladder between nodes a and b"""
        n = max(1, int(math.ceil(length / SECTION)))
        seg = length / n
        Ls, Cs, Rs = LPM * 1e-9 * seg, CPM * 1e-12 * seg, RPM * seg
        prev = a
        for i in range(n):
            nxt = b if i == n - 1 else self.uid('t')
            mid = self.uid('m')
            self.add('C%s %s 0 %.4g' % (self.uid(), prev, Cs / 2))
            self.add('L%s %s %s %.4g' % (self.uid(), prev, mid, Ls))
            self.add('R%s %s %s %.4g' % (self.uid(), mid, nxt, Rs))
            self.add('C%s %s 0 %.4g' % (self.uid(), nxt, Cs / 2))
            prev = nxt

    def pin(self, pad_node, kind, role, cin, label, drive=None, corner='typ', ctl=None):
        """a chip pin: package inductance, capacitance, clamps, and the output stage if it drives.
        drive: None (input / off) or 'on'.  ctl: node that is 1 for high, 0 for low."""
        die = self.uid('d')
        self.add('L%s %s %s %.3g' % (self.uid(), pad_node, die, L_PKG))
        self.add('C%s %s 0 %.4g' % (self.uid(), die, cin))
        # clamps: every family clamps to ground; only the CMOS parts clamp to VCC
        if kind in ('F377', 'F541'):
            self.add('D%s 0 %s dschot' % (self.uid(), die))
        else:
            self.add('D%s 0 %s dclamp' % (self.uid(), die))
        if kind in ('SRAM', 'HCT377', 'HCT574', 'ACT273', 'ACT245', 'EEPROM'):
            self.add('D%s %s vcc dclamp' % (self.uid(), die))
        if drive:
            up, dn, cc = curves(kind, corner)
            self.add('B%s vcc %s I = v(%s) * %s' % (self.uid(), die, ctl, pwl('v(%s)' % die, up)))
            self.add('B%s %s 0 I = (1 - v(%s)) * %s' % (self.uid(), die, ctl, pwl('v(%s)' % die, dn)))
        self.probes[label] = pad_node
        return die

    def text(self, tstop, tstep, outfile):
        pr = ' '.join('v(%s)' % n for n in self.probes.values())
        return '\n'.join(self.l + ['.options reltol=2e-3 abstol=1e-9 vntol=1e-5 method=gear',
                                   '.control', 'set wr_singlescale', 'set wr_vecnames', 'set numdgt=6',
                                   'tran %g %g 0 %g uic' % (tstep, tstop, tstep),
                                   'wrdata %s %s' % (outfile, pr), '.endc', '.end']) + '\n'


def run(ckt, tstop=130e-9, tstep=20e-12, keep=None):
    d = tempfile.mkdtemp(prefix='sp_')
    cir, out = os.path.join(d, 'c.cir'), os.path.join(d, 'o.txt')
    open(cir, 'w').write(ckt.text(tstop, tstep, out))
    if keep:
        open(keep, 'w').write(ckt.text(tstop, tstep, 'o.txt'))
    r = subprocess.run(['ngspice', '-b', cir], capture_output=True, text=True, timeout=900)
    if not os.path.exists(out):
        raise RuntimeError('ngspice failed:\n' + r.stdout[-2000:] + r.stderr[-2000:])
    a = np.loadtxt(out, skiprows=1)
    t = a[:, 0]
    w = {lab: a[:, 1 + i] for i, lab in enumerate(ckt.probes)}
    return t, w


def build_group(nl, netnames, joins=(), title=''):
    """copper of several nets in one circuit.  joins: [(padA, padB, ohms)] series resistors or ties.
    returns ckt, node_of(pad)"""
    c = Ckt(title or '+'.join(netnames))
    node = {}
    for ni, n in enumerate(netnames):
        g = nl.geom(n)
        nm = lambda k: 'n%d_%d' % (ni, k)
        for u, v, L, lay, w in g.edges:
            c.line(nm(u), nm(v), L)
        for k in g.via_nodes:
            c.add('C%s %s 0 %.3g' % (c.uid(), nm(k), nets.VIA_PF * 1e-12))
        for pad, k in g.pad_nodes.items():
            node[pad] = nm(k)
    for a, b, r in joins:
        c.add('R%s %s %s %.4g' % (c.uid(), node[a], node[b], max(r, 1e-3)))
    return c, node


def crossings(t, v, level):
    """times where v crosses level, with direction (+1 up, -1 down)"""
    s = np.sign(v - level)
    s[s == 0] = 1
    idx = np.nonzero(np.diff(s))[0]
    out = []
    for i in idx:
        tt = t[i] + (level - v[i]) * (t[i + 1] - t[i]) / (v[i + 1] - v[i])
        out.append((tt, 1 if v[i + 1] > v[i] else -1))
    return out


def edge_metrics(t, v, t0, t1, rising, vil, vih):
    """what one receiver sees between t0 and t1 for one edge.
    first  = time it first leaves the old valid level (crosses VIL going up / VIH going down)
    last   = time after which it stays at the new valid level (last crossing of VIH up / VIL down)
    ncross = how many times it crosses 1.4 V in that window (1 = clean)
    """
    m = (t >= t0) & (t <= t1)
    tt, vv = t[m], v[m]
    lo, hi = (vil, vih)
    if rising:
        c_first = [x for x, d in crossings(tt, vv, lo) if d > 0]
        c_last = [x for x, d in crossings(tt, vv, hi) if d > 0]
    else:
        c_first = [x for x, d in crossings(tt, vv, hi) if d < 0]
        c_last = [x for x, d in crossings(tt, vv, lo) if d < 0]
    mid = crossings(tt, vv, 1.4)
    c_mid = [x for x, d in crossings(tt, vv, 1.5) if (d > 0) == rising]
    band_t = float(np.sum((vv > lo) & (vv < hi)) * (tt[1] - tt[0])) if len(tt) > 1 else 0.0
    return dict(first=c_first[0] if c_first else None, last=c_last[-1] if c_last else None,
                mid=c_mid[-1] if c_mid else None, ncross=len(mid), vmax=float(vv.max()), vmin=float(vv.min()), band=band_t,
                vend=float(vv[-1]))
