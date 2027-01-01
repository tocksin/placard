"""pathsweep.py : slack of every path class at the real clock, for each PLD build and each kind of run
(ideal = datasheet maxima and ideal wires, nom = typical-part model, range = worst case over tolerances),
merged over the 8 ways the program can line up with the video reads.

  python3 pathsweep.py [--builds asord,fix,2clk] [--modes ideal,nom,range] [--stage 2] [--jobs 4]

Each entry comes from two slow-clock runs (paths.py).  Result: out_vhdl/pathsweep.json
"""
import argparse, subprocess, sys, os, json, shutil, concurrent.futures as cf
import paths, cpucmp
from sweep import BUILD, LABEL, HERE

S1, S2 = 40, 60


def one(stage, build, mode, phase, prog, clocks):
    rows = None
    names = []
    ok = True
    for S in (S1, S2):
        name = 'ps%d_%s_%s_p%d_s%d' % (stage, build, mode, phase, S)
        names.append(name)
        run_us = (clocks * (39.722 + 2 * S) + 400) / 1000.0
        cmd = [sys.executable, os.path.join(HERE, 'run_sim.py'), name, '--stage', str(stage), '--mode', mode, '--vcd',
               '--run-us', '%.1f' % run_us, '--stretch', str(S)] + BUILD[build]
        if stage == 2:
            cmd += ['--prog', prog, '--phase', str(phase)]
        subprocess.run(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if stage == 2:
            try:
                res, emu, sim = cpucmp.compare(os.path.join(HERE, 'out_vhdl', name), os.path.join(HERE, 'out_vhdl', name, 'prog.txt'))
                ok = ok and res['first_bad'] is None and res['writes_emu'] == res['writes_sim'] and res['instr_sim'] >= res['instr_emu']
            except Exception:
                ok = False
    try:
        rows = paths.paired(*(os.path.join(HERE, 'out_vhdl', n) for n in names))
    except Exception as e:                      # noqa
        rows = []
    best = paths.summarize(rows)
    for n in names:
        shutil.rmtree(os.path.join(HERE, 'out_vhdl', n), ignore_errors=True)
    return dict(stage=stage, build=build, mode=mode, phase=phase, follows_emulator=ok,
                rows=[dict(cls=r['cls'], chip=r['chip'], check=r['check'], obj=r['obj'], frm=r['frm'], slack=round(r['slack'], 2), span=r['span'], n=r['n'],
                           clean=r['clean']) for r in best])


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--builds', default='asord,fix,2clk')
    ap.add_argument('--modes', default='ideal,nom,range')
    ap.add_argument('--stage', type=int, default=2)
    ap.add_argument('--prog', default=os.path.join(HERE, 'prog', 'cputest.txt'))
    ap.add_argument('--clocks', type=int, default=250)
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--out', default=os.path.join(HERE, 'out_vhdl', 'pathsweep.json'))
    a = ap.parse_args()
    phases = range(8) if a.stage == 2 else [0]
    todo = [(a.stage, b, m, p, a.prog, a.clocks if a.stage == 2 else 1100) for b in a.builds.split(',') for m in a.modes.split(',') for p in phases]
    res = []
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for r in ex.map(lambda t: one(*t), todo):
            res.append(r)
            w = r['rows'][0] if r['rows'] else None
            print('stage %d %-6s %-5s phase %d  %s  worst %s' % (r['stage'], r['build'], r['mode'], r['phase'], 'follows the emulator' if r['follows_emulator'] else 'DIFFERS',
                  ('%.1f ns %s %s %s' % (w['slack'], w['chip'], w['obj'], w['cls'])) if w else '-'), flush=True)
            old = json.load(open(a.out)) if os.path.exists(a.out) else []
            keep = [o for o in old if (o['stage'], o['build'], o['mode'], o['phase']) != (r['stage'], r['build'], r['mode'], r['phase'])]
            json.dump(keep + [r], open(a.out, 'w'))
