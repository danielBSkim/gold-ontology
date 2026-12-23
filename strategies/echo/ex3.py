import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from sim import *
k=sys.argv[1]; st=pd.Timestamp({'gold':'2018-09-01','brent':'2018-09-01','btc':'2021-04-01'}[k])
b,o,v,F,c,lg=setup('work/design.pkl',k); mod=np.asarray(o['mod']).astype(np.int64); days=np.busday_count(st.date(),b.index[-1].date())
for w in (3,15):
  for mult,zt in ((3,2),(6,2),(6,3),(10,3),(15,3)):
    s=signal(b,o,v,F,c,k,w,mult,zt,st)
    for sk,tm,T in ((1.,2.,60),(2.,2.,120)):
        R=(sk*v*np.sqrt(30)).to_numpy()
        for lat in (1,2):
            t=run(s,*lg,c.to_numpy(),R,tm,T,mod,lat)
            if len(t)<60: continue
            print(k,f'w{w} gap>{mult}xcost,{zt}sd stop{sk} T{T} lat{lat}',stats(t,b.index,days)[1])
