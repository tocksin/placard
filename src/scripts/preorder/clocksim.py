"""clocksim.py : simulate the clock circuit (oscillator, CLK_E, the delay track, CLK, and the
cartridge's clock pin when the cartridge is in) and turn the waveform at every clock pin
into a table the timing simulation can play back:

  tern   [(ns after the oscillator's ideal rising edge, '0' | 'X' | '1')]  one period, where
         '0' = below VIL 0.8 V, '1' = above VIH 2.0 V, 'X' = in between (the part may read either)
  nom    the same with one threshold at 1.5 V (what a typical part sees)

Usage: python3 clocksim.py [--nocart] [--duty 0.5] [--corner typ] [--out out_clock]
       (no --corner: all three oscillator strengths)
"""
import os, json, argparse
import numpy as np
import parts, nets, spice, system

T = 1.0 / parts.OSC['f']
NPER = 8
VIL, VIH, VMID = 0.8, 2.0, 1.5


def clock_nets(S):
    return S.group_of('CLK_E')


def circuit(S, corner, duty=0.5, fitted=None):
    grp, links, pulls = clock_nets(S)
    c, node = spice.build_group(S, grp, joins=links, title='clock tree %s duty %.2f' % (corner, duty))
    te = spice.T_EDGE['OSC']
    c.add('Vctl ctl 0 PULSE(0 1 %g %g %g %g %g)' % (1e-9, te, te, duty * T - te, T))
    for n in grp:
        for p in S.pins[n]:
            pad = p['pad']
            if pad not in node:
                continue
            if p['ref'].split('.')[-1].startswith('X'):
                c.pin(node[pad], 'OSC', 'out', 5e-12, pad, drive='on', corner=corner, ctl='ctl')
            elif p['kind']:
                c.add('C%s %s 0 %.3g' % (c.uid(), node[pad], nets.SOCKET_PF * 1e-12))
                if fitted is not None and p['ref'] not in fitted:
                    continue                                                        # empty socket
                cin, _ = nets.pin_cap(p, 'typ')
                c.pin(node[pad], p['kind'], p['role'], cin * 1e-12, pad)
            elif p['role'] == 'conn':
                c.add('C%s %s 0 %.3g' % (c.uid(), node[pad], nets.CONN_PF * 1e-12))
    return c


def run(S, corner, duty=0.5, fitted=None, keep=None):
    c = circuit(S, corner, duty, fitted)
    return spice.run(c, tstop=NPER * T, tstep=25e-12, keep=keep)


def _classify(tt, vv, lo, hi):
    """[(time, state)] state changes of a waveform against two thresholds (one threshold if lo == hi)"""
    if lo == hi:
        st = np.where(vv > lo, 2, 0)
    else:
        st = np.where(vv > hi, 2, np.where(vv < lo, 0, 1))
    out = [(tt[0], int(st[0]))]
    idx = np.nonzero(np.diff(st))[0]
    for i in idx:
        a, b = int(st[i]), int(st[i + 1])
        # threshold crossed between sample i and i+1: interpolate on the threshold between the two states
        steps = range(a, b, 1 if b > a else -1)
        for s in steps:
            s2 = s + (1 if b > a else -1)
            if lo == hi:
                level = lo
                s2 = b
            else:
                level = hi if max(s, s2) == 2 else lo
            tc = tt[i] + (level - vv[i]) * (tt[i + 1] - tt[i]) / (vv[i + 1] - vv[i])
            out.append((tc, s2))
            if lo == hi:
                break
    return out


def tables(t, w, pads):
    """one steady period per pad, times in ns from the oscillator's ideal rising edge"""
    t0 = 1e-9 + (NPER - 2) * T            # start of the ideal rising edge of the last full period
    m = (t >= t0 - 1e-12) & (t <= t0 + T)
    res = {}
    for pad in pads:
        tt, vv = t[m], w[pad][m]
        ent = {}
        for key, lo, hi in (('tern', VIL, VIH), ('nom', VMID, VMID)):
            ch = _classify(tt, vv, lo, hi)
            sym = {0: '0', 1: 'X', 2: '1'}
            lst = [(0.0, sym[ch[0][1]])] + [(round((x - t0) * 1e9, 3), sym[s]) for x, s in ch[1:]]
            ent[key] = lst
        ent['vmax'] = round(float(vv.max()), 3)
        ent['vmin'] = round(float(vv.min()), 3)
        res[pad] = ent
    return res


def clock_pads(S):
    grp = clock_nets(S)[0]
    return [p['pad'] for n in grp for p in S.pins[n] if p['kind'] and p['role'] in ('in', 'clk', 'async', 'io')]


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--nocart', action='store_true')
    ap.add_argument('--duty', type=float, action='append')
    ap.add_argument('--corner', action='append')
    ap.add_argument('--out', default='out_clock')
    a = ap.parse_args()
    S = system.load(cart=not a.nocart)
    cfg = 'nocart' if a.nocart else 'cart'
    os.makedirs(a.out, exist_ok=True)
    pads = clock_pads(S)
    for corner in (a.corner or ['weak', 'typ', 'strong']):
        for duty in (a.duty or [0.5]):
            t, w = run(S, corner, duty)
            tab = tables(t, w, pads)
            fn = os.path.join(a.out, 'clocktab_%s_%s_%02d.json' % (cfg, corner, round(duty * 100)))
            json.dump(dict(period_ns=T * 1e9, duty=duty, corner=corner, config=cfg, pins=tab), open(fn, 'w'), indent=0)
            worst = max(len(v['tern']) for v in tab.values())
            print('%s: %d pins, most state changes per period on one pin: %d' % (fn, len(tab), worst - 1))
            for pad in ('U11-1', 'U15-9', 'U15-1', 'U23-11'):
                if pad in tab:
                    print('   %-7s %s' % (pad, ' '.join('%s@%.2f' % (v, x) for x, v in tab[pad]['tern'])))
