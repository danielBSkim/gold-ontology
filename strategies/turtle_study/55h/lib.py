import pandas as pd,numpy as np,json
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
WIN,LOSE,INK,INK2,GRID,CH='#257de0','#e0601f','#191919','#666666','#e8e8e8','#6a4ce2'
NAME={'gold':'Gold','btc':'Bitcoin','brent':'Brent'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.edgecolor':'#bbbbbb','text.color':INK,'axes.labelcolor':INK2,'xtick.color':INK2,'ytick.color':INK2})
H={m:pd.read_csv(f'data/h1_{m}.csv',parse_dates=['time'],index_col='time') for m in NAME}
for m,h in H.items():
    h['eh'],h['el']=h.high.rolling(55).max().shift(1),h.low.rolling(55).min().shift(1)
A=pd.read_csv('data/trades.csv',parse_dates=['time','exit_time'])
A['fills']=A.fills.map(json.loads)
A['hours']=(A.exit_time-A.time).dt.total_seconds()/3600
T=A[A.exit_reason!='end of data'].copy()
def path(t):
    """Rebuild the stop level hour by hour from the hourly candles (the backtest itself used minutes)."""
    h=H[t.market]; d=t.direction; N=t.n
    f=[(pd.Timestamp(a),p) for a,p in t.fills]
    w=h[(h.index>=t.time.floor('h'))&(h.index<=t.exit_time)]
    best=f[0][1]; trail=None; out=[]; peak=0
    for ts,c in w.iterrows():
        end=ts+pd.Timedelta(hours=1)
        k=[p for a,p in f if a<end]; stop=k[-1]-d*2*N
        lv=stop if trail is None else (max(stop,trail) if d==1 else min(stop,trail))
        out.append((ts,lv))
        last=end>t.exit_time
        if ts>=t.time and not last: best=max(best,c.high) if d==1 else min(best,c.low)
        else: best=max([best]+k) if d==1 else min([best]+k)
        if ts<t.time and not last: best=max(best,c.close) if d==1 else min(best,c.close)
        peak=max(peak,sum(d*(best-p) for p in k)/(2*N))
        trail=best-d*4*N
    return w,out,peak
