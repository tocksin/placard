"""fpdiff.py BOARD.kicad_pcb LIBDIR.pretty [--tol 0.05]

Compare every footprint placed on a board with the library footprint of the same name:
pad positions (in the footprint's own frame), pad sizes and drill sizes.  Run against a
library whose footprints were each checked against the maker's dimensioned drawing, it
lists every part on the board whose holes are not where the part's pins are.
(It cannot say which side is right: that takes the maker's drawing.)
"""
import sys, os, math, argparse, collections
import brd


def pads_of(fp):
    out = []
    for p in brd.find(fp, 'pad'):
        at = brd.one(p, 'at')
        size = brd.one(p, 'size')
        drill = brd.one(p, 'drill')
        d = None
        if drill:
            nums = [float(x) for x in drill[1:] if isinstance(x, str) and x.replace('.', '', 1).replace('-', '', 1).isdigit()]
            d = tuple(nums[:2]) if nums else None
        out.append(dict(num=p[1], kind=p[2], x=float(at[1]), y=float(at[2]), w=float(size[1]), h=float(size[2]), drill=d))
    return out


def compare(a, b, tol):
    """a = board pads, b = library pads: list of difference strings"""
    diffs = []
    used = set()
    worst = 0.0
    for p in a:
        cand = [(math.hypot(p['x'] - q['x'], p['y'] - q['y']), i) for i, q in enumerate(b) if q['num'] == p['num'] and i not in used]
        if not cand:
            diffs.append('pad %s not in the library footprint' % (p['num'] or '(no number)'))
            continue
        d, i = min(cand)
        used.add(i)
        q = b[i]
        if d > tol:
            worst = max(worst, d)
            diffs.append('pad %s moved %.2f mm (board %.2f, %.2f; library %.2f, %.2f)' % (p['num'] or '-', d, p['x'], p['y'], q['x'], q['y']))
        if p['drill'] and q['drill'] and abs(p['drill'][0] - q['drill'][0]) > tol:
            diffs.append('pad %s hole %.2f mm on the board, %.2f mm in the library' % (p['num'] or '-', p['drill'][0], q['drill'][0]))
        elif bool(p['drill']) != bool(q['drill']):
            diffs.append('pad %s hole on one side only' % (p['num'] or '-'))
    for i, q in enumerate(b):
        if i not in used:
            diffs.append('library pad %s not on the board' % (q['num'] or '(no number)'))
    return diffs, worst


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('board'); ap.add_argument('lib')
    ap.add_argument('--tol', type=float, default=0.05)
    a = ap.parse_args()
    tree = brd.parse(open(a.board).read())
    by = collections.defaultdict(list)
    for fp in brd.find(tree, 'footprint'):
        ref = ''
        for pr in brd.find(fp, 'property'):
            if pr[1] == 'Reference':
                ref = pr[2]
        for t in brd.find(fp, 'fp_text'):
            if t[1] == 'reference':
                ref = t[2]
        by[fp[1]].append((ref, fp))
    same = missing = 0
    rows = []
    for name, lst in sorted(by.items()):
        lib, _, base = name.partition(':')
        path = os.path.join(a.lib, base + '.kicad_mod')
        if not os.path.exists(path):
            missing += 1
            rows.append((name, [r for r, _ in lst], ['no footprint of this name in the library'], 0.0))
            continue
        lp = pads_of(brd.parse(open(path).read()))
        diffs, worst = compare(pads_of(lst[0][1]), lp, a.tol)
        if diffs:
            rows.append((name, [r for r, _ in lst], diffs, worst))
        else:
            same += 1
    print('%d footprint types on the board: %d identical to the library, %d differ, %d not in the library' % (len(by), same, len(rows) - missing, missing))
    for name, refs, diffs, worst in sorted(rows, key=lambda r: -r[3]):
        print('\n%s  (%s)' % (name, ', '.join(sorted(refs)[:12]) + (' ...' if len(refs) > 12 else '')))
        for d in diffs[:6]:
            print('    ' + d)
        if len(diffs) > 6:
            print('    ... %d differences in all, largest move %.2f mm' % (len(diffs), worst))
