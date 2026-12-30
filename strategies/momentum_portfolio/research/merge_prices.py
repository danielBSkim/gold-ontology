"""Joins the 5-minute and older 30-minute prices of each market into one history from 2016."""
import os; WORK=os.environ.get('MOMENTUM_WORK','data/momentum_portfolio/work')   # broker prices and results stay here, never on GitHub
from core import *; import os
q=lambda p:(lambda z:{k:z[k] for k in('t','o','h','l','c','sp')})(np.load(p)); D=WORK+'/b16/'; info={}
def cut(x,a,b): w=(x['t']>=a)&(x['t']<b); return {k:v[w] for k,v in x.items()}
S=lambda s:int(pd.Timestamp(s).timestamp())
for m in 'ustec us500 us30 us2000 de40 uk100 gold silver brent xti jp225 hk50 stoxx50 btc eth eurusd usdjpy gbpusd audusd nzdusd usdchf eurjpy gbpjpy eurgbp'.split():
    P=[q(B5+m+'.npz')]; e=WORK+f'/b5e/{m}.npz'
    if os.path.exists(e): x=cut(q(e),S('2016-01-01'),P[0]['t'][0]); P.insert(0,x) if len(x['t']) else 0
    f5=pd.Timestamp(P[0]['t'][0],unit='s'); l=WORK+f"/long/{dict(gold='xauusd').get(m,m)}_30m.npz"
    if os.path.exists(l):
        z=np.load(l); sv=pd.to_datetime(z['time'],unit='s'); u=(sv-pd.Timedelta(hours=7)).tz_localize(NYZ,ambiguous='NaT',nonexistent='NaT').tz_convert('UTC'); ok=np.asarray(~u.isna()); t=u[ok].tz_localize(None).values.astype('datetime64[s]').astype(np.int64); o,h,lw,c=[z[k][ok].astype(float) for k in('open','high','low','close')]; w=(t>=S('2016-01-01'))&(t<P[0]['t'][0]); t,o,h,lw,c=t[w],o[w],h[w],lw[w],c[w]; ex=lambda x:np.c_[x,np.repeat(c[:,None],5,1)].ravel(); P.insert(0,dict(t=(t[:,None]+np.arange(6)*300).ravel(),o=ex(o),h=ex(h),l=ex(lw),c=ex(c),sp=np.zeros(6*len(t))))
    x={k:np.concatenate([p[k] for p in P]) for k in P[0]}; i=np.argsort(x['t'],kind='stable'); x={k:v[i] for k,v in x.items()}; k_=np.r_[True,np.diff(x['t'])>0]; np.savez(D+m+'.npz',**{k:v[k_] for k,v in x.items()}); info[m]=(str(pd.Timestamp(x['t'][0],unit='s').date()),str(f5.date())); print(m,*info[m])
pd.to_pickle(info,D+'info.pkl')
