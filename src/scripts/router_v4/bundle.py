"""bundle.py in.kicad_pcb out.kicad_pcb : bundle-first routing (prototype, 2026-12-09).
Open connections whose two ends sit on neighboring pins of the same two parts are routed together as one band: the first
member is routed alone with a high bend cost, every next member is pulled into the lane PITCH cells beside the one
before it and may only change layer cheaply next to that one's via. The other open connections are then routed one at a
time around the bands. Nothing is ripped up: what does not fit stays open (finish with mroute3.py / mroute4.py).
env: PITCH (cells between band members, default 8 = 1.0 mm)  OFF (extra cost per cell outside the lane, 1.0)
     BBEND (bend cost while bundling, cells, 24)  VOFF (via cost factor away from the neighbor's via, 3)
     DIAG (1) 45-degree moves; T45 (0.5) T90 (3) T135 (6): cost of a turn in bend costs, by its angle (a turn at a via is free)
     DSTATE (1) direction-aware search astar_d; JOGLEN (mm, 3.0) JOGC (2): a turn back within JOGLEN of the last turn costs JOGC bends more;
     CHAMLEN (mm, 0.5): shorter chamfers cost a square corner; FREET (1.0) FREED (mm, 3.0): a turn FREED or more from any pin or copper costs 1+FREET times
     TRUNK (0 = off; N = nets touching N or more parts are routed whole before the bands, longest first)
     NEARPIN (mm, two pins are neighbors, 5.2)  WIN (search window margin mm, 20)  MINB (smallest band, 2)  ORDER (1 = widest band first)"""
import sys, os, math, time, collections
TOOLS=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,TOOLS)
src,dst=sys.argv[1:3]
import gridcore
from gridcore import *
from conn import conn
from scipy.ndimage import distance_transform_edt
PITCH=int(E('PITCH','8')); OFF=float(E('OFF','1.0')); BBEND=float(E('BBEND','24')); VOFF=float(E('VOFF','3')); NEARPIN=float(E('NEARPIN','5.2'))
WIN=float(E('WIN','20')); MINB=int(E('MINB','2'))
t0=time.time()
opens=conn(src)
b0,nets0,_,_,_=load(src); nid0={v:k for k,v in nets0.items()}
names=[n for n in opens if n not in ('GND','+5V')]
if E('NETS'): names=[l.strip() for l in open(E('NETS')[1:],encoding='utf-8') if l.strip()] if E('NETS').startswith('@') else E('NETS').split(',')
scope=[nid0[n] for n in names if n in nid0]
g=Grid(src,scope=scope); g.BEND=BBEND
g.DIAG=int(E('DIAG','1'))                    # 45-degree moves in the search (N>1: only with N-1 free cells beside)
T45=float(E('T45','0.5')); T90=float(E('T90','3')); T135=float(E('T135','6'))
if g.DIAG and hasattr(gridcore.lib,'astar_turns'):
    gridcore.lib.astar_turns.argtypes=[ctypes.c_float]*3; gridcore.lib.astar_turns(T45,T90,T135)
# direction-aware search (astar_d): exact turn costs, no stair steps, sideways shifts only where something forces them
g.DSTATE=int(E('DSTATE','1')) if hasattr(gridcore.lib,'astar_d') else 0
g.JOGLEN=int(float(E('JOGLEN','3.0'))/G); g.JOGC=float(E('JOGC','2')); g.CHAMLEN=int(float(E('CHAMLEN','0.5'))/G)
FREET=float(E('FREET','1.0')); FREED=float(E('FREED','3.0'))/G     # a turn FREED mm or more from any pin or other copper costs 1+FREET times as much
nets=g.nets; ny,nx=g.ny,g.nx
padsby=collections.defaultdict(list)
for p in g.pads:
    if p['kind']!='np_thru_hole' and p['net'] in g.scope: padsby[p['net']].append(p)
def pcell(p): return int(round((p['y']-g.oy)/G)),int(round((p['x']-g.ox)/G))
def labels(n): return g.components(n)
def lab_at(labs,p):
    iy,ix=pcell(p)
    for lb in labs:
        if lb[iy,ix]: return int(lb[iy,ix])
    for lb in labs:                        # centre cell not copper (odd pad): look around it
        w=lb[max(0,iy-4):iy+5,max(0,ix-4):ix+5]
        if w.any(): return int(w[w>0][0])
    return 0
def gmask(labs,lab,p=None):
    """cells of one connected piece; a bare pad is entered and left only at its centre so the track leaves it straight"""
    m={L:(labs[l]==lab) for l,L in enumerate(LAY)}
    if p is not None and sum(int(m[L].sum()) for L in LAY)<=2*int(math.pi*(1.3/G)**2):
        iy,ix=pcell(p); c={L:np.zeros((ny,nx),bool) for L in LAY}
        for L in LAY:
            if m[L][iy,ix]: c[L][iy,ix]=True
        if any(c[L].any() for L in LAY): return c
    return m
def search(n,a,goal,lane=None,soft=0.0,lock=()):
    for pad in (WIN,60,1e9):
        win=g.window([a,goal],pad) if pad<1e9 else (0,nx,0,ny)
        bt,bv=g.blocked(n,not soft,win); wx0,wx1,wy0,wy1=win; Wn=(slice(wy0,wy1),slice(wx0,wx1))
        ring=g.own_ring(n,win)
        ct=[1.0+g.RING*ring[l] for l in range(2)]; cvia=None
        if soft:                                   # other new routes may be crossed at a price; locked nets stay hard
            own=g.stamps.get(n,[]); g.apply_stamps(own,-1)
            ct=[ct[l]+soft*(g.occ_t[L][Wn]>0) for l,L in enumerate(LAY)]; cvia=g.VIA_COST*(1.0+soft*(g.occ_v[Wn]>0)).astype(np.float32)
            g.apply_stamps(own,1)
            for m in lock:
                for kind,L,j0,i0,mk in g.stamps.get(m,[]):
                    a0=max(j0,wy0); a1=min(j0+mk.shape[0],wy1); b0=max(i0,wx0); b1=min(i0+mk.shape[1],wx1)
                    if a1<=a0 or b1<=b0: continue
                    sub=mk[a0-j0:a1-j0,b0-i0:b1-i0]
                    if kind=='t': bt[LAY.index(L)][a0-wy0:a1-wy0,b0-wx0:b1-wx0]|=sub
                    else: bv[a0-wy0:a1-wy0,b0-wx0:b1-wx0]|=sub
        if lane is not None:
            lt,lv=lane; cvia=np.full((wy1-wy0,wx1-wx0),VOFF*g.VIA_COST,np.float32)
            for l,L in enumerate(LAY):
                sub=lt[L][wy0:wy1,wx0:wx1]
                if sub.any():
                    d=distance_transform_edt(~sub); ct[l]=ct[l]+OFF*(np.abs(d-PITCH)>0.75)
                else: ct[l]=ct[l]+OFF
            sv=lv[wy0:wy1,wx0:wx1]
            if sv.any(): cvia[distance_transform_edt(~sv)<=2.0*PITCH]=g.VIA_COST
            else: cvia[:]=g.VIA_COST*VOFF
        g.tf=None
        if g.DSTATE and FREET>0:
            near=bt[0]|bt[1]
            for m_ in (a,goal):
                for L in LAY: near=near|m_[L][wy0:wy1,wx0:wx1]
            g.tf=(1.0+FREET*np.minimum(1.0,distance_transform_edt(~near)/FREED)).astype(np.float32) if near.any() else None
        path,ne=g.astar(a,goal,bt,bv,ct,cvia,win)
        if path and len(path)>=2: return path
    return None
def victims(n,path):
    """paths of other nets that the new path collides with (clearance included)"""
    tm={L:np.zeros((ny,nx),bool) for L in LAY}; vm=np.zeros((ny,nx),bool)
    for kind,L,j0,i0,mk in g.path_stamps(path):
        if kind=='t': tm[L][j0:j0+mk.shape[0],i0:i0+mk.shape[1]]|=mk
        else: vm[j0:j0+mk.shape[0],i0:i0+mk.shape[1]]|=mk
    out=[]
    for m,paths in g.routes.items():
        if m==n: continue
        for p in paths:
            hit=False
            for i,(l,iy,ix) in enumerate(p):
                if tm[LAY[l]][iy,ix] or (i and p[i-1][0]!=l and (vm[iy,ix] or tm[LAY[1-l]][iy,ix])): hit=True; break
            if hit: out.append((m,p))
    return out
def add(n,path): g.set_route(n,g.routes.get(n,[])+[path])
def lane_of(path):
    lt={L:np.zeros((ny,nx),bool) for L in LAY}; lv=np.zeros((ny,nx),bool)
    for i,(l,iy,ix) in enumerate(path):
        lt[LAY[l]][iy,ix]=True
        if i and path[i-1][0]!=l: lv[iy,ix]=True
    return lt,lv
# ---- open connections as pin pairs: spanning tree over each net's connected pieces
tasks=[]
for n in g.scope:
    labs=labels(n); grp=collections.defaultdict(list)
    for p in padsby[n]:
        lb=lab_at(labs,p)
        if lb: grp[lb].append(p)
    ks=list(grp)
    if len(ks)<2: continue
    intree=[ks[0]]; rest=set(ks[1:])
    while rest:
        best=min(((abs(p['x']-q['x'])+abs(p['y']-q['y']),id(p),id(q),p,q,kb) for ka in intree for kb in rest for p in grp[ka] for q in grp[kb]),key=lambda t:t[:3])
        tasks.append(dict(n=n,a=best[3],b=best[4],d=best[0])); intree.append(best[5]); rest.discard(best[5])
print('open pin pairs',len(tasks),'in',len({t['n'] for t in tasks}),'nets',flush=True)
# ---- bands: pin pairs between the same two parts whose pins are neighbors at both ends
par=list(range(len(tasks)))
def f(i):
    while par[i]!=i: par[i]=par[par[i]]; i=par[i]
    return i
def near(p,q): return p['ref']==q['ref'] and math.hypot(p['x']-q['x'],p['y']-q['y'])<=NEARPIN
for i,t in enumerate(tasks):
    for j in range(i):
        u=tasks[j]
        if t['n']==u['n']: continue
        if near(t['a'],u['a']) and near(t['b'],u['b']): par[f(i)]=f(j)
        elif near(t['a'],u['b']) and near(t['b'],u['a']): par[f(i)]=f(j)
bands=collections.defaultdict(list)
for i,t in enumerate(tasks): bands[f(i)].append(t)
bands=[v for v in bands.values() if len(v)>=MINB]; inband={id(t) for v in bands for t in v}
for v in bands:
    ra=v[0]['a']['ref']
    for t in v:
        if t['a']['ref']!=ra and t['b']['ref']==ra: t['a'],t['b']=t['b'],t['a']
    xs=[t['a']['x'] for t in v]; ys=[t['a']['y'] for t in v]
    v.sort(key=(lambda t:t['a']['x']) if max(xs)-min(xs)>=max(ys)-min(ys) else (lambda t:t['a']['y']))
bands.sort(key=lambda v:(-len(v),sum(t['d'] for t in v)))
print('bands',len(bands),'sizes',collections.Counter(len(v) for v in bands).most_common(),'pin pairs in bands',sum(len(v) for v in bands),flush=True)
# ---- trunks: the nets that touch many parts go first, whole, so the bands cannot close their channels
TRUNK=int(E('TRUNK','0')); trunks=[]
if TRUNK:
    def span0(n):
        ps=padsby[n]; return (max(p['x'] for p in ps)-min(p['x'] for p in ps))+(max(p['y'] for p in ps)-min(p['y'] for p in ps))
    trunks=sorted([n for n in g.scope if len({p['ref'] for p in padsby[n]})>=TRUNK],key=lambda n:-span0(n))
    for n in trunks:
        while True:
            labs=labels(n); ids=sorted({int(x) for lb in labs for x in np.unique(lb) if x},key=lambda k:sum(int((lb==k).sum()) for lb in labs))
            if len(ids)<2: break
            k=ids[0]; a={L:(labs[l]==k) for l,L in enumerate(LAY)}; rest={L:(labs[l]>0)&(labs[l]!=k) for l,L in enumerate(LAY)}
            one_pad=[p for p in padsby[n] if lab_at(labs,p)==k]
            if len(one_pad)==1: a=gmask(labs,k,one_pad[0])
            path=search(n,a,rest)
            if path is None: break
            add(n,path)
    print('trunks',len(trunks),[nets[n] for n in trunks],round(time.time()-t0),'s',flush=True)
done=0; fail=[]; inlane=0
for v in bands:
    prev=None
    for t in v:
        n=t['n']; labs=labels(n); la,lb=lab_at(labs,t['a']),lab_at(labs,t['b'])
        if la==lb: continue                       # already joined by an earlier path of the same net
        path=search(n,gmask(labs,la,t['a']),gmask(labs,lb,t['b']),lane_of(prev) if prev else None)
        if path is None: fail.append(t); continue
        add(n,path); done+=1; prev=path; t['path']=path
    print('band',v[0]['a']['ref'],'-',v[0]['b']['ref'],len(v),[nets[t['n']] for t in v],'ok' if all('path' in t for t in v) else 'partial',round(time.time()-t0),'s',flush=True)
print('band pin pairs routed',done,'failed',len(fail),flush=True)
# ---- everything else: join each net's pieces one at a time, short nets first
g.BEND=float(E('SBEND',str(BBEND)))
def span(n):
    ps=padsby[n]; return (max(p['x'] for p in ps)-min(p['x'] for p in ps))+(max(p['y'] for p in ps)-min(p['y'] for p in ps)) if ps else 0
def join(n,soft=0.0,lock=()):
    """join the net's pieces; returns True when it is one piece, and the nets whose paths were lifted on the way"""
    lifted=set()
    while True:
        labs=labels(n); ids=sorted({int(x) for lb in labs for x in np.unique(lb) if x},key=lambda k:sum(int((lb==k).sum()) for lb in labs))
        if len(ids)<2: return True,lifted
        k=ids[0]; a={L:(labs[l]==k) for l,L in enumerate(LAY)}; rest={L:(labs[l]>0)&(labs[l]!=k) for l,L in enumerate(LAY)}
        one_pad=[p for p in padsby[n] if lab_at(labs,p)==k]
        if len(one_pad)==1: a=gmask(labs,k,one_pad[0])
        path=search(n,a,rest)
        if path is None and soft:
            path=search(n,a,rest,soft=soft,lock=lock)
            if path is not None:
                for m,p in victims(n,path):
                    g.set_route(m,[q for q in g.routes[m] if q is not p]); lifted.add(m)
        if path is None: return False,lifted
        add(n,path)
RIP=float(E('RIP','40')); RIPMAX=int(E('RIPMAX','4')); TRIES=int(E('TRIES','600'))
queue=collections.deque(sorted(g.scope,key=span)); ripped=collections.Counter(); left=[]; tries=0
while queue and tries<TRIES:
    n=queue.popleft(); tries+=1
    lock=[m for m in g.scope if ripped[m]>=RIPMAX]
    ok,lifted=join(n,RIP,lock)
    for m in lifted:
        ripped[m]+=1
        if m not in queue: queue.append(m)
    if not ok and n not in left: left.append(nets[n])
    if lifted: print('rip',nets[n],'lifted',[nets[m] for m in lifted],'queue',len(queue),flush=True)
left=[]
for n in g.scope:
    labs=labels(n)
    if len({int(x) for lb in labs for x in np.unique(lb) if x})>1: left.append(nets[n])
print('nets left open',len(left),left,flush=True)
g.write_out(dst)
open(dst+'.nets','w',encoding='utf-8').write('\n'.join(nets[n] for n in g.scope)+'\n')
open(dst+'.bands','w',encoding='utf-8').write('\n'.join(' '.join(nets[t['n']] for t in v) for v in bands)+'\n')
print('total',round(time.time()-t0),'s')
