"""slack.py : worst-case setup slack at the real clock speed, from two slow-clock runs.

A path that misses its clock edge cannot be measured at full speed (the data is still
changing when the register looks).  So the same board is run with the oscillator slowed by
S ns per half period (same edge shapes), twice.  Every setup margin then grows by
0, 1 or 2 x S depending on whether the path spans no, half or a whole clock period, and the
margin at the real speed follows:   margin(0) = margin(S1) - slope * S1.

  python3 slack.py out_vhdl/RUN_s40 out_vhdl/RUN_s60 [--all]
"""
import sys, os
import simlog
import parts

PERIOD = 1e9 / parts.OSC['f']
SETUP = ('setup_pin', 'enable_setup', 'data_setup', 'addr_to_write_end', 'addr_setup', 'write_pulse', 'write_enable_time')


def stretch_of(run):
    g = open(os.path.join(run, 'gen.log')).read().split()
    return float(g[g.index('--stretch') + 1])


def table(run1, run2):
    s1, s2 = stretch_of(run1), stretch_of(run2)
    m1 = {(m['chip'], m['check'], m['obj'].split(' from')[0]): m for m in simlog.load(run1)[1]}
    m2 = {(m['chip'], m['check'], m['obj'].split(' from')[0]): m for m in simlog.load(run2)[1]}
    rows = []
    for k, a in m1.items():
        if k[1] not in SETUP or k not in m2:
            continue
        b = m2[k]
        slope = (b['margin'] - a['margin']) / (s2 - s1)
        slope_r = round(slope * 2) / 2.0
        clean = abs(slope - slope_r) < 0.02 and a['margin'] >= 0 and b['margin'] >= 0
        m0 = a['margin'] - slope_r * s1
        # the clock period at which this check would just pass with worst-case parts
        pmin = PERIOD - 2 * m0 / slope_r if slope_r > 0 else None
        rows.append(dict(chip=k[0], check=k[1], obj=k[2], frm=a['obj'].split(' from ')[-1] if ' from ' in a['obj'] else '',
                         slope=slope_r, clean=clean, slack=m0, pmin=pmin, m1=a['margin'], m2=b['margin']))
    return sorted(rows, key=lambda r: r['slack'])


if __name__ == '__main__':
    rows = table(sys.argv[1], sys.argv[2])
    print('%-9s %-18s %-8s %-8s %9s %6s %9s %s' % ('chip', 'check', 'pin', 'from', 'slack ns', 'spans', 'passes at', ''))
    for r in rows:
        if r['slack'] > 8 and '--all' not in sys.argv:
            continue
        print('%-9s %-18s %-8s %-8s %9.2f %6.1f %9s %s' % (r['chip'], r['check'], r['obj'], r['frm'], r['slack'], r['slope'] / 2.0,
              ('%.1f MHz' % (1e3 / r['pmin'])) if r['pmin'] else '-', '' if r['clean'] else '(not clean: %.2f / %.2f)' % (r['m1'], r['m2'])))
