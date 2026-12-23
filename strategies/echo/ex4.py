import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from sim import *
k=sys.argv[1]; st=pd.Timestamp('2018-09-01' if k=='gold' else '2021-04-01')
b,o,v,F,c,lg=setup('work/design.pkl',k); mod=np.asarray(o['mod']).astype(np.int64); days=np.busday_count(st.date(),b.index[-1].date())
f,y=F[3]; sg=np.sign(f-y); own=(-sg*y); imp=sg*f; share=(imp/(own+imp).where((own+imp)>0)).to_numpy()   # 1 = pure echo, 0 = pure snapback
H=mod//60
masks={'all':np.ones(len(b),bool),'echo share>.6':share>.6,'mixed .3-.6':(share>.3)&(share<=.6),'snapback <.3':share<=.3,'UK0-7':H<7,'UK7-12':(H>=7)&(H<12),'UK12-17':(H>=12)&(H<17),'UK17-20':H>=17,
 'vol high':(v/np.sqrt((v**2).ewm(halflife=6900).mean())>1).to_numpy(),'vol low':(v/np.sqrt((v**2).ewm(halflife=6900).mean())<=1).to_numpy()}
for mult,zt in (((3,2),(6,2)) if k=='gold' else ((6,2),(15,2))):
    s=signal(b,o,v,F,c,k,3,mult,zt,st)
    for n,m in masks.items():
        R=(1.*v*np.sqrt(30)).to_numpy(); t,z=stats(run(s*m,*lg,c.to_numpy(),R,2.,60,mod,1),b.index,days)
        se=t.R.std()/len(t)**.5
        print(k,mult,zt,n,'n',len(t),'grossR %.3f netR %.3f t %.1f hit %.2f pay %.2f S %.2f'%((t.g/t.r).mean(),z['R'],t.R.mean()/se,z['hit'],z['pay'],z['S']),z['yr'])
