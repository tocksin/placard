"""eqcheck.py : prove that a compiled JEDEC file and its CUPL source describe the same logic.

For every macrocell the pin level (or the next pin level, for a register), the output
enable, AR and SP are compared over every combination of the pins either side reads.
This is the self-check of jed.py's fuse map reading, and it also shows a stale or
mis-paired .jed.  Usage:  python3 eqcheck.py file.jed file.pld  [...pairs]
"""
import sys
import numpy as np
from jed import Jed, OLMC_PINS
from cupl import Cupl, evaluate


def check(jedpath, pldpath, verbose=True):
    j = Jed(jedpath)
    c = Cupl(pldpath)
    problems = []
    if j.checksum != j.checksum_file:
        problems.append('fuse checksum %s, file says %s' % (j.checksum, j.checksum_file))
    # pins read by either side
    used = set()
    for pin, cell in j.cells.items():
        for t in cell['terms'] + ([cell['oe']] if cell['oe'] else []):
            used |= {p for p, _ in t}
    for t in (j.ar, j.sp):
        if t:
            used |= {p for p, _ in t}

    def walk(e, acc):
        if e[0] == 'var':
            acc.add(c.pins[e[1]][0])
        elif e[0] == 'not':
            walk(e[1], acc)
        elif e[0] != 'const':
            walk(e[1], acc); walk(e[2], acc)
    exp = {k: c.expand(e) for k, e in c.eq.items()}
    for e in exp.values():
        walk(e, used)
    used = sorted(used)
    n = len(used)
    idx = np.arange(1 << n, dtype=np.uint32)
    L = {p: ((idx >> i) & 1).astype(np.uint8) for i, p in enumerate(used)}

    def jlit(p, v):
        lev = L[p]
        if p in j.cells and j.cells[p]['s1'] == 0 and j.cells[p]['oe'] is not None:
            q = lev if j.cells[p]['s0'] else 1 - lev
            lev = 1 - q            # the array sees /Q of a register
        return lev if v else 1 - lev

    def jterm(t):
        if t is None:
            return np.zeros(1 << n, np.uint8)
        r = np.ones(1 << n, np.uint8)
        for p, v in t:
            r &= jlit(p, v)
        return r

    def jsum(terms):
        r = np.zeros(1 << n, np.uint8)
        for t in terms:
            r |= jterm(t)
        return r

    def cval(name):
        p, pol = c.pins[name]
        return L[p] if pol else 1 - L[p]

    def cexpr(e):
        r = evaluate(e, cval)
        if isinstance(r, int):
            r = np.full(1 << n, r, np.uint8)
        return r

    rows = []
    for pin in OLMC_PINS:
        cell = j.cells[pin]
        name = c.pinname.get(pin)
        ceq = None
        kind = None
        if name is not None:
            if (name, 'D') in exp:
                ceq, kind = exp[(name, 'D')], 'reg'
            elif (name, '') in exp:
                ceq, kind = exp[(name, '')], 'comb'
        jdrives = cell['oe'] is not None
        if ceq is None:
            if jdrives:
                problems.append('pin %d drives in the JED but has no equation in the source' % pin)
            rows.append((pin, name or '-', 'input' if not jdrives else '?', 0))
            continue
        if not jdrives:
            problems.append('pin %d %s has an equation but never drives in the JED' % (pin, name))
            continue
        jkind = 'reg' if cell['s1'] == 0 else 'comb'
        if jkind != kind:
            problems.append('pin %d %s: %s in the JED, %s in the source' % (pin, name, jkind, kind))
        s = jsum(cell['terms'])
        jlev = s if cell['s0'] else 1 - s
        pol = c.pins[name][1]
        e = cexpr(ceq)
        clev = e if pol else 1 - e
        nd = int((jlev != clev).sum())
        if nd:
            problems.append('pin %d %s: logic differs in %d of %d input combinations' % (pin, name, nd, 1 << n))
        # output enable
        joe = jterm(cell['oe'])
        coe = cexpr(exp[(name, 'OE')]) if (name, 'OE') in exp else np.ones(1 << n, np.uint8)
        if int((joe != coe).sum()):
            problems.append('pin %d %s: output enable differs' % (pin, name))
        rows.append((pin, name, jkind + ('/hi' if cell['s0'] else '/lo'), len(cell['terms'])))
    for ext, t in (('AR', j.ar), ('SP', j.sp)):
        ce = [exp[k] for k in exp if k[1] == ext]
        jv = jterm(t)
        if ce:
            for e in ce:
                if int((jv != cexpr(e)).sum()):
                    problems.append('%s differs from the source' % ext)
                    break
        elif int(jv.sum()):
            problems.append('%s is used in the JED but not in the source' % ext)
    if verbose:
        print('%-28s %-14s rev %-3s checksum %s  %2d pins compared over 2^%d combinations: %s' % (
            jedpath.split('/')[-1], c.header.get('Name', '').strip(), j.header.get('Revision'), j.checksum, len(rows), n,
            'SAME' if not problems else 'DIFFERENT'))
        for p in problems:
            print('    ' + p)
    return problems, rows


if __name__ == '__main__':
    a = sys.argv[1:]
    bad = 0
    for k in range(0, len(a), 2):
        pr, _ = check(a[k], a[k + 1])
        bad += bool(pr)
    sys.exit(1 if bad else 0)
