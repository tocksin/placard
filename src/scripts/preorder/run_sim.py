#!/usr/bin/env python3
"""run_sim.py : build and run one whole-board timing simulation, then summarize its logs.

  python3 run_sim.py NAME --stage 1|2 --mode ideal|range|nom [--osc typ] [--duty 50]
                     [--jed U11=file.jed ...] [--run-us 45] [--vcd]

Stage 1: main board alone, JP1 fitted, RUN low (no cartridge): the video side only.
         Starts one character group before the line-code read of a visible line.
Stage 2: the 32K cartridge plugged in and already loaded (cartridge PLD registers preset
         to RUN = 1), CPU running the test program given with --prog.
"""
import os, sys, subprocess, argparse, random, shutil, time

HERE = os.path.dirname(os.path.abspath(__file__))
VHDL = os.path.join(HERE, 'vhdl')

# register output levels at the start of stage 1 (pin levels; everything else powers up at 0):
#   V counter U14 = 544 (first visible line), Sync U15 V_VIDEO_ACTIVE = 1,
#   H counter U13 at character group 44 (H9..H3 = 0101100), /HSYNC high
STAGE1_SET = ['U14:19=1', 'U14:21=1', 'U15:23=1', 'U15:18=1', 'U15:20=1', 'U15:21=1', 'U15:22=1',
              'U13:19=1', 'U13:17=1', 'U13:16=1', 'U13:21=1']


def ram_file(path, seed, fixed=()):
    rnd = random.Random(seed)
    mem = [rnd.randrange(256) for _ in range(32768)]
    for lo, hi, val in fixed:
        for a in range(lo, hi + 1):
            mem[a] = val
    open(path, 'w').write('\n'.join(str(b) for b in mem) + '\n')


def sh(cmd, cwd, log=None):
    r = subprocess.run(cmd, cwd=cwd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if log:
        open(os.path.join(cwd, log), 'w').write(r.stdout)
    return r


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('name')
    ap.add_argument('--stage', type=int, default=1)
    ap.add_argument('--mode', default='range')
    ap.add_argument('--osc', default='typ')
    ap.add_argument('--duty', type=int, default=50)
    ap.add_argument('--jed', action='append', default=[])
    ap.add_argument('--set', action='append', default=[])
    ap.add_argument('--run-us', type=float, default=45.0)
    ap.add_argument('--vcd', action='store_true')
    ap.add_argument('--stretch', type=float, default=0.0)
    ap.add_argument('--prog', help='stage 2: program image for the cartridge RAM (one decimal byte per line)')
    ap.add_argument('--ramfill', type=int, default=None, help='fill both RAMs with this byte instead of a random pattern')
    ap.add_argument('--phase', type=int, default=0, help='stage 2: where the 8-clock video group starts against the program (0-7)')
    ap.add_argument('--outroot', default=os.path.join(HERE, 'out_vhdl'))
    a = ap.parse_args()
    out = os.path.join(a.outroot, a.name)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    cmd = [sys.executable, os.path.join(HERE, 'gen_top.py'), '--mode', a.mode, '--osc', a.osc, '--duty', str(a.duty),
           '--out', out, '--run-us', str(a.run_us), '--stretch', str(a.stretch)]
    sets = list(a.set)
    if a.stage == 1:
        cmd.append('--nocart')
        sets += STAGE1_SET
        # random picture memory, with the line-code bytes 00 (every line shows pixels, 1 bit per pixel)
        ram_file(os.path.join(out, 'ram_U31.txt'), 31, fixed=[(0x5A00, 0x5BFF, 0x00)])
        ram_file(os.path.join(out, 'ram_U32.txt'), 32)
        cmd += ['--mem', 'U31=ram_U31.txt', '--mem', 'U32=ram_U32.txt']
    else:
        # cartridge already loaded: its PLD holds RUN = 1, SYNCED = 1, PREV15 = 1, strobes off;
        # the video side starts as in stage 1, so the program runs with a pixel read every 8 clocks
        sets += STAGE1_SET + ['cart.U1:22=1', 'cart.U1:21=1', 'cart.U1:18=1', 'cart.U1:19=1', 'cart.U1:20=1']
        sets += ['U15:%d=%d' % (pin, (a.phase >> b) & 1) for b, pin in enumerate((14, 15, 16))]
        if a.ramfill is None:
            ram_file(os.path.join(out, 'ram_U31.txt'), 31, fixed=[(0x5A00, 0x5BFF, 0x00)])
            ram_file(os.path.join(out, 'ram_U32.txt'), 32)
        else:
            for n in ('ram_U31.txt', 'ram_U32.txt'):
                open(os.path.join(out, n), 'w').write(('%d\n' % a.ramfill) * 32768)
        shutil.copy(a.prog, os.path.join(out, 'prog.txt'))
        cmd += ['--mem', 'U31=ram_U31.txt', '--mem', 'U32=ram_U32.txt', '--mem', 'cart.U3=prog.txt', '--mem', 'cart.U2=prog.txt']
    for j in a.jed:
        cmd += ['--jed', j]
    for s in sets:
        cmd += ['--set', s]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    open(os.path.join(out, 'gen.log'), 'w').write(' '.join(cmd) + '\n' + r.stdout)
    if r.returncode:
        print(r.stdout)
        sys.exit(1)
    files = [os.path.join(VHDL, f.strip()) for f in open(os.path.join(VHDL, 'files.txt')) if f.strip()]
    r = sh('ghdl -a --std=08 ' + ' '.join(files) + ' board.vhd', out, 'compile.log')
    if r.returncode:
        print(r.stdout[:3000])
        sys.exit(1)
    t0 = time.time()
    r = sh('ghdl -r --std=08 board ' + ('--vcd=board.vcd ' if a.vcd else '') + '--ieee-asserts=disable', out, 'run.log')
    dt = time.time() - t0
    nv = sum(1 for l in open(os.path.join(out, 'violations.log')) if l.startswith('V|')) if os.path.exists(os.path.join(out, 'violations.log')) else 0
    print('%s: %.0f s, exit %d, %d violation lines' % (a.name, dt, r.returncode, nv))
    try:
        print(r.stdout[-600:])
    except BrokenPipeError:
        pass
