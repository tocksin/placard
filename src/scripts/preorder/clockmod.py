"""clockmod.py : the rev A clock buffer modification, simulated from the real tracks before building it.

The mod as built on the bench (2026-12-08 to 2026-12-18): the delay track is cut across its six
runs at x = 196 mm, the oscillator keeps only its two taps (U11 pin 1, U15 pin 9) and the buffer
inputs, and an SN74ACT245 drives the CLK net through N resistors in parallel, landed on the CLK
track at (216.375, 160.125).

  python3 clockmod.py [--nres 4,2,1] [--rser 33] [--fitted U15,U13,...] [--nocart] [--tables]

Prints, for every clock pin, the peak and trough (as simulated, and as a 100 MHz scope would
show them), the edge time and the number of threshold crossings, for three buffer strengths.
--tables also writes the per-pin clock tables the timing simulation plays back
(out_clock/clocktab_<cfg>_buf<N>_50.json, used with run_sim.py --osc buf<N>).

ASSUMED (not from a datasheet or the layout): 10 nH for each hand-soldered lead, the buffer's
typical and strong output resistance, its 1.5 ns internal edge, and the scope as one 100 MHz pole.
"""
import os, json, argparse, collections
import numpy as np
import parts, nets, spice, system, clocksim

T = clocksim.T
NPER = clocksim.NPER
CUT_X = 196.0
FEED = (216.375, 160.125)
L_WIRE = 10e-9
BUF_TPD = 4e-9          # SN74ACT245 tPLH / tPHL typical 4 ns (TI SCAS452H, 5 V, 25 C)
BUF_CIO = 15e-12        # its A and B pins are both I/O pins: Cio 15 pF typical


def build(S, nres, corner='typ', osc='typ', duty=0.5, fitted=None, rser=33.0, swap=None):
    grp, links, pulls = clocksim.clock_nets(S)
    c = spice.Ckt('clock buffer mod: %d x %g ohm, buffer %s' % (nres, rser, corner))
    node = {}
    feed = None
    for ni, n in enumerate(grp):
        g = S.geom(n)
        nm = lambda k, ni=ni: ('n%d_%d' % (ni, k)) if isinstance(k, int) else k
        edges = []
        for (u, v, L, lay, w) in g.edges:
            (xu, yu), (xv, yv) = (g.pos[u], g.pos[v]) if n == 'CLK_E' else ((0, 0), (0, 0))
            if n == 'CLK_E' and lay == 'F.Cu' and 153.0 <= yu <= 156.5 and abs(yu - yv) < 0.01 and min(xu, xv) < CUT_X < max(xu, xv):
                edges.append((u, 'cut%da' % len(edges), max(abs(xu - CUT_X) - 0.25, 0.1)))     # the two stubs left by the cut
                edges.append((v, 'cut%db' % len(edges), max(abs(xv - CUT_X) - 0.25, 0.1)))
            else:
                edges.append((u, v, L))
        # keep only copper still joined to a pad (the cut leaves floating islands of track)
        par = {}

        def find(a):
            par.setdefault(a, a)
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        for u, v, L in edges:
            par[find(u)] = find(v)
        live = {find(k) for k in g.pad_nodes.values()}
        kept = 0.0
        for u, v, L in edges:
            if find(u) in live:
                c.line(nm(u), nm(v), L)
                kept += L
        for k in g.via_nodes:
            if find(k) in live:
                c.add('C%s %s 0 %.3g' % (c.uid(), nm(k), nets.VIA_PF * 1e-12))
        for pad, k in g.pad_nodes.items():
            node[pad] = nm(k)
        if n == 'CLK':
            k = min(g.pos, key=lambda k: (g.pos[k][0] - FEED[0]) ** 2 + (g.pos[k][1] - FEED[1]) ** 2)
            feed = nm(k)
        c.l.append('* net %s: %.1f mm of track kept' % (n, kept))
    for a, b, r in links:
        if a in node and b in node:
            c.add('R%s %s %s %.4g' % (c.uid(), node[a], node[b], max(r, 1e-3)))
    te = spice.T_EDGE['OSC']
    c.add('Vctl ctl 0 PULSE(0 1 %g %g %g %g %g)' % (1e-9, te, te, duty * T - te, T))
    tb = spice.T_EDGE['ACT245']
    c.add('Vctlb ctlb 0 PULSE(0 1 %g %g %g %g %g)' % (1e-9 + BUF_TPD, tb, tb, duty * T - tb, T))
    for n in grp:
        for p in S.pins[n]:
            pad = p['pad']
            if pad not in node:
                continue
            ref = p['ref'].split('.')[-1]
            if ref.startswith('X'):
                c.pin(node[pad], 'OSC', 'out', 5e-12, pad, drive='on', corner=osc, ctl='ctl')
                # the buffer's four paralleled inputs on a short wire
                bi = c.uid('bi')
                c.add('L%s %s %s %.3g' % (c.uid(), node[pad], bi, L_WIRE))
                c.add('C%s %s 0 %.3g' % (c.uid(), bi, 4 * BUF_CIO))
            elif p['kind']:
                c.add('C%s %s 0 %.3g' % (c.uid(), node[pad], nets.SOCKET_PF * 1e-12))
                if fitted is not None and p['ref'] not in fitted:
                    continue
                kind = (swap or {}).get(p['ref'], p['kind'])
                q = dict(p, kind=kind)
                cin, _ = nets.pin_cap(q, 'typ')
                c.pin(node[pad], kind, p['role'], cin * 1e-12, pad)
            elif p['role'] == 'conn' and fitted is None:
                c.add('C%s %s 0 %.3g' % (c.uid(), node[pad], nets.CONN_PF * 1e-12))
    # the buffer outputs: each through its own resistor, joined, one lead to the CLK track
    join = c.uid('bj')
    for i in range(nres):
        o = c.uid('bo')
        c.pin(o, 'ACT245', 'out', BUF_CIO, 'BUF-B%d' % (i + 1), drive='on', corner=corner, ctl='ctlb')
        c.add('R%s %s %s %.4g' % (c.uid(), o, join, rser))
    c.add('L%s %s %s %.3g' % (c.uid(), join, feed, L_WIRE))
    c.probes['feed'] = feed
    return c


def scope(t, v, bw=100e6):
    """the waveform through one pole at the scope's bandwidth (the time steps are not all equal)"""
    tau = 1.0 / (2 * np.pi * bw)
    out = np.empty_like(v)
    y = v[0]
    out[0] = y
    for i in range(1, len(v)):
        dt = t[i] - t[i - 1]
        y += dt / (dt + tau) * (v[i] - y)
        out[i] = y
    return out


def measure(t, v):
    t0 = 1e-9 + (NPER - 3) * T
    m = (t >= t0) & (t < t0 + 2 * T)
    tt, vv = t[m], v[m]
    sv = scope(t, v)[m]
    cr = spice.crossings(tt, vv, 1.4)
    r10 = [x for x, d in spice.crossings(tt, vv, 0.5) if d > 0]
    r90 = [x for x, d in spice.crossings(tt, vv, 4.0) if d > 0]
    edge = None
    if r10 and r90:
        later = [x for x in r90 if x > r10[0]]
        edge = (later[0] - r10[0]) * 1e9 if later else None
    dts = np.diff(tt)
    inband = ((vv > 0.8) & (vv < 2.0))[:-1]
    return dict(vmax=float(vv.max()), vmin=float(vv.min()), smax=float(sv.max()), smin=float(sv.min()),
                ncross=len(cr) / 2.0, edge=edge, band=float(np.sum(dts[inband])) / 4.0 * 1e9)


def clean_tables(tab, runt=1.5):
    """The clock tables with every pin switching once per edge: the 1.5 V crossings with
    pulses shorter than runt ns taken out, used for both the typical and the range mode."""
    out = {}
    for pad, e in tab.items():
        ev = [list(x) for x in e['nom']]
        i = 1
        while i + 1 < len(ev):
            if ev[i + 1][0] - ev[i][0] < runt:
                del ev[i:i + 2]
            else:
                i += 1
        out[pad] = dict(e, nom=ev, tern=[list(x) for x in ev])
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--nres', default='4,2,1')
    ap.add_argument('--rser', type=float, default=33.0)
    ap.add_argument('--fitted', default='')
    ap.add_argument('--swap', default='U23=F377', help='parts fitted in place of the ordered ones, REF=KIND')
    ap.add_argument('--nocart', action='store_true')
    ap.add_argument('--tables', action='store_true')
    ap.add_argument('--out', default='out_clock')
    ap.add_argument('--pins', default='U15-1,U3-1,U1-1,U18-11,U22-11,U11-1')
    a = ap.parse_args()
    S = system.load(cart=not a.nocart)
    fitted = set(a.fitted.split(',')) | {'X1'} if a.fitted else None
    swap = dict(x.split('=') for x in a.swap.split(',') if x)
    cfg = 'nocart' if a.nocart else 'cart'
    show = a.pins.split(',')
    allres = {}
    for nres in [int(x) for x in a.nres.split(',')]:
        print('\n%d x %g ohm (%.1f ohm in all)%s' % (nres, a.rser, a.rser / nres, '' if fitted is None else ', chips fitted: ' + ' '.join(sorted(fitted))))
        print('  %-8s %-24s %-26s %-40s %s' % ('pin', 'peak V weak/typ/strong', 'trough V', 'on a 100 MHz scope: peak / trough (typ)', 'edge 0.5-4 V ns, crossings per period'))
        res = {}
        for corner in ('weak', 'typ', 'strong'):
            c = build(S, nres, corner=corner, fitted=fitted, rser=a.rser, swap=swap)
            t, w = spice.run(c, tstop=NPER * T, tstep=25e-12, keep=os.path.join(a.out, 'clockmod_%s_%dx_%s.cir' % (cfg, nres, corner)))
            res[corner] = {pad: measure(t, v) for pad, v in w.items()}
            if a.tables and corner == 'typ':
                pads = [p for p in clocksim.clock_pads(S) if p in w]
                tab = clocksim.tables(t, w, pads)
                fn = os.path.join(a.out, 'clocktab_%s_buf%d_50.json' % (cfg, nres))
                json.dump(dict(period_ns=T * 1e9, duty=0.5, corner='buffer mod, %d x %g ohm, typical' % (nres, a.rser), config=cfg, pins=tab), open(fn, 'w'), indent=0)
                print('  wrote', fn, '(%d pins)' % len(tab))
                # the same clock taken as clean: each pin switches once per edge at 1.5 V
                # (pulses shorter than 1.5 ns left out), used as run_sim.py --osc buf<N>n
                fn = os.path.join(a.out, 'clocktab_%s_buf%dn_50.json' % (cfg, nres))
                json.dump(dict(period_ns=T * 1e9, duty=0.5, config=cfg, pins=clean_tables(tab),
                               corner='buffer mod, %d x %g ohm, typical; every pin taken to switch once per edge at 1.5 V' % (nres, a.rser)),
                          open(fn, 'w'), indent=0)
            if corner == 'typ':
                np.savez_compressed(os.path.join(a.out, 'clockmod_%s_%dx_typ.npz' % (cfg, nres)), t=t, **{k.replace('-', '_'): v for k, v in w.items()})
        allres[nres] = res
        for pad in show:
            if pad not in res['typ']:
                continue
            r = [res[k][pad] for k in ('weak', 'typ', 'strong')]
            f = lambda key, fmt='%.2f': ' / '.join((fmt % x[key]) if x[key] is not None else '-' for x in r)
            print('  %-8s %-24s %-26s %-40s %s   %s' % (pad, f('vmax'), f('vmin'), '%.2f / %.2f' % (r[1]['smax'], r[1]['smin']), f('edge', '%.1f'), f('ncross', '%.0f')))
        worst = max(res['strong'].items(), key=lambda kv: kv[1]['vmax'] if kv[0].startswith('U') else 0)
        print('  highest peak on any chip pin (strong buffer): %s %.2f V' % (worst[0], worst[1]['vmax']))
    json.dump({str(k): v for k, v in allres.items()}, open(os.path.join(a.out, 'clockmod_%s.json' % cfg), 'w'), indent=1)
