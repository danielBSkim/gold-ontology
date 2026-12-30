"""Search B: random system generator. A system = entry signal x timeframe x daily filter x time window x stop x target x trail x holding time x trades a day x direction.
Each random system is run unchanged on every market; results kept per market and per group. python gen.py N seed kind(real|fake) set out"""
import os; WORK=os.environ.get('MOMENTUM_WORK','data/momentum_portfolio/work')   # broker prices and results stay here, never on GitHub
from core import *
import sys,os,time
from numba import njit
CAL0=np.datetime64('2003-01-01')
@njit(cache=True)
def sim(O,H,L,C,half,day,slot,ix,sv,flt,sig,w0,w1,flat,stp,tgt,trl,hold,mx,out,cnt,cx):
    """ix,sv: candles with a signal and its side, filled at next open of the same day. stp,tgt,trl in daily-vol units (0 = none). hold in candles."""
    n=len(O); ntr=0; cur=-1; W=0; GP=0.; GL=0.; G=0.; free=0
    for u in range(len(ix)):
        k=ix[u]; i=k+1; s=sv[u]
        if i<free or i>=n: continue
        d=day[k]
        if d!=cur: cur=d; ntr=0
        if day[i]!=d or ntr>=mx or slot[i]>=flat or i==n-1 or day[i+1]!=d: continue
        if slot[k]<w0 or slot[k]>=w1 or sig[i]<=0 or (flt[k]!=2 and flt[k]!=s): continue
        e=O[i]; ei=i; ntr+=1; sgx=sig[i]*e; sp=e-s*stp*sgx if stp>0 else (0. if s>0 else 1e18); tp=e+s*tgt*sgx if tgt>0 else (1e18 if s>0 else 0.); best=e
        while True:
            x=0.; lastbar=(i==n-1) or day[i+1]!=d
            if slot[i]>=flat and i>ei: x=O[i]
            elif i-ei>=hold: x=O[i]
            elif s>0:
                if L[i]<=sp: x=min(O[i],sp) if i>ei else sp
                elif H[i]>=tp: x=tp
            else:
                if H[i]>=sp: x=max(O[i],sp) if i>ei else sp
                elif L[i]<=tp: x=tp
            if x==0. and lastbar: x=C[i]
            if x!=0.:
                g=s*(x-e)/sgx; r=g-cx*(half[ei]+half[i])/sig[ei]; out[d]+=r; cnt[d]+=1; G+=g
                if r>0: W+=1; GP+=r
                else: GL-=r
                free=i+1; break
            if trl>0:
                if s>0: best=max(best,H[i]); sp=max(sp,best-trl*sgx)
                else: best=min(best,L[i]); sp=min(sp,best+trl*sgx)
            i+=1
    return W,GP,GL,G
def ema(x,n): return pd.Series(x).ewm(span=n,adjust=False).mean().to_numpy()
def rsi(c,n):
    d=pd.Series(c).diff(); u=d.clip(lower=0).ewm(alpha=1/n).mean(); w=(-d.clip(upper=0)).ewm(alpha=1/n).mean(); return (100*u/(u+w+1e-12)).to_numpy()
class Flat:
    """real candles only, flattened, plus signal and filter libraries"""
    def __init__(f,m,start='2018-06-01',end='2024-01-01',dir=B5,flip=None):
        s=Mk(m,start,end,dir,flip); f.m=m; f.group=s.group; r=s.real.ravel(); a=lambda x:x.ravel()[r]
        f.O,f.H,f.L,f.C,f.half=map(a,(s.O,s.H,s.L,s.C,s.half)); f.slot=np.tile(np.arange(NS),s.N)[r]; di=np.repeat(np.arange(s.N),NS)[r]; f.di=di
        f.day=((s.days.values.astype('datetime64[D]')-CAL0).astype(int))[di]; f.sig=np.nan_to_num(np.where(s.good,s.sig,0))[di]; f.D=f.sig*f.C; f.s=s
        f.home={'us':(198,276),'eu':(120,222),'asia':(24,108),'crypto':(198,276),'alt':(198,276)}.get(f.group,(120,240)); f.lib(); f.filters()
        f.HT=f.half.astype(float)
    def tf(f,q):
        if q==5: e=np.arange(len(f.C)); return f.O,f.H,f.L,f.C,e
        b=f.di.astype(np.int64)*NS+f.slot//(q//5)*(q//5); st=np.flatnonzero(np.r_[True,b[1:]!=b[:-1]]); e=np.r_[st[1:]-1,len(b)-1]
        return f.O[st],np.maximum.reduceat(f.H,st),np.minimum.reduceat(f.L,st),f.C[e],e
    def put(f,name,q,e,v,both=True):
        z=np.zeros(len(f.C),np.int8); z[e]=np.nan_to_num(v).astype(np.int8); i=np.flatnonzero(z); f.S[(name,q)]=(i.astype(np.int32),z[i])
    def lib(f):
        f.S={}; sh=lambda x,k=1:pd.Series(x).shift(k).to_numpy()
        for q in(5,15,30,60):
            o,h,l,c,e=f.tf(q); D=f.D[e]; D=np.where(D>0,D,np.nan); R=lambda x,n:pd.Series(x).rolling(n); dd=f.di[e]; same=np.r_[False,dd[1:]==dd[:-1]]
            P=lambda nm,v:f.put(nm,q,e,v)
            for n in(12,24,48,96): 
                H,Lw=sh(R(h,n).max()),sh(R(l,n).min()); P(f'breakout{n}',(c>H)*1.-(c<Lw)); w=(H-Lw)/D; nar=w<pd.Series(w).rolling(500,min_periods=200).quantile(.25).to_numpy(); P(f'squeeze_breakout{n}',((c>H)*1.-(c<Lw))*nar)
                P(f'failed_break{n}',((l<Lw)&(c>Lw))*1.-((h>H)&(c<H)))
            for a,b in((5,20),(9,21),(20,50),(50,200)):
                x=ema(c,a)-ema(c,b); P(f'ema_cross{a}_{b}',np.sign(x)*(np.sign(x)!=np.sign(sh(x)))); 
                P(f'pullback{a}_{b}',np.sign(x)*((np.sign(x)>0)&(l<=ema(c,a))&(c>ema(c,a))|(np.sign(x)<0)&(h>=ema(c,a))&(c<ema(c,a))))
            for n,k in((2,10),(2,5),(7,25),(14,30)):
                r=rsi(c,n); P(f'rsi{n}_{k}_fade',(r<k)*1.-(r>100-k)); 
            r=rsi(c,14); P('rsi14_mom',((r>60)&(sh(r)<=60))*1.-((r<40)&(sh(r)>=40)))
            for n,k in((20,2),(20,2.5),(50,2)):
                ma,sd=R(c,n).mean().to_numpy(),R(c,n).std().to_numpy(); P(f'boll{n}_{k}_fade',(c<ma-k*sd)*1.-(c>ma+k*sd)); u=c>ma+k*sd; d=c<ma-k*sd; P(f'boll{n}_{k}_ride',(u&~sh(u).astype(bool))*1.-(d&~sh(d).astype(bool)))
            for n in(1,3,6,12):
                m=(c-sh(c,n))/D
                for k in(.25,.5,1.): kk=k*np.sqrt(n*q/60/4); P(f'thrust{n}_{k}',(m>kk)*1.-(m<-kk))
            up=(c>o)*1; dn=(c<o)*1
            for n in(3,4,5): P(f'streak{n}',(R(up,n).sum()==n)*1.-(R(dn,n).sum()==n)*1.)
            rg=h-l; body=np.abs(c-o); P('pin_bar',((np.minimum(o,c)-l>.6*rg)&(rg>R(rg,20).mean()))*1.-((h-np.maximum(o,c)>.6*rg)&(rg>R(rg,20).mean())))
            P('engulf',((c>o)&(sh(c)<sh(o))&(c>=sh(o))&(o<=sh(c)))*1.-((c<o)&(sh(c)>sh(o))&(c<=sh(o))&(o>=sh(c))))
            ins=(h<sh(h))&(l>sh(l)); pi=sh(ins).astype(bool); P('inside_break',(pi&(c>sh(h,2)))*1.-(pi&(c<sh(l,2)))); 
            big=(rg>2.5*sh(R(rg,20).mean()))&(body>.6*rg); P('big_bar',big*np.sign(c-o))
            mac=ema(c,12)-ema(c,26); si=ema(mac,9); x=mac-si; P('macd_cross',np.sign(x)*(np.sign(x)!=np.sign(sh(x))))
            tp=(h+l+c)/3; # session average price from the day start
            cs=pd.Series(tp).groupby(dd).cumsum().to_numpy(); k_=pd.Series(tp).groupby(dd).cumcount().to_numpy()+1; tw=cs/k_; x=np.sign(c-tw); P('avgprice_cross',x*(x!=sh(x))*same)
            z=(c-tw)/D
            for k in(.4,.8): P(f'avgprice_stretch{k}',(z<-k)*1.-(z>k))
            # fair value gap (ICT) and market structure shift
            P('fvg',((l>sh(h,2))&(l-sh(h,2)>.05*D))*1.-((h<sh(l,2))&(sh(l,2)-h>.05*D)))
            sH,sL=sh(R(h,5).max(),3),sh(R(l,5).min(),3); sw=(R(l,6).min().to_numpy()<sh(R(l,48).min(),7)); sb=(R(h,6).max().to_numpy()>sh(R(h,48).max(),7)); P('sweep_shift',(sw&(c>sH))*1.-(sb&(c<sL)))
            # supertrend-like flip
            a=R(rg,14).mean().to_numpy(); mid=(R(h,20).max()+R(l,20).min()).to_numpy()/2; x=np.sign(c-mid); P('midline_flip',x*(x!=sh(x)))
            hd=pd.Series(rg).rolling(4).min().to_numpy()==rg; P('nr4_break',sh(hd).astype(bool)*((c>sh(h))*1.-(c<sh(l))))
        # day structure signals (5-minute clock)
        s=f.s; N=s.N; H,L,C,O=s.H,s.L,s.C,s.O; hi,lo,cl=np.nanmax(np.where(s.real,H,np.nan),1),np.nanmin(np.where(s.real,L,np.nan),1),C[:,-1]
        ph,pl,pc=[np.r_[np.nan,x[:-1]][f.di] for x in(hi,lo,cl)]; c=f.C; D=np.where(f.D>0,f.D,np.nan); e=np.arange(len(c)); a,b=f.home
        F=lambda nm,v:f.put(nm,5,e,v)
        F('prevday_break',(c>ph)*1.-(c<pl)); F('prevday_failed',((f.H>ph)&(c<ph-.03*D))*-1.+((f.L<pl)&(c>pl+.03*D)))
        fo=np.array([O[i][s.real[i]][0] if s.real[i].any() else np.nan for i in range(N)])
        ho=np.where(np.isfinite(O[:,a]),O[:,a],np.nan)
        for k in(.25,.5,.75): F(f'dayopen_break{k}',(c>fo[f.di]+k*D)*1.-(c<fo[f.di]-k*D)); F(f'homeopen_break{k}',((c>ho[f.di]+k*D)*1.-(c<ho[f.di]-k*D))*(f.slot>=a))
        for q in(3,6,12):
            rh,rl=np.nanmax(np.where(s.real[:,a:a+q],H[:,a:a+q],np.nan),1)[f.di],np.nanmin(np.where(s.real[:,a:a+q],L[:,a:a+q],np.nan),1)[f.di]; act=f.slot>=a+q
            F(f'open_range{q*5}',((c>rh)*1.-(c<rl))*act); F(f'open_range{q*5}_failed',(((f.H>rh)&(c<rh))*-1.+((f.L<rl)&(c>rl)))*act)
        if a>60:
            rh,rl=np.nanmax(np.where(s.real[:,12:a],H[:,12:a],-np.inf),1)[f.di],np.nanmin(np.where(s.real[:,12:a],L[:,12:a],np.inf),1)[f.di]; act=f.slot>=a; ok=np.isfinite(rh)&np.isfinite(rl)
            F('overnight_range_break',((c>rh)*1.-(c<rl))*act*ok); F('overnight_range_failed',(((f.H>rh)&(c<rh))*-1.+((f.L<rl)&(c>rl)))*act*ok)
        gap=(ho-cl_prev(cl,a,s))/(s.sig*ho); g=gap[f.di]; F('gap_go',np.sign(g)*(np.abs(g)>.3)*(f.slot==a+2)*(np.sign(c-ho[f.di])==np.sign(g))); F('gap_fade',-np.sign(g)*(np.abs(g)>.3)*(f.slot==a+2)*(np.sign(c-ho[f.di])==-np.sign(g)))
        for h in(0,30,60): F(f'clock_long{h}',(f.slot==max(a+h//5-1,24))*1.)
        f.names=[k for k,v in f.S.items() if len(v[0])>=100]
    def filters(f):
        """+1 only longs, -1 only shorts, 2 both, 0 none; known before the day starts, or from finished candles"""
        s=f.s; n=len(f.C); one=np.full(n,2,np.int8); f.F={'none':one}; cl=pd.Series(s.lc[:,-1]); up=lambda v:np.nan_to_num(np.sign(v)).astype(np.int8)
        for k in(5,20,60): v=up((cl-cl.rolling(k).mean()).shift(1).to_numpy())[f.di]; f.F[f'with_{k}d_trend']=v; f.F[f'against_{k}d_trend']=(-v).astype(np.int8)
        rg=pd.Series(np.log(np.nanmax(np.where(s.real,s.H,np.nan),1)/np.nanmin(np.where(s.real,s.L,np.nan),1))); q=(rg/rg.rolling(60,min_periods=30).median()).shift(1).to_numpy(); 
        f.F['after_quiet_day']=np.where(q<.8,2,0).astype(np.int8)[f.di]; f.F['after_wild_day']=np.where(q>1.25,2,0).astype(np.int8)[f.di]
        vv=pd.Series(s.sig); r=(vv/vv.rolling(250,min_periods=60).median()).to_numpy(); f.F['high_vol']=np.where(r>1.1,2,0).astype(np.int8)[f.di]; f.F['low_vol']=np.where(r<.9,2,0).astype(np.int8)[f.di]
        v=up(s.dr*1.); v=np.r_[0,v[:-1]].astype(np.int8)[f.di]; f.F['with_yesterday']=v; f.F['against_yesterday']=(-v).astype(np.int8)
        do=np.array([s.O[i][s.real[i]][0] if s.real[i].any() else np.nan for i in range(s.N)])[f.di]; v=up(f.C-do); f.F['with_today']=v; f.F['against_today']=(-v).astype(np.int8)
        f.F['longs']=np.ones(n,np.int8); f.F['shorts']=-np.ones(n,np.int8)
def cl_prev(cl,a,s): # price at the end of the previous home session
    b={'us':275,'eu':221,'asia':95}.get(s.group,240); return np.r_[np.nan,s.C[:-1,b]]
WIN=['all','home','home_first2h','before_home','us_hours']
def window(f,w):
    a,b=f.home
    return {'all':(18,264,276),'home':(a,b-12,b),'home_first2h':(a,a+24,b),'before_home':(18,a,min(a+24,276)),'us_hours':(198,258,276)}[w]
def draw(r,names,filts):
    k=names[r.integers(len(names))]
    stp=float(r.choice([0,.15,.25,.4,.6,1.])); tr=float(r.choice([0,0,0,.25,.5,1.]))
    rr=float(r.choice([0,0,1,1.5,2,3,5])); tgt=rr*(stp if stp>0 else .4)
    return dict(sig=k[0],tf=k[1],flip=int(r.choice([1,1,-1])),filt=filts[r.integers(len(filts))] if r.random()<.75 else 'none',win=WIN[r.integers(5)],stp=stp,tgt=round(tgt,3),trl=tr,hold=int(r.choice([6,12,36,72,300])),mx=int(r.choice([1,1,2,5])))
def run(f,c,ND,cx=1.):
    out=np.zeros(ND); cnt=np.zeros(ND); sg=f.S.get((c['sig'],c['tf']))
    if sg is None: return None
    ix,sv=sg
    if c['flip']<0: sv=-sv
    w0,w1,fl=window(f,c['win']); W,GP,GL,G=sim(f.O,f.H,f.L,f.C,f.HT,f.day,f.slot,ix,sv,f.F[c['filt']],f.sig,w0,w1,fl,c['stp'],c['tgt'],c['trl'],c['hold'],c['mx'],out,cnt,cx); return out,cnt,W,GP,GL,G
_F=None
def init(ms,flip,start,end):
    global _F,GR,DAYS,ND; _F=[Flat(m,start,end,B5,flip) for m in ms]; ND=int(max(f.day[-1] for f in _F))+1
    GR={}
    for i,f in enumerate(_F): GR.setdefault(f.group,[]).append(i)
    idx=[i for i,f in enumerate(_F) if f.group in('us','eu','asia')]
    if idx: GR['indices']=idx
    GR['everything']=list(range(len(_F))); GR={k:v for k,v in GR.items() if len(v)>1}
    # open days per group
    A=np.stack([np.bincount(np.unique(f.day),minlength=ND)>0 for f in _F]); DAYS={k:np.flatnonzero(A[v].any(0)) for k,v in GR.items()}; DAYS.update({f.m:np.flatnonzero(A[i]) for i,f in enumerate(_F)})
def many(a):
    seed,n=a; r=np.random.default_rng(seed); names=sorted(set().union(*[f.names for f in _F])); filts=sorted(_F[0].F); rows=[]
    for j in range(n):
        c=draw(r,names,filts); X=[run(f,c,ND) for f in _F]; base=(seed,j)
        for k,v in list(GR.items())+[(f.m,[i]) for i,f in enumerate(_F)]:
            Y=[X[i] for i in v if X[i] is not None]
            if not Y: continue
            d=DAYS[k]; p=sum(y[0] for y in Y)[d]; nt=sum(y[1].sum() for y in Y)
            if nt<150: continue
            sd=p.std(); 
            if sd<=0: continue
            h=len(p)//2; gl=sum(y[4] for y in Y); rows.append((*base,k,len(Y),nt,nt/len(d),p.mean()/sd*len(p)**.5,p[:h].sum(),p[h:].sum(),sum(y[2] for y in Y)/nt,sum(y[3] for y in Y)/max(gl,1e-9),p.sum()/nt,sum(y[5] for y in Y)/nt))
        if j==0: pass
    return pd.DataFrame(rows,columns='seed j where nm n perday t h1 h2 win pf net gross'.split()).astype({'t':'float32','h1':'float32','h2':'float32','win':'float32','pf':'float32','net':'float32','gross':'float32','perday':'float32'})
def config(seed,j,names,filts):
    r=np.random.default_rng(seed)
    for i in range(j+1): c=draw(r,names,filts)
    return c
if __name__=='__main__':
    from multiprocessing import Pool
    n,seed0,kind,tag=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3],sys.argv[4]; ms=sys.argv[5].split(',') if len(sys.argv)>5 else list(MK)[:16]; t0=time.time()
    ch=100; np_=int(os.environ.get('NP','4'))
    with Pool(np_,initializer=init,initargs=(ms,None if kind=='real' else int(kind[4:] or 1),'2018-06-01','2024-01-01')) as p: R=p.map(many,[(seed0+i,ch) for i in range(n//ch)],chunksize=1)
    o=pd.concat(R,ignore_index=True); o['kind']=kind; o.to_parquet(WORK+f'/gen_{tag}_{kind}_{seed0}.parquet'); print(kind,len(o),'market-tests',round(time.time()-t0),'s')
    print(o.groupby('where').t.agg(['size','max',*[(f'>{x}',lambda v,x=x:(v>x).mean()*1e4) for x in(2,2.5,3,3.5)]]).round(2).to_string())
