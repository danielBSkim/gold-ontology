"""Intraday lab engine and strategy families. Rules: RULES.md. Reads cached candles only; never trades."""
import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, sys
from numba import njit
from pathlib import Path as _P; D=str(_P(__file__).resolve().parents[2]/'data')+'/'
FILES=dict(gold='xauusd',ndx='us100',btc='btc',brent='brent',silver='silver')
NY,LD,UTC='America/New_York','Europe/London','UTC'
SESS={'ndx_NY':('ndx',NY,570,960),'gold_LD':('gold',LD,480,990),'gold_NY':('gold',NY,500,960),
 'silver_LD':('silver',LD,480,990),'silver_NY':('silver',NY,500,960),'brent_LD':('brent',LD,480,990),'brent_NY':('brent',NY,540,870),
 'btc_UTC':('btc',UTC,0,1200),'btc_NY':('btc',NY,570,960)}
FLOOR=dict(gold=.05,ndx=1.,btc=12.,brent=.02,silver=.01)
EXTRA=dict(gold=.10,ndx=.5,brent=.01,silver=.006)

def load(m,start='2018-06-01',end='2024-01-01'):
    d=pd.read_pickle(D+f'mt5_{FILES[m]}_1m.pkl')
    d=d[(d.utc>=start)&(d.utc<end)&(d[['open','high','low','close']]>0).all(axis=1)]
    d=d.drop_duplicates('utc',keep='last').sort_values('utc').reset_index(drop=True)
    if m!='btc': pass
    else: d=d[d.utc.dt.dayofweek<5].reset_index(drop=True)
    return d

class M:
    """one market: candles, trading day (17:00 New York roll), lagged daily volatility, cost"""
    def __init__(s,m,start='2018-06-01',end='2024-01-01',costx=1.):
        d=load(m,start,end); s.m=m; s.d=d
        s.o,s.h,s.l,s.c=[d[k].to_numpy(float) for k in('open','high','low','close')]
        t=d.utc.dt.tz_localize('UTC'); s.t=d.utc
        ny=t.dt.tz_convert(NY); s.day=((ny+pd.Timedelta(hours=7)).dt.tz_localize(None).dt.normalize()).to_numpy()
        s.loc={z:(lambda x:(x.dt.hour*60+x.dt.minute).to_numpy())(t.dt.tz_convert(z)) for z in(NY,LD,UTC)}
        dc=pd.Series(s.c).groupby(s.day).last(); r=np.log(dc).diff()
        sg=r.rolling(20,min_periods=15).std().shift(1); s.dc=dc
        s.sig=sg.reindex(s.day).to_numpy(); s.pc=dc.shift(1).reindex(s.day).to_numpy()
        g=pd.DataFrame(dict(h=s.h,l=s.l)).groupby(s.day).agg(dict(h='max',l='min')).shift(1)
        s.ph,s.pl=g.h.reindex(s.day).to_numpy(),g.l.reindex(s.day).to_numpy()
        s.D=s.pc*s.sig
        sp=np.maximum(d.spread_usd.to_numpy(float),FLOOR[m]); ex=s.c*1e-4 if m=='btc' else EXTRA[m]
        s.half=costx*(sp+ex)/2
        s.udays=dc.index
class S:
    """one market-session: minute of session k (-1 outside), arrays anchored at the session open"""
    def __init__(s,mk,name):
        m,z,a,b=SESS[name]; s.M=mk; s.name=name; mod=mk.loc[z]; s.L=b-a
        k=np.where((mod>=a)&(mod<b),mod-a,-1); 
        n=pd.Series(k>=0).groupby(mk.day).transform('sum').to_numpy(); k=np.where(n>=.8*s.L,k,-1)
        k=np.where(np.isfinite(mk.D)&(mk.D>0),k,-1); s.k=k; ins=k>=0
        s.ins=ins; day=pd.Series(mk.day)
        first=np.flatnonzero(ins&~np.r_[False,ins[:-1]&(mk.day[1:]==mk.day[:-1])])
        s.sid=np.where(ins,np.searchsorted(first,np.arange(len(k)),side='right')-1,-1); s.first=first
        s.last=np.r_[[np.flatnonzero(s.sid==-2)]] if False else None
        nxt=np.r_[s.sid[1:],-1]; s.end=ins&(nxt!=s.sid)     # last candle of the session
        so=np.full(len(k),np.nan); so[ins]=mk.o[first][s.sid[ins]]; s.so=so
        # session close-to-close reference: last price of the previous session
        endc=mk.c[s.end]; p=np.r_[np.nan,endc[:-1]]; pc=np.full(len(k),np.nan); pc[ins]=p[s.sid[ins]]; s.pc=pc
        tp=np.where(ins,(mk.h+mk.l+mk.c)/3,0.); cs=np.cumsum(tp); cs0=np.r_[0,cs][first]
        tw=np.full(len(k),np.nan); i=np.flatnonzero(ins); tw[i]=(cs[i]-cs0[s.sid[i]])/(i-first[s.sid[i]]+1); s.twap=tw
        s.days=pd.DatetimeIndex(mk.day[first])

@njit(cache=True)
def sim(o,h,l,c,half,ins,end,sid,sig,stop,tgt,hold,ex,follow,nsess):
    """sig: +1/-1/0 at a finished candle; fill next open. stop,tgt: distances (nan=none). hold: candles.
    ex: +1 closes longs, -1 closes shorts, 2 closes both (on close, fill next open). follow=1: opposite signal reverses."""
    n=len(o); pnl=np.zeros(nsess); T=[]; pos=0; e=0.; sp=0.; tp=0.; ei=0; ent=0
    pend=0; ps=0.; pt=0.; ph=0; hd=0; closeit=False
    for i in range(n):
        if not ins[i]:
            pend=0; continue
        if pos!=0 and closeit:
            x=o[i]; g=pos*(x-e)-half[i]-half[ei]; T.append((ei,i,pos,g)); pnl[sid[i]]+=g; pos=0
        closeit=False
        if pos==0 and pend!=0 and not end[i]:
            pos=pend; e=o[i]; ei=i; hd=ph; sp=e-pos*ps; tp=e+pos*pt
        pend=0
        if pos!=0:
            x=np.nan
            if not np.isnan(sp):
                if pos>0 and l[i]<=sp: x=min(o[i],sp)
                elif pos<0 and h[i]>=sp: x=max(o[i],sp)
            if np.isnan(x) and not np.isnan(tp):
                if pos>0 and h[i]>=tp: x=max(tp,tp)
                elif pos<0 and l[i]<=tp: x=tp
            if np.isnan(x) and end[i]: x=c[i]
            if not np.isnan(x):
                g=pos*(x-e)-half[i]-half[ei]; T.append((ei,i,pos,g)); pnl[sid[i]]+=g; pos=0
            else:
                if i-ei+1>=hd or ex[i]==2 or ex[i]==pos: closeit=True
                if follow and sig[i]==-pos: closeit=True
        if not end[i] and sig[i]!=0 and (pos==0 or (closeit and sig[i]==-pos)):
            pend=sig[i]; ps=stop[i]; pt=tgt[i]; ph=hold[i]
    return pnl,T

def run(s,sig,stop=np.nan,tgt=np.nan,hold=10**6,ex=None,follow=0,last=30):
    m=s.M; n=len(m.o); A=lambda x:np.broadcast_to(np.asarray(x,float),(n,)).copy()
    sig=np.where(s.ins&(s.k<s.L-last),np.nan_to_num(np.asarray(sig,float)),0).astype(np.int64)
    ex=np.zeros(n,np.int64) if ex is None else np.asarray(ex).astype(np.int64)
    p,T=sim(m.o,m.h,m.l,m.c,m.half,s.ins,s.end,s.sid,sig,A(stop),A(tgt),np.broadcast_to(np.asarray(hold,np.int64),(n,)).copy(),ex,follow,len(s.first))
    Dd=m.D[s.first]
    T=np.array(T) if T else np.zeros((0,4))
    tr=pd.DataFrame(T,columns=['i','j','dir','g']); ii=tr.i.astype(int).to_numpy(); tr['r']=tr.g/m.D[ii]
    tr['day']=m.day[ii]; tr['cost']=(m.half[ii]+m.half[tr.j.astype(int)])/m.D[ii]
    return pd.Series(p/Dd,s.days),tr

roll=lambda x,n:pd.Series(x).rolling(n)
def reg(x,n):
    """rolling straight-line fit: slope per candle, R2, end-of-line value, residual sd"""
    x=np.asarray(x,float); i=np.arange(len(x),dtype=float); x0=x-x[0]
    cs=np.r_[0,np.cumsum(x0)]; cx=np.r_[0,np.cumsum(x0*i)]; c2=np.r_[0,np.cumsum(x0*x0)]
    j=np.arange(n,len(x)+1); sx=cs[j]-cs[j-n]; sxt=cx[j]-cx[j-n]-(j-n)*sx; sxx=c2[j]-c2[j-n]
    tm=(n-1)/2; St=n*(n*n-1)/12; b=(sxt-tm*sx)/St; syy=np.maximum(sxx-sx*sx/n,1e-12); r2=np.clip(b*b*St/syy,0,1)
    f=sx/n+b*tm+x[0]; sd=np.sqrt(syy*(1-r2)/n)
    pad=lambda v:np.r_[np.full(n-1,np.nan),v]
    return pad(b),pad(r2),pad(f),pad(sd)
def bars(s,q):
    """closes of q-minute candles aligned to the session, and where they finish"""
    k=s.k; return s.ins&((k+1)%q==0)
def onbars(s,q,fn):
    """run fn(closes, highs, lows) on q-minute candles over all hours, put results back at the finishing minute"""
    m=s.M; b=(m.t.astype('int64').to_numpy()//(60*10**6*q)); e=np.r_[b[1:]!=b[:-1],True]; i=np.flatnonzero(e)
    st=np.r_[0,i[:-1]+1]; H=np.maximum.reduceat(m.h,st); Lw=np.minimum.reduceat(m.l,st)
    out=fn(m.c[i],H,Lw); r=[]
    for v in out:
        z=np.full(len(m.c),np.nan); z[i]=v; r.append(z)
    return r
nz=np.nan_to_num

# ---------------------------------------------------------------- families: each yields (setting, daily result, trades)
def noise_sigma(s,n):
    k=s.k; i=np.flatnonzero(s.ins); a=np.full((len(s.first),s.L),np.nan)
    a[s.sid[i],k[i]]=np.abs(s.M.c[i]/s.so[i]-1); a=pd.DataFrame(a).ffill(axis=1).rolling(n,min_periods=n).mean().shift(1).to_numpy()
    z=np.full(len(k),np.nan); z[i]=a[s.sid[i],k[i]]; return z
def noise(s,filt=None):
    m=s.M; chk=bars(s,30)
    for n in(14,30):
        for mult in(1.,1.5):
            g=noise_sigma(s,n)*mult; up=np.fmax(s.so,s.pc)*(1+g); dn=np.fmin(s.so,s.pc)*(1-g)
            sg=np.where(chk,(m.c>up)*1-(m.c<dn)*1,0)
            if filt is not None: sg=np.where(filt,sg,0)
            ex=np.where(chk,np.where(m.c<np.maximum(up,s.twap),1,0)+np.where(m.c>np.minimum(dn,s.twap),-1,0),0)
            both=chk&(m.c<np.maximum(up,s.twap))&(m.c>np.minimum(dn,s.twap)); ex=np.where(both,2,ex)
            yield f'{n}d x{mult}',*run(s,sg,ex=ex,follow=1,last=15)
def noise_har(s):
    m=s.M; i=np.flatnonzero(s.ins); r=np.zeros(len(m.c)); r[1:]=np.diff(np.log(m.c)); 
    rv=np.log(np.sqrt(pd.Series(r[i]**2).groupby(s.sid[i]).sum())+1e-6)
    X=pd.DataFrame({'d':rv.shift(1),'w':rv.shift(1).rolling(5).mean(),'m':rv.shift(1).rolling(22).mean()}); X['c']=1.
    y=rv.to_numpy(); Xa=X.to_numpy(); f=np.full(len(y),np.nan)
    for a in range(250,len(y),20):
        ok=np.isfinite(Xa[:a]).all(1); b=np.linalg.lstsq(Xa[:a][ok],y[:a][ok],rcond=None)[0]; f[a:a+20]=Xa[a:a+20]@b
    med=rv.shift(1).rolling(60).median().to_numpy(); hi=f>med; z=np.zeros(len(m.c),bool); z[i]=hi[s.sid[i]]
    yield from noise(s,z)
def orb(s):
    m=s.M
    for q in(5,15,30,60):
        hi=np.full(len(s.first),-np.inf); lo=np.full(len(s.first),np.inf); w=s.ins&(s.k<q); np.maximum.at(hi,s.sid[w],m.h[w]); np.minimum.at(lo,s.sid[w],m.l[w])
        H=np.where(s.ins,hi[s.sid],np.nan); Lw=np.where(s.ins,lo[s.sid],np.nan)
        act=s.ins&(s.k>=q); sg=np.where(act,(m.c>H)*1-(m.c<Lw)*1,0); sg=firstonly(s,sg)
        st=np.where(sg>0,m.c-Lw,np.where(sg<0,H-m.c,np.nan)); yield f'{q}m',*run(s,sg,stop=st,last=60)
def firstonly(s,sg):
    i=np.flatnonzero(sg!=0); 
    if not len(i): return sg
    _,f=np.unique(s.sid[i],return_index=True); o=np.zeros_like(sg); o[i[f]]=sg[i[f]]; return o
def at(s,k0):  # value at the finish of session minute k0, spread over the session
    v=np.full(len(s.first),np.nan); w=s.ins&(s.k<=k0); v[s.sid[w]]=s.M.c[w]; return np.where(s.ins,v[s.sid],np.nan)
def lasthalf(s):
    for q in(30,60):
        sg=np.where(s.k==s.L-q-1,np.sign(s.M.c-s.pc),0); yield f'last {q}m',*run(s,sg,last=0)
def firsthalf(s):
    p=at(s,29)
    for q in(30,60):
        sg=np.where(s.k==s.L-q-1,np.sign(p-s.pc),0); yield f'last {q}m',*run(s,sg,last=0)
def gapgo(s):
    m=s.M; gap=(s.so-s.pc)/m.D
    for q in(5,15):
        for g in(.25,.5):
            mv=m.c-s.so; sg=np.where((s.k==q-1)&(np.abs(gap)>g)&(np.sign(mv)==np.sign(gap)),np.sign(gap),0)
            yield f'{q}m gap{g}',*run(s,sg,stop=.5*m.D)
def gapfade(s):
    m=s.M; gap=(s.so-s.pc)/m.D
    for q in(5,15):
        for g in(.25,.5):
            mv=m.c-s.so; ds=np.abs(m.c-s.pc); sg=np.where((s.k==q-1)&(np.abs(gap)>g)&(np.sign(mv)==-np.sign(gap))&(np.sign(m.c-s.pc)==np.sign(gap)),-np.sign(gap),0)
            yield f'{q}m gap{g}',*run(s,sg,stop=ds,tgt=ds)
def channel(s):
    m=s.M; b=bars(s,5)
    for n in(120,240,480):
        H=roll(m.h,n).max().shift(1).to_numpy(); Lw=roll(m.l,n).min().shift(1).to_numpy()
        h2=roll(m.h,n//2).max().shift(1).to_numpy(); l2=roll(m.l,n//2).min().shift(1).to_numpy()
        yield f'{n}m',*run(s,np.where(b,(m.c>H)*1-(m.c<Lw)*1,0),stop=.75*m.D,ex=np.where(m.c<l2,1,np.where(m.c>h2,-1,0)),last=60)
def squeeze(s):
    m=s.M
    for n in(60,120):
        H=roll(m.h,n).max().shift(1); Lw=roll(m.l,n).min().shift(1); w=(H-Lw)/m.D
        q=w[::15].rolling(5*92).quantile(.2).reindex(w.index).ffill().to_numpy(); w=w.to_numpy(); H,Lw=H.to_numpy(),Lw.to_numpy()
        W=H-Lw; sq=w<q; yield f'{n}m',*run(s,np.where(sq,(m.c>H)*1-(m.c<Lw)*1,0),stop=W,tgt=3*W,last=60)
def regtrend(s):
    m=s.M; b=bars(s,5)
    for n in(60,120,240):
        sl,r2,f,sd=reg(m.c,n); yield f'{n}m',*run(s,np.where(b&(r2>.7),np.sign(sl),0),stop=.5*m.D,ex=np.where(b&(r2<.4),2,0),follow=1,last=60)
@njit(cache=True)
def kal(y,q):
    n=len(y); lv=y[0]; v=0.; P00=1.;P01=0.;P11=1.; R=1.; o=np.zeros(n)
    for i in range(1,n):
        lv+=v; a=P00+2*P01+P11+q; b=P01+P11; c=P11+q*.01; S=a+R; k0=a/S;k1=b/S; e=y[i]-lv; lv+=k0*e; v+=k1*e
        P00=a*(1-k0);P01=b*(1-k0);P11=c-k1*b; o[i]=v/np.sqrt(P11)
    return o
def kalman(s):
    m=s.M
    for q in(.01,.05):
        def f(c,h,l):
            r=np.log(c); sdv=pd.Series(r).diff().ewm(halflife=288).std().shift(1).bfill().to_numpy(); y=np.cumsum(np.r_[0,np.diff(r)]/np.maximum(sdv,1e-7)); return (kal(y,q),)
        z,=onbars(s,5,f); fin=np.isfinite(z); zz=nz(z)
        yield f'q{q}',*run(s,np.where(np.abs(zz)>2,np.sign(zz),0),stop=.5*m.D,ex=np.where(fin&(np.abs(zz)<.5),2,0),follow=1,last=60)
def bigmove(s,sgn=1):
    m=s.M; b=bars(s,5); lc=np.log(m.c); r=np.r_[np.full(30,np.nan),lc[30:]-lc[:-30]]; sd=np.sqrt(pd.Series(r**2).ewm(halflife=5*1380).mean()).shift(30).to_numpy()
    for z in(3,4):
        for H in(60,120): yield f'{z}sd {H}m',*run(s,np.where(b&(np.abs(r)>z*sd),sgn*np.sign(r),0),stop=.5*m.D,hold=H,last=60)
def bigfade(s): yield from bigmove(s,-1)
def twaptrend(s):
    b=bars(s,30); m=s.M
    yield '30m',*run(s,np.where(b,np.sign(m.c-s.twap),0),follow=1,last=60)
    b=bars(s,60); yield '60m',*run(s,np.where(b,np.sign(m.c-s.twap),0),follow=1,last=60)
def pdbreak(s):
    m=s.M
    for x in(0.,.1):
        sg=firstonly(s,np.where(s.ins&bars(s,5),(m.c>m.ph+x*m.D)*1-(m.c<m.pl-x*m.D)*1,0)); yield f'+{x}D',*run(s,sg,stop=.5*m.D,last=60)
def twapfade(s):
    m=s.M; dv=m.c-s.twap; i=np.flatnonzero(s.ins); v=np.full(len(m.c),np.nan)
    c2=np.cumsum(np.where(s.ins,dv**2,0)); c0=np.r_[0,c2][s.first]; v[i]=np.sqrt((c2[i]-c0[s.sid[i]])/(i-s.first[s.sid[i]]+1))
    for z in(2.,2.5):
        sg=np.where((s.k>60)&(np.abs(dv)>z*v)&(np.abs(dv)>.15*m.D),-np.sign(dv),0); ds=np.abs(dv); yield f'{z}sd',*run(s,sg,stop=ds,ex=np.where(dv>0,1,-1),last=60)
def regfade(s):
    m=s.M
    for n in(60,120,240):
        sl,r2,f,sd=reg(m.c,n); e=m.c-f; ds=np.abs(e); yield f'{n}m',*run(s,np.where((ds>2.5*sd)&(r2<.3),-np.sign(e),0),stop=1.5*ds,ex=np.where(e>0,1,-1),hold=n,last=30)
def rsi2(s):
    m=s.M
    for q in(5,15):
        def f(c,h,l):
            x=pd.Series(c); d=x.diff(); u=d.clip(lower=0).ewm(alpha=.5).mean(); w=(-d.clip(upper=0)).ewm(alpha=.5).mean(); R=100*u/(u+w+1e-12)
            ma=x.rolling(200).mean(); a5=x.rolling(5).mean(); return (np.where((R<10)&(x>ma),1,np.where((R>90)&(x<ma),-1,0)),np.where(x>a5,1,-1))
        a,e=onbars(s,q,f); yield f'{q}m',*run(s,nz(a),stop=.3*m.D,ex=nz(e))
def boll(s):
    m=s.M
    for q in(5,15):
        def f(c,h,l):
            x=pd.Series(c); a=x.rolling(20).mean(); sd=x.rolling(20).std(); return (np.where(x<a-2*sd,1,np.where(x>a+2*sd,-1,0)),np.where(x>a,1,-1),3*sd)
        a,e,sd=onbars(s,q,f); yield f'{q}m',*run(s,nz(a),stop=sd,ex=nz(e))
def ou(s):
    m=s.M
    for n in(48,96):
        def f(c,h,l):
            x=pd.Series(c); y=x.shift(1); cv=x.rolling(n).cov(y); b=(cv/y.rolling(n).var()).clip(.01,.9999); mu=(x.rolling(n).mean()-b*y.rolling(n).mean())/(1-b)
            sd=np.sqrt((x-y).rolling(n).var()/(1-b**2)); hl=-np.log(2)/np.log(b); z=(x-mu)/sd
            return (np.where((hl<12)&(z.abs()>1.5),-np.sign(z),0),np.where(z>0,1,-1),2*sd,(2*hl*5).clip(10,240))
        a,e,sd,hl=onbars(s,5,f); yield f'{n}x5m',*run(s,nz(a),stop=sd,ex=nz(e),hold=nz(hl,nan=10).astype(np.int64))
def wyckoff(s):
    m=s.M; b=bars(s,5)
    for n in(240,480,1380):
        H=roll(m.h,n).max().shift(30).to_numpy(); Lw=roll(m.l,n).min().shift(30).to_numpy(); hh=roll(m.h,30).max().to_numpy(); ll=roll(m.l,30).min().to_numpy()
        W=H-Lw; tight=W<np.sqrt(n/1380)*1.5*m.D; pr=roll(m.c,1).mean().shift(5).to_numpy()
        up=(ll<Lw)&(m.c>Lw+.1*W)&(pr<=Lw+.1*W); dn=(hh>H)&(m.c<H-.1*W)&(pr>=H-.1*W); sg=np.where(b&tight,up*1-dn*1,0)
        yield f'{n}m',*run(s,sg,stop=np.where(sg>0,m.c-ll,hh-m.c),tgt=np.where(sg>0,H-m.c,m.c-Lw),last=60)
def sweep(s):
    m=s.M; b=bars(s,5)
    for n in(30,60):
        hh=roll(m.h,n).max().to_numpy(); ll=roll(m.l,n).min().to_numpy(); up=(ll<m.pl)&(m.c>m.pl+.05*m.D); dn=(hh>m.ph)&(m.c<m.ph-.05*m.D); sg=firstonly(s,np.where(b,up*1-dn*1,0))
        sd=np.where(sg>0,m.c-ll,hh-m.c); yield f'{n}m',*run(s,sg,stop=sd,tgt=2*sd,last=60)
def varratio(s):
    m=s.M; b=bars(s,30); lc=np.log(m.c); r1=np.r_[0,np.diff(lc)]; r15=np.r_[np.zeros(15),lc[15:]-lc[:-15]]; r60=np.r_[np.zeros(60),lc[60:]-lc[:-60]]
    for n in(1380,6900):
        vr=(roll(r15**2,n).sum()/(15*roll(r1**2,n).sum())).to_numpy(); d=np.where(vr>1.05,1,np.where(vr<.95,-1,0))
        yield f'{n//1380}d',*run(s,np.where(b&(np.abs(r60)>.15*m.sig),d*np.sign(r60),0),stop=.5*m.D,hold=60)
def samehalf(s):
    m=s.M; i=np.flatnonzero(s.ins); nb=s.L//30; bk=np.minimum(s.k//30,nb-1); a=np.full((len(s.first),nb),np.nan); 
    c=pd.DataFrame(dict(d=s.sid[i],b=bk[i],o=m.o[i],c=m.c[i],D=m.D[i])).groupby(['d','b']).agg(o=('o','first'),c=('c','last'),D=('D','first')); v=((c.c-c.o)/c.D).unstack().to_numpy()
    for n in(20,40):
        z=pd.DataFrame(v); q=(z.rolling(n).mean()/z.rolling(n).std()*np.sqrt(n)).shift(1).to_numpy()
        # signal is set at the finish of the candle before each half hour
        sg=np.zeros(len(m.c)); w=s.ins&((s.k+1)%30==0)&((s.k+1)//30<nb); x=q[s.sid[w],(s.k[w]+1)//30]; sg[w]=np.where(np.abs(x)>1.5,np.sign(x),0)
        yield f'{n}d',*run(s,sg,hold=30,last=0)
FAM=dict(noise=noise,noise_har=noise_har,orb=orb,lasthalf=lasthalf,firsthalf=firsthalf,gapgo=gapgo,channel=channel,squeeze=squeeze,regtrend=regtrend,kalman=kalman,bigmove=bigmove,
 twaptrend=twaptrend,pdbreak=pdbreak,gapfade=gapfade,bigfade=bigfade,twapfade=twapfade,regfade=regfade,rsi2=rsi2,boll=boll,ou=ou,wyckoff=wyckoff,sweep=sweep,varratio=varratio,samehalf=samehalf)

# ---------------------------------------------------------------- clock effects, machine learning, gold/silver pair
TK='Asia/Tokyo'
SESS.update({'gold_ASIA':('gold',TK,540,900),'gold_FIX':('gold',LD,780,900),'btc_21to23':('btc',UTC,1260,1380)})
def drift(s,d):
    # signal on the first candle, so the trade opens on the second and runs to the session end
    yield 'hold',*run(s,np.where(s.k==0,d,0),last=0)
def eia(s):
    a,b=at(s,89),at(s,119); wed=s.M.d.utc.dt.dayofweek.to_numpy()==2   # 10:30-11:00 New York (session opens 09:00)
    for q in(30,60): yield f'last {q}m',*run(s,np.where((s.k==s.L-q-1)&wed,np.sign(b-a),0),last=0)
def features(s):
    m=s.M; lc=np.log(m.c); X={}
    for n in(5,30,60,240,1380,6900): X[f'r{n}']=(lc-pd.Series(lc).shift(n).to_numpy())/(m.sig*np.sqrt(n/1380))
    X['twap']=(m.c-s.twap)/m.D; X['pc']=(m.c-s.pc)/m.D; X['open']=(m.c-s.so)/m.D; X['pos']=(m.c-m.pl)/(m.ph-m.pl)-.5; X['k']=s.k/s.L
    r1=np.r_[0,np.diff(lc)]; X['vol']=np.log((np.sqrt((roll(r1**2,60).sum()*23).to_numpy())+1e-6)/m.sig)
    for n in(60,240):
        sl,r2,f,sd=reg(m.c,n); X[f'tr{n}']=np.sign(sl)*r2
    r15=np.r_[np.zeros(15),lc[15:]-lc[:-15]]; X['vr']=(roll(r15**2,1380).sum()/(15*roll(r1**2,1380).sum())).to_numpy()
    return np.clip(np.column_stack(list(X.values())),-6,6)
def ml(s):
    from sklearn.linear_model import Ridge; from sklearn.ensemble import HistGradientBoostingRegressor as G
    m=s.M; g=bars(s,30)&(s.k<s.L-60); i=np.flatnonzero(g); i=i[i+61<len(m.o)]; X=features(s)[i]; y=(m.o[i+61]-m.o[i+1])/m.D[i]
    ok=np.isfinite(X).all(1)&np.isfinite(y); i,X,y=i[ok],X[ok],np.clip(y[ok],-1.5,1.5); q=(m.t.dt.year*2+(m.t.dt.month>6)).to_numpy()[i]; c=2*m.half[i]/m.D[i]
    for nm in('ridge','trees'):
        p=np.zeros(len(i))
        for a in np.unique(q):
            tr=i<i[q==a].min()-70
            if tr.sum()<3000: continue
            if nm=='ridge': mu,sd=X[tr].mean(0),X[tr].std(0)+1e-9; f=Ridge(alpha=tr.sum()*.1).fit((X[tr]-mu)/sd,y[tr]); p[q==a]=f.predict((X[q==a]-mu)/sd)
            else: f=G(max_iter=80,learning_rate=.05,max_leaf_nodes=8,min_samples_leaf=200,l2_regularization=10,random_state=0).fit(X[tr],y[tr]); p[q==a]=f.predict(X[q==a])
        sg=np.zeros(len(m.c)); sg[i]=np.where(np.abs(p)>c,np.sign(p),0); yield nm,*run(s,sg,hold=60)
def pair(s,sv):
    """gold against silver, hedge ratio from the last 5 days of 5-minute returns; two legs, two costs"""
    m=s.M; x=pd.Series(np.arange(len(sv.c)),sv.t.to_numpy()).reindex(m.t.to_numpy()).ffill().fillna(0).astype(int).to_numpy(); sc,so,sh=sv.c[x],sv.o[x],sv.half[x]
    lg,ls=np.log(m.c),np.log(sc); rg=pd.Series(lg).diff(5); rs=pd.Series(ls).diff(5); beta=(rg.rolling(6900).cov(rs)/rs.rolling(6900).var()).to_numpy()
    cg,cs=m.half/m.c,sh/sc
    for n in(240,480):
        e=pd.Series(lg-0)-0; z=np.full(len(lg),np.nan); 
        a=(lg-roll(lg,n).mean().to_numpy())-beta*(ls-roll(ls,n).mean().to_numpy()); z=a/roll(a,n).std().to_numpy()
        pos=0; T=[]
        for i in np.flatnonzero(s.ins):
            if pos and (s.end[i] or pos*z[i]>=0 or abs(z[i])>4.5):
                j=i if s.end[i] else i+1; pg,ps=(m.c[i],sc[i]) if s.end[i] else (m.o[j],so[j])
                g=pos*(np.log(pg/m.o[ei])-bt*np.log(ps/so[ei]))-cg[ei]-cg[j]-bt*(cs[ei]+cs[j]); T.append((ei,j,pos,g*m.pc[ei])); pos=0; continue
            if not pos and s.k[i]<s.L-60 and 2<abs(z[i])<4 and not s.end[i]: pos=-int(np.sign(z[i])); ei=i+1; bt=beta[i]
        tr=pd.DataFrame(T,columns=['i','j','dir','g']); ii=tr.i.to_numpy(int); tr['r']=tr.g/m.D[ii]; tr['day']=m.day[ii]; tr['cost']=np.nan
        yield f'{n}m',tr.groupby('day').r.sum().reindex(s.days).fillna(0),tr
def trials():
    o=[(f,s) for s in list(SESS)[:9] for f in FAM]+[('ml',s) for s in list(SESS)[:9]]+[('asia_long','gold_ASIA'),('fix_short','gold_FIX'),('btc_late','btc_21to23'),('eia','brent_NY'),('pair','gold_LD'),('pair','gold_NY')]
    return o
def fam(f,s,sv=None):
    if f in FAM: return FAM[f](s)
    return dict(ml=lambda:ml(s),asia_long=lambda:drift(s,1),fix_short=lambda:drift(s,-1),btc_late=lambda:drift(s,1),eia=lambda:eia(s),pair=lambda:pair(s,sv))[f]()
def market_job(a):
    m,start,end,costx,sess=a; import lab
    mk=M(m,start,end,costx); mk.loc[TK]=(lambda x:(x.dt.hour*60+x.dt.minute).to_numpy())(mk.t.dt.tz_localize('UTC').dt.tz_convert(TK)); out={}
    sv=M('silver',start,end,costx) if m=='gold' else None
    for n in sess:
        s=S(mk,n)
        for f,q in trials():
            if q==n:
                L=list(fam(f,s,sv)); out[(f,n)]=(pd.concat([d for _,d,_ in L],axis=1,keys=[k for k,_,_ in L]),pd.concat([t for _,_,t in L],keys=[k for k,_,_ in L]))
    return costx,out
def everything(start,end,costs=(1.,1.5)):
    from multiprocessing import get_context
    J=[(v[0],start,end,c,(n,)) for c in costs for n,v in SESS.items()]; R={c:{} for c in costs}
    with get_context('spawn').Pool(4) as p:
        for c,o in p.imap_unordered(market_job,J,chunksize=1): R[c].update(o)
    return R
