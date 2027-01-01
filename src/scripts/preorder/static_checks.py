"""static_checks.py : checks that need only the datasheets, the compiled PLD files and the
board file.  No simulation.  Prints a report and writes static_checks.json.

  1  clock limits of every clocked chip against the oscillator (frequency, pulse width)
  2  load on every driver against the load its datasheet timing is given for
  3  first-step voltage a driver can launch into its track (ledge screen)
  4  logic level margins, driver by driver
  5  supply current against the fuse, the connector and the 5 V path resistance

Usage: python3 static_checks.py [board.kicad_pcb]
"""
import sys, json, math, collections
import cfg
import parts, nets
from nets import Netlist, net_cap, pin_cap

PCB = sys.argv[1] if len(sys.argv) > 1 else cfg.MAIN_PCB
nl = Netlist(PCB)
Z0, TD, CPM, LPM = parts.microstrip()
OUT = {}


def interp(tab, x):
    if x <= tab[0][0]:
        return tab[0][1]
    for (x0, y0), (x1, y1) in zip(tab, tab[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    (x0, y0), (x1, y1) = tab[-2], tab[-1]
    return y1 + (y1 - y0) * (x - x1) / (x1 - x0)


def clock_domain():
    """nets fed by the oscillator: its output net and everything joined to it by a net tie"""
    src = [p for ps in nl.pins.values() for p in ps if p['ref'].startswith('X') and p['role'] == 'out']
    dom = []
    todo = [p['net'] for p in src]
    ties = [c for r, c in nl.chip.items() if r.startswith('NT')]
    while todo:
        n = todo.pop()
        if n in dom:
            continue
        dom.append(n)
        for t in ties:
            tn = [p['net'] for p in t['pins'].values()]
            if n in tn:
                todo += [x for x in tn if x not in dom]
    return src, dom


# ---------------------------------------------------------------- 1 clock limits
def check_clock():
    src, dom = clock_domain()
    f = parts.OSC['f'] / 1e6
    T = 1000.0 / f
    lo, hi = parts.OSC['sym']
    half50 = T / 2
    half_min = T * lo / 100.0
    rows = []
    print('\n1  CLOCK LIMITS   oscillator %.3f MHz, period %.2f ns, half period %.2f ns, shortest half %.2f ns'
          % (f, T, half50, half_min))
    print('   (symmetry %d/%d %% at %.1f V: %s)' % (lo, hi, parts.OSC['sym_at'], parts.SRC['ECS-100']))
    print('   %-5s %-15s %-5s %-22s %-24s %s' % ('chip', 'part', 'net', 'max clock MHz', 'min pulse ns', 'result'))
    for n in dom:
        for p in sorted(nl.pins[n], key=lambda p: (p['ref'][0], int(''.join(c for c in p['ref'] if c.isdigit()) or 0))):
            if p['role'] != 'clk':
                continue
            d = getattr(parts, p['kind'])
            if p['kind'] == 'ATF':
                fm, tw = (d['fmax_ext'],), (d['tW'],)
            elif p['kind'] == 'F377':
                fm, tw = (d['fmax'],), (d['tW'],)
            else:
                fm, tw = d['fmax'], d['tW']
            fm = fm if isinstance(fm, tuple) else (fm,)
            tw = tw if isinstance(tw, tuple) else (tw,)
            # the commercial range figure is the design figure: index 1 where three are given
            fmd = fm[1] if len(fm) > 1 else fm[0]
            twd = tw[1] if len(tw) > 1 else tw[0]
            res = []
            if f > fmd:
                res.append('FAIL clock %.3f MHz is above the guaranteed %.0f MHz' % (f, fmd))
            elif f > fm[0]:
                res.append('FAIL at 25 C too')
            if half50 < twd:
                res.append('FAIL pulse: needs %.0f ns, a perfect 50 %% clock gives %.2f' % (twd, half50))
            elif half_min < twd:
                res.append('FAIL pulse at %d %% duty: needs %.0f ns, gets %.2f' % (lo, twd, half_min))
            if len(fm) > 1 and f > fm[0]:
                res.append('(25 C figure %.0f MHz is also below the clock)' % fm[0])
            if len(tw) > 1 and half50 < tw[0]:
                res.append('(25 C pulse figure %.0f ns is also above the half period)' % tw[0])
            r = dict(ref=p['ref'], pin=p['num'], part=p['value'], net=n, fmax=fm, tw=tw,
                     ok=not res, notes=res, src=parts.SRC[d['src']])
            rows.append(r)
            print('   %-5s %-15s %-5s %-22s %-24s %s' % (p['ref'], p['value'], n, '/'.join('%g' % x for x in fm),
                                                         '/'.join('%g' % x for x in tw), 'ok' if not res else '; '.join(res)))
    # level users of the clock (not edge triggered): they turn every extra threshold crossing into a pulse
    lev = [p for n in dom for p in nl.pins[n] if p['role'] in ('in', 'async')]
    for p in lev:
        print('   %-5s pin %-2s reads %s as a level in an equation: any extra threshold crossing becomes a pulse on its outputs'
              % (p['ref'], p['num'], p['net']))
    OUT['clock'] = dict(f=f, T=T, half_min=half_min, rows=rows, level_users=[p['pad'] for p in lev], domain=dom)


# ---------------------------------------------------------------- 2 loading
def check_load():
    src, dom = clock_domain()
    print('\n2  DRIVER LOADING   track %.3f pF/mm (Z0 %.1f ohm, %.2f ps/mm on the PCBWay stackup); via %.1f pF, socket %.1f pF, '
          'connector contact %.1f pF are assumptions' % (CPM, Z0, TD, nets.VIA_PF, nets.SOCKET_PF, nets.CONN_PF))
    rows = []
    # the oscillator drives the whole clock domain as one net
    groups = [('+'.join(dom), dom)] + [(n, [n]) for n in nl.signal_nets() if n not in dom]
    for gname, gnets in groups:
        drv = [p for n in gnets for p in nl.drivers(n)]
        if not drv:
            continue
        cap = collections.Counter()
        capt = collections.Counter()
        for n in gnets:
            cap.update({k: v for k, v in net_cap(nl, n, 'max').items()})
            capt.update({k: v for k, v in net_cap(nl, n, 'typ').items()})
        npins = sum(len([p for p in nl.pins[n] if p['kind']]) for n in gnets)
        ncon = sum(len([p for p in nl.pins[n] if p['role'] == 'conn']) for n in gnets)
        far = 0.0
        for n in gnets:
            g = nl.geom(n)
            for d in [p for p in nl.drivers(n)]:
                far = max(far, g.farthest(d['pad']))
        kinds = sorted({d['kind'] or 'OSC' for d in drv})
        r = dict(net=gname, drivers=[d['pad'] for d in drv], kinds=kinds, mm=cap['mm'], vias=cap['via'] / nets.VIA_PF,
                 chip_pins=npins, conn_pins=ncon, c_typ=capt['total'] - capt['pin'] + capt['pin'], c_max=cap['total'],
                 c_track=cap['track'], far_mm=far, unsourced=cap['unsourced'])
        # test load of the (first) driver kind
        k = kinds[0]
        cl = parts.OSC.get('cap_rating') if k == 'OSC' else getattr(parts, k)['CL_test']
        r['cl_test'] = cl
        r['ratio'] = (r['c_max'] / cl) if cl else None
        if 'ATF' in kinds:
            reg = any(nets.jed_of(d['ref']).registered(int(d['num'])) for d in drv if d['kind'] == 'ATF')
            tab = parts.ATF['dtCO_load'] if reg else parts.ATF['dtPD_load']
            r['derate_typ'] = interp(tab, r['c_typ'])
            r['derate_max'] = interp(tab, r['c_max'])
            r['derate_kind'] = 'tCO' if reg else 'tPD'
        rows.append(r)
    rows.sort(key=lambda r: -r['c_max'])
    print('   %-34s %-10s %6s %5s %5s %8s %8s %7s  %s' % ('net', 'driver', 'mm', 'pins', 'conn', 'C typ pF', 'C max pF', 'x load', 'added PLD delay ns (datasheet curve)'))
    for r in rows[:45]:
        print('   %-34s %-10s %6.0f %5d %5d %8.0f %8.0f %7s  %s' % (
            r['net'][:34], '/'.join(r['kinds']), r['mm'], r['chip_pins'], r['conn_pins'], r['c_typ'], r['c_max'],
            ('%.1f' % r['ratio']) if r['ratio'] else 'n/a',
            ('+%.1f to +%.1f (%s)' % (r['derate_typ'], r['derate_max'], r['derate_kind'])) if 'derate_max' in r else ''))
    over = [r for r in rows if r['ratio'] and r['ratio'] > 1.0]
    print('   %d of %d driven nets carry more than the load their driver is specified at; %d more than twice it'
          % (len(over), len(rows), len([r for r in over if r['ratio'] > 2])))
    # the oscillator: current needed to move the clock net at the datasheet edge rate
    r0 = rows[[r['net'] for r in rows].index('+'.join(dom))]
    dv = parts.OSC['tr_levels'][1] - parts.OSC['tr_levels'][0]
    i_need = r0['c_max'] * 1e-12 * dv / (parts.OSC['tr_max'] * 1e-9) * 1000
    i_need_t = r0['c_typ'] * 1e-12 * dv / (parts.OSC['tr_max'] * 1e-9) * 1000
    print('   Oscillator X1: drives %d chip pins and %d connector contacts on %.0f mm of track, %.0f to %.0f pF.'
          % (r0['chip_pins'], r0['conn_pins'], r0['mm'], r0['c_typ'], r0['c_max']))
    print('     Its datasheet rates the load as "%d TTL" and gives no capacitance.  To move that capacitance %.1f V in the'
          % (parts.OSC['load_ttl'], dv))
    print('     datasheet edge time of %.0f ns takes %.0f to %.0f mA; the only guaranteed high drive is %.1f mA at %.1f V.'
          % (parts.OSC['tr_max'], i_need_t, i_need, -parts.OSC['VOH'][1], parts.OSC['VOH'][0]))
    OUT['load'] = dict(rows=rows, osc=dict(i_need_typ=i_need_t, i_need_max=i_need, c_typ=r0['c_typ'], c_max=r0['c_max']))
    return rows


# ---------------------------------------------------------------- 3 first-step voltage
def iv_of(kind):
    """(pull-up table V->mA sourced, pull-down table V->mA sunk, VOH open, label)"""
    if kind == 'ATF':
        return parts.ATF['iv_up'], parts.ATF['iv_dn'], 3.9, 'typical curves in the datasheet'
    return None


def launch(kind, zeff):
    iv = iv_of(kind)
    if iv is None:
        return None
    up, dn, voh, _ = iv
    # rising from 0 V: the driver sources I_up(V) into a line that takes V / zeff
    vr = 0.0
    for k in range(0, 400):
        v = k * 0.01
        if -interp(up, v) / 1000.0 >= v / zeff:
            vr = v
    # falling from voh: the driver sinks I_dn(V); the line supplies (voh - V) / zeff
    vf = voh
    for k in range(0, 400):
        v = voh - k * 0.01
        if v < 0:
            break
        if interp(dn, v) / 1000.0 >= (voh - v) / zeff:
            vf = v
    return vr, vf


def branches(g, pad, d=12.0):
    """number of track branches leaving a pad, counted d mm along the copper"""
    dist = g.dist_from(pad)
    n = 0
    for u, v, L, lay, w in g.edges:
        du, dv = dist.get(u), dist.get(v)
        if du is None or dv is None:
            continue
        a, b = min(du, dv), max(du, dv)
        if a < d <= b or (b < d and False):
            n += 1
    return max(n, 1)


def check_launch():
    print('\n3  FIRST-STEP VOLTAGE   what a PLD output launches into its track before any reflection comes back')
    print('   (ATF22V10C typical output curves at 5 V, 25 C; a track is %.0f ohm, two branches at the pin are %.0f ohm)' % (Z0, Z0 / 2))
    for nb in (1, 2, 3, 4):
        vr, vf = launch('ATF', Z0 / nb)
        print('     %d branch%s: rising edge steps to %.2f V, falling edge steps down to %.2f V' % (nb, '' if nb == 1 else 'es', vr, vf))
    rows = []
    for n in nl.signal_nets():
        g = nl.geom(n)
        for d in nl.drivers(n):
            if d['kind'] != 'ATF':
                continue
            nb = branches(g, d['pad'])
            vr, vf = launch('ATF', Z0 / nb)
            for rc in nl.receivers(n):
                if rc['pad'] == d['pad']:
                    continue
                L = g.path(d['pad'], rc['pad'])
                if L is None:
                    continue
                far = g.farthest(d['pad'])
                vih = getattr(parts, rc['kind'])['VIH']
                vil = getattr(parts, rc['kind'])['VIL']
                # a receiver part way along waits for the reflection from the far end
                wait = 2 * (far - L) * TD / 1000.0
                rows.append(dict(net=n, drv=d['pad'], rcv=rc['pad'], role=rc['role'], mm=L, far=far, nb=nb, vr=vr, vf=vf,
                                 vih=vih, vil=vil, rise_ledge=vr < vih, fall_ledge=vf > vil,
                                 flight=L * TD / 1000.0, wait=wait))
    bad = [r for r in rows if r['rise_ledge'] or r['fall_ledge']]
    nets_bad = sorted({r['net'] for r in bad})
    print('   %d of %d PLD-driven receiver pins get a first step that stops short of the receiver threshold, on %d nets.'
          % (len(bad), len(rows), len(nets_bad)))
    print('   Until the reflection returns the pin sits on a ledge; the wait is twice the track time from the pin to the far end.')
    worst = sorted(bad, key=lambda r: -(r['flight'] + r['wait']))[:30]
    print('   %-26s %-8s %-8s %-5s %4s %6s %6s %6s %6s %7s' % ('net', 'driver', 'receiver', 'role', 'br', 'mm', 'rise V', 'fall V', 'VIH', 'late ns'))
    for r in worst:
        print('   %-26s %-8s %-8s %-5s %4d %6.0f %6.2f %6.2f %6.1f %7.2f' % (r['net'][:26], r['drv'], r['rcv'], r['role'], r['nb'], r['mm'],
                                                                           r['vr'], r['vf'], r['vih'], r['flight'] + r['wait']))
    edge = [r for r in bad if r['role'] in ('clk', 'async')]
    print('   Edge-triggered or asynchronous inputs among them (a ledge at the threshold can clock twice):')
    for r in sorted(edge, key=lambda r: r['net']):
        print('     %-22s %s -> %s (%s)  rise step %.2f V against VIH %.1f' % (r['net'], r['drv'], r['rcv'], r['role'], r['vr'], r['vih']))
    OUT['launch'] = dict(rows=rows, nets_bad=nets_bad)
    return rows


# ---------------------------------------------------------------- 4 logic levels
def check_levels():
    print('\n4  LOGIC LEVELS   guaranteed output level against the input level each receiver needs')
    pairs = collections.OrderedDict()
    for n in nl.signal_nets():
        for d in nl.drivers(n):
            for rc in nl.receivers(n):
                if rc['pad'] == d['pad'] or not d['kind'] or not rc['kind']:
                    continue
                pairs.setdefault((d['kind'], rc['kind']), []).append(n)
    # the oscillator
    src, dom = clock_domain()
    for n in dom:
        for rc in nl.receivers(n):
            pairs.setdefault(('OSC', rc['kind']), []).append(n)
    rows = []
    print('   %-8s %-8s %10s %9s %8s %9s %8s %8s %5s' % ('driver', 'receiver', 'VOH min', 'at mA', 'VIH', 'margin H', 'VOL max', 'margin L', 'nets'))
    for (dk, rk), ns in pairs.items():
        D = parts.OSC if dk == 'OSC' else getattr(parts, dk)
        R = getattr(parts, rk)
        mh = D['VOH'][0] - R['VIH']
        ml = R['VIL'] - D['VOL'][0]
        rows.append(dict(drv=dk, rcv=rk, voh=D['VOH'][0], ioh=D['VOH'][1], vih=R['VIH'], mh=mh, vol=D['VOL'][0], vil=R['VIL'], ml=ml,
                         nets=len(set(ns)), example=sorted(set(ns))[:4]))
        print('   %-8s %-8s %10.2f %9.1f %8.1f %9.2f %8.2f %8.2f %5d %s' % (dk, rk, D['VOH'][0], D['VOH'][1], R['VIH'], mh, D['VOL'][0], ml,
                                                                         len(set(ns)), '  <-- no margin' if mh <= 0.001 else ''))
    OUT['levels'] = rows


# ---------------------------------------------------------------- 5 supply
def check_supply():
    print('\n5  SUPPLY CURRENT   datasheet supply currents, all chips fitted (20 PLDs)')
    tot_t = tot_m = 0.0
    cnt = collections.Counter()
    for ref, c in nl.chip.items():
        if c['kind']:
            cnt[c['kind']] += 1
    lines = []
    for k, n in sorted(cnt.items()):
        d = getattr(parts, k)
        t = d.get('ICC_typ')
        m = d.get('ICC_max')
        tt = (t if t is not None else m) * n
        tot_t += tt
        tot_m += m * n
        lines.append((k, n, t, m, tt, m * n))
        print('   %-8s x %2d   typ %s mA  max %6.2f mA   subtotal typ %7.1f  max %7.1f' % (k, n, ('%5.0f' % t) if t is not None else '  n/a', m, tt, m * n))
    osc = parts.OSC['IDD_max']
    print('   oscillator X1        max %.0f mA (no typical given)' % osc)
    tot_m += osc
    tot_t += osc
    print('   total: about %.2f A typical, %.2f A with every part at its datasheet maximum (before LEDs, cartridge, cards, SD card)' % (tot_t / 1000, tot_m / 1000))
    f1 = parts.POWER['F1']
    print('   fuse F1 MF-RG300 holds %.1f A at 23 C, %.1f A at 40 C, %.1f A at 50 C, %.1f A at 60 C (datasheet derating); USB-C connector is rated %.1f A.'
          % (f1['ihold'], f1['ihold_derate'][40], f1['ihold_derate'][50], f1['ihold_derate'][60], parts.POWER['J13']['vbus_amps']))
    rmax = f1['r1_max'] + parts.POWER['K1_bought']['r_contact_max'] + parts.POWER['SW1']['r_contact_max'] + parts.POWER['J13']['r_contact_max'] / 2
    rtyp = (f1['r_min'] + f1['r_max']) / 2
    print('   series parts in the 5 V path, datasheet maximum: fuse %.4f (after a trip) + relay contact %.3f + switch %.3f + two VBUS contacts in parallel %.3f = %.3f ohm'
          % (f1['r1_max'], parts.POWER['K1_bought']['r_contact_max'], parts.POWER['SW1']['r_contact_max'], parts.POWER['J13']['r_contact_max'] / 2, rmax))
    for amps in (1.0, tot_t / 1000, tot_m / 1000):
        print('     at %.2f A: %.2f V lost in those parts alone (copper and cable not included)' % (amps, amps * rmax))
    OUT['supply'] = dict(lines=lines, typ_A=tot_t / 1000, max_A=tot_m / 1000, r_parts_max=rmax, fuse=f1)


check_clock()
check_load()
check_launch()
check_levels()
check_supply()
json.dump(OUT, open('static_checks.json', 'w'), indent=1, default=str)
