#!/usr/bin/env python3
"""gen_top.py : write the whole-board top level of the timing simulation from the layout.

Every chip on the main board (and on the cartridge, when it is plugged in) becomes one
instance of its model; every (driver pin, receiver pin) pair on a circuit becomes one
`wire` with the delay window that pair has on the real tracks.

Three ways to build it (--mode):
  ideal   the method the board was passed with before it was ordered: datasheet maximum
          delays only, a perfect square clock at every pin, wires = track length x 6.11 ps/mm
  range   the tolerance run: datasheet minimum..maximum delays, wire windows from the
          signal-shape scan (earliest over the three driver strengths .. latest), and the
          clock as each pin really sees it (0 below 0.8 V, 1 above 2.0 V, undefined between)
  nom     typical guess: mid-range chip delays, wires at their 1.5 V crossing (typical
          driver), clock at a single 1.5 V threshold

Usage: python3 gen_top.py --mode range [--nocart] [--osc typ] [--duty 50] [--out dir]
                          [--jed U11=path.jed ...] [--set U14:19=1 ...] [--run-us 45]
"""
import os, re, json, argparse, collections, datetime
import parts, nets, system
from jed import Jed

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = 0.7                       # ns, = simtiming.guardTime
PERIOD = 1e9 / parts.OSC['f']      # ns
ENTITY = {'ATF': 'atf22v10c', 'F377': 'sn74f377', 'HCT377': 'cd74hct377', 'ACT273': 'cd74act273',
          'F541': 'sn74f541', 'HCT574': 'sn74hct574', 'SRAM': 'as7c256c', 'EEPROM': 'at28c256'}
DRIVER_ROLES = ('out', 'out3', 'io')
Z0, TD_PS_MM, C_PF_MM, L_NH_MM = parts.microstrip()

# datasheet maximum used as the only delay (mode ideal)
IDEAL_GENERICS = {
    'ATF': 'tPdMin => 7.5 ns, tCoMin => 5.5 ns, tEaMin => 7.5 ns, tApMin => 10.0 ns',
    'F377': 'tCoMin => 10.0 ns',
    'HCT377': 'tCoMin => 48 ns',
    'ACT273': 'tCoMin => 12.3 ns',
    'HCT574': 'tCoMin => 45 ns',
    'F541': 'tPdMin => 6.0 ns, tOnMin => 9.5 ns',
    'SRAM': '',
    'EEPROM': '',
}
# mid-range delays (mode nom).  ASSUMED: none of these datasheets gives a typical figure for
# every delay, so the middle of minimum..maximum is used; for the RAM 0.75 x maximum.
NOM_GENERICS = {
    'ATF': 'tPdMin => 5.25 ns, tPdMax => 5.25 ns, tCoMin => 3.75 ns, tCoMax => 3.75 ns, tEaMin => 5.25 ns, tEaMax => 5.25 ns, tErMax => 5.25 ns, tCfMax => 1.75 ns',
    'F377': 'tCoMin => 7.0 ns, tCoMaxRise => 7.0 ns, tCoMaxFall => 7.25 ns',
    'HCT377': 'tCoMin => 24 ns, tCoMaxRise => 24 ns, tCoMaxFall => 24 ns',
    'ACT273': 'tCoMin => 7.9 ns, tCoMax => 7.9 ns',
    'HCT574': 'tCoMin => 22 ns, tCoMax => 22 ns',
    'F541': 'tPdMin => 3.75 ns, tPlhMax => 3.75 ns, tPhlMax => 3.75 ns, tOnMin => 6.0 ns, tPzhMax => 6.0 ns, tPzlMax => 6.25 ns, tOffMax => 4.0 ns',
    'SRAM': 'tAA => 11.25 ns, tACE => 11.25 ns, tOE => 5.25 ns, tCHZ => 5.25 ns, tOHZ => 5.25 ns',
    'EEPROM': '',
}


def ident(pad):
    return re.sub(r'[^A-Za-z0-9]', '_', pad.replace('cart.', 'cart'))


def ports_of(entity):
    s = open(os.path.join(HERE, 'vhdl', entity + '.vhd')).read()
    s = s[s.index('port ('):s.index('end entity')]
    ins = [int(x) for x in re.findall(r'\bpin(\d+)\b(?!Drive)', s)]
    outs = [int(x) for x in re.findall(r'\bpin(\d+)Drive\b', s)]
    return sorted(set(ins)), sorted(set(outs))


def ns(x):
    return '%.3f ns' % x


class Gen:
    def __init__(self, a):
        self.a = a
        self.cart = not a.nocart
        self.cfg = 'cart' if self.cart else 'nocart'
        self.S = system.load(cart=self.cart)
        self.sig, self.body, self.notes = [], [], []
        self.declared = set()
        self.uid = 0
        self.pairs = {}
        for c in ('weak', 'typ', 'strong'):
            for r in json.load(open(os.path.join(HERE, a.scan, 'scan_%s_%s.json' % (self.cfg, c)))):
                self.pairs.setdefault((r['drv'], r['rcv']), {})[c] = r
        self.clock = json.load(open(os.path.join(HERE, a.clock, 'clocktab_%s_%s_%d.json' % (self.cfg, a.osc, a.duty))))
        self.jed = {}
        for ref, ch in self.S.chip.items():
            if ch['kind'] == 'ATF' and ch.get('jed'):
                self.jed[ref] = os.path.join(HERE, a.jeddir, ch['jed'] + '.jed')
        for o in a.jed or ():
            ref, path = o.split('=', 1)
            assert ref in self.jed, ref
            self.jed[ref] = os.path.abspath(path)
        self.levels = collections.defaultdict(dict)          # ref -> {pin: level} wanted at the start
        for o in a.set or ():
            m = re.match(r'^([\w.]+):(\d+)=([01])$', o)
            self.levels[m.group(1)][int(m.group(2))] = int(m.group(3))
        self.stats = collections.Counter()
        self.clip = 0.0

    # ------------------------------------------------------------------ helpers
    def n(self):
        self.uid += 1
        return self.uid

    def declare(self, name, init=None):
        if name not in self.declared:
            self.declared.add(name)
            self.sig.append('  signal %s : std_logic%s;' % (name, (" := '%s'" % init) if init else ''))
        return name

    def modelled(self, p):
        return p['kind'] in ENTITY

    def route(self, dpad, rpad):
        """(mm of track, ohms in series) between two pads, through links"""
        S = self.S
        a, b = S.pad[dpad], S.pad[rpad]
        todo, seen = [(a['net'], dpad, 0.0, 0.0)], set()
        while todo:
            net, entry, mm, ohm = todo.pop(0)
            if net in seen:
                continue
            seen.add(net)
            g = S.geom(net)
            if net == b['net']:
                return mm + (self.plen(g, entry, rpad)), ohm
            for nb, here, there, r, what in S.adj.get(net, ()):
                if nb not in seen:
                    todo.append((nb, there, mm + self.plen(g, entry, here), ohm + r))
        return None, None

    @staticmethod
    def plen(g, a, b):
        if a == b:
            return 0.0
        try:
            return g.path(a, b) or 0.0
        except Exception:
            return 0.0

    def window(self, dpad, rpad):
        """(earlyRise, lateRise, earlyFall, lateFall) in ns for the wire generics"""
        mode = self.a.mode
        rows = self.pairs.get((dpad, rpad))
        if mode == 'ideal' or not rows or len(rows) < 3:
            mm, ohm = self.route(dpad, rpad)
            d = (mm or 0.0) * TD_PS_MM * 1e-3
            if mode != 'ideal':
                self.stats['pairs with no scan row (track delay only)'] += 1
            return d + GUARD, d, d + GUARD, d
        if mode == 'nom':
            r = rows['typ']
            mr, mf = max(r['mid_r'], 0.0), max(r['mid_f'], 0.0)
            return mr + GUARD, mr, mf + GUARD, mf
        er = min(rows[c]['early_r'] for c in rows) + GUARD
        ef = min(rows[c]['early_f'] for c in rows) + GUARD
        lr = max(rows[c]['late_r'] for c in rows)
        lf = max(rows[c]['late_f'] for c in rows)
        for e in (er, ef):
            if e < 0:
                self.clip = min(self.clip, e)
                self.stats['early figures clipped to 0'] += 1
        er, ef = max(er, 0.0), max(ef, 0.0)
        return er, max(lr, er), ef, max(lf, ef)

    # ------------------------------------------------------------------ circuits
    def circuits(self):
        S = self.S
        clock_nets = set(S.group_of('CLK_E')[0])
        self.clock_pads = []
        in_ports = {k: set(ports_of(e)[0]) for k, e in ENTITY.items()}
        for grp in S.groups():
            pins = [p for n in grp for p in S.pins[n] if self.modelled(p) and p['num'].isdigit()]
            rcv = [p for p in pins if int(p['num']) in in_ports[p['kind']]]
            drv = [p for p in pins if p['role'] in DRIVER_ROLES]
            if not rcv and len(drv) < 2:
                continue
            if clock_nets & set(grp):
                self.clock_pads += [p['pad'] for p in rcv]
                continue
            gname = ' + '.join(grp)
            static = S.static_level(grp[0])
            _, links, pulls = S.group_of(grp[0])
            soft = [(pad, rail, r) for pad, rail, r in pulls if r >= 1.0]
            if not drv or (static and any(r < 1.0 for _, _, r in pulls)):
                for p in rcv:
                    nm = self.declare('n_' + ident(p['pad']))
                    if static:
                        self.body.append("  %s <= '%s';   -- %s (no chip drives it)" % (nm, static, gname))
                    else:
                        self.notes.append('floating input: %s on %s (%s)' % (p['pad'], gname, p['role']))
                        self.stats['floating inputs'] += 1
                continue
            # keeper figures from the pull resistors and the capacitance of the circuit
            pull, leave, arrive = 'Z', 0.0, 0.0
            if soft:
                cap = sum(nets.net_cap(S, n, 'max')['total'] for n in grp)
                up = [r for _, rail, r in soft if rail == 'vcc']
                dn = [r for _, rail, r in soft if rail == '0']
                import math
                if up and not dn:
                    rr = 1.0 / sum(1.0 / r for r in up)
                    tau = rr * cap * 1e-3                      # ns (ohm x pF = ps)
                    pull, leave, arrive = 'H', tau * -math.log(1 - 0.8 / 5.0), tau * -math.log(1 - 2.0 / 4.5)
                elif dn and not up:
                    rr = 1.0 / sum(1.0 / r for r in dn)
                    tau = rr * cap * 1e-3
                    pull, leave, arrive = 'L', tau * math.log(2.4 / 2.0), tau * math.log(5.5 / 0.8)
            self.body.append('  -- %s%s' % (gname, ('   [pull %s, leaves the old level after %.0f ns, valid at the rail after %.0f ns]' % (pull, leave, arrive)) if pull != 'Z' else ''))
            for p in rcv:
                nm = self.declare('n_' + ident(p['pad']))
                mine = [d for d in drv if not (d['pad'] == p['pad'] and p['kind'] != 'ATF')]
                # drivers behind a series resistor, as this pin sees them, cannot move the bus
                # against a driver that is straight on it: they go through a busjoin
                ohms = {d['pad']: (0.0 if d['pad'] == p['pad'] else (self.route(d['pad'], p['pad'])[1] or 0.0)) for d in mine}
                behind = [d for d in mine if ohms[d['pad']] >= 10.0]
                split = bool(behind) and len(behind) < len(mine) and not self.a.nojoin
                rec_r = rec_f = 0.0
                for d in mine:
                    er, lr, ef, lf = self.window(d['pad'], p['pad'])
                    dn_ = self.declare('d_' + ident(d['pad']), 'Z')
                    tgt = nm
                    if split:
                        if d in behind:
                            tgt = self.declare('r_' + ident(p['pad']), 'Z')
                            rec_r, rec_f = max(rec_r, lr), max(rec_f, lf)
                            self.body.append('  %s <= %s;' % (self.declare('q_' + ident(p['pad']), 'Z'), dn_))
                        else:
                            tgt = self.declare('s_' + ident(p['pad']), 'Z')
                    self.body.append('  w%d : entity work.wire generic map (earlyRise => %s, lateRise => %s, earlyFall => %s, lateFall => %s) port map (a => %s, y => %s);'
                                     % (self.n(), ns(er), ns(lr), ns(ef), ns(lf), dn_, tgt))
                    self.stats['wires'] += 1
                if split:
                    self.body.append('  j%d : entity work.busjoin generic map (recoverRise => %s, recoverFall => %s, fightIsX => %s) port map (s => %s, r => %s, q => %s, y => %s);'
                                     % (self.n(), ns(rec_r), ns(rec_f), 'true' if self.a.mode == 'range' else 'false',
                                        's_' + ident(p['pad']), 'r_' + ident(p['pad']), 'q_' + ident(p['pad']), nm))
                    self.stats['pins on a bus with drivers behind a series resistor'] += 1
                if pull != 'Z':
                    self.body.append("  k%d : entity work.keeper generic map (pull => '%s', leaveTime => %s, arriveTime => %s) port map (n => %s);"
                                     % (self.n(), pull, ns(leave), ns(arrive), nm))
                else:
                    self.body.append('  k%d : entity work.keeper port map (n => %s);' % (self.n(), nm))
            # bus overlap monitors
            if len(drv) > 1 and not self.a.nomon:
                for i in range(len(drv)):
                    for j in range(i + 1, len(drv)):
                        a, b = drv[i], drv[j]
                        mm, ohm = self.route(a['pad'], b['pad'])
                        path = 'direct' if (ohm or 0) < 1.0 else '%.0f ohm between' % ohm
                        self.body.append('  m%d : entity work.pairmon generic map (nameA => "%s", nameB => "%s", path => "%s") port map (a => %s, b => %s);'
                                         % (self.n(), a['pad'], b['pad'], path, self.declare('d_' + ident(a['pad']), 'Z'), self.declare('d_' + ident(b['pad']), 'Z')))
                        self.stats['bus overlap monitors'] += 1

    # ------------------------------------------------------------------ clock
    def clocks(self):
        S, mode = self.S, self.a.mode
        settle = self.a.settle
        osc = [p['pad'] for n in S.group_of('CLK_E')[0] for p in S.pins[n] if p['ref'].split('.')[-1].startswith('X') and p['role'] == 'out'][0]
        self.body.append('  -- clock: each pin plays back what it sees (%s)' % {'ideal': 'ideal square wave, track delay only',
                         'range': 'oscillator %s, duty %d %%, 0 below 0.8 V, 1 above 2.0 V' % (self.a.osc, self.a.duty),
                         'nom': 'oscillator %s, duty %d %%, one threshold at 1.5 V' % (self.a.osc, self.a.duty)}[mode])
        for pad in sorted(self.clock_pads):
            nm = self.declare('n_' + ident(pad))
            if mode == 'ideal':
                mm, _ = self.route(osc, pad)
                d = (mm or 0.0) * TD_PS_MM * 1e-3
                tab = [(d, '1'), (d + PERIOD * self.a.duty / 100.0, '0')]
            else:
                key = 'tern' if mode == 'range' else 'nom'
                tab = [(t, s) for t, s in self.clock['pins'][pad][key]]
            tab = sorted((t % PERIOD, s) for t, s in tab)
            # drop repeats
            out = []
            for t, s in tab:
                if out and out[-1][1] == s:
                    continue
                out.append((t, s))
            if len(out) > 1 and out[0][1] == out[-1][1]:
                out.pop(0)
            if mode == 'nom':
                # a pulse shorter than half the minimum clock width is reported and left out: a
                # typical part does not clock on it (the tolerance run treats it as a hazard)
                k = 0
                while k < len(out) and len(out) > 2:
                    nxt_t = out[(k + 1) % len(out)][0] + (PERIOD if k + 1 == len(out) else 0.0)
                    if nxt_t - out[k][0] < self.a.runt:
                        self.notes.append('runt clock pulse left out: %s is %s for %.2f ns at %.2f ns after the oscillator edge (1.5 V threshold)'
                                          % (pad, out[k][1], nxt_t - out[k][0], out[k][0]))
                        self.stats['runt clock pulses left out'] += 1
                        a_, b_ = k, (k + 1) % len(out)
                        for idx in sorted((a_, b_), reverse=True):
                            out.pop(idx)
                        k = 0
                        continue
                    k += 1
            period = PERIOD
            if self.a.stretch > 0:
                # the same edges from a slower oscillator: hold the settled level for `stretch` ns
                # before each oscillator edge
                S_, split = self.a.stretch, PERIOD * self.a.duty / 100.0 - 0.05
                st_split = [s for t, s in out if t < split][-1] if any(t < split for t, s in out) else out[-1][1]
                new = [(t, s) for t, s in out if t < split]
                if st_split != '1':
                    new.append((split, '1'))
                new += [(t + S_, s) for t, s in out if t >= split]
                if new[-1][1] != '0':
                    new.append((PERIOD + S_, '0'))
                out, period = new, PERIOD + 2 * S_
            start = out[-1][1]
            lines = ['  clk_%s : process' % ident(pad), '  begin', "    %s <= '%s';" % (nm, start),
                     '    wait for %s;' % ns(settle + out[0][0]), '    loop']
            for i, (t, s) in enumerate(out):
                nxt = out[i + 1][0] if i + 1 < len(out) else out[0][0] + period
                lines.append("      %s <= '%s'; wait for %s;" % (nm, s, ns(nxt - t)))
            lines += ['    end loop;', '  end process;']
            self.body += lines
            self.stats['clock pins'] += 1

    # ------------------------------------------------------------------ chips
    def chips(self):
        S, mode = self.S, self.a.mode
        for ref in sorted(S.chip, key=lambda r: (r.startswith('cart.'), re.sub(r'\d+', '', r), int(re.sub(r'\D', '', r) or 0))):
            ch = S.chip[ref]
            if ch['kind'] not in ENTITY:
                continue
            ent = ENTITY[ch['kind']]
            ins, outs = ports_of(ent)
            gen = ['refDes => "%s"' % ref]
            if ch['kind'] == 'ATF':
                gen.append('jedFile => "%s"' % self.jed[ref])
                if ref in self.levels:
                    j = Jed(self.jed[ref])
                    st = ''
                    for pin in (23, 22, 21, 20, 19, 18, 17, 16, 15, 14):
                        lev = self.levels[ref].get(pin, None)
                        c = j.cells[pin]
                        if lev is None:
                            q = 0
                        else:
                            q = lev if c['s0'] else 1 - lev
                        st += str(q)
                    gen.append('initState => "%s"' % st)
            if ch['kind'] in ('SRAM', 'EEPROM'):
                f = self.a.mem.get(ref)
                if f:
                    gen.append('initFile => "%s"' % f)
                elif ch['kind'] == 'SRAM':
                    gen.append('seed => %d' % (1 + sum(ord(c) for c in ref)))
            extra = {'ideal': IDEAL_GENERICS, 'nom': NOM_GENERICS}.get(mode, {}).get(ch['kind'], '')
            if extra:
                gen.append(extra)
            pm = []
            for pin in ins:
                p = ch['pins'].get(str(pin))
                if ch['kind'] == 'ATF' and pin >= 14 and (p is None or not p['net'] or 'unconnected' in p['net']):
                    # a macrocell pin with no track: the chip still reads the pin level back (used
                    # as an internal node), with nothing but the pin itself as load
                    pad = '%s-%d' % (ref, pin)
                    nm = self.declare('n_' + ident(pad))
                    self.body.append('  w%d : entity work.wire port map (a => %s, y => %s);   -- %s has no track: internal node'
                                     % (self.n(), self.declare('d_' + ident(pad), 'Z'), nm, pad))
                    self.stats['22V10 pins used as internal nodes (no track)'] += 1
                elif p is None or not p['net']:
                    nm = self.declare('n_' + ident('%s-%d' % (ref, pin)), 'Z')
                elif p['net'] in nets.POWER_NETS:
                    nm = "'1'" if p['net'] in ('+5V', '+3V3') else "'0'"
                else:
                    nm = self.declare('n_' + ident(p['pad']))
                pm.append('pin%d => %s' % (pin, nm))
            for pin in outs:
                p = ch['pins'].get(str(pin))
                pad = p['pad'] if p else '%s-%d' % (ref, pin)
                pm.append('pin%dDrive => %s' % (pin, self.declare('d_' + ident(pad), 'Z')))
            self.body.append('  u_%s : entity work.%s\n    generic map (%s)\n    port map (%s);' % (ident(ref), ent, ', '.join(gen), ', '.join(pm)))
            self.stats['chips'] += 1

    def write(self):
        a = self.a
        self.circuits()
        self.clocks()
        self.chips()
        os.makedirs(a.out, exist_ok=True)
        head = ['-- board.vhd : the whole machine for the timing simulation.  GENERATED by gen_top.py, do not edit.',
                '--   configuration: %s; mode: %s; oscillator %s, duty %d %%' % ('main board with the 32K cartridge' if self.cart else 'main board alone, JP1 fitted', a.mode, a.osc, a.duty),
                '--', '-- Date: %s' % datetime.date.today().isoformat(), '',
                'library ieee;', 'use ieee.std_logic_1164.all;', 'use work.simtiming.all;', '',
                'entity board is', '  generic (runTime : time := %d ns);' % int(a.run_us * 1000), 'end entity board;', '',
                'architecture sim of board is']
        tail = ['  ctl : process', '  begin', '    wait for runTime;', '    simDone <= true;', '    wait for 1 ns;', '    std.env.finish;', '  end process;',
                'end architecture sim;', '']
        open(os.path.join(a.out, 'board.vhd'), 'w').write('\n'.join(head + self.sig + ['begin'] + self.body + tail))
        rep = ['%s: %d' % kv for kv in sorted(self.stats.items())]
        if self.clip:
            rep.append('largest clip of an early figure: %.2f ns' % self.clip)
        open(os.path.join(a.out, 'gen_notes.txt'), 'w').write('\n'.join(rep + self.notes) + '\n')
        print('\n'.join(rep))
        print(len(self.notes), 'notes in', os.path.join(a.out, 'gen_notes.txt'))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', default='range', choices=('ideal', 'range', 'nom'))
    ap.add_argument('--nocart', action='store_true')
    ap.add_argument('--osc', default='typ')
    ap.add_argument('--duty', type=int, default=50)
    ap.add_argument('--out', default='out_vhdl/run')
    ap.add_argument('--scan', default='out_nets')
    ap.add_argument('--clock', default='out_clock')
    ap.add_argument('--jeddir', default='jed_reva')
    ap.add_argument('--jed', action='append', help='REF=file.jed : program this chip with another file')
    ap.add_argument('--set', action='append', help='REF:PIN=0|1 : register output level at the start')
    ap.add_argument('--mem', action='append', default=[], help='REF=file : memory contents (one decimal byte per line)')
    ap.add_argument('--run-us', type=float, default=45.0)
    ap.add_argument('--settle', type=float, default=200.0, help='ns before the clock starts')
    ap.add_argument('--nomon', action='store_true')
    ap.add_argument('--nojoin', action='store_true', help='leave out the bus recovery model (busjoin)')
    ap.add_argument('--runt', type=float, default=1.5, help='nom mode: leave out clock pulses shorter than this, ns')
    ap.add_argument('--stretch', type=float, default=0.0, help='ns added to each half of the clock period (slower oscillator, same edges)')
    a = ap.parse_args()
    a.mem = dict(m.split('=', 1) for m in a.mem)
    Gen(a).write()
