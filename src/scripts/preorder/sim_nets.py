"""sim_nets.py : signal-shape scan.  For every circuit (a net, or nets joined by a series resistor
or the cartridge connector) and every chip that can drive it, simulate one rising and one
falling edge on the real tracks and measure what each receiver pin sees.

For each receiver, in ns, all measured from the moment the driver would cross 1.5 V into the
load its datasheet timing is specified with (so the figure ADDS to the datasheet delay):
  early_r / early_f   the input first leaves the old valid level (hold checks; can be negative)
  mid_r / mid_f       the input crosses 1.5 V for the last time (what a typical part responds to)
  late_r / late_f     the input is at a guaranteed level for good (last crossing of VIH up / VIL down)
and
  ncross              crossings of 1.4 V per edge (1 = clean; more = a ledge or ring-back at threshold)
  vmax / vmin         peak and trough at the pin (against absolute maximum ratings)

Usage: python3 sim_nets.py --all [--nocart] [--corner typ|weak|strong] [--out dir] [--save-waves]
       python3 sim_nets.py --net PIXEL_ENABLE --save-waves
"""
import sys, os, json, argparse, re, multiprocessing
import numpy as np
import parts, nets, spice, system

T_RISE, T_FALL, T_STOP = 5e-9, 65e-9, 125e-9
MODELLED = ('ATF', 'F377', 'F541', 'SRAM', 'HCT377', 'HCT574', 'ACT273')
CLOCK_NETS = ('CLK', 'CLK_E')
_S = {}


def SYS(cart):
    if cart not in _S:
        _S[cart] = system.load(cart=cart)
    return _S[cart]


def fixture(c, kind, corner, ctl):
    """the same output stage into the load its datasheet timing is measured with"""
    c.pin('ref', kind, 'out', 1e-15, 'REF', drive='on', corner=corner, ctl=ctl)
    if kind == 'ATF':
        c.add('Cref ref 0 50p'); c.add('Rref1 ref vcc 300'); c.add('Rref2 ref 0 390')
    elif kind in ('F377', 'F541', 'ACT273'):
        c.add('Cref ref 0 50p'); c.add('Rref1 ref 0 500')
    elif kind == 'SRAM':
        c.add('Cref ref 0 30p'); c.add('Vref15 vr15 0 1.5'); c.add('Rref1 ref vr15 500')
    else:
        c.add('Cref ref 0 50p')


def sim_driver(args):
    net, dpad, corner, outdir, save, cart = args
    S = SYS(cart)
    grp, links, pulls = S.group_of(net)
    c, node = spice.build_group(S, grp, joins=links, title='%s driven by %s (%s)' % (net, dpad, corner))
    for px, rail, r in pulls:
        if px in node:
            c.add('R%s %s %s %.4g' % (c.uid(), node[px], rail, max(r, 1e-3)))
    drv, rcv = None, []
    for n in grp:
        for p in S.pins[n]:
            pad = p['pad']
            if pad not in node:
                continue
            if p['kind']:
                c.add('C%s %s 0 %.3g' % (c.uid(), node[pad], nets.SOCKET_PF * 1e-12))
                cin, _ = nets.pin_cap(p, 'typ')
                if pad == dpad:
                    drv = p
                    up, dn, cc = spice.curves(p['kind'], corner)
                    c.pin(node[pad], p['kind'], p['role'], cc, pad, drive='on', corner=corner, ctl='ctl')
                else:
                    c.pin(node[pad], p['kind'], p['role'], cin * 1e-12, pad)
                    if p['role'] in ('in', 'clk', 'async', 'io'):
                        rcv.append(p)
            elif p['role'] == 'conn':
                c.add('C%s %s 0 %.3g' % (c.uid(), node[pad], nets.CONN_PF * 1e-12))
    if drv is None:
        return []
    kind = drv['kind']
    te = spice.T_EDGE.get(kind, 1.5e-9)
    if kind == 'SRAM':
        te = 1.3e-9           # IBIS ramp: 1.87 V in 0.79 ns (20-80 %) typ
    c.add('Vctl ctl 0 PWL(0 0 %g 0 %g 1 %g 1 %g 0)' % (T_RISE, T_RISE + te, T_FALL, T_FALL + te))
    fixture(c, kind, corner, 'ctl')
    t, w = spice.run(c, tstop=T_STOP, tstep=20e-12)
    ref = w['REF']
    mr = (t >= T_RISE) & (t < T_FALL)
    mf = t >= T_FALL
    rr = [x for x, d in spice.crossings(t[mr], ref[mr], 1.5) if d > 0]
    rf = [x for x, d in spice.crossings(t[mf], ref[mf], 1.5) if d < 0]
    tref_r = rr[0] if rr else None
    tref_f = rf[0] if rf else None
    rel = lambda x, r0: round((x - r0) * 1e9, 3) if (x is not None and r0 is not None) else None
    rows = []
    own = []
    if kind == 'ATF':
        # the chip's own view of this pin (a 22V10 feeds the pin level back into its array)
        own = [dict(drv, role='self')]
    for p in rcv + own:
        d = getattr(parts, p['kind'])
        vil, vih = d['VIL'], d['VIH']
        v = w[p['pad']]
        er = spice.edge_metrics(t, v, T_RISE, T_FALL, True, vil, vih)
        ef = spice.edge_metrics(t, v, T_FALL, T_STOP, False, vil, vih)
        L = S.geom(p['net']).path(dpad, p['pad']) if (p['net'] == drv['net'] and p['pad'] != dpad) else (0.0 if p['pad'] == dpad else None)
        rows.append(dict(net=drv['net'], drv=dpad, drv_kind=kind, rcv=p['pad'], rcv_net=p['net'], rcv_kind=p['kind'],
                         role=p['role'], mm=L,
                         late_r=rel(er['last'], tref_r), mid_r=rel(er['mid'], tref_r), early_r=rel(er['first'], tref_r),
                         late_f=rel(ef['last'], tref_f), mid_f=rel(ef['mid'], tref_f), early_f=rel(ef['first'], tref_f),
                         ncross_r=er['ncross'], ncross_f=ef['ncross'],
                         band_r=round(er['band'] * 1e9, 3), band_f=round(ef['band'] * 1e9, 3),
                         vmax=round(max(er['vmax'], ef['vmax']), 3), vmin=round(min(er['vmin'], ef['vmin']), 3),
                         vhigh=round(er['vend'], 3), vlow=round(ef['vend'], 3), vil=vil, vih=vih, corner=corner))
    if save:
        os.makedirs(outdir, exist_ok=True)
        np.savez_compressed(os.path.join(outdir, 'w_%s__%s__%s.npz' % (re.sub(r'[^A-Za-z0-9]+', '_', net), dpad, corner)),
                            t=t, **{re.sub(r'[^A-Za-z0-9]', '_', k): v for k, v in w.items()})
    return rows


def jobs_for(S, netlist, corner, outdir, save, cart):
    js, seen = [], set()
    for n in netlist:
        grp = S.group_of(n)[0]
        if any(g in CLOCK_NETS for g in grp):
            continue
        for d in S.drivers(n):
            if d['kind'] in MODELLED and d['pad'] not in seen:
                seen.add(d['pad'])
                js.append((d['net'], d['pad'], corner, outdir, save, cart))
    return js


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--net', action='append', default=[])
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--nocart', action='store_true', help='main board alone with the JP1 shunt fitted')
    ap.add_argument('--corner', default='typ')
    ap.add_argument('--out', default='out_nets')
    ap.add_argument('--save-waves', action='store_true')
    ap.add_argument('-j', type=int, default=4)
    a = ap.parse_args()
    cart = not a.nocart
    S = SYS(cart)
    os.makedirs(a.out, exist_ok=True)
    names = S.signal_nets() if a.all else a.net
    js = jobs_for(S, names, a.corner, a.out, a.save_waves, cart)
    print(len(js), 'driver simulations (%s)' % ('with cartridge' if cart else 'no cartridge'))
    rows = []
    with multiprocessing.Pool(a.j) as pool:
        for k, r in enumerate(pool.imap_unordered(sim_driver, js, chunksize=1)):
            rows += r
            if (k + 1) % 50 == 0:
                print('  %d / %d' % (k + 1, len(js)), flush=True)
    cfg = 'cart' if cart else 'nocart'
    tag = cfg if a.all else re.sub(r'[^A-Za-z0-9]+', '_', '_'.join(a.net))[:40]
    json.dump(rows, open(os.path.join(a.out, 'scan_%s_%s.json' % (tag, a.corner)), 'w'), indent=0)
    f = lambda x: ('%6.2f' % x) if x is not None else '   -  '
    print('%-24s %-10s %-11s %-5s %6s %6s %6s %6s %3s %3s %6s %6s' % ('net', 'driver', 'rcv', 'role', 'lateR', 'lateF', 'earlyR', 'earlyF', 'xR', 'xF', 'vmax', 'vmin'))
    for r in sorted(rows, key=lambda r: -max(r['late_r'] or 0, r['late_f'] or 0))[:12]:
        print('%-24s %-10s %-11s %-5s %s %s %s %s %3d %3d %6.2f %6.2f' % (r['net'][:24], r['drv'], r['rcv'], r['role'],
              f(r['late_r']), f(r['late_f']), f(r['early_r']), f(r['early_f']), r['ncross_r'], r['ncross_f'], r['vmax'], r['vmin']))
    miss = [r for r in rows if None in (r['late_r'], r['late_f'], r['early_r'], r['early_f'])]
    if miss:
        print('receivers that never reached a valid level:', [(r['drv'], r['rcv']) for r in miss][:20])
