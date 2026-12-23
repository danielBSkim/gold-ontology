import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from feat import *
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor as G
k=sys.argv[1]
b=load('work/design.pkl')
if k=='btc': b=b[b.index>='2021-02-25']
d=matrix(b,k); d.to_pickle(f'work/m_{k}.pkl')
fe=[c for c in d.columns if c not in('v','cost','mod') and not c.startswith('y')]
anti=[c for c in fe if ANTI(c)]; ev=[c for c in fe if not ANTI(c)]
qs=pd.date_range('2022-01-01' if k=='btc' else '2020-01-01','2024-01-01',freq='6MS')
for h in (15,30,60):
    P=[]
    for s,e in zip(qs[:-1],qs[1:]):
        tr=d[(d.index<s-pd.Timedelta('1D'))].dropna(subset=[f'y{h}']); te=d[(d.index>=s)&(d.index<e)].dropna(subset=[f'y{h}'])
        te=te[te['mod']<1245-h]; tr=tr[tr['mod']<1245-h]
        sc=tr.v*np.sqrt(h); y=(tr[f'y{h}']/sc).clip(-4,4)
        A=tr[anti].fillna(0); rg=Ridge(alpha=3000,fit_intercept=False).fit(A,y)
        # symmetric trees: mirror the market
        X1=tr[fe].copy(); X2=X1.copy(); X2[anti]*=-1
        g=G(max_iter=150,learning_rate=.03,max_leaf_nodes=16,min_samples_leaf=3000,l2_regularization=50,early_stopping=False,random_state=0).fit(pd.concat([X1,X2]),np.r_[y,-y])
        Z=te[fe].copy(); Z2=Z.copy(); Z2[anti]*=-1
        q=te[['v','cost',f'y{h}']].copy(); q['ridge']=rg.predict(te[anti].fillna(0))*te.v*np.sqrt(h); q['tree']=(g.predict(Z)-g.predict(Z2))/2*te.v*np.sqrt(h); q['mix']=(q.ridge+q.tree)/2
        P.append(q)
    q=pd.concat(P); q.to_pickle(f'work/p_{k}_{h}.pkl'); y=q[f'y{h}']
    for m in ('ridge','tree','mix'):
        p=q[m]; line=[]
        for th in (.5,1,1.5,2,3):
            s=p.abs()>th*q.cost
            # one position at a time
            t=q.index[s]; keep=[];last=pd.Timestamp(0)
            for i in t:
                if i>=last: keep.append(i); last=i+pd.Timedelta(minutes=h)
            z=q.loc[keep]; n=np.sign(z[m])*z[f'y{h}']; net=n-z.cost
            if len(z)<30: continue
            dd=net.groupby(net.index.normalize()).sum(); days=np.busday_count(q.index[0].date(),q.index[-1].date()); dd=np.r_[dd.to_numpy(),np.zeros(max(0,days-len(dd)))]
            line.append(f'x{th}: n/d {len(z)/days:.1f} gross {n.mean():+.2f} net {net.mean():+.2f} hit {(net>0).mean():.0%} S {dd.mean()/dd.std()*252**.5:+.2f} yrs {net.groupby(net.index.year).sum().round(0).astype(int).tolist()}')
        print(k,h,m,f'IC {np.corrcoef(p/q.v,(y/q.v).clip(-60,60))[0,1]:+.4f}'); [print('    ',l) for l in line]
