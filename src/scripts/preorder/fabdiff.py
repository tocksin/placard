"""fabdiff.py OLD.kicad_pcb NEW.kicad_pcb : what changed on each layer between two versions of a board.

Counts, per layer: tracks, vias, pads, pours, drawn lines/shapes and TEXT items (board text
and visible footprint text).  A design rule check does not notice something that is
missing, so before fab files go out every difference in this table should be one that was
meant.  A count that drops, above all a text count that drops to 0, is flagged.
"""
import sys, collections
import brd


def count(path):
    t = brd.parse(open(path).read())
    c = collections.Counter()

    def layer_of(n):
        l = brd.one(n, 'layer')
        return l[1] if l else '?'
    for n in t:
        if not isinstance(n, list) or not n:
            continue
        k = n[0]
        if k == 'segment' or k == 'arc':
            c[(layer_of(n), 'tracks')] += 1
        elif k == 'via':
            c[('all copper', 'vias')] += 1
        elif k == 'zone':
            ls = brd.one(n, 'layers') or brd.one(n, 'layer')
            for l in (ls[1:] if ls else ['?']):
                c[(l, 'pours')] += 1
        elif k == 'gr_text':
            c[(layer_of(n), 'text')] += 1
        elif k.startswith('gr_'):
            c[(layer_of(n), 'lines and shapes')] += 1
        elif k == 'footprint':
            for p in brd.find(n, 'pad'):
                c[('all copper', 'pads')] += 1
            for f in n:
                if isinstance(f, list) and f and f[0] in ('fp_text', 'property') and 'hide' not in str(f):
                    if f[0] == 'fp_text' or brd.one(f, 'layer'):
                        c[(layer_of(f), 'text')] += 1
                elif isinstance(f, list) and f and f[0].startswith('fp_') and f[0] != 'fp_text':
                    c[(layer_of(f), 'lines and shapes')] += 1
    return c


if __name__ == '__main__':
    a, b = count(sys.argv[1]), count(sys.argv[2])
    flags = 0
    print('%-14s %-18s %6s %6s' % ('layer', 'what', 'old', 'new'))
    for k in sorted(set(a) | set(b)):
        if a[k] == b[k] and '--all' not in sys.argv:
            continue
        note = ''
        if b[k] < a[k]:
            note = '  <-- fewer' + (': ALL GONE' if b[k] == 0 else '')
            flags += 1
        print('%-14s %-18s %6d %6d%s' % (k[0], k[1], a[k], b[k], note))
    print('%d count(s) dropped' % flags)
    sys.exit(1 if flags else 0)
