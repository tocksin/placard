"""flipcheck.py BOARD.kicad_pcb [REF ...] [--tol 0.15] [--all]

Can a part, or a plug-on board, physically go in more than one way?

For each footprint it takes the holes (plated and unplated, with their sizes) and tries the
moves a person can make by mistake:

  turned end for end    the part rotated half a turn, same face up
  other face            the part fitted from the other side of the board, or a plug-on board
                        turned over (the hole pattern mirrored along or across its length)

A move "fits" when every hole lands on a hole of the same size.  If it fits and pins land on
different nets, the part can be fitted wrongly and nothing mechanical stops it.  The script
lists which pins trade places and how many nets change, so a key (an off-center peg, a blocked
position) or marks on both faces can be added before ordering.

With no REF it checks connectors, switches, relays and similar (J, SW, K, X, F, RN, JP);
standard chip packages are left out unless --all (their guard is the pin 1 mark).
Exit code 1 when anything can be fitted wrongly.
"""
import sys, math, argparse, collections, re
import brd

MOVES = [
    ('turned end for end (same face up)', lambda x, y: (-x, -y)),
    ('other face, mirrored across its length', lambda x, y: (-x, y)),
    ('other face, mirrored along its length', lambda x, y: (x, -y)),
]
ODD = re.compile(r'^(J|SW|K|X|F|RN|JP|LS|BT)\d')


def check(pads, tol):
    """pads: list of dict(num, lx, ly, drill, netname).  Returns list of (move name, swaps, nets changed)."""
    holes = [p for p in pads if p['drill'] > 0]
    if len(holes) < 2:
        return []
    xs = [p['lx'] for p in holes]; ys = [p['ly'] for p in holes]
    cx = (min(xs) + max(xs)) / 2.0; cy = (min(ys) + max(ys)) / 2.0
    res = []
    for name, f in MOVES:
        used = set(); pairs = []; ok = True
        for p in holes:
            tx, ty = f(p['lx'] - cx, p['ly'] - cy)
            best = None
            for i, q in enumerate(holes):
                if i in used:
                    continue
                d = math.hypot(q['lx'] - cx - tx, q['ly'] - cy - ty)
                if d <= tol and abs(q['drill'] - p['drill']) <= 0.11 and (best is None or d < best[0]):
                    best = (d, i)
            if best is None:
                ok = False
                break
            used.add(best[1])
            pairs.append((p, holes[best[1]]))
        if not ok:
            continue
        moved = [(p, q) for p, q in pairs if p is not q]
        changed = [(p, q) for p, q in moved if p['netname'] != q['netname']]
        if changed:
            res.append((name, moved, changed))
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('board')
    ap.add_argument('refs', nargs='*')
    ap.add_argument('--tol', type=float, default=0.15, help='how far off a hole may be and the pin still goes in, mm')
    ap.add_argument('--all', action='store_true')
    a = ap.parse_args()
    b = brd.Board(a.board)
    by = collections.defaultdict(list)
    for p in b.pads:
        by[p['ref']].append(p)
    bad = 0
    seen = {}
    for ref in sorted(by, key=lambda r: (re.sub(r'\d+', '', r), int(re.sub(r'\D', '', r) or 0))):
        if a.refs and ref not in a.refs:
            continue
        if not a.refs and not a.all and not ODD.match(ref):
            continue
        res = check(by[ref], a.tol)
        if not res:
            continue
        lib = b.fps[ref]['lib'].split(':')[-1]
        if lib in seen and not a.refs:
            seen[lib].append(ref)
            continue
        seen[lib] = [ref]
        bad += 1
        print('%s  %s  (%d holes)' % (ref, lib, sum(1 for p in by[ref] if p['drill'] > 0)))
        for name, moved, changed in res:
            ex = ', '.join('%s<>%s' % (p['num'] or '-', q['num'] or '-') for p, q in changed[:6])
            print('    FITS %s: %d pins land on another pin\'s hole, %d of them on a different net (%s%s)'
                  % (name, len(moved), len(changed), ex, ' ...' if len(changed) > 6 else ''))
    for lib, refs in seen.items():
        if len(refs) > 1:
            print('same footprint, same result: %s' % ' '.join(refs))
    if not bad:
        print('no part in the list fits more than one way')
    sys.exit(1 if bad else 0)
