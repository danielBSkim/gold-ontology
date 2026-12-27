from lib import *
T=pd.read_pickle('T.pkl');r=T.r_net
pf=lambda x:-x[x>0].sum()/x[x<=0].sum()
print('all',len(T),r.sum(),r.mean(),(r>0).mean(),pf(r),'t',r.mean()/r.std()*len(r)**.5)
for m in NAME:
    x=T[T.market==m].r_net;print(m,len(x),(x>0).mean(),x[x>0].mean(),x[x<=0].mean(),x.mean(),x.sum(),pf(x),x.mean()/x.std()*len(x)**.5)
for y,g in T.groupby(T.time.dt.year): x=g.r_net;print(y,len(x),(x>0).mean(),x.mean(),x.sum(),pf(x))
z=T.sort_values('exit_time');c=np.r_[0,z.r_net.cumsum()];mx=np.maximum.accumulate(c);k=(mx-c).argmax();print('DD',(mx-c).max(),z.exit_time.iloc[c[:k+1].argmax()-1],z.exit_time.iloc[k-1])
print('dir',T.groupby('direction').r_net.agg(['size','mean','sum']))
for m in NAME:
    h=H[m];a=h[h.index>='2023'];print(m,a.open.iloc[0],a.close.iloc[-1],a.close.iloc[-1]/a.open.iloc[0]-1)
for n in (10,30,59,147): print('without best',n,r.sum()-r.nlargest(n).sum())
W=T[r>0];L=T[r<=0]
print('win 4 units',(W.units==4).sum(),len(W),W.units.value_counts().to_dict())
print('reached 4',(T.units==4).mean(), 'win if 4',(T[T.units==4].r_net>0).mean())
print('median h',W.hours.median(),L.hours.median(),'losers <=24h',(L.hours<=24).mean(),'winners >24',(W.hours>24).mean())
gb=(W.peak*0+W.peak-W.r_net);print('giveback med',gb.median(),'peak',W.peak.median(),W.r_net.median())
# losers whose open profit >=4R
print('losers peak>=4',(L.peak>=4).sum(),(L.peak>=2).sum(),len(L)); print('trades peak>=8',(T.peak>=8).sum(),(T[T.peak>=8].r_net>0).mean())
wk=T.apply(lambda t:any((t.time.normalize()+pd.Timedelta(days=i)).dayofweek==6 for i in range(1,(t.exit_time.normalize()-t.time.normalize()).days+1)),axis=1)&(T.market!='btc')
print('weekend',wk.sum(),T[wk].r_net.mean(),T[wk].r_net.sum(),'gap exits >0.5R',((T.dev>.5)&(T.market!='btc')).sum()); print(T[wk].groupby('market').r_net.agg(['size','mean','sum']))
tw=T[wk];nw=T[~wk&(T.market!='btc')];print('hours>24 non weekend',nw[nw.hours>24].r_net.mean())
o=T.sort_values('time');s=k=0
for x in o.r_net:
    s=s+1 if x<=0 else 0;k=max(k,s)
print('streak',k)
mth=z.groupby(z.exit_time.dt.to_period('M')).r_net.sum();print('months',len(mth),(mth>0).sum(),mth.max(),mth.idxmax(),mth.min(),mth.idxmin())
print('cost R',T.cost_r.sum(),(T.swap/(2*T.n)).sum()); print((r.nsmallest(5).index.map(lambda i:(T.market[i],T.exit_time[i],round(r[i],1),wk[i]))).tolist())
print(T.exit_reason.value_counts(normalize=True)); q=r.nlargest(147);print('5% sum',q.sum())
