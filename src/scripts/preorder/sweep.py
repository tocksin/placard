"""sweep.py : run the CPU test program on several PLD builds, at every one of the 8 ways the
program can line up with the video reads, and compare each run with the emulator.

  python3 sweep.py [--builds asord,fix,2clk,fixrw,2clkrw] [--modes ideal,nom] [--fills rnd,00] [--jobs 4]

A run "passes" when every instruction and every memory write matches the emulator.
"""
import argparse, subprocess, sys, os, json, concurrent.futures as cf
import cpucmp, simlog

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = ['--jed', 'U11=jed_fix/U11_MEM_CTRL_r11.jed', '--jed', 'U15=jed_fix/U15_SYNC_r14.jed']
TWO = ['--jed', 'U11=jed_fix/U11_MEM_CTRL_r11.jed', '--jed', 'U13=jed_2clk/U13_HCOUNT_08U.jed', '--jed', 'U15=jed_2clk/U15_SYNC_14U.jed']
BUILD = {
    'asord': [],
    'fix': FIX,
    '2clk': TWO + ['--jed', 'U2=jed_2clk/U2_BRANCH_15T.jed'],
    'fixrw': FIX + ['--jed', 'U2=jed_whatif/U2_BRANCH_whatif_rewait.jed'],
    '2clkrw': TWO + ['--jed', 'U2=jed_whatif/U2_BRANCH_15T_whatif_rewait.jed'],
    # the board as it is on the bench: two-clock video read PLDs and the clock buffer mod (2 x 33 ohm)
    '2clkb': TWO + ['--jed', 'U2=jed_2clk/U2_BRANCH_15T.jed', '--osc', 'buf2'],
    '2clkbrw': TWO + ['--jed', 'U2=jed_whatif/U2_BRANCH_15T_whatif_rewait.jed', '--osc', 'buf2'],
    # the same with every clock pin taken to switch once per edge at 1.5 V (worst-case path timing apart from clock quality)
    '2clkbn': TWO + ['--jed', 'U2=jed_2clk/U2_BRANCH_15T.jed', '--osc', 'buf2n'],
}
LABEL = {'asord': 'as ordered', 'fix': 'clock-gating fix (U11 r11, U15 r14)', '2clk': 'two-clock video read, clock as ordered',
         'fixrw': 'clock-gating fix + what-if re-wait', '2clkrw': 'two-clock read + what-if re-wait',
         '2clkb': 'two-clock read + clock buffer (bench now)', '2clkbn': 'two-clock read + clock buffer, clock taken as clean', '2clkbrw': 'two-clock read + clock buffer + what-if re-wait'}


def one(build, mode, fill, phase, prog, run_us):
    name = 'sw_%s_%s_%s_p%d' % (build, mode, fill, phase)
    cmd = [sys.executable, os.path.join(HERE, 'run_sim.py'), name, '--stage', '2', '--mode', mode, '--prog', prog, '--vcd',
           '--run-us', str(run_us), '--phase', str(phase)] + BUILD[build]
    if fill != 'rnd':
        cmd += ['--ramfill', str(int(fill, 16))]
    r = subprocess.run(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    run = os.path.join(HERE, 'out_vhdl', name)
    try:
        res, emu, sim = cpucmp.compare(run, os.path.join(run, 'prog.txt'))
    except Exception as e:                       # noqa
        return dict(build=build, mode=mode, fill=fill, phase=phase, ok=False, first=None, why='no result: %s' % e, run=name)
    ok = res['first_bad'] is None and res['instr_sim'] >= res['instr_emu'] and res['writes_emu'] == res['writes_sim']
    why = ''
    if res['first_bad'] is not None:
        i = res['first_bad']
        e0 = emu[i - 1] if i else emu[0]
        why = 'after op %02X at x%04X (instruction %d): board AC %s C %s, emulator AC %02X C %d' % (
            e0['opc'], e0['pc'], i, cpucmp.fmt(sim[i]['ac']), sim[i]['c'], emu[i]['ac'], emu[i]['c'])
    elif not ok:
        why = 'writes differ' if res['writes_emu'] != res['writes_sim'] else 'program did not finish in the run time'
    # the run also has to be free of late data: the models let late data through so the run can
    # go on, which a real register would not do
    worst = None
    try:
        for m in simlog.load(run)[1]:
            if m['chip'] != 'U23' and m['check'] in ('setup', 'enable_setup', 'data_setup', 'addr_to_write_end', 'write_pulse'):
                if worst is None or m['margin'] < worst[0]:
                    worst = (m['margin'], m['chip'], m['check'], m['obj'])
    except Exception:
        pass
    os.remove(os.path.join(run, 'board.vcd')) if ok else None
    return dict(build=build, mode=mode, fill=fill, phase=phase, ok=ok, first=res['first_bad'], why=why, run=name,
                worst=worst, clean=bool(ok and worst is not None and worst[0] >= 0))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--builds', default='asord,fix,2clk,fixrw,2clkrw')
    ap.add_argument('--modes', default='ideal,nom')
    ap.add_argument('--fills', default='rnd,00')
    ap.add_argument('--prog', default=os.path.join(HERE, 'prog', 'cputest.txt'))
    ap.add_argument('--run-us', type=float, default=12.0)
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--out', default=os.path.join(HERE, 'out_vhdl', 'sweep.json'))
    a = ap.parse_args()
    todo = [(b, m, f, p, a.prog, a.run_us) for b in a.builds.split(',') for m in a.modes.split(',') for f in a.fills.split(',') for p in range(8)]
    res = []
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for r in ex.map(lambda t: one(*t), todo):
            res.append(r)
            print('%-7s %-5s fill %-3s phase %d  %s  %s  %s' % (r['build'], r['mode'], r['fill'], r['phase'],
                  'matches the emulator' if r['ok'] else 'DIFFERS', r['why'],
                  ('latest data %.1f ns at %s %s' % (r['worst'][0], r['worst'][1], r['worst'][3])) if r.get('worst') else ''), flush=True)
    old = json.load(open(a.out)) if os.path.exists(a.out) else []
    keep = [o for o in old if not any(o['run'] == r['run'] for r in res)]
    json.dump(keep + res, open(a.out, 'w'), indent=1)
    print()
    for b in a.builds.split(','):
        for m in a.modes.split(','):
            for f in a.fills.split(','):
                rr = [r for r in res if (r['build'], r['mode'], r['fill']) == (b, m, f)]
                ws = [r['worst'][0] for r in rr if r.get('worst')]
                print('%-42s %-5s video RAM %-6s: %d of 8 line-ups match the emulator, %d with no late data (worst margin %s ns)' % (
                      LABEL[b], m, 'random' if f == 'rnd' else 'all ' + f, sum(r['ok'] for r in rr), sum(r['clean'] for r in rr),
                      ('%.1f' % min(ws)) if ws else '?'))
