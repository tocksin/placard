"""vcd.py : minimal reader for the value-change dump of a run (ghdl --vcd).
load(path, names) -> {name: [(t_ns, value), ...]} for the signals whose name is in `names`
(names as in board.vhd, lower case in the dump)."""
import re


def load(path, names=None, t0=0.0, t1=None):
    want = None if names is None else {n.lower() for n in names}
    code = {}
    out = {}
    scale = 1e-6           # fs -> ns
    t = 0.0
    with open(path, errors='replace') as f:
        for line in f:
            if line.startswith('$var'):
                p = line.split()
                name = p[4].lower()
                if want is None or name in want:
                    code.setdefault(p[3], []).append(name)
                    out[name] = []
            elif line.startswith('$timescale'):
                m = re.search(r'(\d+)\s*(fs|ps|ns)', line + next(f, ''))
                if m:
                    scale = int(m.group(1)) * {'fs': 1e-6, 'ps': 1e-3, 'ns': 1.0}[m.group(2)]
            elif line.startswith('$enddefinitions'):
                break
        for line in f:
            c = line[0]
            if c == '#':
                t = int(line[1:]) * scale
                if t1 is not None and t > t1:
                    break
            elif c in '01xXzZuUwWlLhH-':
                k = line[1:].strip()
                if k in code and t >= t0:
                    for n in code[k]:
                        out[n].append((t, c.upper()))
    return out


def at(tr, t):
    """value of one trace at time t"""
    v = 'U'
    for tt, x in tr:
        if tt > t:
            break
        v = x
    return v
