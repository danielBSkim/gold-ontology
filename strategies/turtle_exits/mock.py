import sys,time;sys.path[:0]=['strategies','.']
import numpy as np,pandas as pd,turtle_exits as te
meta={'gold':(.07,dict(swap_mode=1,swap_long=-52.3,swap_short=35.6,point=.01,trade_contract_size=100.,swap_rollover3days=3)),'btc':(0.,dict(swap_mode=5,swap_long=-20.,swap_short=0.,point=.01,trade_contract_size=1.,swap_rollover3days=7)),'brent':(0.,dict(swap_mode=1,swap_long=50.5,swap_short=-97.4,point=.001,trade_contract_size=100.,swap_rollover3days=5))}
def mk(m):
    # fake minutes: 4 points inside each real hour, so only the plumbing is tested
    h=pd.read_csv(f'../t24/data/h1_{m}.csv',parse_dates=['time'],index_col='time').iloc[:9000]
    o,hi,lo,c=h.to_numpy().T; up=c>=o
    a=np.where(up,lo,hi);b=np.where(up,hi,lo);p=np.c_[o,a,(a+b)/2,b,c]
    r=[]
    for k in range(4): r.append(pd.DataFrame({'open':p[:,k],'high':np.maximum(p[:,k],p[:,k+1]),'low':np.minimum(p[:,k],p[:,k+1]),'close':p[:,k+1],'spread_usd':.0001*o},index=h.index+pd.Timedelta(minutes=15*k)))
    return (m,pd.concat(r).sort_index(),*meta[m])
if __name__=='__main__':
    te.CUT=pd.Timestamp('2023-07-01'); s=time.time()
    J=[mk(m) for m in meta]
    te.main(J,[J[0]]); print(time.time()-s)
