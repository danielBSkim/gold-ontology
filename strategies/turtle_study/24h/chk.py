from lib import *
e=[];pk={}
for i,t in T.iterrows():
    w,o,p=path(t);pk[i]=p
    e.append(abs(o[-1][1]-t.exit)/(2*t.n))
    T.loc[i,'dev']=e[-1]
T['peak']=pd.Series(pk);e=np.array(e)
print('exit within .02R of rebuilt stop',(e<.02).mean(),'<.1',(e<.1).mean(),(e>.5).sum())
T.to_pickle('T.pkl')
q=['market','time','exit_time','direction','units','entry','exit','r_net','hours','peak','dev','exit_reason']
pd.set_option('display.width',220,'display.max_columns',20)
def near(x,v,n=4): return x.loc[(x.r_net-v).abs().sort_values().index[:n],q]
W=T[T.r_net>0];g=W[W.market=='gold'];print('med gold win',g.r_net.median(),'\n',near(g,g.r_net.median(),6))
x=T[(T.units==1)&(T.market=='gold')];print(near(x,x.r_net.median()))
x=T[(T.units==4)&(T.r_net<0)&(T.market=='btc')];print(x.r_net.median(),near(x,x.r_net.median()))
print(T[T.r_net<0].nlargest(6,'peak')[q]);print(T.nsmallest(5,'r_net')[q])
for m in NAME: print(T[T.market==m].nlargest(3,'r_net')[q])
print(T[T.direction==-1].nlargest(5,'r_net')[q])
