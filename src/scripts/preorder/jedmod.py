"""jedmod.py IN.jed OUT.jed --pin N --drop "9=1,18=0" [--note text]

Write a copy of a 22V10 fuse file with one product term of one macrocell taken out
(every fuse of that row put back in, which makes the row never true).  For "what if"
simulation runs only: the result is NOT a release file and has never been through WinCUPL.
--drop gives the term to remove as the literals jed.py prints for it.
"""
import argparse, datetime
import jed


def row_of(j, pin, want):
    a = 44
    for p, nt in zip(jed.OLMC_PINS, jed.NTERMS):
        a += 44                      # output enable row
        for _ in range(nt):
            if p == pin and j._term(a) == want:
                return a
            a += 44
    return None


def write(j, path, note):
    f = j.f
    s = 0
    for i in range(0, j.qf, 8):
        s += sum(1 << b for b in range(8) if i + b < j.qf and f[i + b])
    body = ['\x02', 'WHAT-IF COPY, simulation only, not compiled by WinCUPL: ' + note,
            'made by jedmod.py from ' + j.path.split('/')[-1] + ' on ' + datetime.date.today().isoformat(),
            'Device          g22v10', '*QP24 ', '*QF%d ' % j.qf, '*G0 ', '*F0 ']
    for a in range(0, j.qf, 32):
        bits = f[a:a + 32]
        if any(bits):
            body.append('*L%05d %s' % (a, ''.join(map(str, bits))))
    body.append('*C%04X' % (s & 0xFFFF))
    txt = '\r\n'.join(body) + '\r\n*\x03'
    txt += '%04X' % (sum(txt.encode('latin-1')) & 0xFFFF)
    open(path, 'w', newline='').write(txt)
    return '%04X' % (s & 0xFFFF)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--pin', type=int, required=True)
    ap.add_argument('--drop', required=True)
    ap.add_argument('--note', default='')
    a = ap.parse_args()
    j = jed.Jed(a.src)
    want = tuple(sorted((int(x.split('=')[0]), int(x.split('=')[1])) for x in a.drop.split(',')))
    r = row_of(j, a.pin, want)
    assert r is not None, 'no such term on pin %d: %s' % (a.pin, want)
    for i in range(44):
        j.f[r + i] = 0
    c = write(j, a.dst, a.note or 'pin %d term %s removed' % (a.pin, a.drop))
    k = jed.Jed(a.dst)
    assert want not in k.cells[a.pin]['terms'] and k.checksum == c
    print('%s: row at fuse %d removed, fuse checksum %s (was %s)' % (a.dst, r, c, j.checksum_file))
    for t in k.cells[a.pin]['terms']:
        print('   pin %d term left: %s' % (a.pin, t))
