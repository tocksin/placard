"""simlog.py : read the logs of one timing-simulation run.

  python3 simlog.py out_vhdl/NAME            table of violations (grouped) and smallest margins
"""
import os, sys, collections

FS = 1e-6      # fs -> ns


def t_ns(s):
    return float(s.split()[0]) * FS


def load(run):
    V, M = [], []
    p = os.path.join(run, 'violations.log')
    if os.path.exists(p):
        for l in open(p, errors='replace'):
            f = l.rstrip('\n').split('|')
            if f[0] == 'V' and len(f) >= 7:
                V.append(dict(t=t_ns(f[1]), chip=f[2], check=f[3], obj=f[4], slack=t_ns(f[5]), detail='|'.join(f[6:])))
    p = os.path.join(run, 'margins.log')
    if os.path.exists(p):
        for l in open(p, errors='replace'):
            f = l.rstrip('\n').split('|')
            if f[0] == 'M' and len(f) >= 7:
                M.append(dict(chip=f[1], check=f[2], obj=f[3], margin=t_ns(f[4]), t=t_ns(f[5]), bad=int(f[6])))
    return V, M


def grouped(V):
    g = collections.OrderedDict()
    for v in V:
        k = (v['chip'], v['check'], v['obj'])
        e = g.setdefault(k, dict(n=0, worst=0.0, first=v['t'], detail=v['detail'], tworst=v['t']))
        e['n'] += 1
        if v['slack'] < e['worst']:
            e['worst'], e['detail'], e['tworst'] = v['slack'], v['detail'], v['t']
    return g


def report(run, limit=60, show_margins=True, overlap=False):
    V, M = load(run)
    g = grouped([v for v in V if overlap or v['check'] != 'bus_overlap'])
    print('== %s: %d violation lines, %d distinct (chip, check, pin)' % (os.path.basename(run.rstrip('/')), len(V), len(g)))
    for (chip, check, obj), e in sorted(g.items(), key=lambda kv: kv[1]['worst'])[:limit]:
        print('  %-8s %-18s %-7s worst %7.2f ns  x%-4d first %9.1f ns  %s' % (chip, check, obj, e['worst'], e['n'], e['first'], e['detail'][:150]))
    if show_margins:
        print('-- smallest margins (one line per chip and check)')
        for m in sorted(M, key=lambda m: m['margin']):
            if m['check'] in ('bus_overlap', 'bus_fight'):
                continue
            print('  %-8s %-18s %-7s %8.2f ns  at %9.1f ns  violations %d' % (m['chip'], m['check'], m['obj'], m['margin'], m['t'], m['bad']))
    ov = [m for m in M if m['check'] in ('bus_overlap', 'bus_fight')]
    if ov:
        print('-- bus hand-overs where two outputs may drive at once: %d pairs' % len([m for m in ov if m['check'] == 'bus_overlap']))
        for m in sorted(ov, key=lambda m: m['margin'])[:24]:
            print('  %-11s %-46s longest %6.2f ns  x%d' % (m['check'], m['obj'], -m['margin'], m['bad']))


if __name__ == '__main__':
    report(sys.argv[1], overlap='--overlap' in sys.argv)
