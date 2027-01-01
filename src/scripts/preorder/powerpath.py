"""powerpath.py BOARD.kicad_pcb NET:PADA:PADB ... [--um 35] [--grid 0.1]

DC resistance of the copper between two pads of a net, from the layout: tracks and filled
pours are put on a square grid per copper layer (sheet resistance rho / thickness per
square), layers are joined at vias and through-hole pads, and the network is solved with
1 A from pad A to pad B.  Use it on each net of a power input chain and add the parts'
own resistance from their datasheets.

Copper thickness is an input: outer layers of a standard 4-layer board are usually 35 um
finished, inner 17.5 um; take the board house's figure.  Temperature 40 C.
"""
import sys, re, math, argparse
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl
from matplotlib.path import Path
import brd

RHO = 1.72e-8 * (1 + 0.0039 * (40 - 20))      # ohm m, copper at 40 C


def zone_polys(txt, net):
    out = []
    for m in re.finditer(r'\(zone\s+\(net \d+\)\s+\(net_name "%s"\)' % re.escape(net), txt):
        d = 0
        j = m.start()
        while True:
            c = txt[j]
            if c == '(':
                d += 1
            elif c == ')':
                d -= 1
                if d == 0:
                    break
            j += 1
        blk = txt[m.start():j + 1]
        for fm in re.finditer(r'\(filled_polygon\s+\(layer "([^"]+)"\)(.*?)\n\s*\)\s*\n', blk, re.S):
            pts = [(float(a), float(b)) for a, b in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', fm.group(2))]
            if len(pts) >= 3:
                out.append((fm.group(1), pts))
    return out


def solve(b, txt, net, pa, pb, t_um, h):
    n = b.nid[net]
    segs, vias, pads = b.segs[n], b.vias[n], b.padsby[n]
    polys = zone_polys(txt, net)
    layers = sorted({s['layer'] for s in segs} | {l for l, _ in polys})
    xs = [p[0] for _, pp in polys for p in pp] + [s[k][0] for s in segs for k in ('a', 'b')] + [p['x'] for p in pads]
    ys = [p[1] for _, pp in polys for p in pp] + [s[k][1] for s in segs for k in ('a', 'b')] + [p['y'] for p in pads]
    x0, x1, y0, y1 = min(xs) - 2, max(xs) + 2, min(ys) - 2, max(ys) + 2
    nx, ny = int((x1 - x0) / h) + 1, int((y1 - y0) / h) + 1
    gx, gy = np.meshgrid(x0 + h * np.arange(nx), y0 + h * np.arange(ny))
    P = np.column_stack([gx.ravel(), gy.ravel()])
    cu = {}
    for lay in layers:
        m = np.zeros(nx * ny, bool)
        for l, pts in polys:
            if l == lay:
                m |= Path(pts).contains_points(P)
        for s in segs:
            if s['layer'] != lay:
                continue
            a, c = np.array(s['a']), np.array(s['b'])
            d = c - a
            L2 = float(d @ d)
            t = np.clip(((P - a) @ d) / L2, 0, 1) if L2 > 0 else np.zeros(len(P))
            m |= np.hypot(*(P - (a + np.outer(t, d))).T) <= s['w'] / 2
        cu[lay] = m.reshape(ny, nx)
    idx = {}
    k = 0
    for lay in layers:
        ii = -np.ones((ny, nx), int)
        w = np.argwhere(cu[lay])
        ii[cu[lay]] = np.arange(k, k + len(w))
        k += len(w)
        idx[lay] = ii
    N = k
    gs = (t_um * 1e-6) / RHO                    # conductance of one square
    rows, cols, vals = [], [], []

    def link(i, j, g):
        rows.extend((i, j, i, j)); cols.extend((i, j, j, i)); vals.extend((g, g, -g, -g))
    for lay in layers:
        ii = idx[lay]
        a, c = ii[:, :-1], ii[:, 1:]
        ok = (a >= 0) & (c >= 0)
        for i, j in zip(a[ok], c[ok]):
            link(i, j, gs)
        a, c = ii[:-1, :], ii[1:, :]
        ok = (a >= 0) & (c >= 0)
        for i, j in zip(a[ok], c[ok]):
            link(i, j, gs)

    def cells(x, y, r, lays):
        out = []
        for lay in lays:
            if lay not in idx:
                continue
            m = (np.hypot(gx - x, gy - y) <= r) & (idx[lay] >= 0)
            out.extend(idx[lay][m].tolist())
        return out
    big = 1e4                                   # a via or a pad barrel: far below a square
    for v in vias:
        cs = cells(v['at'][0], v['at'][1], v['size'] / 2, layers)
        for c in cs[1:]:
            link(cs[0], c, big)
    term = {}
    for p in pads:
        th = '*.Cu' in p['layers']
        lays = layers if th else [l for l in p['layers'] if l in layers]
        cs = cells(p['x'], p['y'], max(min(p['w'], p['h']) / 2, h), lays)
        for c in cs[1:]:
            link(cs[0], c, big)
        term['%s-%s' % (p['ref'], p['num'])] = cs
    if not term.get(pa) or not term.get(pb):
        return None, layers, polys
    G = sp.csr_matrix((vals, (rows, cols)), shape=(N, N))
    ia, ib = term[pa][0], term[pb][0]
    keep = np.array([i for i in range(N) if i != ib])
    I = np.zeros(N); I[ia] = 1.0
    Gk = G[keep][:, keep] + sp.identity(len(keep)) * 1e-9
    V = spl.spsolve(Gk.tocsc(), I[keep])
    r = float(V[np.where(keep == ia)[0][0]])
    return (r if r < 1e6 else None), layers, polys


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('board')
    ap.add_argument('hops', nargs='+')
    ap.add_argument('--um', type=float, default=35.0)
    ap.add_argument('--grid', type=float, default=0.1)
    a = ap.parse_args()
    b = brd.Board(a.board)
    txt = open(a.board).read()
    tot = 0.0
    for hop in a.hops:
        net, pa, pb = hop.split(':')
        r, layers, polys = solve(b, txt, net, pa, pb, a.um, a.grid)
        n = b.nid[net]
        wid = sorted({s['w'] for s in b.segs[n]})
        print('%-24s %-8s to %-8s  layers %s, %d pours, track widths %s mm: %s' % (net, pa, pb, ','.join(layers), len(polys), wid,
              'no copper path found' if r is None else '%.1f mohm' % (r * 1e3)))
        tot += r or 0.0
    print('copper in series: %.1f mohm at %.0f um, 40 C' % (tot * 1e3, a.um))
