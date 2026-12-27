import warnings; warnings.filterwarnings('ignore')
import pickle; from round2 import *
R=pickle.load(open('r2_design.pkl','rb')); t=table(R); t['member']=(t.t>=2)&(t.t1>0)&(t.t2>0)&(t.t_cost15>0)&(t.t2024>0); m=t[t.member]
print(m.round(2).to_string()); D=pickle.load(open('lock.pkl','rb'))
X=pd.DataFrame({f+' '+k:R[(f,k,1.)][0].mean(axis=1) for f,k in zip(m.fam,m.market)}|{a:D[(a,1.)][0].mean(axis=1) for a,c in D if c==1.}); print(X[:'2023'].corr().round(2).to_string())
print(len(t),'trials; positive in design',(t.t>0).sum(),'positive in 2024',(t.t2024>0).sum())
