"""Round 2: noise area and opening range breakout, unchanged, on new markets. Rules: ROUND2_RULES.md
   python round2.py design|open"""
import lab, sys, pickle, numpy as np, pandas as pd
from pathlib import Path
from lab import NY,LD,UTC,S,M
P=Path(__file__).resolve().parents[2]/'data'/'intraday'; BE,TK,HK,SY='Europe/Berlin','Asia/Tokyo','Asia/Hong_Kong','Australia/Sydney'
SP={'us500':(NY,570,960,.4,.2),'us30':(NY,570,960,1.5,1.),'us2000':(NY,570,960,.3,.1),'de40':(BE,540,1050,1.,.5),'stoxx50':(BE,540,1050,1.5,.5),'f40':(BE,540,1050,1.,.5),
 'uk100':(LD,480,990,1.,.5),'jp225':(TK,540,900,6.,2.),'hk50':(HK,570,960,5.,2.),'aus200':(SY,600,960,1.,.5),'eth':(NY,570,960,1.,None),'xti':(NY,540,870,.02,.01)}
for k,(z,a,b,f,e) in SP.items(): lab.SESS[k]=(k,z,a,b); lab.FLOOR[k]=f; lab.EXTRA[k]=e
def load2(m,start='2018-06-01',end='2024-01-01'):
    q=np.load(P/f'{m}_1m.npz'); t=pd.to_datetime(q['time'],unit='s')
    utc=(t-pd.Timedelta(hours=7)).tz_localize(NY,ambiguous='NaT',nonexistent='NaT').tz_convert('UTC').tz_localize(None)  # IC Markets server = New York + 7 hours
    d=pd.DataFrame({k:q[k].astype(float) for k in('open','high','low','close')}); d['spread_usd']=q['spread']*float(q['point']); d['utc']=utc
    d=d[(d.utc>=start)&(d.utc<end)&(d[['open','high','low','close']]>0).all(axis=1)].drop_duplicates('utc',keep='last').sort_values('utc')
    if m=='eth': d=d[d.utc.dt.dayofweek<5]; d['spread_usd']=np.maximum(d.spread_usd,d.close*3e-4)
    return d.reset_index(drop=True)
class M2(M):
    """trading day rolls at 17:00 New York as before, except Asian and Australian sessions, which must not straddle the roll"""
    def __init__(s,m,start,end,costx=1.):
        old=lab.load; lab.load=load2
        try:
            if m=='eth': lab.EXTRA[m]=0.
            super().__init__(m,start,end,costx)
        finally: lab.load=old
        if m=='eth': s.half=s.half+costx*s.c*1e-4/2
        z=SP[m][0]; x=s.t.dt.tz_localize('UTC').dt.tz_convert(z); s.loc[z]=(x.dt.hour*60+x.dt.minute).to_numpy()
def T(x): return x.mean()/x.std()*len(x)**.5 if len(x)>5 and x.std()>0 else 0.
def job(a):
    m,f,end,c=a; mk=M2(m,'2018-06-01',end,c); s=S(mk,m); L=list(lab.FAM[f](s))
    t=pd.concat([b for _,_,b in L],keys=[k for k,_,_ in L]); return (f,m,c),(pd.concat([d for _,d,_ in L],axis=1,keys=[k for k,_,_ in L]),t)
def go(end):
    from multiprocessing import get_context
    have=[m for m in SP if (P/f'{m}_1m.npz').exists()]
    J=[(m,f,end,c) for m in have for f in('noise','orb') for c in(1.,1.5)]
    with get_context('spawn').Pool(4) as p: return dict(p.imap_unordered(job,J,chunksize=2))
def table(R):
    r=[]
    for (f,m,c),(d,t) in R.items():
        if c!=1.: continue
        x=d.mean(axis=1); a=x[:'2023']; h=len(a)//2; b=x['2024']; y=R[(f,m,1.5)][0].mean(axis=1)[:'2023']; q=t[t.day<'2024-01-01']
        r.append((f,m,str(x.index[0])[:10],len(q)/d.shape[1]/max(len(a),1),(q.r>0).mean(),(q.r+q.cost).mean(),q.r.mean(),T(a),T(a[:h]),T(a[h:]),T(y),T(b)))
    return pd.DataFrame(r,columns='fam market start per_day win gross net t t1 t2 t_cost15 t2024'.split()).sort_values('t',ascending=False)
if __name__=='__main__':
    end={'design':'2025-01-01','open':'2026-12-19'}[sys.argv[1]]; R=go(end); pickle.dump(R,open(f'r2_{sys.argv[1]}.pkl','wb')); print(table(R).round(3).to_string())
