// astar.c : grid A* for the PCB router (2 layers, 90-degree moves, layer 0 horizontal / layer 1 vertical preferred)
// build: gcc -O3 -shared -fPIC -o astar.so astar.c
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

typedef struct { float f; int32_t idx; } HE;
static HE *heap; static size_t hn, hcap;
static void hpush(float f,int32_t idx){
    if(hn==hcap){ hcap=hcap?hcap*2:1<<20; heap=realloc(heap,hcap*sizeof(HE)); }
    size_t i=hn++;
    while(i){ size_t p=(i-1)/2; if(heap[p].f<=f) break; heap[i]=heap[p]; i=p; }
    heap[i].f=f; heap[i].idx=idx;
}
static HE hpop(void){
    HE top=heap[0]; HE last=heap[--hn]; size_t i=0;
    for(;;){ size_t a=2*i+1,b=a+1,m=i; float fm=last.f;
        if(a<hn && heap[a].f<fm){ m=a; fm=heap[a].f; }
        if(b<hn && heap[b].f<fm){ m=b; }
        if(m==i) break; heap[i]=heap[m]; i=m; }
    heap[i]=last; return top;
}

/* bt[2][ny][nx] blocked for track; bv[ny][nx] blocked for via; ct[2][ny][nx] cell cost; cvia[ny][nx] via cost;
   H[ny][nx] heuristic (distance to goal in cells); src/goal[2][ny][nx]; field[ny][nx] no horizontal moves.
   out: path as (l,iy,ix) triplets, goal first; returns length (triplets) or 0 if none; expanded in *ne. */
/* astar2: as astar, with sinit[2][ny][nx] (may be NULL) = start cost of each source cell (length-budget repair: the copper
   distance from the driver to that tree cell, so the search minimises driver-to-load length, not just the new branch) */
/* astar3: nl layers (2 or 3). Layer 2 is the jumper layer (Justin 2026-11-10: short runs on the +5V inner plane in tough
   spots): no preferred direction, every run on it pays jentry once (when a source cell on it starts the path, or when a
   via enters it), its per-cell cost is in ct[2]. A via at a cell joins all layers (through via). A run on it is at most
   jmax cells long (the length of the cheapest way to each cell is what counts; 0 = no limit). */
/* turn costs as multiples of bend, by the angle of the turn (2026-12-09, Justin: 45-degree bends preferred, a square
   corner only at a via). Defaults 1,1,1 = every turn costs bend, as before. A turn at a via costs nothing (as before). */
static float turn45=1.0f, turn90=1.0f, turn135=1.0f;
void astar_turns(float t45,float t90,float t135){ turn45=t45; turn90=t90; turn135=t135; }

int astar3(int nl,int nx,int ny,int wx0,int wx1,int wy0,int wy1,
          const uint8_t *bt,const uint8_t *bv,const float *ct,const float *cvia,const float *H,
          const uint8_t *src,const uint8_t *goal,float against,float bend,const uint8_t *field,
          int32_t *out,int maxlen,int64_t *ne,int diag,const float *sinit,float jentry,int jmax)
{
    size_t N=(size_t)nx*ny, N2=(size_t)nl*N;
    float *dist=malloc(N2*sizeof(float)); int32_t *prev=malloc(N2*sizeof(int32_t)); uint8_t *closed=calloc(N2,1);
    int32_t *jlen=(nl>2&&jmax>0)?calloc(N,sizeof(int32_t)):NULL;
    for(size_t i=0;i<N2;i++) dist[i]=INFINITY;
    memset(prev,-1,N2*sizeof(int32_t));
    hn=0;
    for(int l=0;l<nl;l++) for(int iy=wy0;iy<wy1;iy++) for(int ix=wx0;ix<wx1;ix++){
        size_t c=(size_t)iy*nx+ix, s=l*N+c;
        if(src[s] && !bt[s]){ float d0=(sinit?sinit[s]:0.0f)+(l==2?jentry:0.0f); dist[s]=d0; hpush(d0+H[c],(int32_t)s); }
    }
    int64_t cnt=0; int32_t end=-1;
    while(hn){
        HE e=hpop(); size_t s=e.idx;
        if(closed[s]) continue; closed[s]=1; cnt++;
        if(goal[s]){ end=(int32_t)s; break; }
        int l=(int)(s/N); size_t c=s-l*N; int iy=c/nx, ix=c%nx; float d=dist[s];
        float cv = l==0?against:1.0f, ch = l==1?against:1.0f;
        int pdy=0,pdx=0; int32_t p=prev[s];
        if(p>=0 && (int)((size_t)p/N)==l){ size_t pc=p-l*N; pdy=iy-(int)(pc/nx); pdx=ix-(int)(pc%nx); }
        const int dys[8]={1,-1,0,0,1,1,-1,-1}, dxs[8]={0,0,1,-1,1,-1,1,-1};
        int nk=diag?8:4;
        for(int k=0;k<nk;k++){
            int dy=dys[k],dx=dxs[k]; int jy=iy+dy,jx=ix+dx;
            if(jy<wy0||jy>=wy1||jx<wx0||jx>=wx1) continue;
            size_t jc=(size_t)jy*nx+jx, js=l*N+jc;
            if(bt[js]) continue;
            if(dx && (field[c]||field[jc])) continue;
            float step;
            if(dy&&dx){ if(bt[l*N+(size_t)iy*nx+jx]||bt[l*N+(size_t)jy*nx+ix]) continue;
                /* diag>1: slack rule (Justin): a diagonal step needs diag-1 free cells beside it on both sides, otherwise the
                   search falls back to orthogonal steps in tight spots */
                int ok=1;
                for(int t=2;t<=diag&&ok;t++){
                    int ay=iy+t*dy, ax=ix+t*dx, by=jy-t*dy, bx=jx-t*dx;
                    if(ay>=wy0&&ay<wy1&&bt[l*N+(size_t)ay*nx+ix]) ok=0;
                    if(ax>=wx0&&ax<wx1&&bt[l*N+(size_t)iy*nx+ax]) ok=0;
                    if(by>=wy0&&by<wy1&&bt[l*N+(size_t)by*nx+jx]) ok=0;
                    if(bx>=wx0&&bx<wx1&&bt[l*N+(size_t)jy*nx+bx]) ok=0;
                }
                if(!ok) continue;
                step=1.41421356f*(0.5f*(cv+ch)); }
            else step=dx?ch:cv;
            if(jlen && l==2 && jlen[c]+1>jmax) continue;
            float nd=d+step*ct[js];
            if(p>=0 && (pdy||pdx) && (pdy!=dy||pdx!=dx)){ int dot=pdy*dy+pdx*dx; nd+=bend*(dot>0?turn45:(dot==0?turn90:turn135)); }
            if(nd<dist[js]){ dist[js]=nd; prev[js]=(int32_t)s; if(jlen&&l==2) jlen[jc]=jlen[c]+1; hpush(nd+H[jc],(int32_t)js); }
        }
        if(!bv[c]){
            for(int m=0;m<nl;m++){ if(m==l) continue; size_t ms=m*N+c;
                if(!bt[ms]){ float nd=d+cvia[c]+(m==2?jentry:0.0f); if(nd<dist[ms]){ dist[ms]=nd; prev[ms]=(int32_t)s; if(jlen&&m==2) jlen[c]=0; hpush(nd+H[c],(int32_t)ms); } } }
        }
    }
    *ne=cnt; int len=0;
    if(end>=0){
        int32_t s=end;
        while(s>=0 && len<maxlen){ int l=(int)((size_t)s/N); size_t c=s-l*N; out[3*len]=l; out[3*len+1]=c/nx; out[3*len+2]=c%nx; len++; s=prev[s]; }
    }
    free(dist); free(prev); free(closed); free(jlen);
    return len;
}

int astar(int nx,int ny,int wx0,int wx1,int wy0,int wy1,
          const uint8_t *bt,const uint8_t *bv,const float *ct,const float *cvia,const float *H,
          const uint8_t *src,const uint8_t *goal,float against,float bend,const uint8_t *field,
          int32_t *out,int maxlen,int64_t *ne,int diag)
{
    return astar3(2,nx,ny,wx0,wx1,wy0,wy1,bt,bv,ct,cvia,H,src,goal,against,bend,field,out,maxlen,ne,diag,NULL,0.0f,0);
}
int astar2(int nx,int ny,int wx0,int wx1,int wy0,int wy1,
          const uint8_t *bt,const uint8_t *bv,const float *ct,const float *cvia,const float *H,
          const uint8_t *src,const uint8_t *goal,float against,float bend,const uint8_t *field,
          int32_t *out,int maxlen,int64_t *ne,int diag,const float *sinit)
{
    return astar3(2,nx,ny,wx0,wx1,wy0,wy1,bt,bv,ct,cvia,H,src,goal,against,bend,field,out,maxlen,ne,diag,sinit,0.0f,0);
}

/* astar_d (2026-12-09): the same search with the direction of travel in the state (2 layers x 9 directions per cell;
   8 = no direction yet: a source cell or the far side of a via). With turn costs, the per-cell search above keeps one way
   into each cell and so makes bends it did not need (Justin's marks: a second bend into a pin, two bends out of a pin
   where one 45-degree turn would do). Extra rules, all in units of bend:
   tf[ny][nx] (may be NULL): factor on the turn cost at each cell (high in open space, 1 next to pins and other copper, so
       a sideways shift is made where something forces it, not early in the open);
   joglen, jogc: a turn the other way less than joglen cells after the last turn (a stair step) costs jogc more;
   chamlen: a second 45-degree turn the same way less than chamlen cells after the first is a square corner in all but
       name and costs what a square corner costs. Runs that start at a pin or a via are exempt from both. */
int astar_d(int nx,int ny,const uint8_t *bt,const uint8_t *bv,const float *ct,const float *cvia,const float *H,
            const uint8_t *src,const uint8_t *goal,float against,float bend,const uint8_t *field,
            int32_t *out,int maxlen,int64_t *ne,int diag,const float *tf,int joglen,float jogc,int chamlen)
{
    size_t N=(size_t)nx*ny, S=18*N;
    float *dist=malloc(S*sizeof(float)); uint8_t *pb=malloc(S); uint8_t *closed=calloc(S,1);
    if(!dist||!pb||!closed){ free(dist); free(pb); free(closed); *ne=-1; return 0; }
    for(size_t i=0;i<S;i++) dist[i]=INFINITY;
    memset(pb,0xFF,S);
    static const int dys[8]={1,-1,0,0,1,1,-1,-1}, dxs[8]={0,0,1,-1,1,-1,1,-1};
    size_t hn2=0, hcap2=1<<20; struct HE2 { float f; uint32_t lo; uint32_t hi; } *hp=malloc(hcap2*sizeof(*hp));
    #define PUSH(F,ST) do{ if(hn2==hcap2){ hcap2*=2; hp=realloc(hp,hcap2*sizeof(*hp)); } size_t i_=hn2++; float f_=(F); \
        while(i_){ size_t p_=(i_-1)/2; if(hp[p_].f<=f_) break; hp[i_]=hp[p_]; i_=p_; } \
        hp[i_].f=f_; hp[i_].lo=(uint32_t)((ST)&0xFFFFFFFFu); hp[i_].hi=(uint32_t)((uint64_t)(ST)>>32); }while(0)
    for(int l=0;l<2;l++) for(size_t c=0;c<N;c++){
        if(src[l*N+c] && !bt[l*N+c]){ size_t s=(size_t)(l*9+8)*N+c; dist[s]=0.0f; PUSH(H[c],s); }
    }
    int64_t cnt=0; int64_t end=-1; int maxrun=joglen>chamlen?joglen:chamlen;
    while(hn2){
        struct HE2 top=hp[0], last=hp[--hn2]; size_t i=0;
        for(;;){ size_t a=2*i+1,b=a+1,m=i; float fm=last.f;
            if(a<hn2 && hp[a].f<fm){ m=a; fm=hp[a].f; }
            if(b<hn2 && hp[b].f<fm){ m=b; }
            if(m==i) break; hp[i]=hp[m]; i=m; }
        hp[i]=last;
        size_t s=((size_t)top.hi<<32)|top.lo;
        if(closed[s]) continue; closed[s]=1; cnt++;
        int ld=(int)(s/N); size_t c=s-(size_t)ld*N; int l=ld/9, dr=ld%9; int iy=c/nx, ix=c%nx; float d=dist[s];
        if(goal[l*N+c]){ end=(int64_t)s; break; }
        float cv = l==0?against:1.0f, ch = l==1?against:1.0f;
        /* the run that ends here: its length and the direction before it (-1: it starts at a pin or a via, or is long) */
        int run=0, pdir=-1;
        if(dr<8 && maxrun>0){
            size_t st=s, cc=c;
            while(run<maxrun){
                int q=pb[st]; cc-=(size_t)((long)dys[dr]*nx+dxs[dr]); run++;
                if(q>=8) break;
                if(q!=dr){ pdir=q; break; }
                st=(size_t)(l*9+dr)*N+cc;
            }
        }
        for(int k=0;k<(diag?8:4);k++){
            int dy=dys[k],dx=dxs[k]; int jy=iy+dy,jx=ix+dx;
            if(jy<0||jy>=ny||jx<0||jx>=nx) continue;
            size_t jc=(size_t)jy*nx+jx;
            if(bt[l*N+jc]) continue;
            if(dx && (field[c]||field[jc])) continue;
            float step;
            if(dy&&dx){ if(bt[l*N+(size_t)iy*nx+jx]||bt[l*N+(size_t)jy*nx+ix]) continue;
                int ok=1;
                for(int t=2;t<=diag&&ok;t++){
                    int ay=iy+t*dy, ax=ix+t*dx, by=jy-t*dy, bx=jx-t*dx;
                    if(ay>=0&&ay<ny&&bt[l*N+(size_t)ay*nx+ix]) ok=0;
                    if(ax>=0&&ax<nx&&bt[l*N+(size_t)iy*nx+ax]) ok=0;
                    if(by>=0&&by<ny&&bt[l*N+(size_t)by*nx+jx]) ok=0;
                    if(bx>=0&&bx<nx&&bt[l*N+(size_t)jy*nx+bx]) ok=0;
                }
                if(!ok) continue;
                step=1.41421356f*(0.5f*(cv+ch)); }
            else step=dx?ch:cv;
            float nd=d+step*ct[l*N+jc];
            if(dr<8 && dr!=k){
                int dot=dys[dr]*dy+dxs[dr]*dx;
                nd+=bend*(dot>0?turn45:(dot==0?turn90:turn135))*(tf?tf[c]:1.0f);
                if(pdir>=0){
                    int s1=dxs[pdir]*dys[dr]-dys[pdir]*dxs[dr], s2=dxs[dr]*dy-dys[dr]*dx;
                    if(s1*s2<0 && run<joglen) nd+=jogc*bend;
                    if(s1*s2>0 && run<chamlen && dot>0 && dys[pdir]*dys[dr]+dxs[pdir]*dxs[dr]>0 && turn90>2*turn45) nd+=(turn90-2*turn45)*bend;
                }
            }
            size_t js=(size_t)(l*9+k)*N+jc;
            if(nd<dist[js]){ dist[js]=nd; pb[js]=(uint8_t)dr; PUSH(nd+H[jc],js); }
        }
        if(!bv[c]){
            int m=1-l; size_t ms=(size_t)(m*9+8)*N+c;
            if(!bt[m*N+c]){ float nd=d+cvia[c]; if(nd<dist[ms]){ dist[ms]=nd; pb[ms]=(uint8_t)(dr|0x10); PUSH(nd+H[c],ms); } }
        }
    }
    #undef PUSH
    *ne=cnt; int len=0;
    if(end>=0){
        size_t s=(size_t)end;
        for(;;){
            int ld=(int)(s/N); size_t c=s-(size_t)ld*N; int l=ld/9, dr=ld%9;
            if(len<maxlen && !(len && out[3*len-3]==l && (size_t)out[3*len-2]*nx+out[3*len-1]==c)){ out[3*len]=l; out[3*len+1]=c/nx; out[3*len+2]=c%nx; len++; }
            int q=pb[s];
            if(q==0xFF) break;
            if(q&0x10) s=(size_t)((1-l)*9+(q&0xF))*N+c;
            else s=(size_t)(l*9+q)*N+(c-(size_t)((long)dys[dr]*nx+dxs[dr]));
            if(len>=maxlen) break;
        }
    }
    free(dist); free(pb); free(closed); free(hp);
    return len;
}
