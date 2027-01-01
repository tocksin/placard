"""cpucmp.py RUN [--prog image.txt] [--all] : compare the board simulation with the emulator, instruction by instruction.

The emulator (the project's placard_sim.py, ALU as built) gives the registers before each
instruction and the list of memory writes.  The board run gives the same from its waveform
dump (registers sampled just before each clock edge that loads the instruction register)
and from writes.log (every byte a RAM took in).  The first difference is where the board,
with the delays of that run, stops doing what the logic says.
"""
import sys, os, argparse
import cfg
import vcd

REVA = cfg.REVA
sys.path.insert(0, os.path.join(REVA, 'src', 'scripts'))

Q377 = (2, 5, 6, 9, 12, 15, 16, 19)
PCQ = (15, 22, 21, 16, 20, 17, 19, 18)
IRQ = (14, 15, 16, 17, 18, 19, 20, 21)
REG = {'ac': ('u19', Q377), 'x': ('u20', Q377), 'y': ('u21', Q377), 'd': ('u18', Q377), 'pcl': ('u3', PCQ), 'pch': ('u4', PCQ),
       'ir': ('u17', IRQ), 'map': ('u25', Q377)}


class LogMem(bytearray):
    def __setitem__(self, k, v):
        self.log.append((k, v))
        bytearray.__setitem__(self, k, v)


def emu_trace(image, max_steps=2000):
    import placard_sim as ps
    rom = {i: int(l) for i, l in enumerate(open(image).read().split())}
    cpu = ps.Cpu({}, hw_alu=True, rom=rom)
    m = LogMem(cpu.mem)
    m.log = []
    cpu.mem = m
    rows = []
    for _ in range(max_steps):
        pc = cpu.pc
        rows.append(dict(pc=pc, opc=cpu.read(pc), ac=cpu.ac, x=cpu.x, y=cpu.y, c=int(bool(cpu.c)), map=cpu.map))
        here = cpu.step()
        if cpu.pc == here and ps.m_is_branch(cpu.read(here)):
            rows.append(dict(pc=cpu.pc, opc=cpu.read(cpu.pc), ac=cpu.ac, x=cpu.x, y=cpu.y, c=int(bool(cpu.c)), map=cpu.map))
            break
    return rows, m.log


def sim_trace(run):
    names = ['d_%s_%d' % (u, p) for u, ps_ in REG.values() for p in ps_] + ['n_u17_1', 'n_u17_10', 'd_u2_20']
    tr = vcd.load(os.path.join(run, 'board.vcd'), names)

    def val(k, t):
        u, ps_ = REG[k]
        bits = ''.join(vcd.at(tr['d_%s_%d' % (u, p)], t) for p in reversed(ps_))
        return int(bits, 2) if set(bits) <= set('01') else bits
    rows = []
    prev = 'U'
    for t, v in tr['n_u17_1']:
        if prev == '0' and v != '0':
            ts = t - 0.01
            ld = vcd.at(tr['n_u17_10'], ts)
            if ld != '1':
                pch, pcl = val('pch', ts), val('pcl', ts)
                pc = (pch << 8 | pcl) if isinstance(pch, int) and isinstance(pcl, int) else '%s%s' % (pch, pcl)
                rows.append(dict(t=t, pc=pc, opc=val('ir', t + 12.0), ac=val('ac', ts), x=val('x', ts), y=val('y', ts),
                                 c=vcd.at(tr['d_u2_20'], ts), map=val('map', ts), ld=ld))
        if v in '01':
            prev = v
        elif prev == '0':
            prev = 'x0'
    return rows


def sim_writes(run):
    out = []
    p = os.path.join(run, 'writes.log')
    if os.path.exists(p):
        for l in open(p):
            f = l.strip().split('|')
            if f[0] == 'W':
                out.append((float(f[1].split()[0]) * {'fs': 1e-6, 'ps': 1e-3, 'ns': 1.0}[f[1].split()[1]], f[2], int(f[3]), int(f[4])))
    return out


def fmt(v, w=2):
    return ('%0*X' % (w, v)) if isinstance(v, int) else str(v)


def compare(run, image, show_all=False):
    emu, ewr = emu_trace(image)
    sim = sim_trace(run)
    lines = []
    first = None
    n = min(len(emu), len(sim))
    for i in range(n):
        e, s = emu[i], sim[i]
        bad = [k for k in ('pc', 'opc', 'ac', 'x', 'y', 'c', 'map') if str(s[k]) != str(e[k])]
        if s['ld'] != '0':
            bad.append('load strobe unsure')
        if bad and first is None:
            first = i
        if show_all or (first is not None and i <= first + 2) :
            lines.append('%3d %9.1f ns  board PC %s op %s AC %s X %s Y %s C %s map %s | emulator PC %s op %s AC %s X %s Y %s C %s map %s %s' % (
                i, s['t'], fmt(s['pc'], 4), fmt(s['opc']), fmt(s['ac']), fmt(s['x']), fmt(s['y']), s['c'], fmt(s['map']),
                fmt(e['pc'], 4), fmt(e['opc']), fmt(e['ac']), fmt(e['x']), fmt(e['y']), e['c'], fmt(e['map']), ('<-- ' + ', '.join(bad)) if bad else ''))
    swr = sim_writes(run)
    ew = [('U31' if a < 0x8000 else 'U32', a & 0x7FFF, v) for a, v in ewr]
    sw = [(c, a, v) for _, c, a, v in swr]
    res = dict(instr_emu=len(emu), instr_sim=len(sim), first_bad=first, writes_emu=ew, writes_sim=sw, lines=lines,
               reached_end=(first is None and len(sim) >= len(emu)))
    return res, emu, sim


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('run')
    ap.add_argument('--prog', default=None)
    ap.add_argument('--all', action='store_true')
    a = ap.parse_args()
    image = a.prog or os.path.join(a.run, 'prog.txt')
    res, emu, sim = compare(a.run, image, a.all)
    print('\n'.join(res['lines']))
    if res['first_bad'] is None:
        print('%s: %d instructions loaded on the board, %d in the emulator run; every one of the first %d matches%s' % (
            os.path.basename(a.run), res['instr_sim'], res['instr_emu'], min(res['instr_sim'], res['instr_emu']),
            '' if res['reached_end'] else ' (the board run stopped before the end of the program)'))
    else:
        i = res['first_bad']
        print('%s: FIRST DIFFERENCE at instruction %d (board time %.1f ns), after %s at x%04X' % (
            os.path.basename(a.run), i, sim[i]['t'], 'op %02X' % emu[i - 1]['opc'] if i else '-', emu[i - 1]['pc'] if i else 0))
    print('memory writes: emulator %s' % ' '.join('%s[%04X]=%02X' % w for w in res['writes_emu']))
    print('memory writes: board    %s' % ' '.join('%s[%04X]=%02X' % w for w in res['writes_sim']))
    print('writes match' if res['writes_emu'] == res['writes_sim'] else 'WRITES DIFFER')
