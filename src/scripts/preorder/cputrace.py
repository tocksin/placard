"""cputrace.py RUN : the CPU's registers each time the instruction register loads (from the waveform dump)"""
import sys, vcd, cpustate
run = sys.argv[1]
names = ['d_%s_%d' % (u, p) for u, ps in cpustate.REG.values() for p in ps] + ['d_u1_18', 'd_u1_15', 'd_u2_20', 'd_u15_19']
tr = vcd.load(run + '/board.vcd', names)
def val(k, t):
    u, ps = cpustate.REG[k]
    bits = ''.join(vcd.at(tr['d_%s_%d' % (u.lower(), p)], t) for p in reversed(ps))
    return ('%02X' % int(bits, 2)) if set(bits) <= set('01') else bits
# times when IR changes
ts = sorted({t for p in cpustate.IRQ for t, v in tr['d_u17_%d' % p] if v in '01'})
last = None
out = []
for t in ts:
    t2 = t + 30.0
    row = (val('PCH', t2) + val('PCL', t2), val('IR', t2))
    if row != last:
        out.append('%9.1f  PC %s IR %s  AC %s X %s Y %s D %s MAP %s  carry %s' % (t, row[0], row[1], val('AC', t2), val('X', t2), val('Y', t2), val('D', t2), val('MAP', t2), vcd.at(tr['d_u2_20'], t2)))
        last = row
print('\n'.join(out[:int(sys.argv[2]) if len(sys.argv) > 2 else 200]))
