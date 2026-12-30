"""Round 2 E: no picking. One system per market = the average of 300 random 'join the move' chart systems (any join signal, any timeframe, home hours, any stop, hold to the end of the day). python ens.py"""
import os; WORK=os.environ.get('MOMENTUM_WORK','data/momentum_portfolio/work')   # broker prices and results stay here, never on GitHub
from signals import *; import re; from multiprocessing import Pool
FADEB={'avgprice_stretch','rsi_fade','boll_fade','failed_break','prevday_failed','open_range_failed','overnight_range_failed','gap_fade'}
JN='avgprice_stretch dayopen_break homeopen_break breakout squeeze_breakout boll_ride thrust open_range prevday_break overnight_range_break big_bar streak'.split()
famk=lambda s:re.sub(r'[\d._]+(?=(_|$))','',s.replace('boll20_2.5','boll').replace('boll20_2','boll').replace('boll50_2','boll')).strip('_')
def job(a):
    m,d,st,en=a; f=Flat(m,st,en,d); ND=int(f.day[-1])+1; nm=sorted(k for k in f.S if famk(k[0]) in JN); by={}; [by.setdefault(famk(k[0]),[]).append(k) for k in nm]; r=np.random.default_rng(5); fam=sorted(by); X=np.zeros(ND); X2=np.zeros(ND); K=np.zeros(ND)
    for i in range(300):
        k=by[fam[i%len(fam)]]; k=k[r.integers(len(k))]; c=dict(sig=k[0],tf=k[1],flip=-1 if famk(k[0]) in FADEB else 1,filt='none',win=str(r.choice(['home','home_first2h'])),stp=float(r.choice([.25,.4,.6,1.])),tgt=0.,trl=0.,hold=300,mx=1); o=run(f,c,ND); 
        if o is None: continue
        X+=o[0]/300; K+=o[1]/300; X2+=run(f,c,ND,0.)[0]/300
    dd=np.unique(f.day); D=pd.DatetimeIndex(CAL0+dd); return m,pd.Series(X[dd],D),pd.Series(X2[dd],D),pd.Series(K[dd],D)
if __name__=='__main__':
    import glob; J=[(os.path.basename(f)[:-4],B5,'2018-06-01','2027-01-01') for f in sorted(glob.glob(B5+'*.npz'))]+[(m,WORK+'/b5e/','2006-01-01','2018-06-01') for m in('eurusd','usdjpy','gbpjpy','us500')]+[(m,WORK+'/bn/','2017-08-01','2021-03-01') for m in('btc','eth')]
    with Pool(4) as p: R=p.map(job,J,chunksize=1)
    pd.to_pickle([(j[0],j[1],*r[1:]) for j,r in zip(J,R)],WORK+'/ens.pkl')
    for (m,d,*_),(_,x,g,k) in zip(J,R): y=x.groupby(x.index.year); print(f"{m:8s} {d[7:]:5s} net t {t_(x.to_numpy()):5.2f} gross t {t_(g.to_numpy()):5.2f} | sharpe by year",' '.join(f'{q}:{v.mean()/v.std()*252**.5:.1f}' for q,v in y if len(v)>60))
