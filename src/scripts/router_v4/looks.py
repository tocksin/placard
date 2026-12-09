"""looks.py pcb [pcb2 ...] [JSON=out.json] [LABELS=a,b,c] : tidiness score, how much a routed board looks hand-routed.
score.py measures cost (length, vias, rule breaks); this measures looks, from what Justin picked out on 2026-12-09 when he
judged pictures of human and autorouted boards (docs in README.md, "Tidiness score"). Scope: every signal net (not GND, +5V)
on F.Cu and B.Cu. Nine measurements, each mapped to 0..1 between a "bad" and a "good" anchor, then weighted to 0..100:
  bends      corners per pin-to-pin connection (a 90-degree turn made of two 45s counts once)            weight 30
  parallel   share of track in straight runs >= RUN mm that have another net's track parallel beside it  weight 20
  exits      pads left straight (>= EXIT mm before the first corner, or that corner only 45 degrees) and neighbor pins leaving together  weight 15
  vias       share of vias that sit in a row with another net's via (aligned, <= VROW mm apart)          weight 10
  space      share of track squeezed against a neighbor (gap <= TIGHT) with >= FREE mm empty on its other side   weight 10
  wander     share of track outside the box of the net's own pads (grown by BOX mm)                      weight 8
  squiggle   jogs (two opposite corners < JOG mm apart) and U-turns per metre of track                   weight 5
  angle      share of track off the 0/45/90 directions, not counting pieces within NEAR mm of a pad      weight 2
  square     share of same-layer corners that turn 90 degrees in one step instead of two 45s (Justin 2026-12-09:
             45-degree bends preferred, a square corner only where the track changes layer)                 weight 8
(bends, parallel and wander give up 5, 2 and 1 points of weight for it: see ANCH.)
Odd angles near pins are reported but never penalised (Justin: allowed in tight areas like BGAs or around pins)."""
import sys, os, math, json, collections
TOOLS=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,TOOLS)
from board import *
import numpy as np, shapely
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree
E=os.environ.get
RUN=float(E('RUN','5')); EXIT=float(E('EXIT','1.0')); VROW=float(E('VROW','2.6')); TIGHT=float(E('TIGHT','0.3')); FREE=float(E('FREE','1.5'))
BOX=float(E('BOX','3')); JOG=float(E('JOG','2.0')); NEAR=float(E('NEAR','2.5')); STEP=float(E('STEP','1.0')); PROBE=float(E('PROBE','3.0')); SIDE=float(E('SIDE','0.8'))
LAY=('F.Cu','B.Cu')
# (weight, bad, good): the value that scores 0 and the value that scores 1
ANCH=dict(bends=(25,7.0,2.0), parallel=(18,15.0,60.0), exits=(15,50.0,95.0), vias=(10,10.0,60.0), space=(10,6.0,0.0),
          wander=(7,6.0,0.0), squiggle=(5,25.0,0.0), angle=(2,3.0,0.0), square=(8,60.0,5.0))
def K(p): return (round(p[0],3),round(p[1],3))
def ang(a,e): return math.degrees(math.atan2(e[1]-a[1],e[0]-a[0]))
def dturn(a1,a2): return (a2-a1+180)%360-180

def measure(pcb):
    b,nets,fps,pads,edges=load(pcb)
    scope={n for n in nets if n and not nets[n].startswith('unconnected-') and nets[n] not in ('GND','+5V')}
    segs=[]; vias=[]
    for s in find(b,'segment'):
        L=one(s,'layer')[1]
        if L not in LAY: continue
        a=tuple(map(float,one(s,'start')[1:3])); e=tuple(map(float,one(s,'end')[1:3]))
        if math.dist(a,e)<1e-4: continue
        segs.append((int(one(s,'net')[1]),L,K(a),K(e),float(one(s,'width')[1])))
    for v in find(b,'via'):
        vias.append((int(one(v,'net')[1]),K(tuple(map(float,one(v,'at')[1:3]))),float(one(v,'size')[1])))
    viaat=collections.defaultdict(set)
    for n,at,sz in vias: viaat[n].add(at)
    padsby=collections.defaultdict(list)
    for p in pads:
        if p['kind']!='np_thru_hole': padsby[p['net']].append(p)
    # ---- chains: per net and layer, straight runs joined at plain two-segment corners
    runs=[]      # (net, layer, a, e, width) after joining collinear pieces
    bends=jogs=uturns=square=0
    exits=collections.defaultdict(list)   # pad index -> [(dir8, layer, clean)]
    padpoly=[pad_poly(p) for p in pads]; padidx=collections.defaultdict(list)
    for i,p in enumerate(pads): padidx[p['net']].append(i)
    bynl=collections.defaultdict(list)
    for s in segs:
        if s[0] in scope: bynl[(s[0],s[1])].append(s)
    for (n,L),ss in bynl.items():
        adj=collections.defaultdict(list)
        for i,(_,_,a,e,w) in enumerate(ss): adj[a].append(i); adj[e].append(i)
        stop={k for k in adj if len(adj[k])!=2 or k in viaat[n]}
        for k in list(adj):
            if k in stop: continue
            for i in padidx[n]:
                if padpoly[i].covers(Point(k)): stop.add(k); break
        used=set()
        def walk(start,i):
            pts=[start]; cur=start
            while True:
                used.add(i); a,e=ss[i][2],ss[i][3]; cur=e if a==cur else a; pts.append(cur)
                if cur in stop: return pts
                nx=[j for j in adj[cur] if j!=i]
                if not nx or nx[0] in used: return pts
                i=nx[0]
        chains=[]
        for k in stop:
            for i in adj[k]:
                if i not in used: chains.append((walk(k,i),ss[i][4]))
        for i in range(len(ss)):                      # closed loops with no stop node
            if i not in used: chains.append((walk(ss[i][2],i),ss[i][4]))
        for pts,w in chains:
            m=[pts[0],pts[1]]                         # join collinear
            for p in pts[2:]:
                if abs(dturn(ang(m[-2],m[-1]),ang(m[-1],p)))<0.5: m[-1]=p
                else: m.append(p)
            for a,e in zip(m,m[1:]):
                if math.dist(a,e)>1e-4: runs.append((n,L,a,e,w))
            turns=[dturn(ang(m[i-1],m[i]),ang(m[i],m[i+1])) for i in range(1,len(m)-1)]
            lens=[math.dist(a,e) for a,e in zip(m,m[1:])]
            corners=[]                                # (signed angle, index of the segment after it)
            i=0
            while i<len(turns):
                t=turns[i]
                if i+1<len(turns) and lens[i+1]<3.0 and t*turns[i+1]>0 and abs(t)<=46 and abs(turns[i+1])<=46:
                    corners.append((t+turns[i+1],i+2,i)); i+=2      # chamfered corner
                else:
                    corners.append((t,i+1,i)); i+=1
                    if abs(t)>=80: square+=1
            bends+=len(corners)
            for (t1,after1,_),(t2,_,before2) in zip(corners,corners[1:]):
                gap=sum(lens[after1:before2+1])
                if t1*t2<0 and gap<JOG: jogs+=1
                if t1*t2>0 and abs(t1+t2)>=170 and gap<3.0: uturns+=1
            # exits: chain ends that sit in a pad of this net
            for end,(p0,p1),outlen_i in ((0,(m[0],m[1]),0),(1,(m[-1],m[-2]),len(lens)-1)):
                for i in padidx[n]:
                    if L not in pads[i]['layers'] and '*.Cu' not in pads[i]['layers']: continue
                    if not padpoly[i].covers(Point(p0)): continue
                    inside=LineString([p0,p1]).intersection(padpoly[i]).length
                    out=lens[outlen_i]-inside
                    if out<=1e-3: break               # this piece never leaves the pad
                    d=ang(p0,p1); on45=abs(dturn(0,d)%45)<1 or abs(dturn(0,d)%45)>44
                    first=abs(turns[0] if end==0 else turns[-1]) if turns else 0
                    straight=len(m)==2 or out>=EXIT or first<=46   # no corner, far enough before the first one, or that corner is one 45-degree turn (Justin 2026-12-09)
                    exits[i].append((int(round(d/45))%8,L,bool(on45 and straight))); break
    track=sum(math.dist(a,e) for _,_,a,e,_ in runs)
    conns=sum(max(0,len(padsby[n])-1) for n in scope if any(r[0]==n for r in runs)) if runs else 0
    netsrouted={r[0] for r in runs}
    conns=sum(max(0,len(padsby[n])-1) for n in netsrouted)
    # ---- side probes: what sits beside each millimetre of track
    geoms=[]; gnet=[]; gkind=[]; gdir=[]; glay=[]
    for s in find(b,'segment'):
        L=one(s,'layer')[1]
        if L not in LAY: continue
        a=tuple(map(float,one(s,'start')[1:3])); e=tuple(map(float,one(s,'end')[1:3])); w=float(one(s,'width')[1])
        geoms.append(LineString([a,e]).buffer(w/2,4) if math.dist(a,e)>1e-4 else Point(a).buffer(w/2,4))
        gnet.append(int(one(s,'net')[1])); gkind.append(0); gdir.append(ang(a,e)%180); glay.append(L)
    for n,at,sz in vias:
        for L in LAY: geoms.append(Point(at).buffer(sz/2,8)); gnet.append(n); gkind.append(1); gdir.append(-1); glay.append(L)
    for p,g in zip(pads,padpoly):
        for L in LAY:
            if L in p['layers'] or '*.Cu' in p['layers']: geoms.append(g); gnet.append(p['net']); gkind.append(2); gdir.append(-1); glay.append(L)
    gnet=np.array(gnet); gkind=np.array(gkind); gdir=np.array(gdir); glay=np.array(glay); geoms=np.array(geoms,dtype=object)
    tot_samples=0; acc_long=0; crowded=0
    padpts=np.array([(p['x'],p['y']) for p in pads if p['kind']!='np_thru_hole'])
    for L in LAY:
        sel=np.where(glay==L)[0]; tree=STRtree(geoms[sel])
        S=[]                                           # (run id, point, unit normal, half width, net, dir)
        for ri,(n,l,a,e,w) in enumerate(runs):
            if l!=L: continue
            d=math.dist(a,e); k=max(1,int(round(d/STEP))); ux,uy=(e[0]-a[0])/d,(e[1]-a[1])/d
            for j in range(k):
                t=(j+0.5)*d/k; S.append((ri,a[0]+ux*t,a[1]+uy*t,-uy,ux,w/2,n,ang(a,e)%180,d/k))
        if not S: continue
        S=np.array(S); ns=len(S)
        res=[]
        for sgn in (1,-1):
            sx=S[:,1]+sgn*S[:,3]*(S[:,5]+0.01); sy=S[:,2]+sgn*S[:,4]*(S[:,5]+0.01)
            ex=S[:,1]+sgn*S[:,3]*(S[:,5]+PROBE); ey=S[:,2]+sgn*S[:,4]*(S[:,5]+PROBE)
            probes=shapely.linestrings(np.stack([np.stack([sx,sy],1),np.stack([ex,ey],1)],1))
            starts=shapely.points(sx,sy)
            qi,gi=tree.query(probes,predicate='intersects'); g=sel[gi]
            keep=gnet[g]!=S[qi,6].astype(int); qi,g=qi[keep],g[keep]
            dist=shapely.distance(starts[qi],geoms[g])
            gap=np.full(ns,np.inf); kind=np.full(ns,-1); par=np.zeros(ns,bool); nb=np.full(ns,-1)
            order=np.lexsort((dist,qi)); qi,g,dist=qi[order],g[order],dist[order]
            first=np.ones(len(qi),bool); first[1:]=qi[1:]!=qi[:-1]
            q=qi[first]; gap[q]=dist[first]; kind[q]=gkind[g[first]]; nb[q]=gnet[g[first]]
            dd=np.abs(gdir[g[first]]-S[q,7]); par[q]=(gkind[g[first]]==0)&((dd<1)|(dd>179))
            res.append((gap,kind,par,nb))
        (g1,k1,p1,n1),(g2,k2,p2,n2)=res
        crowd=((g1<=TIGHT)&(k1<2)&(g2>=FREE)&(k2!=2))|((g2<=TIGHT)&(k2<2)&(g1>=FREE)&(k1!=2))
        tot_samples+=S[:,8].sum(); crowded+=S[crowd,8].sum()
        rid=S[:,0].astype(int); inlong=np.zeros(ns,bool)   # stretches >= RUN mm on one straight run beside the SAME neighbor net
        for par,gp,nbn in ((p1,g1,n1),(p2,g2,n2)):
            ok=par&(gp<=SIDE); i=0
            while i<ns:
                if not ok[i]: i+=1; continue
                j=i
                while j<ns and ok[j] and rid[j]==rid[i] and nbn[j]==nbn[i]: j+=1
                if S[i:j,8].sum()>=RUN: inlong[i:j]=True
                i=j
        acc_long+=S[inlong,8].sum()
    # ---- exits
    ex_total=sum(len(v) for v in exits.values()); ex_clean=sum(1 for v in exits.values() for x in v if x[2])
    pairs=together=0
    byref=collections.defaultdict(list)
    for i in exits: byref[pads[i]['ref']].append(i)
    for ref,ii in byref.items():
        for x,i in enumerate(ii):
            for j in ii[x+1:]:
                if math.dist((pads[i]['x'],pads[i]['y']),(pads[j]['x'],pads[j]['y']))<=2.6:
                    pairs+=1; together+=bool({(d,l) for d,l,_ in exits[i]}&{(d,l) for d,l,_ in exits[j]})
    # ---- vias in rows
    sv=[(n,at) for n,at,sz in vias if n in scope]; inrow=0
    if sv:
        vt=STRtree([Point(at) for _,at in sv])
        for i,(n,at) in enumerate(sv):
            for j in vt.query(Point(at).buffer(VROW)):
                m,bt=sv[j]
                if m==n: continue
                dx,dy=abs(bt[0]-at[0]),abs(bt[1]-at[1])
                if math.hypot(dx,dy)<=VROW and (dx<0.06 or dy<0.06 or abs(dx-dy)<0.06): inrow+=1; break
    # ---- wandering and odd angles
    outside=0.0; odd_open=0.0; odd_near=0.0
    bb={}
    for n in netsrouted:
        ps=padsby[n]
        if ps: bb[n]=(min(p['x'] for p in ps)-BOX,min(p['y'] for p in ps)-BOX,max(p['x'] for p in ps)+BOX,max(p['y'] for p in ps)+BOX)
    ptree=STRtree([Point(x,y) for x,y in padpts])
    for n,L,a,e,w in runs:
        d=math.dist(a,e)
        if n in bb:
            x0,y0,x1,y1=bb[n]; k=max(1,int(d/STEP))
            for j in range(k):
                t=(j+0.5)/k; x=a[0]+(e[0]-a[0])*t; y=a[1]+(e[1]-a[1])*t
                if not (x0<=x<=x1 and y0<=y<=y1): outside+=d/k
        r=ang(a,e)%45
        if 0.5<r<44.5:
            mid=Point((a[0]+e[0])/2,(a[1]+e[1])/2)
            if len(ptree.query(mid.buffer(NEAR),predicate='intersects')): odd_near+=d
            else: odd_open+=d
    T=max(track,1e-9)
    m=dict(nets=len(netsrouted),connections=conns,track_m=round(track/1000,2),corners=bends,
           bends=round(bends/max(1,conns),2), parallel=round(100*acc_long/T,1),
           exits_straight=round(100*ex_clean/max(1,ex_total),1), exits_together=round(100*together/max(1,pairs),1),
           vias=round(100*inrow/max(1,len(sv)),1) if sv else 100.0, vias_n=len(sv),
           space=round(100*crowded/max(tot_samples,1e-9),2), wander=round(100*outside/T,2),
           jogs=jogs,uturns=uturns,square=round(100*square/max(1,bends),1),squiggle=round((jogs+uturns)/(T/1000),1),
           angle=round(100*odd_open/T,2), odd_near_pins=round(100*odd_near/T,2))
    m={k:(float(v) if isinstance(v,(np.floating,float)) else int(v) if isinstance(v,np.integer) else v) for k,v in m.items()}
    m['exits']=round((m['exits_straight']+m['exits_together'])/2,1)
    sub={}; tot=0.0
    for k,(wt,bad,good) in ANCH.items():
        s=min(1.0,max(0.0,(m[k]-bad)/(good-bad))); sub[k]=round(s,2); tot+=wt*s
    m['sub']=sub; m['tidiness']=round(tot,1)
    return m

if __name__=='__main__':
    files=sys.argv[1:]; labels=E('LABELS').split(',') if E('LABELS') else [os.path.basename(f).replace('.kicad_pcb','') for f in files]
    R=[measure(f) for f in files]
    rows=[('tidiness (0-100)','tidiness',''),('bends per connection','bends','bends'),('long parallel runs, % of track','parallel','parallel'),
          ('pads left straight, %','exits_straight','exits'),('neighbor pins leaving together, %','exits_together','exits'),
          ('vias in a row, %','vias','vias'),('squeezed with free room beside, % of track','space','space'),
          ('outside the net\'s own box, % of track','wander','wander'),('jogs + U-turns per metre','squiggle','squiggle'),
          ('square corners (not cut at 45), % of corners','square','square'),('odd angle in the open, % of track','angle','angle'),('odd angle near pins, % (not penalised)','odd_near_pins',''),
          ('track, m','track_m',''),('vias','vias_n',''),('nets routed','nets','')]
    print('| measure | '+' | '.join(labels)+' |'); print('|---|'+'---|'*len(labels))
    for name,k,s in rows:
        print(f'| {name} | '+' | '.join(f"{r[k]}"+(f" ({r['sub'][s]:.2f})" if s else '') for r in R)+' |')
    print('\n(In brackets: that measure\'s part score, 0 = bad anchor, 1 = good anchor. Weights and anchors: ANCH in looks.py.)')
    if E('JSON'): json.dump(dict(zip(labels,R)),open(E('JSON'),'w'),indent=1)
