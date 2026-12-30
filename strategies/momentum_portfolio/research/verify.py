"""Independent re-write of 4 of the 18 systems with plain pandas and day-by-day loops, straight from the price files. Shares no code with the engine."""
import os; WORK=os.environ.get('MOMENTUM_WORK','data/momentum_portfolio/work')   # broker prices and results stay here, never on GitHub
import numpy as np,pandas as pd; from multiprocessing import Pool
S,Y=pd.read_pickle(WORK+'/prac2_full.pkl')
def load(m,z,shift):
    q=np.load(WORK+f'/b5/{m}.npz'); t=pd.to_datetime(q['t'],unit='s').tz_localize('UTC').tz_convert(z).tz_localize(None)+pd.Timedelta(hours=shift); return pd.DataFrame({k:q[k] for k in('o','h','l','c','sp')},t)['2022-06-01':'2026-12-31']
def daily(x):
    x=x.copy(); x['d']=x.index.normalize(); n=x.groupby('d').size(); ok=n.index[(n>=60)&(n.index.dayofweek<5)]; x=x[x.d.isin(ok)]; cl=np.log(x.groupby('d').c.last()); r=cl.diff(); return x,r.clip(-.2,.2).rolling(20,min_periods=15).std().shift(1),cl
def bars(x,q): g=x.groupby(['d',pd.Grouper(freq=f'{q}min')]) if False else x.groupby([x.d,x.index.floor(f'{q}min')]); return g.agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last')).reset_index(level=0),g.apply(lambda v:v.index[-1]).to_numpy()
def go(a):
    name,m,z,sh,q,sigf,w0,w1,fl,stp,floor,extra,kind,filt=a; x,sg,cl=daily(load(m,z,sh)); b,last=bars(x,q); s=sigf(b,x,sg); s=pd.Series(s,index=pd.DatetimeIndex(last)); s=s[s!=0]; out={}; F=filt(cl,x) if filt else None
    by=dict(tuple(x.groupby('d')))
    for t,v in s.items():
        d=t.normalize(); 
        if d in out or not(w0<=(t-d).seconds//60<w1): continue
        if F is not None and not F(d,v): continue
        y=by[d]; y=y[y.index>t]; vol=sg.get(d,np.nan)
        if len(y)<2 or not vol>0 or (y.index[0]-d).seconds//60>=fl: continue
        e=y.o.iloc[0]; D=vol*e; sp=e-v*stp*D; ex=None
        for i,(tt,o,h,l,c) in enumerate(zip(y.index,y.o,y.h,y.l,y.c)):
            if i and (tt-d).seconds//60>=fl: ex=o;j=i;break
            if v>0 and l<=sp: ex=min(o,sp) if i else sp;j=i;break
            if v<0 and h>=sp: ex=max(o,sp) if i else sp;j=i;break
        if ex is None: ex=y.c.iloc[-1];j=len(y)-1
        co=lambda k:(max(y.sp.iloc[k],floor if kind=='px' else floor*y.c.iloc[k])+(extra if kind=='px' else extra*y.c.iloc[k]))/2/y.c.iloc[k]; out[d]=v*(ex-e)/D-(co(0)+co(j))/vol
    return name,pd.Series(out)
def big(b,x,sg): rg=b.h-b.l; return np.where((rg>2.5*rg.rolling(20).mean().shift(1))&((b.c-b.o).abs()>.6*rg),np.sign(b.c-b.o),0)
def streak4(b,x,sg): u,d=(b.c>b.o)*1,(b.c<b.o)*1; return ((u.rolling(4).sum()==4)*1-(d.rolling(4).sum()==4)*1).to_numpy()
def ride(b,x,sg): m,s=b.c.rolling(20).mean(),b.c.rolling(20).std(); u=b.c>m+2*s; d=b.c<m-2*s; return ((u&~u.shift(1,fill_value=False))*1-(d&~d.shift(1,fill_value=False))*1).to_numpy()
def stretch(b,x,sg): tp=(b.h+b.l+b.c)/3; k=tp.groupby(b.d).expanding().mean().droplevel(0).to_numpy(); z=(b.c.to_numpy()-k)/(b.d.map(sg).to_numpy()*b.c.to_numpy()); return np.where(z>.4,1,np.where(z<-.4,-1,0))
def trend20(cl,x): u=np.sign((cl-cl.rolling(20).mean()).shift(1)); return lambda d,v:u.get(d,0)==v
J=[('ustec big_bar 60','ustec','America/New_York',7,60,big,990,1110,1380,.4,1.,.5,'px',None),('de40 streak4 5','de40','Europe/Berlin',1,5,streak4,600,1050,1110,.4,1.,.5,'px',None),('de40 boll20_2_ride 30','de40','Europe/Berlin',1,30,ride,600,720,1110,.4,1.,.5,'px',trend20),('ustec avgprice_stretch0.4 15','ustec','America/New_York',7,15,stretch,990,1320,1380,.4,1.,.5,'px',trend20)]
if __name__=='__main__':
    E={f"{o['m']} {o['cfg']['sig']} {o['tf']}":y for o,(y,*_) in zip(S,Y)}
    with Pool(4) as p:
        for n,y in p.map(go,J): e=E[n]['2023':]; e=e[e!=0]; y=y['2023':]; k=e.index.intersection(y.index); print(f"{n}: engine {len(e)} trades total {e.sum():.1f} | re-write {len(y)} trades total {y.sum():.1f} | same days {len(k)} corr {np.corrcoef(e[k],y[k])[0,1]:.3f}")
