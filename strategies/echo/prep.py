import pandas as pd,numpy as np
import os; os.makedirs('work',exist_ok=True)     # broker prices: never uploaded
P='../../data/mt5_%s_1m.pkl'
D={n:pd.read_pickle(P%n) for n in ['xauusd','btc','brent','silver','us100']}
S={'xauusd':'gold','btc':'btc','brent':'brent','silver':'silver','us100':'ndx'}
idx=None
out={}
for n,d in D.items():
    d=d[(d[['open','high','low','close']]>0).all(axis=1)].drop_duplicates('utc',keep='last').set_index('utc').sort_index()
    out[S[n]]=d.astype(float)
start=pd.Timestamp('2018-07-01')
idx=pd.date_range(start,'2026-12-18 21:00',freq='min')
idx=idx[(idx.dayofweek<5)|((idx.dayofweek==6)&(idx.hour>=22))]
res={}
for k,d in out.items():
    r=d.reindex(idx)
    for c in ['open','high','low','close','spread_usd']: res[f'{k}_{c}']=r[c].to_numpy(np.float64)
a=pd.DataFrame(res,index=idx); a.index.name='utc'
print(a.shape,a.isna().mean().round(3).to_string())
a[a.index<'2024-01-01'].to_pickle('work/design.pkl')
a[(a.index>='2023-12-01')&(a.index<'2025-01-01')].to_pickle('work/rehearsal.pkl')
a[a.index>='2024-12-01'].to_pickle('work/lockbox.pkl')
