"""sim_clock.py : the clock as each chip would see it, from the real tracks.

The oscillator's datasheet gives no output curve, so its output stage is bracketed
(weak / mid / strong).  The check is whether the clock is usable at every pin for every
bracket, not what the exact waveform is.

Usage: python3 sim_clock.py [board.kicad_pcb] [--fitted U13,U14,...] [--out dir] [--tag name]
Pass/fail per pin:
  crossings  the clock must cross 1.4 V exactly twice per period
  band       time spent between 0.8 V and 2.0 V per edge (the input is undefined there)
  pulse      high and low time at 1.4 V against the part's minimum pulse width
  levels     peak and trough against the part's absolute maximum
"""
import sys, os, json, argparse
import cfg
import numpy as np
import parts, nets, spice
from nets import Netlist

ap = argparse.ArgumentParser()
ap.add_argument('pcb', nargs='?', default=cfg.MAIN_PCB)
ap.add_argument('--fitted', default='')
ap.add_argument('--out', default='out_clock')
ap.add_argument('--tag', default='all_fitted')
ap.add_argument('--cut', default='', help='ignored')
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
nl = Netlist(a.pcb)
fitted = set(a.fitted.split(',')) if a.fitted else None

T = 1e9 / parts.OSC['f'] * 1e-9
NPER = 8


def build(corner, duty=0.5):
    dom = ['CLK_E', 'CLK']
    c, node = spice.build_group(nl, dom, joins=[('NT2-1', 'NT2-2', 0.001)], title='clock tree ' + corner)
    te = spice.T_EDGE['OSC']
    c.add('Vctl ctl 0 PULSE(0 1 %g %g %g %g %g)' % (1e-9, te, te, duty * T - te, T))
    for n in dom:
        for p in nl.pins[n]:
            pad = p['pad']
            if p['ref'].startswith('X'):
                c.pin(node[pad], 'OSC', 'out', 5e-12, pad, drive='on', corner=corner, ctl='ctl')
            elif p['kind']:
                if fitted is not None and p['ref'] not in fitted:
                    c.add('C%s %s 0 %.3g' % (c.uid(), node[pad], nets.SOCKET_PF * 1e-12))      # empty socket
                    continue
                cin, _ = nets.pin_cap(p, 'typ')
                c.add('C%s %s 0 %.3g' % (c.uid(), node[pad], nets.SOCKET_PF * 1e-12))
                c.pin(node[pad], p['kind'], p['role'], cin * 1e-12, pad)
            elif p['role'] == 'conn':
                c.add('C%s %s 0 %.3g' % (c.uid(), node[pad], nets.CONN_PF * 1e-12 if fitted is None else 0.3e-12))
    return c


def analyse(t, w):
    rows = []
    t0 = (NPER - 3) * T + 1e-9
    m = (t >= t0) & (t < t0 + 2 * T)
    for pad, v in w.items():
        tt, vv = t[m], v[m]
        cr = spice.crossings(tt, vv, 1.4)
        ncross = len(cr) / 2.0                     # per period
        ups = [x for x, d in cr if d > 0]
        dns = [x for x, d in cr if d < 0]
        # widths between successive crossings
        times = sorted(cr)
        highs = [b[0] - a_[0] for a_, b in zip(times, times[1:]) if a_[1] > 0]
        lows = [b[0] - a_[0] for a_, b in zip(times, times[1:]) if a_[1] < 0]
        dt = tt[1] - tt[0]
        band = float(np.sum((vv > 0.8) & (vv < 2.0)) * dt) / 4.0       # per edge (2 periods = 4 edges)
        # 10-90 % style edge: 0.8 -> 2.0 V on the first rising edge
        r08 = [x for x, d in spice.crossings(tt, vv, 0.8) if d > 0]
        r20 = [x for x, d in spice.crossings(tt, vv, 2.0) if d > 0]
        rows.append(dict(pad=pad, ncross=ncross, vmax=float(vv.max()), vmin=float(vv.min()),
                         high_min=min(highs) * 1e9 if highs else None, low_min=min(lows) * 1e9 if lows else None,
                         band_ns=band * 1e9, t_rise=(ups[0] - t0) * 1e9 if ups else None,
                         n08=len(r08), n20=len(r20)))
    return rows


res = {}
waves = {}
for corner in ('weak', 'typ', 'strong'):
    c = build(corner)
    t, w = spice.run(c, tstop=NPER * T, tstep=25e-12, keep=os.path.join(a.out, 'clock_%s_%s.cir' % (a.tag, corner)))
    res[corner] = analyse(t, w)
    waves[corner] = (t, w)

order = [r['pad'] for r in sorted(res['typ'], key=lambda r: (r['t_rise'] if r['t_rise'] is not None else 1e9))]
tw = {}
for n in ('CLK_E', 'CLK'):
    for p in nl.pins[n]:
        if p['kind']:
            d = getattr(parts, p['kind'])
            x = d.get('tW')
            tw[p['pad']] = (x[1] if isinstance(x, tuple) and len(x) > 1 else (x[0] if isinstance(x, tuple) else x), p)
print('clock at each pin, %s, three oscillator strengths (weak / mid / strong)' % a.tag)
print('%-8s %-6s %-14s %-17s %-17s %-17s %-20s %s' % ('pin', 'role', 'crossings/period', 'ns in 0.8-2.0 V', 'peak V', 'trough V', 'shortest half ns', 'verdict'))
summary = []
for pad in order:
    rr = [next(r for r in res[c] if r['pad'] == pad) for c in ('weak', 'typ', 'strong')]
    need, p = tw.get(pad, (None, None))
    role = p['role'] if p else '-'
    verdict = []
    if any(abs(r['ncross'] - 2.0) > 0.01 for r in rr):
        verdict.append('EXTRA CROSSINGS')
    if any(r['n08'] != r['n20'] or r['n08'] > 2 for r in rr):
        verdict.append('re-enters 0.8-2.0 V')
    sh = [min(x for x in (r['high_min'], r['low_min']) if x is not None) if (r['high_min'] or r['low_min']) else None for r in rr]
    if need and any(s is not None and s < need for s in sh):
        verdict.append('pulse shorter than %.0f ns' % need)
    if any(r['band_ns'] > 3.0 for r in rr):
        verdict.append('slow through threshold')
    if any(r['vmax'] > 7.0 or r['vmin'] < -2.0 for r in rr):
        verdict.append('beyond absolute maximum')
    f3 = lambda k, fmt: ' / '.join((fmt % r[k]) if r[k] is not None else '-' for r in rr)
    print('%-8s %-6s %-14s %-17s %-17s %-17s %-20s %s' % (pad, role, f3('ncross', '%.1f'), f3('band_ns', '%.1f'), f3('vmax', '%.1f'), f3('vmin', '%.1f'),
                                                   ' / '.join(('%.1f' % s) if s is not None else '-' for s in sh), ', '.join(verdict) or 'ok'))
    summary.append(dict(pad=pad, role=role, rows=rr, verdict=verdict))
json.dump(summary, open(os.path.join(a.out, 'clock_%s.json' % a.tag), 'w'), indent=1)

# ---- picture: one small panel per pin, the three strengths overlaid
import plotstyle
plt = plotstyle.setup()
pads = order
ncol = 4
nrow = int(np.ceil(len(pads) / ncol))
fig, axs = plt.subplots(nrow, ncol, figsize=(12.5, 2.05 * nrow), sharex=True, sharey=True)
axs = np.atleast_2d(axs)
t0 = (NPER - 2) * T
for i, pad in enumerate(pads):
    ax = axs[i // ncol][i % ncol]
    for k, corner in enumerate(('weak', 'typ', 'strong')):
        t, w = waves[corner]
        m = (t >= t0) & (t <= t0 + 1.25 * T)
        ax.plot((t[m] - t0) * 1e9, w[pad][m], color=plotstyle.SERIES[k], lw=1.3, label={'weak': 'weak output', 'typ': 'mid', 'strong': 'strong output'}[corner])
    plotstyle.thresholds(ax)
    v = next(s for s in summary if s['pad'] == pad)['verdict']
    ax.set_title(pad.replace('-', ' pin ') + ('   ' + v[0].lower() if v else ''), color=plotstyle.CRIT if v else plotstyle.TEXT)
    ax.set_ylim(-2.2, 7.2)
for j in range(len(pads), nrow * ncol):
    axs[j // ncol][j % ncol].axis('off')
for ax in axs[-1]:
    ax.set_xlabel('ns')
for r in range(nrow):
    axs[r][0].set_ylabel('V')
h, l = axs[0][0].get_legend_handles_labels()
fig.legend(h, l, loc='upper right', ncol=3)
fig.suptitle('Simulated clock at every pin from the rev A tracks (%s); oscillator output bracketed' % a.tag.replace('_', ' '), x=0.01, ha='left', fontsize=11, fontweight='bold')
fig.tight_layout(rect=(0, 0, 1, 0.965))
png = os.path.join(a.out, 'clock_%s.png' % a.tag)
fig.savefig(png, dpi=130)
print('wrote', png)
