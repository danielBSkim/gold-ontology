import numpy as np,pandas as pd,pickle
from scipy.stats import norm,skew,kurtosis
R=pickle.load(open('lock.pkl','rb')); N=[k for k,c in R if c==1.]
def port(c):
    idx=pd.bdate_range('2018-07-01','2026-12-18'); o=[]
    for n in N:
        x=R[(n,c)][0].mean(axis=1); base=R[(n,1.)][0].mean(axis=1); v=base.rolling(120,min_periods=60).std().shift(1); o.append((x/v).rename(n))
    z=pd.concat(o,axis=1); live=z.notna().cummax() if False else z.notna(); lv=live.reindex(idx).fillna(False); first={n:z[n].first_valid_index() for n in N}
    k=sum((idx>=first[n]).astype(int) for n in N); z=z.reindex(idx).fillna(0); w=z.div(np.sqrt(np.maximum(k,1)),axis=0)*.01
    return w[idx>=min(first.values())]
def st(x,): return dict(sharpe=x.mean()/x.std()*252**.5,t=x.mean()/x.std()*len(x)**.5,ann=x.mean()*252,pf=x[x>0].sum()/-x[x<0].sum(),dd=((1+x).cumprod()/(1+x).cumprod().cummax()-1).min())
W=port(1.); W5=port(1.5)
if __name__=='__main__':
    P=W.sum(axis=1); P5=W5.sum(axis=1); rows={}
    for nm,a,b in(('design','2018','2023'),('check 2024','2024','2024'),('LOCKBOX','2025','2026'),('2025','2025','2025'),('2026','2026','2026'),('all','2018','2026')):
        rows[nm]=st(P[a:b]); rows[nm+' cost x1.5']=st(P5[a:b])
        if nm in('LOCKBOX','2025','2026'):
            for n in N: rows[nm+' '+n]=st(W[n][a:b])
    print(pd.DataFrame(rows).T.round(3).to_string())
    for n in N:
        t=R[(n,1.)][1]; ns=R[(n,1.)][0].shape[1]; q=t[t.day>='2025-01-01']; r=q.r; days=(W['2025':].index.size)
        print(n,'lockbox trades/day per setting %.2f, win %.2f, avg net %.3fD, avg win/loss %.2f, PF %.2f, avg cost %.3f'%(len(q)/ns/days,(r>0).mean(),r.mean(),r[r>0].mean()/-r[r<0].mean(),r[r>0].sum()/-r[r<0].sum(),q.cost.mean()), 'by setting t', [round(d.mean()/d.std()*len(d)**.5,2) for _,d in R[(n,1.)][0]['2025':].items()])
    x=P; T=len(x); sr=x.mean()/x.std(); K=231; g=.5772; s0=((1-g)*norm.ppf(1-1/K)+g*norm.ppf(1-1/(K*np.e)))/np.sqrt(T)
    print('all-years t',sr*T**.5,'luck-best t',s0*T**.5,'DSR',norm.cdf((sr-s0)*np.sqrt(T-1)/np.sqrt(1-skew(x)*sr+(kurtosis(x,fisher=False)-1)/4*sr*sr)))
    rng=np.random.default_rng(7)
    for nm,x in(('lockbox',P['2025':]),('all',P)):
        v=x.to_numpy(); v=v[:len(v)//5*5].reshape(-1,5); i=((rng.integers(0,len(v),(10000,13))[:,:,None]+np.arange(4))%len(v)).reshape(10000,-1)
        for half in(0,1):
            u=v-half*v.mean()/2
            for risk in(1,2,3):
                e=np.cumprod(1+np.maximum(u[i].reshape(10000,-1)*risk,-.99),axis=1); pk=np.maximum(np.maximum.accumulate(e,1),1); dd=(1-e/pk).max(1)
                print(nm,'half edge' if half else 'full edge',f'{risk}%/day','halved %.3f'%(dd>=.5).mean(),'lost yr %.3f'%(e[:,-1]<1).mean(),'median yr %.3f'%(np.median(e[:,-1])-1),'dd50/95 %.2f %.2f'%tuple(np.percentile(dd,[50,95])))
