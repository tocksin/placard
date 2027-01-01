"""cpustate.py RUN [t_ns] : AC, X, Y, D, PC, instruction register and map register at the end of a run
(or at a given time), read from the waveform dump.  'X' in a value = a bit the run lost track of."""
import sys, vcd
Q377 = (2, 5, 6, 9, 12, 15, 16, 19)
PCQ = (15, 22, 21, 16, 20, 17, 19, 18)
IRQ = (14, 15, 16, 17, 18, 19, 20, 21)
REG = {'AC': ('U19', Q377), 'X': ('U20', Q377), 'Y': ('U21', Q377), 'D': ('U18', Q377), 'PCL': ('U3', PCQ), 'PCH': ('U4', PCQ),
       'IR': ('U17', IRQ), 'MAP': ('U25', Q377)}


def state(run, t=None):
    names = ['d_%s_%d' % (u, p) for u, ps in REG.values() for p in ps]
    tr = vcd.load(run + '/board.vcd', names)
    if t is None:
        t = max(x[-1][0] for x in tr.values() if x)
    out = {}
    for k, (u, ps) in REG.items():
        bits = ''.join(vcd.at(tr['d_%s_%d' % (u.lower(), p)], t) for p in reversed(ps))
        out[k] = ('%02X' % int(bits, 2)) if set(bits) <= set('01') else bits
    return out


if __name__ == '__main__':
    print(state(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else None))
