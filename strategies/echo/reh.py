import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from sim import *
k='gold'
for per,p,st in (('design','work/design.pkl','2018-09-01'),('REHEARSAL 2024','work/rehearsal.pkl','2024-01-01')):
    st=pd.Timestamp(st); b,o,v,F,c,lg=setup(p,k); mod=np.asarray(o['mod']).astype(np.int64); days=np.busday_count(st.date(),b.index[-1].date())
    f,y=F[3]; sg=np.sign(f-y); own=-sg*y; imp=sg*f; snap=((imp/(own+imp).where((own+imp)>0))<=.3).to_numpy()
    for nm,mult,zt,sk,T in (('A',6,2,1.,60),('B',3,2,1.,60),('C',6,2,2.,120)):
        s=signal(b,o,v,F,c,k,3,mult,zt,st)*snap
        for lat in (1,2):
            t,z=stats(run(s,*lg,c.to_numpy(),(sk*v*np.sqrt(30)).to_numpy(),2.,T,mod,lat),b.index,days)
            g=t.g/t.r
            print(per,nm,'delay',lat-1,'min: n/day',z['n_day'],'gross %.3fR (t %.1f) net %.3fR (t %.1f) hit %.3f pay %.2f Sharpe %.2f'%(g.mean(),g.mean()/g.std()*len(g)**.5,z['R'],t.R.mean()/t.R.std()*len(t)**.5,z['hit'],z['pay'],z['S']))
