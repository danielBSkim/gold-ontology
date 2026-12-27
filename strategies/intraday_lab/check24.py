from lab import *; import pickle
T=lambda x:x.mean()/x.std()*len(x)**.5
if __name__=='__main__':
    R=pickle.load(open('design.pkl','rb')); z=pd.read_csv('design.csv')
    P=z[(z.t>=2)&(z.t1>0)&(z.t2>0)&(z.t_cost15>0)]; print(P.round(3).to_string())
    X={}
    for f,s in zip(P.fam,P.sess):
        mk=M(SESS[s][0],'2023-10-01','2025-01-01'); L=[(d,t) for _,d,t in fam(f,S(mk,s))]
        d=pd.concat([a for a,_ in L],axis=1).mean(axis=1)['2024']; t=pd.concat([b for _,b in L]); t=t[t.day>='2024-01-01']
        X[f+' '+s]=pd.concat([R[1.][(f,s)][0].mean(axis=1),d]); print(f,s,'2024: net a trade %.3f  t %.2f Sharpe %.2f  settings'%(t.r.mean(),T(d),d.mean()/d.std()*252**.5),[round(T(a['2024']),1) for a,_ in L])
    print(pd.DataFrame(X)[:'2023'].corr().round(2))
