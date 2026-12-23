import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from core import *
k=sys.argv[1]
b=load('work/design.pkl')
if k=='btc': b=b[b.index>='2021-02-25']
o=prep(b); c=cost_bps(b,k); mod=pd.Series(np.asarray(o['mod']),b.index)
uk=b.index.tz_localize('UTC').tz_convert('Europe/London')
f1,y1=fair(o,k,1)[1]          # implied and own 1-minute returns
import itertools
for an,(name,end) in {0:('UK midnight',1240),420:('UK 07:00',1240),780:('UK 13:00',1240)}.items():
    day=uk.normalize().tz_localize(None); m=(mod>=an)&(mod<=end)
    d=pd.DataFrame({'day':day,'mod':mod.to_numpy(),'own':y1.fillna(0).to_numpy(),'imp':f1.fillna(0).to_numpy(),'cost':c.to_numpy()},b.index)[m.to_numpy()]
    d['own']=d.groupby('day').own.cumsum(); d['imp']=d.groupby('day').imp.cumsum()
    px=o[k+'_o'].shift(-1)*1e4; d['ent']=px[d.index]
    A=d.pivot_table(index='day',columns='mod',values='own',aggfunc='last')
    N=A.abs().rolling(20,min_periods=15).mean().shift(1)
    d['noise']=N.stack().reindex(pd.MultiIndex.from_arrays([d.day,d['mod']])).to_numpy()
    E=d.pivot_table(index='day',columns='mod',values='ent',aggfunc='last')
    d['eod']=E.ffill(axis=1).iloc[:,-1].reindex(d.day).to_numpy()
    for h in (60,180): d[f'f{h}']=px.shift(-h).reindex(d.index)-d.ent
    d['fe']=d.eod-d.ent
    g=d[(d['mod']%15==0)&(d['mod']>=an+30)&(d['mod']<end-180)].dropna(subset=['noise','fe'])
    z=g.own/g.noise; s=np.sign(z); sup=s*g.imp/g.noise
    print(f'== {k} anchor {name}, cost {g.cost.median():.2f}bps  (after a break, bps in direction of break)')
    for zt in (1.,1.5,2.):
        br=z.abs()>zt
        first=br&~br.groupby(g.day).shift(1,fill_value=False)
        for lab,q in {'supported':sup>zt*.5,'middling':(sup<=zt*.5)&(sup>zt*.1),'unsupported':sup<=zt*.1,'ALL':sup>-99}.items():
            e=first&q; r=s[e]; 
            if e.sum()<40: continue
            fe=r*g.fe[e]; t=fe.mean()/fe.std()*len(fe)**.5
            print(f'  z>{zt} {lab:11s} n {e.sum():5d} 60m {(r*g.f60[e]).mean():+6.2f} 3h {(r*g.f180[e]).mean():+6.2f} close {fe.mean():+6.2f} t {t:+.1f} by yr {fe.groupby(fe.index.year).mean().round(0).astype(int).tolist()}')
