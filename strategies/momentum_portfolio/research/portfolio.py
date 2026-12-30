"""Combines the systems, scales them to 10% volatility and prints the yearly results."""
import os; WORK=os.environ.get('MOMENTUM_WORK','data/momentum_portfolio/work')   # broker prices and results stay here, never on GitHub
import pandas as pd,numpy as np; from core import t_
S,Y=pd.read_pickle(WORK+'/prac2_full.pkl'); R=pd.read_pickle(WORK+'/exam_S.pkl'); B=pd.read_pickle(WORK+'/broker_S.pkl')
wk=lambda x:(lambda d:x.groupby(d.where(d.dayofweek<5,d+pd.to_timedelta(7-d.dayofweek,unit='D'))).sum())(x.index)
P={};N={};P15={}; EPS=1e-12
for o,(y,n,y15,_) in zip(S,Y): k=f"{o['m']} {o['cfg']['sig']} {o['tf']}m"; P[k]=wk(y);N[k]=wk(n);P15[k]=wk(y15)
for i,k in((0,'swing nasdaq dip'),(3,'swing btc strength'),(7,'swing nzdusd month end')):
    b=B[i]['2019-04':]; x=pd.concat([R[i]['2016':b.index[0]-pd.Timedelta(days=1)],b])*100; P[k]=wk(x); a=(x.abs()>EPS); N[k]=wk((a&~a.shift(1,fill_value=False))*1.); P15[k]=P[k]
P,N,P15=[pd.concat(z,axis=1,sort=True)['2016':].fillna(0) for z in(P,N,P15)]
def rep(nm,ks,Q=P,w=None):
    x=Q[ks].sum(axis=1); v=P[ks].sum(axis=1)[:'2023'].std()*252**.5; y=x/v*.10; c=y.cumsum(); dd=(c.cummax().clip(lower=0)-c).max(); mo=y.resample('ME').sum(); f=lambda z:f"{z.mean()/z.std()*252**.5:.2f} (t {t_(z.to_numpy()):.1f})"
    print(f"{nm}: {len(ks)} systems | sharpe to2023 {f(y[:'2023'])} 2024-26 {f(y['2024':])} | GBP on 10k by year",{int(a):int(round(b*1e4)) for a,b in y.groupby(y.index.year).sum().items()},f"| worst drop {dd*100:.1f}% | 2024-26 avg/yr {y['2024':].mean()*252*1e4:.0f} | up months 2024-26 {(mo['2024':]>0).mean():.0%} | trades/day 2024-26 {N[ks]['2024':].sum(axis=1).mean():.1f}, days with trade {(N[ks]['2024':].sum(axis=1)>0).mean():.0%} | 1 day's-move risk per system = {10/ (v*100)*100:.2f}% of account"); return y
A=list(P); intr=[k for k in A if 'swing' not in k]; g=P['2024':].sum(); print({k:round(v,1) for k,v in g.items()})
for nm,ks in(('ALL chosen, intraday',intr),('ALL chosen + swing',A)): rep(nm,ks); rep(nm+' cost x1.5',ks,P15)
good=[k for k in A if g[k]>0]; rep('KEEPERS (hindsight)',good); rep('KEEPERS cost x1.5',good,P15); pd.to_pickle((P,N,P15,good),WORK+'/pracport.pkl')
C=P[A].corr().to_numpy(); print('avg corr',round(C[np.triu_indices(len(A),1)].mean(),2)); D=pd.concat({'x':P[A].sum(axis=1)},axis=1).x; print('worst day',D.idxmin().date(),round(D.min()/D[:'2023'].std()/252**.5*10,2),'%')
k14=[k for k in intr if g[k]>0]; print(len(k14)); rep('14',k14); rep('14 x1.5',k14,P15)
for o,(y,n,y15,_) in zip(S,Y):
    w=y[n>0]; z=w['2024':]; k=f"{o['m']} {o['cfg']['sig']} {o['tf']}m"; r=lambda v:v[v>0].sum()/-v[v<0].sum(); print(k,'|',o['cfg']['filt'],o['cfg']['win'],'stop',o['cfg']['stp'],'trail',o['cfg']['trl'],'| trades/yr %.0f win %.0f%% PF to2023 %.2f PF 2024-26 %.2f sum24-26 %.1f years up %d/%d'%(n['2024':].sum()/3,(w>0).mean()*100,r(w[:'2023']),r(z),z.sum(),(y.groupby(y.index.year).sum()>0).sum(),(n.groupby(n.index.year).sum()>0).sum()))
x=P[intr].sum(axis=1); print('pooled PF daily to2023 %.2f 24-26 %.2f'%tuple(v[v>0].sum()/-v[v<0].sum() for v in(x[:'2023'],x['2024':])))
