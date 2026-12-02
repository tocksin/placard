#!/usr/bin/env python3
# fdm_fastener_check.py - usage: python3 fdm_fastener_check.py part.stl fasteners.json
# Date: 2026-12-02
# fasteners.json: list of {"name", "seat":[x,y,z], "axis":[ax,ay,az], "head_d", "head_h", "tool_d", "tool_len"}
#   all in the STL's own (print-orientation) coordinates, mm.
#   seat = centre of the flat surface the screw head, washer or nut bears on;
#   axis = unit direction pointing away from that surface, toward where the head and the tool sit.
# M3 button head with washer: head_d 7.0, head_h 2.2, tool_d 5.0, tool_len 40
import sys, json, struct, numpy as np
def load(p):
    d = open(p, 'rb').read(); n = struct.unpack('<I', d[80:84])[0]
    a = np.frombuffer(d[84:84+n*50], dtype=np.dtype([('n','<3f4'),('v','<9f4'),('a','<u2')]))
    return a['v'].reshape(-1,3,3).astype(float)
def inside(T, P):
    # ray-parity point-in-mesh test, ray in a skewed direction to avoid edge hits
    r = np.array([0.5773, 0.5774, 0.5772]); r /= np.linalg.norm(r)
    v0, e1, e2 = T[:,0], T[:,1]-T[:,0], T[:,2]-T[:,0]
    h = np.cross(r, e2); a = (e1*h).sum(1); ok = np.abs(a) > 1e-12; f = np.where(ok, 1/np.where(ok, a, 1), 0)
    out = []
    for p in P:
        s = p - v0; u = f*(s*h).sum(1); q = np.cross(s, e1); v = f*(q@r); t = f*(q*e2).sum(1)
        out.append(int(((u >= 0) & (v >= 0) & (u+v <= 1) & (t > 1e-9) & ok).sum()) % 2 == 1)
    return np.array(out)
def cyl_points(c, ax, r, z0, z1, nr=4, nt=24, nz=6):
    ax = np.array(ax, float); ax /= np.linalg.norm(ax)
    a = np.cross(ax, [1,0,0]) if abs(ax[0]) < .9 else np.cross(ax, [0,1,0]); a /= np.linalg.norm(a); b = np.cross(ax, a)
    pts = []
    for z in np.linspace(z0, z1, nz):
        pts.append(c + ax*z)
        for rr in np.linspace(r/nr, r, nr):
            for t in np.linspace(0, 2*np.pi, nt, endpoint=False):
                pts.append(c + ax*z + rr*(np.cos(t)*a + np.sin(t)*b))
    return np.array(pts)
T = load(sys.argv[1]); bad = 0
for f in json.load(open(sys.argv[2])):
    c = np.array(f['seat'], float)
    head = cyl_points(c, f['axis'], f['head_d']/2, 0.15, f['head_h'])
    tool = cyl_points(c, f['axis'], f['tool_d']/2, f['head_h'], f['tool_len'], nr=2, nt=12, nz=12)
    hh, th = inside(T, head), inside(T, tool)
    if hh.any() or th.any():
        bad += 1; P = np.vstack([head[hh], tool[th]])
        print(f"  BLOCKED {f['name']}: {hh.sum()} head/washer points, {th.sum()} tool-path points inside material; "
              f"nearest at {np.round(P[np.argmin(np.linalg.norm(P-c,axis=1))],1).tolist()}")
    else:
        print(f"  OK {f['name']}: head/washer and tool path clear")
print(sys.argv[1], 'FAIL' if bad else 'PASS')
