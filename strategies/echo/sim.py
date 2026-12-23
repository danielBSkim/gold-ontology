import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from feat import *
from numba import njit
@njit(cache=True)
def run(sig,O,H,L,C,cost,R,tm,T,mod,lat):
    """sig +-1 at bar close; fill open of bar i+lat; R stop dist (log bps), target tm*R, time T; costs bps. O.. in log bps."""
    n=len(sig); out=[]; i=0
    while i<n-lat-1:
        s=sig[i]
        if s==0 or np.isnan(O[i+lat]) or np.isnan(R[i]): i+=1; continue
        j=i+lat; e=O[j]; r=R[i]; st=e-s*r; tg=e+s*tm*r; x=np.nan; last=e
        while j<n:
            if not np.isnan(O[j]):
                if j>i+lat and (j-i-lat>=T or (mod[j]>=1240 and mod[j]<1400)): x=O[j]; break
                w=L[j] if s>0 else H[j]; b=H[j] if s>0 else L[j]
                if s*(O[j]-st)<=0 and j>i+lat: x=O[j]; break
                if s*(w-st)<=0: x=st; break
                if s*(b-tg)>=0: x=tg; break
                last=C[j]
            elif j-i-lat>=T+30: x=last; break
            j+=1
        if np.isnan(x): x=last
        out.append((i,j,s,s*(x-e),cost[i],r)); i=j
    return out
def stats(tr,idx,days,wt=None,ck=1.):
    t=pd.DataFrame(tr,columns=['i','j','s','g','c','r']); t['t']=idx[t.i.astype(int)]; t['net']=t.g-ck*t.c; t['R']=t.net/t.r
    d=t.groupby(t.t.dt.normalize()).R.sum(); d=np.r_[d.to_numpy(),np.zeros(max(0,days-len(d)))]
    w=t.R[t.R>0]; l=t.R[t.R<=0]
    return t,dict(n_day=round(len(t)/days,2),gross=round(t.g.mean(),2),cost=round(t.c.mean(),2),hit=round((t.R>0).mean(),3),pay=round(w.mean()/-l.mean(),2),R=round(t.R.mean(),3),S=round(d.mean()/d.std()*252**.5,2),yr=t.groupby(t.t.dt.year).R.sum().round(0).astype(int).tolist())
def setup(p,k):
    b=load(p) if isinstance(p,str) else p
    if k=='btc': b=b[b.index>='2021-02-25']
    o=prep(b); r1=o[k].diff()*1e4
    v=np.sqrt((r1.clip(-100,100)**2).ewm(halflife=60).mean()); vd=np.sqrt((r1.clip(-100,100)**2).ewm(halflife=6900).mean()); v=np.maximum(v,.3*vd)
    F=fair(o,k,[3,5,15]); c=cost_bps(b,k)
    lg=[np.log(b[f'{k}_{q}']).to_numpy()*1e4 for q in('open','high','low','close')]
    return b,o,v,F,c,lg
def signal(b,o,v,F,c,k,w,mult,zt,start):
    f,y=F[w]; g=f-y
    ok=(g.abs()>mult*c)&(g.abs()>zt*v*np.sqrt(w))&o['ok']&(np.asarray(o['mod'])<1180)&b[f'{k}_close'].notna()&(b.index>=start)
    return (np.sign(g)*ok).fillna(0).to_numpy()
