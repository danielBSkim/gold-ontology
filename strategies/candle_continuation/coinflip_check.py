"""Coin-flip market with gold's own 2024 candle sizes: shows how much of a candle-based result is only the simulator guessing price order."""
import sys, numpy as np, pandas as pd
import candle_continuation as cc, trailing_stop as ts
d=pd.read_pickle(sys.argv[1]); d=d[(d.utc>="2024-01-01")&(d.utc<"2025-01-01")].reset_index(drop=True)
g=np.random.default_rng(7); sig=((d.high-d.low)/1.6).to_numpy(); N=400; last=2000.; O=[];H=[];L=[];C=[]
for a in range(0,len(d),20000):
    x=g.choice(np.array([-1,1],np.float32),(len(sig[a:a+20000]),N))*(sig[a:a+20000,None]/N**.5).astype(np.float32)
    s=last+np.cumsum(x.ravel().astype(float)).reshape(x.shape); op=np.r_[last,s[:-1,-1]]
    O.append(op);H.append(np.maximum(op,s.max(1)));L.append(np.minimum(op,s.min(1)));C.append(s[:,-1]);last=s[-1,-1]
f=pd.DataFrame(dict(open=np.concatenate(O),high=np.concatenate(H),low=np.concatenate(L),close=np.concatenate(C),spread_usd=d.spread_usd,utc=d.utc))
print("mean candle range, gold vs coin flip",round((d.high-d.low).mean(),3),round((f.high-f.low).mean(),3))
for nm,q in(("gold 2024",d),("coin flip",f)):
    for k,dd,cost,days,a in ts.cases(q):
        if k in "ABF":
            for ex,(tr,tg) in ts.EXITS.items():
                z=cc.stats(ts.simulate(*a,0,tr,tg),dd,cost,days); print(nm,k,ex,{x:round(z[x],3) for x in("per_day","hit","gross","cost","net")})
