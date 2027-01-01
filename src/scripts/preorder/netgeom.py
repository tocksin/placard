"""netgeom.py : one net's copper as an electrical tree/graph: pad-to-pad path lengths, total
length, and the pieces needed to write a transmission-line netlist."""
import heapq, math, collections
import cfg
import brd


class NetGeom:
    def __init__(self, board, name):
        self.name = name
        g = board.graph(name)
        n = len(g['nodes'])
        par = list(range(n))

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a

        def union(a, b):
            a, b = find(a), find(b)
            if a != b:
                par[b] = a
        for kind, v, ks in g['vias']:
            for k in ks[1:]:
                union(ks[0], k)
        self.pad_nodes = {}
        for pname, ks in g['pads'].items():
            for k in ks[1:]:
                union(ks[0], k)
        self.nvias = len(g['vias'])
        self.via_nodes = [find(ks[0]) for kind, v, ks in g['vias'] if ks]
        self.edges = []          # (u, v, length mm, layer, width)
        self.adj = collections.defaultdict(list)
        for i, j, pc in g['edges']:
            u, v = find(i), find(j)
            if u == v:
                continue
            k = len(self.edges)
            self.edges.append((u, v, pc['len'], pc['layer'], pc['w']))
            self.adj[u].append((v, pc['len'], k))
            self.adj[v].append((u, pc['len'], k))
        self.unrouted = []
        for pname, ks in g['pads'].items():
            if ks:
                self.pad_nodes[pname] = find(ks[0])
            else:
                self.unrouted.append(pname)
        self.pos = {find(i): g['nodes'][i][1] for i in range(n)}
        self.total = sum(e[2] for e in self.edges)
        self.by_layer = collections.Counter()
        for e in self.edges:
            self.by_layer[e[3]] += e[2]
        self._dist = {}

    def dist_from(self, pad):
        if pad in self._dist:
            return self._dist[pad]
        src = self.pad_nodes.get(pad)
        d = {}
        if src is not None:
            d[src] = 0.0
            pq = [(0.0, src)]
            while pq:
                dd, u = heapq.heappop(pq)
                if dd > d.get(u, 1e18):
                    continue
                for v, L, k in self.adj[u]:
                    nd = dd + L
                    if nd < d.get(v, 1e18):
                        d[v] = nd
                        heapq.heappush(pq, (nd, v))
        self._dist[pad] = d
        return d

    def path(self, a, b):
        """shortest copper path length from pad a to pad b in mm (None if not joined by tracks)"""
        d = self.dist_from(a)
        nb = self.pad_nodes.get(b)
        return d.get(nb) if nb is not None else None

    def farthest(self, a):
        d = self.dist_from(a)
        return max(d.values()) if d else 0.0

    def is_tree(self):
        nodes = set()
        for u, v, L, lay, w in self.edges:
            nodes.add(u); nodes.add(v)
        return len(self.edges) == len(nodes) - 1


_cache = {}


def get(board, name):
    k = (board.path, name)
    if k not in _cache:
        _cache[k] = NetGeom(board, name)
    return _cache[k]


if __name__ == '__main__':
    B = brd.Board(cfg.MAIN_PCB)
    for nm in ('CLK', 'CLK_E'):
        g = get(B, nm)
        print(nm, 'total %.1f mm' % g.total, dict(g.by_layer), 'vias', g.nvias, 'tree' if g.is_tree() else 'has loops', 'unrouted', g.unrouted)
    g = get(B, 'CLK_E')
    for p in ('U11-1', 'U15-9', 'NT2-1'):
        print('  X1-8 ->', p, '%.1f' % g.path('X1-8', p))
    g = get(B, 'CLK')
    for p in sorted(g.pad_nodes, key=lambda p: g.path('NT2-2', p)):
        print('  NT2-2 ->', p, '%.1f' % g.path('NT2-2', p))
