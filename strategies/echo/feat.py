import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from core import *
W=[1,3,5,15,30,60,240]
def features(b,o,k):
    c=o[k]; r1=c.diff()*1e4
    v=np.sqrt((r1.clip(-100,100)**2).ewm(halflife=60).mean()); vd=np.sqrt((r1.clip(-100,100)**2).ewm(halflife=1380*5).mean())
    v=np.maximum(v,.3*vd)
    X={}
    F=fair(o,k,W)
    for w,(f,y) in F.items():
        s=v*np.sqrt(w)
        X[f'gap{w}']=((f-y)/s); X[f'imp{w}']=f/s; X[f'own{w}']=y/s
    for f in MK:
        if f==k: continue
        q=o[f].diff()*1e4; s=np.sqrt((q.clip(-100,100)**2).ewm(halflife=60).mean())+1e-3
        for w in (1,5,30): X[f'{f}{w}']=o[f].diff(w)*1e4/(s*np.sqrt(w))
    X['volr']=np.log(v/vd); X['vol']=np.log(vd)
    X['vr']=(c.diff(15).abs()*1e4/ r1.abs().rolling(15).sum().clip(lower=.1))
    hi=b[f'{k}_high'].rolling(240,min_periods=60).max(); lo=b[f'{k}_low'].rolling(240,min_periods=60).min()
    X['pos4h']=((b[f'{k}_close']-lo)/(hi-lo)).clip(0,1)-.5
    m=np.asarray(o['mod']); X['ts']=pd.Series(np.sin(2*np.pi*m/1440),b.index); X['tc']=pd.Series(np.cos(2*np.pi*m/1440),b.index)
    return pd.DataFrame(X).clip(-8,8).astype('float32'),v
ANTI=lambda n: n[:3] in('gap','imp','own') or any(n.startswith(f) for f in MK) or n=='pos4h'
def matrix(b,k,H=(5,15,30,60),step=5):
    o=prep(b); X,v=features(b,o,k)
    d=X.copy(); d['v']=v; d['cost']=cost_bps(b,k)
    for h in H: d[f'y{h}']=fwd(o,k,h)
    d['mod']=np.asarray(o['mod'])
    ok=o['ok']&b[f'{k}_close'].notna()&b[f'{k}_open'].shift(-1).notna()
    d=d[ok&(np.asarray(o['mod'])%step==0)]
    return d.dropna(subset=['v','gap60'])
