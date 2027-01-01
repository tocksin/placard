"""system.py : the whole machine as ordered: the main board, and optionally the 32K cartridge
plugged into J8, as one netlist.

Adds to the two board netlists:
  links   things that join two nets into one circuit: series resistors of 100 ohm or less,
          the CLK net tie, fitted jumpers, and the cartridge connector contacts
  pulls   resistors from a net to a supply rail
so a signal can be followed from its driver through a resistor or the connector to every
pin that receives it.

Cartridge refs, pads and nets carry the prefix "cart." (cart.U3-11, cart./DATABUS0).
"""
import os, re, collections
import cfg
import parts, nets
from nets import Netlist

CART_PLD = {'U1': 'ATF22V10_CART'}
CONTACT_OHMS = 0.03          # one mated card-edge contact (ASSUMED; the Molex figure was not looked up)
SERIES_MAX = 100.0           # a resistor of this value or less is treated as part of the signal path


def rvalue(s):
    m = re.match(r'^\s*([0-9.]+)\s*([kKmMR]?)', s or '')
    if not m:
        return None
    return float(m.group(1)) * {'k': 1e3, 'K': 1e3, 'M': 1e6, 'm': 1e-3}.get(m.group(2), 1.0)


class System:
    """main_pcb, cart_pcb (or None), jumpers: refs of the jumpers that have a shunt fitted,
    e.g. ('JP1',) = STALL_IN joined to STALL_OUT (the no-cartridge bring-up setting)."""

    def __init__(self, main_pcb, cart_pcb=None, jumpers=()):
        self.main = Netlist(main_pcb)
        self.cart = Netlist(cart_pcb, pld_file=CART_PLD, prefix='cart.') if cart_pcb else None
        self.boards = [self.main] + ([self.cart] if self.cart else [])
        self.jumpers = tuple(jumpers)
        self.pins = collections.defaultdict(list)
        self.chip = {}
        self.pad = {}
        for b in self.boards:
            for n, ps in b.pins.items():
                self.pins[n] += ps
            self.chip.update(b.chip)
            for ch in b.chip.values():
                for p in ch['pins'].values():
                    self.pad[p['pad']] = p
        self.links = []                              # (padA, padB, ohms, what)
        self.pulls = collections.defaultdict(list)   # net -> [(pad, rail, ohms, ref)]
        self._passives()
        self._bridge()
        self.adj = collections.defaultdict(list)     # net -> [(other net, padHere, padThere, ohms, what)]
        for a, b, r, what in self.links:
            na, nb = self.pad[a]['net'], self.pad[b]['net']
            self.adj[na].append((nb, a, b, r, what))
            self.adj[nb].append((na, b, a, r, what))

    # ---------------------------------------------------------------- building
    def _passives(self):
        rails = {'+5V': 'vcc', '+3V3': 'vcc', 'GND': '0', 'GNDA': '0'}
        for ref, ch in self.chip.items():
            base = ref.split('.')[-1]
            ps = sorted(ch['pins'].values(), key=lambda p: (len(p['num']), p['num']))
            if re.match(r'RN\d', base):
                val = rvalue(ch['value'])
                com = ps[0]
                for p in ps[1:]:
                    self._two(p, com, val, ref, rails)
            elif re.match(r'R\d', base) and len(ps) == 2:
                self._two(ps[0], ps[1], rvalue(ch['value']), ref, rails)
            elif re.match(r'NT\d', base) and len(ps) == 2:
                if ps[0]['net'] not in rails and ps[1]['net'] not in rails:
                    self.links.append((ps[0]['pad'], ps[1]['pad'], 1e-3, ref))
            elif re.match(r'JP\d', base) and len(ps) == 2 and base in self.jumpers:
                self._two(ps[0], ps[1], 1e-3, ref, rails)

    def _two(self, a, b, val, ref, rails):
        if val is None or not a['net'] or not b['net']:
            return
        for x, y in ((a, b), (b, a)):
            if y['net'] in rails and x['net'] not in rails:
                self.pulls[x['net']].append((x['pad'], rails[y['net']], val, ref))
                return
        if a['net'] in rails or b['net'] in rails:
            return
        if val <= SERIES_MAX and not a['net'].startswith('unconnected') and not b['net'].startswith('unconnected'):
            self.links.append((a['pad'], b['pad'], val, ref))

    def _bridge(self):
        """join main J8 to the cartridge edge connector contact by contact"""
        self.contacts = []                           # (contact, main net, cart net)
        if not self.cart:
            return
        mj = {p['num']: p for p in self.main.chip['J8']['pins'].values()}
        cj = {p['num']: p for p in self.cart.chip['cart.J1']['pins'].values()}
        for num, mp in sorted(mj.items()):
            cp = cj.get(num)
            if cp is None:
                continue
            self.contacts.append((num, mp['net'], cp['net']))
            sig = lambda n: n and n not in nets.POWER_NETS and 'unconnected' not in n
            if sig(mp['net']) and sig(cp['net']):
                self.links.append((mp['pad'], cp['pad'], CONTACT_OHMS, 'J8'))
            elif sig(mp['net']) and cp['net'] in ('GND', 'GNDA'):
                self.pulls[mp['net']].append((mp['pad'], '0', CONTACT_OHMS, 'J8'))
            elif sig(mp['net']) and cp['net'] == '+5V':
                self.pulls[mp['net']].append((mp['pad'], 'vcc', CONTACT_OHMS, 'J8'))

    # ---------------------------------------------------------------- queries
    def board_of(self, net):
        return self.cart if (self.cart and net.startswith('cart.')) else self.main

    def geom(self, net):
        return self.board_of(net).geom(net)

    def signal_nets(self):
        out = []
        for b in self.boards:
            out += b.signal_nets()
        return sorted(out)

    def group_of(self, net):
        """(nets that are one circuit with `net`, links inside the group [(padA, padB, ohms)],
        pull resistors [(pad, rail, ohms)])"""
        grp, seen, todo, links = [], set(), [net], []
        while todo:
            n = todo.pop(0)
            if n in seen:
                continue
            seen.add(n)
            grp.append(n)
            for nb, a, b, r, what in self.adj.get(n, ()):
                if (b, a, r) not in links and (a, b, r) not in links:
                    links.append((a, b, r))
                if nb not in seen:
                    todo.append(nb)
        pulls = [(pad, rail, r) for n in grp for pad, rail, r, ref in self.pulls.get(n, ())]
        return grp, links, pulls

    def group_pins(self, net):
        return [p for n in self.group_of(net)[0] for p in self.pins[n]]

    def drivers(self, net):
        return [p for p in self.group_pins(net) if p['role'] in ('out', 'out3', 'io')]

    def receivers(self, net):
        return [p for p in self.group_pins(net) if p['role'] in ('in', 'clk', 'async', 'io')]

    def groups(self):
        """every signal circuit once: [(tuple of nets)]"""
        seen, out = set(), []
        for n in self.signal_nets():
            if n in seen:
                continue
            g = self.group_of(n)[0]
            seen.update(g)
            out.append(tuple(g))
        return out

    def static_level(self, net):
        """'1' / '0' if the circuit has no chip driver and is held by a resistor or strap, else None"""
        grp, links, pulls = self.group_of(net)
        if any(p['role'] in ('out', 'out3', 'io') and p['kind'] for n in grp for p in self.pins[n]):
            hard = [rail for pad, rail, r in pulls if r < 1.0]
            return {'vcc': '1', '0': '0'}[hard[0]] if hard else None
        if not pulls:
            return None
        rail = min(pulls, key=lambda x: x[2])[1]
        return '1' if rail == 'vcc' else '0'


def load(cart=True, jumpers=None, main_pcb=None, cart_pcb=None):
    main_pcb = main_pcb or cfg.MAIN_PCB
    cart_pcb = cart_pcb or cfg.CART_PCB
    if jumpers is None:
        jumpers = () if cart else ('JP1',)
    return System(main_pcb, cart_pcb if cart else None, jumpers)


if __name__ == '__main__':
    import sys
    s = load(cart='--nocart' not in sys.argv)
    gs = s.groups()
    print(len(s.signal_nets()), 'signal nets in', len(gs), 'circuits;', len(s.links), 'links')
    for g in gs:
        if len(g) > 1:
            d = [p['pad'] for p in s.drivers(g[0])]
            print('  %-60s drivers %s' % (' + '.join(g)[:60], ' '.join(d)[:90]))
    if s.cart:
        print('connector contacts whose net names differ between the boards:')
        for num, mn, cn in s.contacts:
            a, b = mn.split('/')[-1].replace('~{', '').replace('}', ''), cn.split('.', 1)[-1].split('/')[-1].replace('~{', '').replace('}', '')
            tail = lambda x: re.sub(r'^Net-\(J\d+-(\{slash\})?|\)$', '', x)
            if mn in nets.POWER_NETS and cn in nets.POWER_NETS:
                if mn != cn:
                    print('  %-4s main %-24s cart %s   <-- supply rails differ' % (num, mn, cn))
                continue
            if 'unconnected' in mn and 'unconnected' in cn:
                continue
            if tail(a) != tail(b):
                print('  %-4s main %-24s cart %s' % (num, mn, cn))
