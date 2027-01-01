"""fpaudit.py BOARD.kicad_pcb [--all]

Where does each footprint on the board come from?  Reads only the board file.

For every footprint type it reads the description text and sorts it into one of:

  UNVERIFIED   the description itself says so (preliminary, unverified, "check the datasheet",
               "from photos", to do ...): somebody left a note that the drawing was never checked
  no source    no maker's part number, drawing number or link in the description
  generic      a standard pattern (DIP, axial, D-sub ...): fine for standard packages, but for a
               connector the numbers in its name must be compared with the drawing of the part bought
  has source   names a maker's part or links a drawing (still only as good as that comparison)

Connectors, switches, relays, sockets for modules and other odd shapes are listed first
(reference letters J, SW, K, F, X, TP, RN, LS, BT, and any U on a non-DIP footprint); --all lists everything.
Exit code 1 when any of those is UNVERIFIED or has no source, so it can gate an order.
"""
import sys, re, argparse, collections
import brd

WARN = re.compile(r'preliminar\w*|unverif\w*|not verified|check the data ?sheet|from photos?|to ?do\b|guess|estimat|approx', re.I)
LINK = re.compile(r'https?://|\.pdf\b', re.I)
GENERIC = re.compile(r'^(DIP-|R_Axial|C_Disc|CP_Radial|D_DO-|LED_D|PinHeader_|TO-92|DSUB-|MountingHole|NetTie|Oscillator_DIP|R_Array_SIP|TestPoint)', re.I)
ODD = re.compile(r'^(J|SW|K|F|X|TP|RN|LS|BT|JP)\d')


def footprints(tree):
    by = collections.OrderedDict()
    for fp in brd.find(tree, 'footprint'):
        ref, descr = '', ''
        for pr in brd.find(fp, 'property'):
            if pr[1] == 'Reference':
                ref = pr[2]
        for t in brd.find(fp, 'fp_text'):
            if t[1] == 'reference':
                ref = t[2]
        d = brd.one(fp, 'descr')
        if d:
            descr = d[1]
        by.setdefault(fp[1], dict(refs=[], descr=descr))['refs'].append(ref)
    return by


def classify(name, descr):
    base = name.split(':')[-1]
    if WARN.search(descr):
        return 'UNVERIFIED', WARN.search(descr).group(0)
    if GENERIC.search(base) or 'KiCad ' in descr and GENERIC.search(descr.split('KiCad ')[1].split(':')[-1]):
        return 'generic', ''
    if LINK.search(descr) or re.search(r'KiCad [A-Za-z_]+:', descr):
        return 'has source', ''
    return 'no source', ''


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('board')
    ap.add_argument('--all', action='store_true')
    a = ap.parse_args()
    by = footprints(brd.parse(open(a.board).read()))
    bad = 0
    rows = []
    for name, d in by.items():
        odd = any(ODD.match(r) for r in d['refs']) or (any(r.startswith('U') for r in d['refs']) and 'DIP-' not in name)
        if not odd and not a.all:
            continue
        kind, why = classify(name, d['descr'])
        rows.append((dict(UNVERIFIED=0).get(kind, 1 if kind == 'no source' else 2 if kind == 'generic' else 3), kind, why, name.split(':')[-1], d))
        if odd and kind in ('UNVERIFIED', 'no source'):
            bad += 1
    rows.sort(key=lambda r: (r[0], r[3]))
    print('%-11s %-52s %s' % ('source', 'footprint', 'parts'))
    for _, kind, why, base, d in rows:
        print('%-11s %-52s %s%s' % (kind, base[:52], ' '.join(sorted(d['refs'])[:8]), ('   ("%s")' % why) if why else ''))
    n = collections.Counter(r[1] for r in rows)
    print('\n%d footprint types listed: %s' % (len(rows), ', '.join('%d %s' % (v, k) for k, v in n.items())))
    if bad:
        print('%d type(s) must be compared with the maker\'s dimensioned drawing before the board is ordered.' % bad)
    sys.exit(1 if bad else 0)
