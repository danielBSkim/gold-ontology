"""The whole selection of select_systems.py on mirrored price histories (every 5-minute candle flipped at random). python placebo.py seed"""
import os; WORK=os.environ.get('MOMENTUM_WORK','data/momentum_portfolio/work')   # broker prices and results stay here, never on GitHub
import sys; seed=int(sys.argv[1]); sys.argv=['x','none']
import select_systems as q; from select_systems import *
class FF(Flat):
    def __init__(f,m,start='2018-06-01',end='2024-01-01',dir=None,flip=None): super().__init__(m,start,end,dir,abs(hash((seed,m)))%10**6 if False else seed*1000+MS.index(m))
q.Flat=FF
if __name__=='__main__':
    with Pool(3) as p:
        R=p.map(q.job2,MS,chunksize=1); S=[o for r in R for o in r[3]]; Y=p.map(q.full,S,chunksize=1) if S else []
    pd.to_pickle((sum(r[1] for r in R),sum(int(r[2]) for r in R),S,Y),WORK+f'/placebo{seed}.pkl'); print(seed,'groups',sum(r[1] for r in R),'t>=2:',sum(int(r[2]) for r in R),'systems',len(S))
