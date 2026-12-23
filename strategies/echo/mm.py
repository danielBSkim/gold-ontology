import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from sim import *
@njit(cache=True)
def maker(fairp,C,O,H,L,sp,ex,v,mod,go,k,S,tm,T):
    n=len(C); out=[]; i=0
    while i<n-2:
        j=i+1
        if not go[i] or np.isnan(H[j]) or np.isnan(v[i]) or v[i]<=0: i+=1; continue
        b=min(fairp[i]-k*v[i],C[i]); a=max(fairp[i]+k*v[i],C[i]+sp[i])
        s=0
        fb=L[j]<=b-2*sp[i]; fa=H[j]>=a+sp[i]
        if fb and fa: i=j; continue      # ambiguous minute, skipped
        if fb: s=1; e=b
        elif fa: s=-1; e=a
        else: i+=1; continue
        r=S*v[i]; st=e-s*r; tg=e+s*tm*r; x=np.nan; last=C[j]; q=j
        off=0. if s>0 else sp[i]
        while q<n:
            if not np.isnan(O[q]):
                if q>j and (q-j>=T or (mod[q]>=1240 and mod[q]<1400)): x=O[q]+off; break
                if q>j and s*(O[q]+off-st)<=0: x=O[q]+off; break
                w=(L[q] if s>0 else H[q])+off; g=(H[q] if s>0 else L[q])+off
                if s*(w-st)<=0: x=st; break
                if q>j and s*(g-tg)>=0: x=tg; break
                last=C[q]+off
            elif q-j>=T+30: x=last; break
            q+=1
        if np.isnan(x): x=last
        out.append((j,q,s,s*(x-e),ex[i],r)); i=q
    return out
def inputs(p,k,st):
    b=load(p)
    if k=='btc': b=b[b.index>='2021-02-25']
    o=prep(b); r1=o[k].diff()*1e4
    v=np.sqrt((r1.clip(-100,100)**2).ewm(halflife=60).mean()); vd=np.sqrt((r1.clip(-100,100)**2).ewm(halflife=6900).mean()); v=np.maximum(v,.3*vd)
    f,y=fair(o,k,1)[1]; d=.5**(1/10); u=(y-f).fillna(0); e=(u.ewm(alpha=1-d,adjust=False).mean()/(1-d))
    lg=[np.log(b[f'{k}_{q}']).to_numpy()*1e4 for q in('open','high','low','close')]
    px=b[f'{k}_close'].ffill(); s=b[f'{k}_spread_usd'].ffill()
    sp={'gold':s.clip(lower=.05),'btc':s.clip(lower=12),'brent':s.clip(lower=.02)}[k]/px*1e4
    ex={'gold':.10/px*1e4,'btc':px*0+1.,'brent':.01/px*1e4}[k]
    m=np.asarray(o['mod']).astype(np.int64); go=(o['ok']&(m<1180)&(m>=0)&b[f'{k}_close'].notna()&(b.index>=pd.Timestamp(st))).to_numpy()
    days=np.busday_count(pd.Timestamp(st).date(),b.index[-1].date())
    return b,days,dict(fairp=lg[3]-e.to_numpy(),C=lg[3],O=lg[0],H=lg[1],L=lg[2],sp=sp.to_numpy(),ex=ex.to_numpy(),v=v.to_numpy(),mod=m,go=go)
def show(tag,tr,b,days,ck=1.):
    t,z=stats(tr,b.index,days,ck=ck)
    print(tag,'n/day',z['n_day'],'grossR %.3f netR %.3f t %.1f hit %.3f pay %.2f Sharpe %.2f'%((t.g/t.r).mean(),z['R'],t.R.mean()/t.R.std()*len(t)**.5,z['hit'],z['pay'],z['S']),z['yr'],flush=True); return t
if __name__=='__main__':
    k=sys.argv[1]; b,days,I=inputs('work/design.pkl',k,'2021-04-01' if k=='btc' else '2018-09-01')
    for K in (3.,5.,7.):
        for S in (3.,6.):
            for T in (30,60): show(f'{k} k{K} S{S} T{T}',maker(**I,k=K,S=S,tm=2.,T=T),b,days)
