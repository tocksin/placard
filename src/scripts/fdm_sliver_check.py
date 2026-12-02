#!/usr/bin/env python3
# fdm_sliver_check.py - usage: python3 fdm_sliver_check.py part1.stl part2.stl ...   (needs numpy and scipy)
# Date: 2026-12-02
# Finds narrow air gaps (default 0.05 to 1.0 mm) between two surfaces that face each other.
import sys, struct, numpy as np
from scipy.spatial import cKDTree
GMIN, GMAX, STEP = 0.05, 1.0, 0.4          # gap range to report (mm), surface sample spacing (mm)
def load(p):
    d = open(p, 'rb').read(); n = struct.unpack('<I', d[80:84])[0]
    a = np.frombuffer(d[84:84+n*50], dtype=np.dtype([('n','<3f4'),('v','<9f4'),('a','<u2')]))
    return a['v'].reshape(-1,3,3).astype(float)
rng = np.random.default_rng(1)
for f in sys.argv[1:]:
    T = load(f); n = np.cross(T[:,1]-T[:,0], T[:,2]-T[:,0]); area = np.linalg.norm(n, axis=1)/2
    ok = area > 1e-9; T, n, area = T[ok], n[ok]/(2*area[ok,None]), area[ok]
    cnt = np.maximum(1, np.ceil(area/STEP**2)).astype(int); idx = np.repeat(np.arange(len(T)), cnt)
    u, v = rng.random(len(idx)), rng.random(len(idx)); s = u+v > 1; u[s], v[s] = 1-u[s], 1-v[s]
    P = T[idx,0] + u[:,None]*(T[idx,1]-T[idx,0]) + v[:,None]*(T[idx,2]-T[idx,0]); N = n[idx]
    tree = cKDTree(P); gap = np.full(len(P), np.inf)
    for i, nb in enumerate(tree.query_ball_point(P, GMAX*1.05)):
        nb = np.array(nb); d = P[nb]-P[i]; along = d@N[i]
        lat = np.linalg.norm(d - along[:,None]*N[i], axis=1)
        m = (along > GMIN) & (along <= GMAX) & (lat < STEP) & (N[nb]@N[i] < -0.7)   # facing surface across air
        if m.any(): gap[i] = along[m].min()
    hit = np.isfinite(gap); print(f)
    if not hit.any(): print('  OK: no gaps narrower than %.1f mm' % GMAX); continue
    H = P[hit]; G = gap[hit]; lab = -np.ones(len(H), int); k = 0; t2 = cKDTree(H)   # cluster hits within 2 mm
    for i in range(len(H)):
        if lab[i] >= 0: continue
        stack = [i]; lab[i] = k
        while stack:
            for j in t2.query_ball_point(H[stack.pop()], 2.0):
                if lab[j] < 0: lab[j] = k; stack.append(j)
        k += 1
    for c in range(k):
        m = lab == c
        if m.sum() < 5: continue
        lo, hi = H[m].min(0), H[m].max(0)
        print(f'  gap {np.median(G[m]):.2f} mm  about {m.sum()*STEP**2/2:5.1f} mm2  x {lo[0]:.1f}..{hi[0]:.1f}  y {lo[1]:.1f}..{hi[1]:.1f}  z {lo[2]:.1f}..{hi[2]:.1f}')
