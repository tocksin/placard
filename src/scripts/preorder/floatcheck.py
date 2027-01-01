"""floatcheck.py [--guide BRINGUP.md] : inputs with nothing driving them, at each step of a staged build.

A board that is built and tested a few chips at a time spends most of bring-up with some
drivers missing.  For each step (the chips named in the guide's "Step N" headings, all
resistors fitted, no cartridge) this lists every input of a fitted chip whose circuit has
no fitted driver: FLOATING if nothing holds it, or the resistor that holds it.  A floating
input is a bring-up fault waiting to happen; an input held only by one resistor tells the
guide that the resistor has to be in by that step.
"""
import re, sys, argparse, collections
import cfg
import system

DRIVERS = ('out', 'out3', 'io')


def steps_from_guide(path):
    out = []
    fitted = []
    for l in open(path, errors='replace'):
        m = re.match(r'#+\s*Step\s+(\d+)\s*:(.*)', l)
        if not m:
            continue
        refs = []
        for a, b in re.findall(r'\b([UX]\d+)(?:\s*-\s*[UX]?(\d+))?', m.group(2)):
            if b:
                refs += ['%s%d' % (a[0], i) for i in range(int(a[1:]), int(b) + 1)]
            else:
                refs.append(a)
        fitted = fitted + [r for r in refs if r not in fitted]
        out.append((int(m.group(1)), m.group(2).strip(), list(fitted)))
    return out


def check(S, fitted):
    rows = []
    for grp in S.groups():
        pins = [p for n in grp for p in S.pins[n]]
        rcv = [p for p in pins if p['kind'] and p['ref'] in fitted and p['role'] in ('in', 'io', 'clk', 'async')]
        if not rcv:
            continue
        drv = [p for p in pins if p['ref'] in fitted and p['role'] in DRIVERS]
        if drv:
            continue
        _, links, pulls = S.group_of(grp[0])
        held = sorted({ref for n in grp for pad, rail, r, ref in S.pulls.get(n, ())})
        rows.append((' + '.join(grp), sorted(p['pad'] for p in rcv), held, S.static_level(grp[0])))
    return rows


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--guide', default=cfg.BRINGUP)
    a = ap.parse_args()
    S = system.load(cart=False)
    prev = {}
    for num, title, fitted in steps_from_guide(a.guide):
        rows = check(S, set(fitted))
        now = {r[0]: r for r in rows}
        new = [r for k, r in now.items() if k not in prev]
        gone = [k for k in prev if k not in now]
        fl = [r for r in rows if not r[2] and not r[3]]
        print('Step %d (%s): %d chips fitted, %d input circuits without a driver, %d of them FLOATING' % (num, title[:50], len(fitted), len(rows), len(fl)))
        for r in new:
            if not r[2] and not r[3]:
                print('     FLOATING  %-34s read by %s' % (r[0][:34], ', '.join(r[1][:6])))
        for r in new:
            if r[2] or r[3]:
                print('     held by %-10s %-30s read by %s' % (','.join(r[2]) or 'a strap', r[0][:30], ', '.join(r[1][:5])))
        prev = now
