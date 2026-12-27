import warnings; warnings.filterwarnings('ignore')
import report as r1; from round2 import *; from scipy.stats import norm,skew,kurtosis
A=pickle.load(open('r2_open.pkl','rb')); st=r1.st; ORIG=list(r1.N); NEW=[('noise','us500')]
for c in(1.,1.5):
    for f,m in NEW: r1.R[(f+' '+m,c)]=A[(f,m,c)]
r1.N[:]=ORIG+[f+' '+m for f,m in NEW]; W=r1.port(1.); W5=r1.port(1.5); P,P5=W.sum(axis=1),W5.sum(axis=1)
r1.N[:]=[k[0]+' '+k[1] for k in A if k[2]==1.]
for (f,m,c),v in A.items(): r1.R[(f+' '+m,c)]=v
AL=r1.port(1.).sum(axis=1); r1.N[:]=ORIG; OLD=r1.port(1.).sum(axis=1)
if __name__=='__main__':
    rows={}
    for n,a,b in(('design','2018','2023'),('2024','2024','2024'),('LOCKBOX','2025','2026'),('2025','2025','2025'),('2026','2026','2026'),('all','2018','2026')):
        rows['extended '+n]=st(P[a:b]); rows['extended x1.5 '+n]=st(P5[a:b]); rows['test A, all 22 new '+n]=st(AL[a:b])
    for n in W: rows['LOCKBOX member '+n]=st(W[n]['2025':])
    print(pd.DataFrame(rows).T.sort_index().round(3).to_string())
    z=[(f,m,round(T(d.mean(axis=1)['2025':]),2)) for (f,m,c),(d,t) in A.items() if c==1.]; print('2025-26 t of every new trial',sorted(z,key=lambda q:-q[2]))
    t=A[('noise','us500',1.)][1]; q=t[t.day>='2025-01-01']; print('us500 25-26 win %.2f avg %.3f trades/day %.2f'%((q.r>0).mean(),q.r.mean(),len(q)/4/len(P['2025':])))
    x=P; N=len(x); sr=x.mean()/x.std(); K=253; g=.5772; s0=((1-g)*norm.ppf(1-1/K)+g*norm.ppf(1-1/(K*np.e)))/N**.5
    print('t all',sr*N**.5,'DSR',norm.cdf((sr-s0)*np.sqrt(N-1)/np.sqrt(1-skew(x)*sr+(kurtosis(x,fisher=False)-1)/4*sr*sr)))
    rng=np.random.default_rng(7)
    for nm,x in(('lockbox',P['2025':]),('all',P)):
        v=x.to_numpy(); v=v[:len(v)//5*5].reshape(-1,5); i=((rng.integers(0,len(v),(10000,13))[:,:,None]+np.arange(4))%len(v)).reshape(10000,-1)
        for half in(0,1):
            for risk in(1,2,3):
                e=np.cumprod(1+np.maximum((v-half*v.mean()/2)[i].reshape(10000,-1)*risk,-.99),axis=1); d=(1-e/np.maximum(np.maximum.accumulate(e,1),1)).max(1); print(nm,'half' if half else 'full',risk,'halved %.4f lose %.3f median %.3f'%((d>=.5).mean(),(e[:,-1]<1).mean(),np.median(e[:,-1])-1))
