import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from core import *
a=load('work/design.pkl')
for k,st in [('gold','2018-09'),('btc','2021-04'),('brent','2018-09')]:
    b=a[a.index>=pd.Timestamp(st+'-01')-pd.Timedelta('30D')]; o=prep(b)
    F=fair(o,k,[1,3,5,15,30,60]); c=cost_bps(b,k); ok=o['ok']&(b.index>=st)
    print('\n==',k,'median cost bps by year',c[ok].groupby(b.index[ok].year).median().round(2).to_dict())
    for w,(f,y) in F.items():
        for h in [1,5,15,30,60]:
            t=fwd(o,k,h); m=ok&f.notna()&y.notna()&t.notna()&b[f'{k}_close'].notna()&(o['mod']<1245-h)
            e=(f-y)[m]; T=t[m]; ff=f[m]
            res=[]
            for s in (e,ff,y[m]):
                q=s.abs()>=s.abs().quantile(.99); g=(np.sign(s)*T)[q]
                res+= [np.corrcoef(s.clip(*s.quantile([.001,.999])),T.clip(-300,300))[0,1],g.mean()]
            g2=e.abs()>=e.abs().quantile(.99)
            yr=(np.sign(e)*T)[g2].groupby(e.index[g2].year).mean().round(1).tolist()
            print(f'w{w:3d} h{h:3d} gap IC {res[0]:+.4f} top1% {res[1]:+.2f} | implied IC {res[2]:+.4f} {res[3]:+.2f} | own IC {res[4]:+.4f} {res[5]:+.2f} | gap by yr {yr}')
