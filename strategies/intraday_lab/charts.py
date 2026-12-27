import warnings; warnings.filterwarnings('ignore')
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, matplotlib.dates as md
from report import *; from lab import *
from pathlib import Path as _P; O=str(_P(__file__).resolve().parents[2]/'results'/'intraday_lab')+'/'; B,OR,A,INK,G,GR='#257de0','#f47230','#00b894','#191919','#666666','#e6e6e6'
plt.rcParams.update({'font.size':11,'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#cccccc','xtick.color':G,'ytick.color':G,'text.color':INK,'axes.grid':True,'axes.grid.axis':'y','grid.color':GR,'axes.axisbelow':True,'lines.solid_capstyle':'round'})
def head(f,t,s): f.text(.02,.975,t,fontsize=16,weight='bold',va='top'); f.text(.02,.92,s,fontsize=11,color=G,va='top')
P=W.sum(axis=1)
# 1 growth
f,ax=plt.subplots(figsize=(11,6)); f.subplots_adjust(.07,.09,.97,.80); head(f,'The combined system kept earning on unseen data, but much less','Account growth from 1.00 after costs, sized so a typical day moves it about 1%. Log scale.')
e=(1+P).cumprod(); ax.plot(e.index,e,color=B,lw=2); ax.set_yscale('log'); ax.set_yticks([1,2,4,8]); ax.set_yticklabels(['1','2','4','8']); ax.minorticks_off(); ax.set_ylim(.8,e.max()*1.9)
ax.axvspan(pd.Timestamp('2025-01-01'),e.index[-1],color=OR,alpha=.10,lw=0)
for a,b,t in(('2018-10','2023-12','Design years, used to choose\nSharpe 1.59'),('2024-01','2024-12','2024 check\nSharpe 2.28'),('2025-01','2026-12','Unseen 2025-26\nSharpe 0.73')):
    x=pd.Timestamp(a)+(pd.Timestamp(b)-pd.Timestamp(a))/2; ax.text(x,e.max()*1.75,t,ha='center',va='top',fontsize=10.5)
ax.axvline(pd.Timestamp('2024-01-01'),color='#bbbbbb',lw=1)
f.savefig(O+'growth.png',dpi=130); 
# 2 families
z=pd.read_csv('design.csv'); z=z[~z.sess.str.startswith('silver')&(z.fam!='pair')]; q=z.groupby('fam')[['gross','net']].mean().sort_values('net')
NM=dict(btc_late='Bitcoin 21-23 UTC drift',bigfade='Fade a big move',gapfade='Fade the opening gap',twapfade='Fade back to session average',boll='Bollinger band fade',firsthalf='First half hour predicts last',ou='Ornstein-Uhlenbeck fade',regfade='Regression channel fade',varratio='Variance-ratio switch',samehalf='Same half hour as past days',rsi2='RSI(2) pullback',fix_short='Gold short into London fix',squeeze='Squeeze breakout',wyckoff='Wyckoff spring / upthrust',ml='Machine learning',regtrend='Regression trend',lasthalf='Last half hour follows day',kalman='Kalman trend',twaptrend='Trend vs session average',eia='Oil inventory half hour',channel='Channel breakout',asia_long='Gold long in Asia',bigmove='Follow a big move',sweep="Sweep of yesterday's high/low",pdbreak="Break of yesterday's high/low",orb='Opening range breakout',noise='Noise area momentum',noise_har='Noise area + volatility forecast',gapgo='Gap and go')
f,ax=plt.subplots(figsize=(11,10)); f.subplots_adjust(.29,.07,.96,.86); f.text(.02,.98,'Most ideas lose to costs; following the opening move did best',fontsize=16,weight='bold',va='top'); f.text(.02,.95,'Average result per trade, 2018-2023, as % of a normal day\'s move. Average over gold, Nasdaq, Bitcoin and Brent.\nSilver (lost in every family) and the gold/silver pair (-5.8%) are left out.',color=G,va='top')
y=np.arange(len(q)); ax.barh(y+.2,q.gross*100,.36,color=A,label='Before costs'); ax.barh(y-.2,q.net*100,.36,color=B,label='After costs'); ax.set_yticks(y); ax.set_yticklabels([NM[k] for k in q.index],color=INK); ax.axvline(0,color=G,lw=1); ax.grid(axis='y',visible=False); ax.grid(axis='x',visible=True); ax.legend(frameon=False,loc='lower right'); ax.set_xlabel("% of a normal day's move",color=G)
f.savefig(O+'families.png',dpi=130)
# 3 example days: median winner and median loser of the unseen Nasdaq trades, chosen by rule
mk=M('ndx','2024-06-01','2026-12-19'); s=S(mk,'ndx_NY'); g=noise_sigma(s,14); up=np.fmax(s.so,s.pc)*(1+g); dn=np.fmin(s.so,s.pc)*(1-g)
t=R[('noise ndx_NY',1.)][1].loc['14d x1.0']; t=t[t.day>='2025-01-01']; one=t[t.groupby('day').r.transform('size')==1]
f,axs=plt.subplots(1,2,figsize=(13,6)); f.subplots_adjust(.06,.09,.98,.76,wspace=.16); head(f,'How the Nasdaq part trades','Every half hour: above the shaded "normal noise" band, buy; below it, sell short. Exit when price falls back, or at the close.\nThese are the middle winner and the middle loser of the unseen years, not hand-picked.')
for ax,(nm,u) in zip(axs,(('Middle winner',one[one.r>0]),('Middle loser',one[one.r<0]))):
    x=u.iloc[(u.r-u.r.median()).abs().argmin()]; w=np.flatnonzero(s.ins&(mk.day==np.datetime64(x.day))); tt=mk.t.dt.tz_localize('UTC').dt.tz_convert(NY).dt.tz_localize(None).to_numpy()[w]
    ax.fill_between(tt,dn[w],up[w],color='#999999',alpha=.18,lw=0,label='Noise band'); ax.plot(tt,s.twap[w],color=OR,lw=1.5,label='Session average'); ax.plot(tt,mk.c[w],color=B,lw=1.6,label='Nasdaq')
    a,b=(pd.Timestamp(v).tz_localize('UTC').tz_convert(NY).tz_localize(None) for v in(x.open,x.close)); d=x['dir']; pe=x.px; px=pe+d*(x.g+x.cost*x.D)
    ax.plot([a],[pe],'^' if d>0 else 'v',color=INK,ms=11,mec='w',mew=2,zorder=5,label='Entry'); ax.plot([b],[px],'X',color=INK,ms=11,mec='w',mew=2,zorder=5,label='Exit')
    ax.set_title(f"{nm}: {pd.Timestamp(x.day):%d %b %Y}, {'bought' if d>0 else 'sold short'}, {x.g:+.0f} points after costs",loc='left',fontsize=12); ax.xaxis.set_major_formatter(md.DateFormatter('%H:%M')); ax.xaxis.set_major_locator(md.HourLocator()); ax.set_xlabel('New York time',color=G); ax.yaxis.set_major_formatter(lambda v,_:f'{v:,.0f}')
axs[0].legend(frameon=False,fontsize=10,ncol=2,loc='best'); f.savefig(O+'how-it-trades.png',dpi=130)
# 4 Monte Carlo from unseen years
rng=np.random.default_rng(7); v=P['2025':].to_numpy(); v=v[:len(v)//5*5].reshape(-1,5); i=((rng.integers(0,len(v),(10000,13))[:,:,None]+np.arange(4))%len(v)).reshape(10000,-1); E=np.c_[np.ones(10000),np.cumprod(1+v[i].reshape(10000,-1),axis=1)]
f,ax=plt.subplots(figsize=(11,6)); f.subplots_adjust(.07,.10,.86,.80); head(f,'Monte Carlo: a blown account is unlikely at 1% a day','10,000 simulated years redrawn from the unseen 2025-26 results in 4-week blocks. Blown = halves from its peak.')
d=np.arange(261); p=np.percentile(E,[5,25,50,75,95],axis=0); ax.fill_between(d,p[0],p[4],color=B,alpha=.10,lw=0); ax.fill_between(d,p[1],p[3],color=B,alpha=.18,lw=0); ax.plot(d,p[2],color=B,lw=2)
ax.axhline(1,color=G,lw=1.5,ls=(0,(4,3))); 
for k,n in((4,'Best 5% above'),(2,'Middle'),(0,'Worst 5% below')): ax.text(263,p[k][-1],f'{n}\n{p[k][-1]:.2f}',va='center',fontsize=10)
ax.text(5,p[4].max()*.985,'Halves within a year: under 0.1% of paths at 1% a day,\n6.6% at 2% a day, 30% at 3% a day.\nEnds the year with a loss: 26% at 1% a day.',va='top'); ax.set_xlabel('Trading days',color=G); ax.set_xlim(0,260); ax.set_ylabel('Account, start = 1.00',color=G)
f.savefig(O+'monte-carlo.png',dpi=130)
pd.DataFrame(P.rename('daily_result')).to_csv(O+'daily_results.csv'); pd.read_csv('design.csv').round(4).to_csv(O+'all_231_trials.csv',index=False)
print((np.maximum.accumulate(E,1)*.5>=E).any(1).mean())
