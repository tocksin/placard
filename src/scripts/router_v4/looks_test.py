"""looks_test.py : self-check of looks.py on two made-up boards with the same 8-net bus between two rows of pins.
'clean' = straight exits, one nested band, two corners per net, each cut at 45 degrees. 'messy' = each net bends at the pin, runs alone, steps
sideways every few mm, and changes layer through scattered vias. The clean board must score high and the messy one low."""
import os, sys, random, tempfile
TOOLS=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,TOOLS)
import looks
def board(tracks,vias):
    o=['(kicad_pcb (version 20221018)']+[f'(net {i+1} "N{i}")' for i in range(8)]
    for ref,x0,y0 in (('U1',20,20),('U2',80,60)):
        o.append(f'(footprint "row" (at {x0} {y0}) (property "Reference" "{ref}")')
        o+= [f'(pad "{i+1}" thru_hole circle (at {2.54*i} 0) (size 1.6 1.6) (drill 0.8) (layers "*.Cu") (net {i+1} "N{i}"))' for i in range(8)]
        o.append(')')
    o+= [f'(segment (start {a[0]:.3f} {a[1]:.3f}) (end {e[0]:.3f} {e[1]:.3f}) (width 0.3) (layer "{L}") (net {n}))' for n,L,a,e in tracks]
    o+= [f'(via (at {x:.3f} {y:.3f}) (size 0.8) (drill 0.4) (layers "F.Cu" "B.Cu") (net {n}))' for n,x,y in vias]
    return '\n'.join(o)+')\n'
def poly(n,L,pts): return [(n,L,a,e) for a,e in zip(pts,pts[1:])]
clean=[]; messy=[]; mv=[]; random.seed(1)
for i in range(8):
    xa,xb=20+2.54*i,80+2.54*i
    y=40-0.8*i; clean+=poly(i+1,'F.Cu',[(xa,20),(xa,y-1),(xa+1,y),(xb-1,y),(xb,y+1),(xb,60)])
    y=44-3*i; pts=[(xa,20),(xa+0.6,20.6),(xa+0.6,y)]; x=xa+0.6
    while x<xb-12:
        x+=4; y2=y+random.choice((-0.6,0.6)); pts+=[(x,y),(x,y2)]; y=y2
    vx=x+2+random.random()*4; pts.append((vx,y)); messy+=poly(i+1,'F.Cu',pts); mv.append((i+1,vx,y))
    messy+=poly(i+1,'B.Cu',[(vx,y),(xb-0.6,y),(xb-0.6,59.4),(xb,60)])
d=tempfile.mkdtemp(); res={}
for name,(t,v) in (('clean',(clean,[])),('messy',(messy,mv))):
    f=os.path.join(d,name+'.kicad_pcb'); open(f,'w').write(board(t,v)); res[name]=looks.measure(f)
    print(name,res[name]['tidiness'],{k:res[name][k] for k in ('bends','parallel','exits_straight','exits_together','vias','space','wander','squiggle')})
assert res['clean']['tidiness']>=85 and res['messy']['tidiness']<=35, 'looks.py no longer separates a clean bus from a messy one'
print('ok')
