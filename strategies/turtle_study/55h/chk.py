from lib import *
pk,dv={},{}
for i,t in T.iterrows():
    w,o,p=path(t);pk[i]=p;dv[i]=abs(o[-1][1]-t.exit)/(2*t.n)
T['peak']=pd.Series(pk);T['dev']=pd.Series(dv);T.to_pickle('T.pkl')
print('rebuilt stop match',(T.dev<.02).mean(),(T.dev>.5).sum())
pd.set_option('display.width',230,'display.max_columns',20)
q=['market','time','exit_time','direction','units','r_net','hours','peak','dev','exit_reason']
near=lambda x,v,n=5:x.loc[(x.r_net-v).abs().sort_values().index[:n],q]
W=T[T.r_net>0];g=W[(W.market=='gold')];print('median gold win',g.r_net.median());print(near(g,g.r_net.median()))
x=T[(T.units==1)&(T.market=='gold')];print(near(x,x.r_net.median(),4))
x=T[(T.units==4)&(T.r_net<0)&(T.market=='btc')];print(x.r_net.median());print(near(x,x.r_net.median(),4))
print(T[T.r_net<0].nlargest(4,'peak')[q]);print(T.nsmallest(5,'r_net')[q])
for m in NAME: print(T[T.market==m].nlargest(2,'r_net')[q])
print(pd.cut(T.r_net,[-99,-3,-2,-1,0,5,10,20,30,99]).value_counts(sort=False))
print('trades/yr market r');print(T.assign(yr=T.time.dt.year).pivot_table(index='yr',columns='market',values='r_net',aggfunc='sum',margins=True).round(1))
print('n over 30',(T.r_net>30).sum(),T.r_net[T.r_net>30].sum(),'over20',(T.r_net>20).sum(),T.r_net[T.r_net>20].sum()); s=T.r_net.sort_values(ascending=False).cumsum().reset_index(drop=True); print('n needed for total',(s<T.r_net.sum()).sum()+1)
print('nights>4',((T.exit_time.dt.normalize()-T.time.dt.normalize()).dt.days>4).sum(),'n,first,last',len(T),T.time.min(),T.exit_time.max())
print('dir/market');print(T.groupby(['market','direction']).r_net.sum()); print(T[T.units<4].r_net.gt(0).sum(),(T.units<4).sum(),(T.units==1).sum())
