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
