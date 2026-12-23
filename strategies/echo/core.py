import pandas as pd,numpy as np
MK=['gold','btc','brent','silver','ndx']
def load(p): return pd.read_pickle(p)
def cost_bps(a,k):
    px=a[f'{k}_close'].ffill(); s=a[f'{k}_spread_usd'].ffill()
    if k=='gold': c=s.clip(lower=.05)+.07+.03
    if k=='btc': c=s.clip(lower=12)+px*1e-4
    if k=='brent': c=s.clip(lower=.02)+.01
    return c/px*1e4
def prep(a):
    o={}
    uk=a.index.tz_localize('UTC').tz_convert('Europe/London')
    o['mod']=uk.hour*60+uk.minute
    o['ok']=~((o['mod']>=20*60+45)|(o['mod']<0))&(o['mod']>=0)
    m=o['mod']; o['ok']=~((m>=1245)&(m<1395))
    for k in MK:
        c=np.log(a[f'{k}_close']).ffill(limit=5); o[k]=c
        o[k+'_o']=np.log(a[f'{k}_open'].fillna(a[f'{k}_close'].ffill(limit=5)))
    return o
def fair(o,k,w,hl=5*1380,cols=None):
    """causal: ewm multi-factor beta on 5-min returns -> implied and own w-minute return (bps)"""
    fs=[f for f in (cols or MK) if f!=k]
    r=pd.DataFrame({f:o[f].diff(5) for f in fs+[k]}).clip(-.01,.01).fillna(0)
    X=r[fs].to_numpy();y=r[k].to_numpy();n=len(fs)
    C=np.empty((len(r),n,n));B=np.empty((len(r),n))
    for i in range(n):
        B[:,i]=pd.Series(X[:,i]*y).ewm(halflife=hl).mean()
        for j in range(i,n): C[:,i,j]=C[:,j,i]=pd.Series(X[:,i]*X[:,j]).ewm(halflife=hl).mean()
    s=60; C=C[::s];B=B[::s]
    d=np.einsum('tii->ti',C).copy(); 
    for i in range(n): C[:,i,i]+=d[:,i]*.05+1e-12
    be=np.linalg.solve(C,B[...,None])[...,0]
    be=np.repeat(be,s,0)[:len(r)]; be=np.vstack([np.zeros((s,n)),be])[:len(r)]
    if isinstance(w,int): w=[w]
    out={}
    for q in w:
        F=np.column_stack([o[f].diff(q).fillna(0) for f in fs])
        out[q]=(pd.Series((F*be).sum(1)*1e4,r.index),o[k].diff(q)*1e4)
    return out
def fwd(o,k,h,lag=1): return (o[k+'_o'].shift(-lag-h)-o[k+'_o'].shift(-lag))*1e4
