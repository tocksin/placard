"""paths.py : setup slack of every register input, sorted by what the board was doing.

  python3 paths.py RUN                    one run at the real clock (ideal or typical parts): margins as measured
  python3 paths.py RUN_sA RUN_sB          two slow-clock runs (range mode): worst-case slack at the real clock

Every setup-type measurement the models make is in events.log.  Each is tied to the clock
edge that captures it and to what that clock cycle was (video read, fetch, operand fetch,
memory read, which kind of execute clock, and whether the cycle before was a video read).
With two slow-clock runs the same event is found in both and its margin at the real clock
follows from the two:  margin(0) = margin(A) - slope * A, slope = how many half periods the
path spans.  Limit: if two paths of different length end on one pin in the same cycle, the
shorter-span one is the one measured at a slow clock.
"""
import sys, os, bisect, collections
import vcd, parts

PERIOD = 1e9 / parts.OSC['f']
IRQ = (14, 15, 16, 17, 18, 19, 20, 21)
UNIT = {'fs': 1e-6, 'ps': 1e-3, 'ns': 1.0, 'us': 1e3}


def tval(s):
    a, u = s.split()
    return float(a) * UNIT[u]


def stretch_of(run):
    g = open(os.path.join(run, 'gen.log')).read().split()
    return float(g[g.index('--stretch') + 1]) if '--stretch' in g else 0.0


class Sampler:
    def __init__(self, tr):
        self.t = [x[0] for x in tr]
        self.v = [x[1] for x in tr]

    def at(self, t):
        i = bisect.bisect_right(self.t, t) - 1
        return self.v[i] if i >= 0 else 'U'


def cycles(run):
    """one entry per rising clock edge (at the State PLD): what the cycle ENDING at that edge was"""
    names = ['n_u1_1', 'd_u1_18', 'd_u1_15', 'd_u15_19', 'd_u2_19', 'd_u2_18'] + ['d_u17_%d' % p for p in IRQ]
    tr = {k: Sampler(v) for k, v in vcd.load(os.path.join(run, 'board.vcd'), names).items()}
    edges = []
    prev = 'U'
    for t, v in zip(tr['n_u1_1'].t, tr['n_u1_1'].v):
        if prev == '0' and v != '0':
            edges.append(t)
        if v in '01':
            prev = v
        elif prev == '0':
            prev = 'x'
    out = []
    pe_prev = '0'
    for k, t in enumerate(edges):
        ts = t - 6.0
        q0, nq1 = tr['d_u1_18'].at(ts), tr['d_u1_15'].at(ts)
        pe, stall, done = tr['d_u15_19'].at(ts), tr['d_u2_19'].at(ts), tr['d_u2_18'].at(ts)
        bits = ''.join(tr['d_u17_%d' % p].at(ts) for p in reversed(IRQ))
        ir = int(bits, 2) if set(bits) <= set('01') else None
        if pe == '1':
            cls = 'video read'
        elif 'X' in (q0, nq1, pe) or ir is None:
            cls = 'unknown'
        else:
            st = {('0', '1'): 'FETCH', ('1', '1'): 'LIMM', ('0', '0'): 'LMEM', ('1', '0'): 'EXEC'}[(q0, nq1)]
            a, m, s = ir >> 5, (ir >> 2) & 7, ir & 3
            if st == 'FETCH':
                cls = 'opcode fetch'
            elif st == 'LIMM':
                cls = 'operand fetch'
            elif st == 'LMEM':
                cls = 'memory read into D'
            elif a == 7:
                cls = 'branch: PC load'
            elif a in (4, 5) and m <= 4:
                cls = 'add/sub wait clock' if stall == '1' else 'add/sub result clock'
            elif m >= 5:
                cls = 'store'
            else:
                cls = 'load/logic op into a register'
            if st == 'EXEC' and a != 7:
                cls += ', source %s' % ('AC' if s >= 2 else 'D')
            if pe_prev == '1':
                cls += ' (after a video read)'
        out.append(dict(k=k, t=t, cls=cls, ir=ir))
        pe_prev = pe
    return out


def events(run, cyc):
    """{(cycle, chip, check, obj): margin}"""
    et = [c['t'] for c in cyc]
    out = {}
    frm = {}
    for l in open(os.path.join(run, 'events.log')):
        f = l.rstrip('\n').split('|')
        if f[0] != 'E':
            continue
        t, chip, check, obj, margin, need = tval(f[1]), f[2], f[3], f[4], tval(f[5]), tval(f[6])
        te = t if margin + need >= -1e-6 else t + margin + need
        i = bisect.bisect_left(et, te)
        k = min((j for j in (i - 1, i) if 0 <= j < len(et)), key=lambda j: abs(et[j] - te))
        o = obj.split(' from ')[0]
        key = (k, chip, check, o)
        if key not in out or margin < out[key]:
            out[key] = margin
            frm[key] = obj.split(' from ')[1] if ' from ' in obj else ''
    return out, frm


def single(run):
    cyc = cycles(run)
    ev, frm = events(run, cyc)
    rows = []
    for (k, chip, check, o), m in ev.items():
        rows.append(dict(cls=cyc[k]['cls'], chip=chip, check=check, obj=o, frm=frm[(k, chip, check, o)], slack=m, span=None, t=cyc[k]['t'], clean=True))
    return rows


def paired(run1, run2):
    s1, s2 = stretch_of(run1), stretch_of(run2)
    c1, c2 = cycles(run1), cycles(run2)
    e1, f1 = events(run1, c1)
    e2, _ = events(run2, c2)
    rows = []
    for key, m1 in e1.items():
        if key not in e2:
            continue
        k, chip, check, o = key
        if k >= len(c2) or c1[k]['cls'] != c2[k]['cls']:
            continue
        slope = (e2[key] - m1) / (s2 - s1)
        sr = round(slope)
        rows.append(dict(cls=c1[k]['cls'], chip=chip, check=check, obj=o, frm=f1[key], slack=m1 - sr * s1, span=sr / 2.0, t=c1[k]['t'],
                         clean=abs(slope - sr) < 0.03))
    return rows


def summarize(rows, limit=None):
    best = {}
    for r in rows:
        key = (r['cls'], r['chip'], r['check'])
        if key not in best or r['slack'] < best[key]['slack']:
            best[key] = r
    n = collections.Counter((r['cls'], r['chip'], r['check']) for r in rows)
    out = sorted(best.values(), key=lambda r: r['slack'])
    for r in out:
        r['n'] = n[(r['cls'], r['chip'], r['check'])]
    return [r for r in out if limit is None or r['slack'] <= limit]


def show(rows, limit):
    print('%-52s %-5s %-18s %-7s %-7s %9s %6s %10s %5s' % ('what the clock cycle was', 'chip', 'check', 'pin', 'from', 'slack ns', 'spans', 'passes at', 'seen'))
    for r in summarize(rows, limit):
        pm = ''
        if r['span']:
            p = PERIOD - r['slack'] / r['span']
            pm = '%.1f MHz' % (1e3 / p)
        print('%-52s %-5s %-18s %-7s %-7s %9.2f %6s %10s %5d %s' % (r['cls'][:52], r['chip'], r['check'], r['obj'], r['frm'], r['slack'],
              ('%.1f' % r['span']) if r['span'] is not None else '', pm, r['n'], '' if r['clean'] else '(slope not whole)'))


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    limit = None if '--all' in sys.argv else 8.0
    rows = paired(args[0], args[1]) if len(args) > 1 else single(args[0])
    show(rows, limit)
