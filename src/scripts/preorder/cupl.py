"""cupl.py : read the subset of CUPL used by the Placard .pld sources into expression trees.

Only what the sources use: PIN declarations (with ! for an active-low pin), intermediate
variables, equations with ! & # $ and parentheses, the extensions .D .OE .AR .SP,
bracket lists on the left side, and the constants 'b'0 / 'b'1.
An expression is a nested tuple: ('var', name) ('const', 0|1) ('not', e) ('and', a, b)
('or', a, b) ('xor', a, b).
"""
import re


def strip_comments(s):
    return re.sub(r'/\*.*?\*/', ' ', s, flags=re.S)


TOK = re.compile(r"\s*('b'[01]|'h'[0-9A-Fa-f]+|[A-Za-z_][A-Za-z0-9_]*|[!&#$()])")


class Parser:
    def __init__(self, text):
        self.toks = []
        pos = 0
        text = text.strip()
        while pos < len(text):
            m = TOK.match(text, pos)
            if not m:
                raise ValueError('bad CUPL expression near: %r' % text[pos:pos + 30])
            self.toks.append(m.group(1))
            pos = m.end()
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else None

    def take(self):
        t = self.peek()
        self.i += 1
        return t

    # CUPL precedence: ! highest, then &, then #, then $
    def expr(self):
        e = self.orx()
        while self.peek() == '$':
            self.take()
            e = ('xor', e, self.orx())
        return e

    def orx(self):
        e = self.andx()
        while self.peek() == '#':
            self.take()
            e = ('or', e, self.andx())
        return e

    def andx(self):
        e = self.unary()
        while self.peek() == '&':
            self.take()
            e = ('and', e, self.unary())
        return e

    def unary(self):
        t = self.take()
        if t == '!':
            return ('not', self.unary())
        if t == '(':
            e = self.expr()
            assert self.take() == ')', 'missing )'
            return e
        if t.startswith("'b'"):
            return ('const', int(t[3:]))
        return ('var', t)


class Cupl:
    def __init__(self, path):
        self.path = path
        src = strip_comments(open(path, errors='replace').read())
        self.header = {}
        self.pins = {}      # name -> (pin number, active level: 1 = high, 0 = low)
        self.pinname = {}   # pin number -> name
        self.eq = {}        # (name, ext) -> expression; ext '' 'D' 'OE' 'AR' 'SP'
        self.inter = {}     # intermediate name -> expression
        for stmt in src.split(';'):
            s = ' '.join(stmt.split())
            if not s:
                continue
            m = re.match(r'(Name|PartNo|Date|Revision|Designer|Company|Assembly|Location|Device)\b\s*(.*)$', s, re.I)
            if m and '=' not in s:
                self.header[m.group(1).capitalize()] = m.group(2).strip()
                continue
            m = re.match(r'PIN\s+(\d+)\s*=\s*(!?)\s*([A-Za-z_][A-Za-z0-9_]*)$', s, re.I)
            if m:
                self.pins[m.group(3)] = (int(m.group(1)), 0 if m.group(2) else 1)
                self.pinname[int(m.group(1))] = m.group(3)
                continue
            if '=' not in s:
                raise ValueError('%s: cannot read statement: %s' % (path, s))
            lhs, rhs = s.split('=', 1)
            e = Parser(rhs).expr()
            lhs = lhs.strip()
            names = []
            m = re.match(r'\[(.*)\]\s*(\.\w+)?$', lhs)
            if m:
                ext = (m.group(2) or '').lstrip('.').upper()
                for part in m.group(1).split(','):
                    part = part.strip()
                    r = re.match(r'([A-Za-z_]+)(\d+)\.\.(?:[A-Za-z_]+)?(\d+)$', part)
                    if r:
                        a, b = int(r.group(2)), int(r.group(3))
                        step = 1 if b >= a else -1
                        names += ['%s%d' % (r.group(1), k) for k in range(a, b + step, step)]
                    else:
                        names.append(part)
            else:
                m = re.match(r'(!?)\s*([A-Za-z_][A-Za-z0-9_]*)\s*(\.\w+)?$', lhs)
                if not m:
                    raise ValueError('%s: cannot read left side: %s' % (path, lhs))
                if m.group(1):
                    e = ('not', e)
                ext = (m.group(3) or '').lstrip('.').upper()
                names = [m.group(2)]
            for n in names:
                if n in self.pins:
                    self.eq[(n, ext)] = e
                else:
                    assert ext == '', '%s: extension on a non-pin %s' % (path, n)
                    self.inter[n] = e

    def expand(self, e, depth=0):
        """replace intermediate variables by their expressions"""
        assert depth < 50, 'intermediate variables loop'
        k = e[0]
        if k == 'var':
            if e[1] in self.inter:
                return self.expand(self.inter[e[1]], depth + 1)
            assert e[1] in self.pins, '%s: unknown name %s' % (self.path, e[1])
            return e
        if k == 'const':
            return e
        if k == 'not':
            return ('not', self.expand(e[1], depth))
        return (k, self.expand(e[1], depth), self.expand(e[2], depth))


def evaluate(e, val):
    """val(name) -> numpy array or int (truth of the CUPL variable)"""
    k = e[0]
    if k == 'var':
        return val(e[1])
    if k == 'const':
        return e[1]
    if k == 'not':
        return 1 - evaluate(e[1], val)
    a, b = evaluate(e[1], val), evaluate(e[2], val)
    if k == 'and':
        return a & b
    if k == 'or':
        return a | b
    return a ^ b
