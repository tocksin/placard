"""brd.py : load a KiCad .kicad_pcb and give nets, pads, track segments, vias and per-net copper graphs.
Used by the pre-order checks. Reuses nothing from the router so it can run on any board file."""
import re, math, heapq, collections
TOK = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')
def parse(s):
    stack=[[]]
    for m in TOK.finditer(s):
        t=m.group()
        if t=='(': stack.append([])
        elif t==')':
            x=stack.pop(); stack[-1].append(x)
        else:
            if t[0]=='"': t=t[1:-1].replace('\\"','"').replace('\\\\','\\')
            stack[-1].append(t)
    return stack[0][0]
def find(node,key): return [c for c in node if isinstance(c,list) and c and c[0]==key]
def one(node,key):
    r=find(node,key); return r[0] if r else None
def rot(x,y,a):
    r=math.radians(a); return (x*math.cos(r)+y*math.sin(r), -x*math.sin(r)+y*math.cos(r))

class Board:
    def __init__(self,path):
        self.path=path
        b=self.b=parse(open(path).read())
        self.nets={int(n[1]):n[2] for n in find(b,'net')}
        self.nid={v:k for k,v in self.nets.items()}
        self.pads=[]; self.fps={}
        for fp in find(b,'footprint'):
            ref=([p[2] for p in find(fp,'property') if p[1]=='Reference']+[t[2] for t in find(fp,'fp_text') if t[1]=='reference'])[0]
            val=([p[2] for p in find(fp,'property') if p[1]=='Value']+[t[2] for t in find(fp,'fp_text') if t[1]=='value']+[''])[0]
            at=one(fp,'at'); x0,y0=float(at[1]),float(at[2]); a=float(at[3]) if len(at)>3 else 0
            self.fps[ref]=dict(ref=ref,x=x0,y=y0,ang=a,lib=fp[1],value=val,layer=one(fp,'layer')[1],node=fp)
            for p in find(fp,'pad'):
                pa=one(p,'at'); px,py=float(pa[1]),float(pa[2]); pang=float(pa[3]) if len(pa)>3 else 0
                dx,dy=rot(px,py,a)
                sz=one(p,'size'); w,h=float(sz[1]),float(sz[2])
                n=one(p,'net'); dr=one(p,'drill')
                drill=0.0
                if dr:
                    vals=[v for v in dr[1:] if not isinstance(v,list) and v!='oval']
                    drill=float(vals[0]) if vals else 0.0
                self.pads.append(dict(ref=ref,num=p[1],kind=p[2],shape=p[3],x=x0+dx,y=y0+dy,ang=pang,w=w,h=h,
                    layers=one(p,'layers')[1:],net=int(n[1]) if n else 0,netname=n[2] if n else '',drill=drill,
                    lx=px,ly=py))
        self.segs=collections.defaultdict(list); self.vias=collections.defaultdict(list)
        for s in find(b,'segment'):
            n=int(one(s,'net')[1])
            self.segs[n].append(dict(layer=one(s,'layer')[1],a=tuple(map(float,one(s,'start')[1:3])),b=tuple(map(float,one(s,'end')[1:3])),w=float(one(s,'width')[1])))
        for s in find(b,'arc'):
            n=int(one(s,'net')[1])
            a=tuple(map(float,one(s,'start')[1:3])); m=tuple(map(float,one(s,'mid')[1:3])); e=tuple(map(float,one(s,'end')[1:3]))
            self.segs[n].append(dict(layer=one(s,'layer')[1],a=a,b=m,w=float(one(s,'width')[1])))
            self.segs[n].append(dict(layer=one(s,'layer')[1],a=m,b=e,w=float(one(s,'width')[1])))
        for v in find(b,'via'):
            n=int(one(v,'net')[1])
            self.vias[n].append(dict(at=tuple(map(float,one(v,'at')[1:3])),size=float(one(v,'size')[1]),drill=float(one(v,'drill')[1])))
        self.padsby=collections.defaultdict(list)
        for p in self.pads: self.padsby[p['net']].append(p)
    def netpads(self,name): return self.padsby[self.nid[name]]
    def pad(self,ref,num):
        for p in self.pads:
            if p['ref']==ref and p['num']==str(num): return p
    # ---- copper graph of one net: nodes = (layer,x,y) points, edges = track pieces with length/width/layer
    def graph(self,name,tol=0.16):
        """Track pieces of one net, split at every junction.  Points on one layer closer than
        tol (about half a track width) are the same node, so a track that ends inside another
        track's width is joined to it.  Duplicate pieces laid over each other are dropped."""
        n=self.nid[name]; segs=self.segs[n]; vias=self.vias[n]; pads=self.padsby[n]
        pts=[]
        for s in segs: pts+= [(s['layer'],s['a']),(s['layer'],s['b'])]
        for v in vias: pts.append((None,v['at']))
        for p in pads:
            lays=[l for l in p['layers'] if l.endswith('.Cu')]
            pts.append((None if ('*.Cu' in p['layers'] or len(lays)>1) else (lays[0] if lays else None),(p['x'],p['y'])))
        pieces=[]
        for s in segs:
            ax,ay=s['a']; bx,by=s['b']; L=math.hypot(bx-ax,by-ay)
            if L<1e-9: continue
            cuts=[0.0,L]
            ux,uy=(bx-ax)/L,(by-ay)/L
            for lay,(px,py) in pts:
                if lay is not None and lay!=s['layer']: continue
                t=(px-ax)*ux+(py-ay)*uy
                if 0.02<t<L-0.02:
                    d=abs((px-ax)*uy-(py-ay)*ux)
                    if d<=s['w']/2+0.01: cuts.append(t)
            cuts=sorted(cuts)
            cc=[cuts[0]]
            for c in cuts[1:]:
                if c-cc[-1]>0.02: cc.append(c)
            if L-cc[-1]<=0.02 and len(cc)>1 and cc[-1]!=L: cc[-1]=L
            for t0,t1 in zip(cc,cc[1:]):
                pieces.append(dict(layer=s['layer'],a=(ax+ux*t0,ay+uy*t0),b=(ax+ux*t1,ay+uy*t1),w=s['w'],len=t1-t0))
        # cluster end points per layer
        nodes=[]; grid=collections.defaultdict(list); cell=tol
        def nid_of(layer,p):
            gx,gy=int(math.floor(p[0]/cell)),int(math.floor(p[1]/cell))
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    for i in grid[(layer,gx+dx,gy+dy)]:
                        q=nodes[i][1]
                        if math.hypot(p[0]-q[0],p[1]-q[1])<=tol: return i
            nodes.append((layer,p)); grid[(layer,gx,gy)].append(len(nodes)-1); return len(nodes)-1
        edges=[]; seen={}
        for pc in sorted(pieces,key=lambda pc:-pc['len']):
            i=nid_of(pc['layer'],pc['a']); j=nid_of(pc['layer'],pc['b'])
            if i==j: continue
            k=(min(i,j),max(i,j),pc['layer'])
            if k in seen and abs(seen[k]-pc['len'])<0.35: continue     # a second piece laid over the first
            seen[k]=pc['len']
            edges.append((i,j,pc))
        joins=[]
        for v in vias:
            ks=[i for i,(l,q) in enumerate(nodes) if math.hypot(q[0]-v['at'][0],q[1]-v['at'][1])<=max(tol,v['size']/2)]
            joins.append(('via',v,ks))
        padnode={}
        for p in pads:
            th='*.Cu' in p['layers']
            lays=[l for l in p['layers'] if l.endswith('.Cu')]
            ks=[i for i,(l,q) in enumerate(nodes) if (th or l in lays) and self._inpad(p,q)]
            padnode[f"{p['ref']}-{p['num']}"]=ks
        return dict(nodes=nodes,edges=edges,vias=joins,pads=padnode,padobjs={f"{p['ref']}-{p['num']}":p for p in pads})
    def _inpad(self,p,q):
        dx,dy=q[0]-p['x'],q[1]-p['y']
        if p['shape']=='circle': return math.hypot(dx,dy)<=p['w']/2+0.05
        a=self.fps[p['ref']]['ang']
        # pad sizes are given in the footprint frame; turn the offset back into it
        r=math.radians(a); lx=dx*math.cos(r)-dy*math.sin(r); ly=dx*math.sin(r)+dy*math.cos(r)
        return abs(lx)<=p['w']/2+0.05 and abs(ly)<=p['h']/2+0.05
    def total_len(self,name):
        n=self.nid[name]; return sum(math.hypot(s['b'][0]-s['a'][0],s['b'][1]-s['a'][1]) for s in self.segs[n])
