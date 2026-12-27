"""independent, plain re-write of noise area 14d x1.0 on the Nasdaq and the 15m opening range on Bitcoin, compared with the engine's trades"""
import pandas as pd,numpy as np,pickle
from pathlib import Path as _P; D=str(_P(__file__).resolve().parents[2]/'data')+'/'
R=pickle.load(open('lock.pkl','rb'))
def days(f,wk=False):
    d=pd.read_pickle(D+f); d=d[(d.utc>='2024-10-01')&(d.utc<'2026-12-19')].drop_duplicates('utc',keep='last'); d['ny']=d.utc.dt.tz_localize('UTC').dt.tz_convert('America/New_York')
    d=d[d.utc.dt.dayofweek<5]; d['m']=d.ny.dt.hour*60+d.ny.dt.minute; d=d[(d.m>=570)&(d.m<960)]
    return d,[(k,g.reset_index(drop=True)) for k,g in d.groupby(d.ny.dt.date) if len(g)>=312]
d,G=days('mt5_us100_1m.pkl'); print('Nasdaq session spread by year',d.groupby(d.utc.dt.year).spread_usd.median().to_dict())
hist=[];prev=None;tr=[]
for k,g in G:
    mv=pd.Series((g.close/g.open[0]-1).abs().to_numpy(),index=g.m-570).reindex(range(390)).ffill()
    if len(hist)>=14 and prev is not None:
        s=pd.concat(hist[-14:],axis=1).mean(axis=1,skipna=False); pos=0;e=0; tw=((g.high+g.low+g.close)/3).expanding().mean()
        for i in range(len(g)):
            m=g.m[i]-570
            if i==len(g)-1:
                if pos: tr.append((k,pos,pos*(g.close[i]-e)));pos=0
                break
            if (m+1)%30: continue
            U=max(g.open[0],prev)*(1+s[m]);L=min(g.open[0],prev)*(1-s[m]);c=g.close[i];nx=g.open[i+1]; want=pos
            if pos==1 and c<max(U,tw[i]): want=0
            if pos==-1 and c>min(L,tw[i]): want=0
            if want==0 and m<375:
                n_=1 if c>U else -1 if c<L else 0
                want=n_ if n_!=pos else 0
            if want!=pos:
                if pos: tr.append((k,pos,pos*(nx-e)))
                pos=want;e=nx
    hist.append(mv);prev=g.close.iloc[-1]
a=pd.DataFrame(tr,columns=['k','p','g']); a=a[a.k>=pd.Timestamp('2025-01-01').date()]
t=R[('noise ndx_NY',1.)][1].loc['14d x1.0']; t=t[t.day>='2025-01-01']; print('Nasdaq plain',len(a),a.g.sum().round(1),'engine',len(t),round((t.g+t.cost*t.D).sum(),1))
d,G=days('mt5_btc_1m.pkl');tr=[]; print('BTC session spread',d.groupby(d.utc.dt.year).spread_usd.median().to_dict())
for k,g in G:
    q=g[g.m<585];H,L=q.high.max(),q.low.min(); r=g[(g.m>=585)]
    x=r[(r.close>H)|(r.close<L)]
    if not len(x) or x.m.iloc[0]>=900: continue
    i=x.index[0]; p=1 if g.close[i]>H else -1; e=g.open[i+1]; w=(g.close[i]-L) if p>0 else (H-g.close[i]); sp=e-p*w; out=None
    for j in range(i+1,len(g)):
        if p>0 and g.low[j]<=sp: out=min(sp,g.open[j]);break
        if p<0 and g.high[j]>=sp: out=max(sp,g.open[j]);break
    tr.append((k,p,p*((g.close.iloc[-1] if out is None else out)-e)))
a=pd.DataFrame(tr,columns=['k','p','g']); a=a[a.k>=pd.Timestamp('2025-01-01').date()]
t=R[('orb btc_NY',1.)][1].loc['15m']; t=t[t.day>='2025-01-01']; print('BTC plain',len(a),a.g.sum().round(0),'engine',len(t),round((t.g+t.cost*t.D).sum(),0))
