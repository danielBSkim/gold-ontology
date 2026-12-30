"""The statistics quoted in the paper: Sharpe ratios, t-statistics, block-bootstrap intervals, costs, dependence on the best days."""
import os; WORK=os.environ.get('MOMENTUM_WORK','data/momentum_portfolio/work')   # broker prices and results stay here, never on GitHub
import pandas as pd,numpy as np,json
P,N,P15,_=pd.read_pickle(WORK+'/pracport.pkl'); A=[c for c in P if 'swing' not in c]; S,Y=pd.read_pickle(WORK+'/prac2_full.pkl'); g=P[A]['2024':].sum(); K=[c for c in A if g[c]>0]
t=lambda x:x.mean()/x.std()*len(x)**.5; sh=lambda x:x.mean()/x.std()*252**.5
def boot(x,n=10000,b=20,seed=0):
    r=np.random.default_rng(seed); z=x.to_numpy(); m=len(z)//b; i=(r.integers(0,len(z)-b,(n,m))[:,:,None]+np.arange(b)).reshape(n,-1); q=z[i]; s=q.mean(1)/q.std(1)*252**.5; return np.percentile(s,[2.5,97.5]).round(2),(q.mean(1)<=0).mean()
def nw(x,L=10):
    e=x.to_numpy()-x.mean(); v=(e@e)/len(e); v+=2*sum((1-k/(L+1))*(e[k:]@e[:-k])/len(e) for k in range(1,L+1)); return x.mean()/(v/len(e))**.5
P2=P15*2-P   # cost x2 (costs are linear)
for lab,ks in(('18',A),('14',K)):
    for cx,Q in((1,P),(1.5,P15),(2,P2)):
        x=Q[ks].sum(axis=1); v=P[ks].sum(axis=1)[:'2023'].std()*252**.5; y=x/v*.1
        for p,z in(('16-23',y[:'2023']),('24-26',y['2024':])): c=z.cumsum(); print(lab,'cost',cx,p,'ann %.1f%% vol %.1f%% sharpe %.2f t %.2f NW t %.2f'%(z.mean()*25200,z.std()*252**.5*100,sh(z),t(z),nw(z)),'boot',*boot(z),'maxDD %.1f%%'%((c.cummax().clip(lower=0)-c).max()*100),'skew %.2f kurt %.1f'%(z.skew(),z.kurt()),'months+ %.0f%%'%((z.resample('ME').sum()>0).mean()*100),'PFday %.2f'%(z[z>0].sum()/-z[z<0].sum()))
ntr=sum(n.sum() for _,(y,n,*_) in zip(S,Y)); print('trades 18',ntr,'24-26',sum(n['2024':].sum() for _,(y,n,*_) in zip(S,Y)))
n=pd.concat([y[n>0]['2024':] for _,(y,n,*_) in zip(S,Y)]); print('trade level 24-26: n',len(n),'win %.3f'%(n>0).mean(),'avg net %.4f'%n.mean(),'PF %.2f'%(n[n>0].sum()/-n[n<0].sum()),'avg win/loss %.2f'%(n[n>0].mean()/-n[n<0].mean()),'t %.2f'%t(n))
b=pd.concat([y[n>0][:'2023'] for _,(y,n,*_) in zip(S,Y)]); print('16-23',len(b),(b>0).mean(),b.mean(),b[b>0].sum()/-b[b<0].sum())
q=pd.read_csv(WORK+'/fred/NASDAQ100.csv',index_col=0,parse_dates=True).iloc[:,0].astype(float).dropna(); r=np.log(q).diff(); x=P[A].sum(axis=1); j=pd.concat([x,r],axis=1).dropna(); print('corr with Nasdaq 16-26 %.2f, 24-26 %.2f'%(j.corr().iloc[0,1],j['2024':].corr().iloc[0,1]))
C=P[A].corr().to_numpy(); print('avg pair corr %.3f max %.2f'%(C[np.triu_indices(18,1)].mean(),np.sort(C[np.triu_indices(18,1)])[-1]))
