"""Market data as day-by-slot matrices, costs, and the mirrored-price option used by the control experiment."""
import os; WORK=os.environ.get('MOMENTUM_WORK','data/momentum_portfolio/work')   # broker prices and results stay here, never on GitHub
import numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore')
NYZ='America/New_York'
# market: (group, clock zone, hour the day starts on that clock, spread floor in price or bp, extra round trip in price or bp)
bp=lambda f,e:('bp',f,e); px=lambda f,e:('px',f,e)
MK={'gold':('metal',NYZ,17,px(.05,.10)),'silver':('metal',NYZ,17,px(.01,.006)),'brent':('energy',NYZ,17,px(.02,.01)),'xti':('energy',NYZ,17,px(.02,.01)),
 'ustec':('us',NYZ,17,px(1.,.5)),'us500':('us',NYZ,17,px(.4,.2)),'us30':('us',NYZ,17,px(1.5,1.)),'us2000':('us',NYZ,17,px(.3,.1)),
 'de40':('eu','Europe/Berlin',23,px(1.,.5)),'stoxx50':('eu','Europe/Berlin',23,px(1.5,.5)),'f40':('eu','Europe/Berlin',23,px(1.,.5)),'uk100':('eu','Europe/London',22,px(1.,.5)),
 'jp225':('asia','Asia/Tokyo',7,px(6.,2.)),'hk50':('asia','Asia/Hong_Kong',6,px(5.,2.)),
 'btc':('crypto',NYZ,17,('mix',12.,1.)),'eth':('crypto',NYZ,17,('mix',1.,1.))}
FXM='eurusd usdjpy gbpusd audusd usdcad usdchf nzdusd'.split(); FXX='eurjpy gbpjpy eurgbp audjpy eurchf audnzd euraud gbpaud cadjpy'.split()
for m in FXM: MK[m]=('fx',NYZ,17,bp(.2,.8))
for m in FXX: MK[m]=('fxx',NYZ,17,bp(.5,.8))
for m in 'usdmxn usdzar usdsek usdnok usdcnh usdsgd'.split(): MK[m]=('fxem',NYZ,17,bp(1.,1.))
for m in 'xptusd xpdusd xngusd xcuusd xaueur xauaud'.split(): MK[m]=('metal2',NYZ,17,bp(1.5,1.))
for m in 'solusd xrpusd ltcusd bnbusd adausd dogeusd'.split(): MK[m]=('alt',NYZ,17,bp(5.,5.))
MK.update({'es35':('eu','Europe/Berlin',23,px(4.,1.)),'it40':('eu','Europe/Berlin',23,px(9.,2.)),'neth25':('eu','Europe/Berlin',23,px(.2,.05)),'swi20':('eu','Europe/Zurich',23,px(3.,1.))})
B5=WORK+'/b5/'; NS=288
class Mk:
    """day x slot matrices on the market's own clock; prices forward filled inside the day"""
    def __init__(s,m,start='2018-06-01',end='2024-01-01',dir=B5,flip=None):
        s.m=m; s.group,z,h0,cost=MK[m]; q=np.load(dir+m+'.npz'); t=pd.DatetimeIndex(q['t'].astype('datetime64[s]'))
        w=(t>=start)&(t<end); t=t[w]; lo=t.tz_localize('UTC').tz_convert(z).tz_localize(None)+pd.Timedelta(hours=(24-h0) if h0>12 else -h0)
        day=lo.normalize(); sl=((lo-day).total_seconds()//300).to_numpy().astype(int); ds,di=np.unique(day.values,return_inverse=True)
        n=np.bincount(di); ok=(n>=60)&(pd.DatetimeIndex(ds).dayofweek<5) if s.group not in('crypto','alt') else n>=200
        keep=ok[di]; ix=np.cumsum(ok)-1; di=ix[di][keep]; sl=sl[keep]; s.days=pd.DatetimeIndex(ds[ok]); N=len(s.days)
        g=lambda k:q[k][w][keep]
        o,hh,l,c,sp=[g(k) for k in('o','h','l','c','sp')]
        C=np.full((N,NS),np.nan); C[di,sl]=c; s.real=np.isfinite(C)
        pc=np.nan; f=pd.Series(C.ravel()).ffill().to_numpy().reshape(N,NS); prev=np.r_[np.nan,f.ravel()[:-1]].reshape(N,NS)
        O=np.where(s.real,np.nan,prev); H=O.copy(); L=O.copy(); O[di,sl]=o; H[di,sl]=hh; L[di,sl]=l
        s.O,s.H,s.L,s.C=O,H,L,np.where(s.real,C,prev)
        S=np.full((N,NS),np.nan); S[di,sl]=sp; k,fl,ex=cost
        if k=='px': S=np.fmax(S,fl)+ex
        elif k=='bp': S=np.fmax(S,s.C*fl*1e-4)+s.C*ex*1e-4
        else: S=np.fmax(S,fl)+s.C*ex*1e-4
        med=np.nanmedian(S,axis=1,keepdims=True); S=np.where(np.isfinite(S),S,med); 
        S[:,:24]=S[:,:24]*2 if s.group not in('crypto','alt') else S[:,:24]
        s.half=S/2/s.C                                   # half the round trip, as a fraction of price
        s.lc=np.log(s.C); s.lo=np.log(s.O)
        dr=np.r_[np.nan,np.diff(s.lc[:,-1])]
        if flip is not None:                             # fake history: mirror every 5-minute candle (and the gap before it) at random: same volatility pattern, no direction to find
            rl=s.real.ravel(); lo,lc,lh,ll=s.lo.ravel()[rl],s.lc.ravel()[rl],np.log(s.H).ravel()[rl],np.log(s.L).ravel()[rl]; n=len(lo); r=np.random.default_rng(flip).choice([-1.,1.],n)
            pv=np.r_[lo[0],lc[:-1]]; c2=lo[0]+np.cumsum((lc-pv)*r); p2=np.r_[lo[0],c2[:-1]]; f=lambda x:(x-pv)*r+p2; o2,h2,l2=f(lo),f(lh),f(ll); h2,l2=np.maximum(h2,l2),np.minimum(h2,l2)
            N_,M_=s.lo.shape; C=np.full(N_*M_,np.nan); C[rl]=c2; pr=pd.Series(C).ffill().shift(1).to_numpy(); g=lambda x:(lambda z:(z.__setitem__(rl,x),z)[1])(pr.copy()).reshape(N_,M_)
            s.lc,s.lo,lH,lL=g(c2),g(o2),g(h2),g(l2); s.C,s.O,s.H,s.L=np.exp(s.lc),np.exp(s.lo),np.exp(lH),np.exp(lL); dr=np.r_[np.nan,np.diff(s.lc[:,-1])]
        s.dr=dr; s.sig=pd.Series(dr).clip(-.2,.2).rolling(20,min_periods=15).std().shift(1).to_numpy()   # yesterday and before
        s.good=np.isfinite(s.sig)&(s.sig>0); s.N=N
def t_(x):
    x=x[np.isfinite(x)]; return x.mean()/x.std()*len(x)**.5 if len(x)>20 and x.std()>0 else 0.
