"""ibis.py : read the I-V tables, ramp and C_comp of one model from an IBIS 2.1 file."""
import re

SUF = {'f': 1e-15, 'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'm': 1e-3, 'k': 1e3, 'M': 1e6}


def num(s):
    s = s.strip()
    if s in ('NA', 'na'):
        return None
    m = re.match(r'^([-+]?[0-9.]+(?:[eE][-+]?\d+)?)\s*([fpnumkM]?)', s)
    return float(m.group(1)) * SUF.get(m.group(2), 1.0)


def read_model(path, model):
    """returns dict: c_comp (typ,min,max) F, tables 'pulldown','pullup','gnd_clamp','power_clamp'
    each a list of (V, Ityp, Imin, Imax) in A, ramp dict."""
    lines = open(path, errors='replace').read().splitlines()
    out = dict(tables={}, ramp={}, pkg={})
    cur = None
    inmodel = False
    for ln in lines:
        s = ln.split('|')[0].rstrip()
        if not s.strip():
            continue
        m = re.match(r'\[(.+?)\]\s*(.*)$', s)
        if m:
            key, rest = m.group(1).strip().lower(), m.group(2).strip()
            if key == 'model':
                inmodel = (rest.split()[0] == model)
                cur = None
                continue
            if key == 'package':
                cur = 'package'
                continue
            if key in ('pin', 'component', 'manufacturer', 'end'):
                cur = None
                if key == 'end':
                    break
                continue
            if not inmodel:
                cur = None if cur != 'package' else cur
                if key != 'package':
                    cur = None
                continue
            k = key.replace(' ', '_')
            if k in ('pulldown', 'pullup', 'gnd_clamp', 'power_clamp'):
                cur = k
                out['tables'][k] = []
            elif k == 'ramp':
                cur = 'ramp'
            elif k == 'voltage_range':
                out['vcc'] = tuple(num(x) for x in rest.split()[:3])
                cur = None
            else:
                cur = None
            continue
        if cur == 'package':
            p = s.split()
            if p[0] in ('R_pkg', 'L_pkg', 'C_pkg'):
                out['pkg'][p[0]] = tuple(num(x) for x in p[1:4])
            continue
        if not inmodel:
            continue
        p = s.split()
        if p[0] == 'C_comp':
            out['c_comp'] = tuple(num(x) for x in p[1:4])
        elif p[0] in ('Vinl', 'Vinh', 'Vmeas', 'Cref', 'Rref', 'Vref') and '=' in s:
            out[p[0]] = num(s.split('=')[1])
        elif cur in ('pulldown', 'pullup', 'gnd_clamp', 'power_clamp'):
            try:
                out['tables'][cur].append(tuple(num(x) for x in p[:4]))
            except Exception:
                pass
        elif cur == 'ramp' and p[0] in ('dV/dt_r', 'dV/dt_f'):
            vals = []
            for x in p[1:4]:
                a, b = x.split('/')
                vals.append((num(a), num(b)))
            out['ramp'][p[0]] = vals
    return out


def interp(tab, v, col=1):
    if v <= tab[0][0]:
        return tab[0][col]
    for a, b in zip(tab, tab[1:]):
        if v <= b[0]:
            return a[col] + (b[col] - a[col]) * (v - a[0]) / (b[0] - a[0])
    return tab[-1][col]


if __name__ == '__main__':
    import sys
    f = sys.argv[1]
    for mdl in sys.argv[2:]:
        m = read_model(f, mdl)
        print(mdl, 'C_comp', m.get('c_comp'), 'vcc', m.get('vcc'), 'pkg', m['pkg'], 'ramp', m['ramp'],
              {k: m.get(k) for k in ('Vinl', 'Vinh', 'Vmeas', 'Cref', 'Rref', 'Vref')})
        for k, t in m['tables'].items():
            print(' ', k, len(t), 'points, V', t[0][0], 'to', t[-1][0])
        if 'pulldown' in m['tables']:
            pd, pu = m['tables']['pulldown'], m['tables']['pullup']
            for v in (0.2, 0.4, 0.8, 1.0, 1.5, 2.0, 3.0, 5.0):
                print('   pulldown at Vout %.1f V: typ %.1f mA  min %.1f  max %.1f' % (v, 1e3 * interp(pd, v, 1), 1e3 * interp(pd, v, 2), 1e3 * interp(pd, v, 3)))
            for v in (0.0, 1.0, 1.5, 2.0, 2.4, 3.0, 3.5, 4.0, 4.5, 5.0):
                # pull-up table is referred to VCC: table voltage = VCC - Vout
                print('   pullup at Vout %.1f V (VCC 5): typ %.1f mA  min(4.5 V rail, Vout %.1f) %.1f  max %.1f' % (
                    v, 1e3 * interp(pu, 5.0 - v, 1), v - 0.5, 1e3 * interp(pu, 5.0 - v, 2), 1e3 * interp(pu, 5.0 - v, 3)))
