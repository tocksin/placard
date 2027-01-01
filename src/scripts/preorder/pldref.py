"""pldref.py : a plain cycle model of a programmed 22V10, straight from jed.py's product terms.
Used to make test vectors that check the VHDL chip model (vhdl/atf22v10c.vhd) reads the
fuse file the same way.  python3 pldref.py file.jed vectors.txt [n]"""
import sys, random
from jed import Jed, OLMC_PINS

IN_PINS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13]
ALL_PINS = IN_PINS + [14, 15, 16, 17, 18, 19, 20, 21, 22, 23]


class Pld:
    def __init__(self, path):
        self.j = Jed(path)
        self.q = {p: 0 for p in OLMC_PINS}
        self.isreg = {p: (c['s1'] == 0 and c['oe'] is not None) for p, c in self.j.cells.items()}
        self.has_reg = any(self.isreg.values())

    def lit(self, lev, p, v):
        x = lev[p]
        if p in self.isreg and self.isreg[p]:
            x = 1 - self.q[p]                      # the array sees /Q
        return x if v else 1 - x

    def term(self, lev, t):
        if t is None:
            return 0
        return int(all(self.lit(lev, p, v) for p, v in t))

    def sumof(self, lev, pin):
        return int(any(self.term(lev, t) for t in self.j.cells[pin]['terms']))

    def settle(self, ext):
        """ext: level applied from outside to every pin.  returns (levels at the pins, drive{pin: '0'/'1'/'Z'})"""
        lev = dict(ext)
        drive = {}
        for _ in range(40):
            changed = False
            for pin in OLMC_PINS:
                c = self.j.cells[pin]
                if c['oe'] is None:
                    drive[pin] = 'Z'
                    continue
                oe = self.term(lev, c['oe'])
                if self.isreg[pin]:
                    val = self.q[pin] if c['s0'] else 1 - self.q[pin]
                else:
                    s = self.sumof(lev, pin)
                    val = s if c['s0'] else 1 - s
                new = val if oe else ext[pin]
                drive[pin] = str(val) if oe else 'Z'
                if lev[pin] != new:
                    lev[pin] = new
                    changed = True
            if not changed:
                return lev, drive
        raise RuntimeError('combinatorial loop does not settle')

    def step(self, ext, clock=True):
        lev, drive = self.settle(ext)
        if self.j.ar and self.term(lev, self.j.ar):
            for p in self.q:
                self.q[p] = 0
            lev, drive = self.settle(ext)
        if clock and self.has_reg:
            nq = {}
            sp = self.term(lev, self.j.sp) if self.j.sp is not None else 0
            ar = self.term(lev, self.j.ar) if self.j.ar is not None else 0
            for p in OLMC_PINS:
                if self.isreg[p]:
                    nq[p] = 0 if ar else (1 if sp else self.sumof(lev, p))
            self.q.update(nq)
            lev, drive = self.settle(ext)
        return lev, drive


def vectors(path, out, n=400, seed=1):
    rnd = random.Random(seed)
    p = Pld(path)
    lines = []
    ext = {pin: 0 for pin in ALL_PINS}
    for i in range(n):
        for pin in ALL_PINS:
            if pin == 1 and p.has_reg:
                continue
            if rnd.random() < 0.35:
                ext[pin] = 1 - ext[pin]
        e2 = dict(ext)
        e2[1] = 0 if p.has_reg else ext[1]
        lev, drive = p.step(e2, clock=True)
        lines.append(''.join(str(e2[q]) for q in ALL_PINS) + ' ' + ''.join(drive[q] for q in (14, 15, 16, 17, 18, 19, 20, 21, 22, 23)))
    open(out, 'w').write(('R\n' if p.has_reg else 'C\n') + '\n'.join(lines) + '\n')
    return p


if __name__ == '__main__':
    vectors(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 400)
