#!/usr/bin/env python3
"""pathreport.py : one table from the path sweep result files.

  python3 pathreport.py out_vhdl/pathsweep_s2.json [more.json ...] [--stage 2] [--json OUT]

For every kind of path (the "cls" that paths.py gives a capture) it prints the smallest
margin over all clock line-ups, per build and per timing mode.  Rows of runs that left the
emulator are marked with a star: after the first wrong value the later numbers in that run
describe a CPU that is doing something else.
"""
import argparse, json, collections, sys

MODES = [('ideal', 'ideal'), ('nom', 'typical'), ('range', 'worst case')]

def load(files, stage):
    rows = collections.defaultdict(lambda: [None, True, 0])   # (cls, build, mode) -> [worst, follows, n]
    builds = []
    for f in files:
        for e in json.load(open(f)):
            if e['stage'] != stage:
                continue
            if e['build'] not in builds:
                builds.append(e['build'])
            for r in e['rows']:
                cls = r['cls']
                if cls == 'video read':
                    # the pixel buffer's own data setup is the video read; the rest are the
                    # CPU registers being told to hold during that clock
                    cls = ('video read: data into the pixel buffer' if r['chip'] == 'U22' and r['check'] == 'setup'
                           else 'video read clock: register hold enables and state')
                k = (cls, e['build'], e['mode'])
                cur = rows[k]
                if cur[0] is None or r['slack'] < cur[0]:
                    cur[0] = r['slack']
                cur[1] = cur[1] and e['follows_emulator']
                cur[2] += 1
    return rows, builds

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='+')
    ap.add_argument('--stage', type=int, default=2)
    ap.add_argument('--json')
    ap.add_argument('--builds')
    a = ap.parse_args()
    rows, builds = load(a.files, a.stage)
    if a.builds:
        builds = a.builds.split(',')
    classes = sorted({k[0] for k in rows}, key=lambda c: min(v[0] for k, v in rows.items() if k[0] == c))
    out = []
    print('%-62s' % 'path' + ''.join('%-30s' % b for b in builds))
    print('%-62s' % '' + ''.join('%-30s' % 'ideal / typical / worst case' for b in builds))
    for c in classes:
        line = '%-62s' % c[:61]
        rec = {'path': c}
        for b in builds:
            cell = []
            for m, label in MODES:
                v = rows.get((c, b, m))
                if v is None or v[0] is None:
                    cell.append('   -  ')
                else:
                    cell.append('%+6.1f%s' % (v[0], '' if v[1] else '*'))
                    rec['%s %s' % (b, label)] = round(v[0], 1)
                    rec['%s %s follows' % (b, label)] = v[1]
            line += '%-30s' % ' '.join(cell)
        print(line)
        out.append(rec)
    if a.json:
        json.dump(out, open(a.json, 'w'), indent=1)

if __name__ == '__main__':
    main()


# ---- the short form: nine kinds of path, smallest margin of each -------------------------
GROUPS = [
    ('Add or subtract right after a video read', lambda c: c.startswith('add/sub result clock') and 'after a video read' in c),
    ('Register load or logic operation',         lambda c: c.startswith('load/logic op')),
    ('Opcode fetch',                             lambda c: c.startswith('opcode fetch')),
    ('Branch (program counter load)',            lambda c: c.startswith('branch')),
    ('Memory read into D',                       lambda c: c.startswith('memory read into D')),
    ('Operand fetch',                            lambda c: c.startswith('operand fetch')),
    ('Store to RAM',                             lambda c: c.startswith('store')),
    ('Add or subtract, not interrupted',         lambda c: c.startswith('add/sub') and not (c.startswith('add/sub result clock') and 'after a video read' in c)),
    ('Video read into the pixel buffer',         lambda c: c.startswith('video read: data')),
]

def grouped(files, stage, pick):
    """pick = {'ideal': build, 'nom': build, 'range': build}; returns [(group, ideal, typical, worst)]."""
    rows, _ = load(files, stage)
    out = []
    for name, test in GROUPS:
        vals = []
        for mode in ('ideal', 'nom', 'range'):
            v = [r[0] for (c, b, m), r in rows.items() if b == pick[mode] and m == mode and test(c) and r[0] is not None]
            vals.append(round(min(v), 1) if v else None)
        out.append((name, vals[0], vals[1], vals[2]))
    return out
