"""trace.py RUN t0 t1 sig [sig ...] : print the changes of some signals of a run in a time window"""
import sys, vcd
run, t0, t1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
names = sys.argv[4:]
tr = vcd.load(run + '/board.vcd', names, t1=t1 + 1)
for n in names:
    ch = tr.get(n.lower(), [])
    before = vcd.at(ch, t0)
    print('%-12s %s | %s' % (n, before, ' '.join('%s@%.1f' % (v, t) for t, v in ch if t0 <= t <= t1)))
