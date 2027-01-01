"""jed.py : read a 22V10 JEDEC fuse file (WinCUPL, device g22v10, QF5892) into product terms.

Fuse map (checked against MAME src/tools/jedutil.cpp, tables gal22v10pinfuserows /
gal22v10pinfusecolumns / config_gal22v10_pins, read 2027-01-01, and proved here by
checking every compiled file against the hand-written VHDL model of the same PLD,
see eqcheck.py):

  44 columns per row, a true/complement pair for each array input, in this pin order:
      1, 23, 2, 22, 3, 21, 4, 20, 5, 19, 6, 18, 7, 17, 8, 16, 9, 15, 10, 14, 11, 13
  even column = "pin high" literal, odd column = "pin low" literal.  Fuse 0 = literal
  in the product, fuse 1 = literal removed.  A row with both literals of one input
  still in is never true (the blank state); a row with every fuse 1 is always true.
  row 0                    asynchronous reset (AR) for all registers
  then, for pins 23, 22, 21, 20, 19, 18, 17, 16, 15, 14:
      one output enable row, then 8, 10, 12, 14, 16, 16, 14, 12, 10, 8 product terms
  last row (fuse 5764)     synchronous preset (SP)
  5808 + 2k   S0 of the k-th macrocell (pin 23 first): 0 = active low, 1 = active high
  5809 + 2k   S1: 0 = registered, 1 = combinatorial
  5828..5891  user signature

Macrocell (Atmel ATF22V10C data sheet 0735, "functional logic diagram"):
  registered:     Q <= OR(terms) on the rising clock (pin 1); AR forces Q = 0, SP sets Q = 1
                  at the clock.  The array sees the register, not the pin.
  combinatorial:  the array sees the pin itself (so a disabled output is an input).
  pin = sum (or Q) when S0 = 1, its complement when S0 = 0.
  In this file the array literal of a macrocell pin always means "the level that the pin
  would show": proved by eqcheck.py for active-high registered outputs (SYNC H0 = !H0).
"""
import re

COLPINS = [1, 23, 2, 22, 3, 21, 4, 20, 5, 19, 6, 18, 7, 17, 8, 16, 9, 15, 10, 14, 11, 13]
OLMC_PINS = [23, 22, 21, 20, 19, 18, 17, 16, 15, 14]
NTERMS = [8, 10, 12, 14, 16, 16, 14, 12, 10, 8]
INPUT_PINS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13]


class Jed:
    def __init__(self, path):
        self.path = path
        txt = open(path, errors='replace').read()
        self.header = {}
        for k in ('Name', 'Partno', 'Revision', 'Date', 'Device', 'Created'):
            m = re.search(r'^%s\s+(.*)$' % k, txt, re.M)
            self.header[k] = m.group(1).strip() if m else ''
        body = txt[txt.index('*'):]
        qf = int(re.search(r'\*\s*QF(\d+)', body).group(1))
        fdef = re.search(r'\*\s*F([01])', body)
        f = [int(fdef.group(1)) if fdef else 0] * qf
        for m in re.finditer(r'\*\s*L(\d+)\s+([01\s]+)', body):
            a = int(m.group(1))
            bits = re.sub(r'\s', '', m.group(2))
            for i, ch in enumerate(bits):
                f[a + i] = int(ch)
        self.qf = qf
        self.f = f
        m = re.search(r'\*\s*C([0-9A-Fa-f]{4})', body)
        self.checksum_file = m.group(1).upper() if m else None
        s = 0
        for i in range(0, qf, 8):
            byte = 0
            for b in range(8):
                if i + b < qf and f[i + b]:
                    byte |= 1 << b
            s += byte
        self.checksum = '%04X' % (s & 0xFFFF)
        # rows
        self.ar = self._term(0)
        self.sp = self._term(5764)
        self.cells = {}
        row = 44
        for k, (pin, nt) in enumerate(zip(OLMC_PINS, NTERMS)):
            oe = self._term(row)
            row += 44
            terms = []
            for _ in range(nt):
                t = self._term(row)
                row += 44
                if t is not None:
                    terms.append(t)
            self.cells[pin] = dict(pin=pin, s0=f[5808 + 2 * k], s1=f[5809 + 2 * k], oe=oe, terms=terms, nterms=nt)
        assert row == 5764

    def _term(self, a):
        """None = never true; else a sorted tuple of (pin, level)."""
        lits = []
        for c in range(22):
            t, n = self.f[a + 2 * c], self.f[a + 2 * c + 1]
            if t == 0 and n == 0:
                return None
            if t == 0:
                lits.append((COLPINS[c], 1))
            elif n == 0:
                lits.append((COLPINS[c], 0))
        return tuple(sorted(lits))

    # ---- facts used by the checks
    def registered(self, pin):
        return self.cells[pin]['s1'] == 0

    def is_output(self, pin):
        """pin can drive: its output enable row is not 'never'."""
        return self.cells[pin]['oe'] is not None

    def oe_always(self, pin):
        return self.cells[pin]['oe'] == ()

    def used(self, pin):
        c = self.cells[pin]
        return c['oe'] is not None and (len(c['terms']) > 0 or True)

    def array_inputs(self, terms):
        s = set()
        for t in terms:
            if t:
                s |= {p for p, _ in t}
        return s

    def inputs_of(self, pin):
        """pins that the data (sum) of this macrocell reads."""
        return self.array_inputs(self.cells[pin]['terms'])

    def reg_data_inputs(self):
        """pins read by any registered macrocell's D (incl. SP); these have setup/hold to pin 1."""
        s = set()
        for pin, c in self.cells.items():
            if c['s1'] == 0 and c['oe'] is not None:
                s |= self.array_inputs(c['terms'])
        if self.sp:
            s |= {p for p, _ in self.sp}
        return s

    def has_registers(self):
        return any(c['s1'] == 0 and c['oe'] is not None and c['terms'] for c in self.cells.values()) or \
            any(c['s1'] == 0 and c['oe'] is not None for c in self.cells.values())

    def eq_text(self, names=None):
        nm = lambda p: (names or {}).get(p, 'p%d' % p)
        def term(t):
            if t is None: return "'0'"
            if t == (): return "'1'"
            return ' & '.join(('' if v else '!') + nm(p) for p, v in t)
        out = []
        out.append('AR = ' + term(self.ar))
        out.append('SP = ' + term(self.sp))
        for pin in OLMC_PINS:
            c = self.cells[pin]
            kind = ('reg' if c['s1'] == 0 else 'comb') + ('/hi' if c['s0'] else '/lo')
            out.append('pin %d %s [%s] oe=%s  (%d of %d terms)' % (pin, nm(pin), kind, term(c['oe']), len(c['terms']), c['nterms']))
            for t in c['terms']:
                out.append('      # ' + term(t))
        return '\n'.join(out)


if __name__ == '__main__':
    import sys
    j = Jed(sys.argv[1])
    print(j.header, 'QF', j.qf, 'checksum file', j.checksum_file, 'calc', j.checksum)
    print(j.eq_text())
