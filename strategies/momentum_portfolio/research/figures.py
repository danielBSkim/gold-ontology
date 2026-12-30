"""Figures for the paper. Example trades are chosen by rule: the 2024-26 trade closest to that system's median winner (or loser).
No price scale is drawn: distances are in normal days, measured from the entry."""
import os; WORK=os.environ.get('MOMENTUM_WORK','data/momentum_portfolio/work')   # broker prices and results stay here, never on GitHub
import sys; sys.path[:0]=[os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import numpy as np,pandas as pd,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from systems import MARKETS,SYSTEMS; from replay import FILES
OUT=WORK+'/paper/figures/'; os.makedirs(OUT,exist_ok=True); BL,OR,INK,SUB,GRID,GR='#257de0','#f47230','#191919','#666666','#e6e6e6','#b9b9b9'
plt.rcParams.update({'font.family':'Inter','font.size':10,'axes.edgecolor':GRID,'axes.labelcolor':SUB,'text.color':INK,'xtick.color':SUB,'ytick.color':SUB,'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.color':GRID,'grid.linewidth':.7,'axes.axisbelow':True,'xtick.major.size':0,'ytick.major.size':0,'savefig.facecolor':'white','axes.titlelocation':'left','axes.titlesize':11,'axes.titleweight':'semibold'})
save=lambda f,n:(f.savefig(OUT+n+'.png',dpi=170,bbox_inches='tight'),plt.close(f))
P,_,P15,good=pd.read_pickle(WORK+'/pracport.pkl'); A=[c for c in P if 'swing' not in c]
x=P[A].sum(axis=1); v=x[:'2023'].std()*252**.5; x=x/v*10; x15=P15[A].sum(axis=1)/(P[A].sum(axis=1)[:'2023'].std()*252**.5)*10; cut=pd.Timestamp('2024-01-01')

def curve():
    f,(a,b)=plt.subplots(2,1,figsize=(8,5.2),height_ratios=[3,1],sharex=True); c,c15=x.cumsum(),x15.cumsum()
    a.axvspan(cut,x.index[-1],color='#f3f3f3',lw=0); b.axvspan(cut,x.index[-1],color='#f3f3f3',lw=0)
    a.plot(c,color=BL,lw=1.8,label='Recorded costs'); a.plot(c15,color=OR,lw=1.8,label='Costs 50% higher'); a.legend(frameon=False,loc='upper left'); a.set_ylabel('Sum of daily returns, %')
    a.text(cut-pd.Timedelta(days=25),6,'Selection period',ha='right',color=SUB); a.text(cut+pd.Timedelta(days=25),6,'Evaluation period',color=SUB)
    d=c-c.cummax().clip(lower=0); b.fill_between(d.index,d,0,color=BL,alpha=.25,lw=0); b.plot(d,color=BL,lw=1); b.set_ylabel('Drawdown, %'); a.margins(x=.01); f.align_ylabels(); save(f,'fig1_equity')
def years():
    y=x.groupby(x.index.year).sum(); f,a=plt.subplots(figsize=(8,3)); a.bar(y.index,y,color=[BL if k<2024 else OR for k in y.index],width=.62); a.grid(axis='x',visible=False); a.set_xticks(y.index); a.set_ylabel('Return in the year, %'); a.axhline(0,color=SUB,lw=.8)
    for k,u in y.items(): a.text(k,u+.8,f'{u:.0f}',ha='center')
    a.bar([2016],[0],color=BL,label='Selection period'); a.bar([2016],[0],color=OR,label='Evaluation period'); a.legend(frameon=False,loc='upper left'); a.set_ylim(0,y.max()*1.18); save(f,'fig2_years')
def systems():
    sh=lambda z:z.mean()/z.std()*252**.5; S,Y=pd.read_pickle(WORK+'/prac2_full.pkl'); NM=dict(ustec='Nasdaq',us500='S&P 500',us30='Dow',us2000='Russell 2000',de40='DAX',gold='Gold',btc='Bitcoin',eurusd='EUR/USD',usdjpy='USD/JPY',gbpusd='GBP/USD',eurjpy='EUR/JPY',gbpjpy='GBP/JPY',usdchf='USD/CHF')
    FM={}; R=[]
    for o,(y,*_) in zip(S,Y): R.append((NM[o['m']]+', '+FAM.get(o['fam'],o['fam']),sh(y[:'2023']),sh(y['2024':])))
    q=pd.DataFrame(R,columns=['n','a','b']).sort_values('b').reset_index(drop=True); print(q); f,a=plt.subplots(figsize=(8,6)); a.axvline(0,color=SUB,lw=.9)
    a.hlines(q.index,q.a,q.b,color=GR,lw=1.5,zorder=1); a.scatter(q.a,q.index,s=52,color=BL,zorder=2,edgecolor='white',label='Selection period, 2016-2023'); a.scatter(q.b,q.index,s=52,color=OR,zorder=2,edgecolor='white',label='Evaluation period, 2024-2026')
    a.set_yticks(q.index,q.n); a.tick_params(axis='y',colors=INK); a.grid(axis='y',visible=False); a.set_xlabel('Annualised Sharpe ratio after costs'); a.legend(frameon=False,loc='upper center',bbox_to_anchor=(.4,1.09),ncol=2); save(f,'fig3_systems'); return q
FAM=dict(avgprice_stretch='stretch',squeeze_breakout='squeeze breakout',big_bar='big candle',streak='four in a row',boll_ride='band ride',open_range='opening range')

T=pd.read_pickle(WORK+'/bot/replay_trades.pkl'); Q={}
def candles(m,tr,tf):
    if m not in Q:
        z=np.load(WORK+f'/b16/{FILES.get(m,m)}.npz'); w=z['t']>=pd.Timestamp('2023-12-01').timestamp(); Q[m]=pd.DataFrame({k:z[k][w] for k in('t','o','h','l','c')})
    z=Q[m]; cfg=MARKETS[m]; loc=pd.to_datetime(z.t,unit='s').dt.tz_localize('UTC').dt.tz_convert(cfg['clock']).dt.tz_localize(None)+pd.Timedelta(hours=cfg['shift'])
    w=loc.dt.date.astype(str)==tr.day; z=z[w].copy(); z['s']=(loc[w].dt.hour*60+loc[w].dt.minute)//5; z['g']=z.s//(tf//5)
    for k in 'ohlc': z[k]=(z[k]-tr.entry)/tr.normal_day
    return z,z.groupby('g').agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'))
def pick(sid,win):
    s=T[(T.system==sid)&(T.opened>=cut.timestamp())]; s=s[(s.net>0)==win]; return s.loc[(s.net-s.net.median()).abs().sort_values().index[0]]
def panel(a,sid,win,uk=False):
    s=next(k for k in SYSTEMS if k['id']==sid); tr=pick(sid,win); m=s['market']; z,b=candles(m,tr,s['tf']); step=s['tf']/60; cfg=MARKETS[m]; e=(tr.opened-z.t.iloc[0])/3600+z.s.iloc[0]/12; ex=(tr.closed-z.t.iloc[0])/3600+z.s.iloc[0]/12+(1/24 if tr.why=='stop' else 0)
    lo,hi=max(0,e-6),min(24,ex+1.2); w=(b.index*step>=lo)&(b.index*step<=hi); q=b[w]; X=q.index*step+step/2
    a.vlines(X,q.l,q.h,color=GR,lw=1); up=q.c>=q.o; a.bar(X[up],(q.c-q.o)[up].clip(lower=.004),bottom=q.o[up],width=step*.7,color='white',edgecolor='#8a8a8a',lw=.8,zorder=2); a.bar(X[~up],(q.o-q.c)[~up].clip(lower=.004),bottom=q.c[~up],width=step*.7,color='#8a8a8a',zorder=2)
    if s['signal']=='stretch':
        tp=((b.h+b.l+b.c)/3).expanding().mean(); u=w&(b.index*step+step<=e+.01); a.plot((b.index*step+step)[u],tp[u],color=INK,lw=1.2,ls=(0,(4,2)),zorder=3)
    a.plot([e,ex],[0,tr.side*tr.gross],color=BL if tr.net>0 else OR,lw=2.2,zorder=5); a.scatter([e],[0],marker='^' if tr.side>0 else 'v',s=95,color=INK,zorder=6,edgecolor='white'); a.scatter([ex],[tr.side*tr.gross],marker='o',s=70,color=BL if tr.net>0 else OR,zorder=6,edgecolor='white')
    st=-tr.side*s['stop']; a.plot([e,ex],[st,st],color=INK,lw=1,ls=(0,(1,1.6)),zorder=4)
    h=np.arange(np.ceil(lo),np.floor(hi)+1); h=h[::2] if len(h)>9 else h; a.set_xticks(h,[(pd.Timestamp(tr.opened+(k-e)*3600,unit='s',tz='UTC').tz_convert('Europe/London' if uk else cfg['clock'])+pd.Timedelta(seconds=1)).strftime('%H:%M') for k in h]); a.set_xlim(lo,hi); yl=[min(q.l.min(),st),max(q.h.max(),st)]; pad=(yl[1]-yl[0])*.08; a.set_ylim(yl[0]-pad,yl[1]+pad)
    a.set_title(f"{s['name']}: {'bought' if tr.side>0 else 'sold'}, {'won' if tr.net>0 else 'lost'} {abs(tr.net):.2f} after costs"); print(sid,win,tr.day,tr.why,round(tr.net,3),'median',round(T[(T.system==sid)&(T.opened>=cut.timestamp())&((T.net>0)==win)].net.median(),3)); return tr
EX=[('nasdaq_stretch',True),('usdjpy_big',True),('dow_breakout',True),('eurusd_four',False),('dax_band',False),('gold_stretch',False)]
def examples():
    f,ax=plt.subplots(3,2,figsize=(11,10.6)); f.subplots_adjust(hspace=.34,wspace=.17)
    for a,(sid,w) in zip(ax.T.ravel(),EX): panel(a,sid,w)
    for a in ax[:,0]: a.set_ylabel('Normal days from entry')
    from matplotlib.lines import Line2D as L
    def leg(av=True): return [k for k in [L([],[],marker='^',color='w',mfc=INK,ms=10,label='Buy'),L([],[],marker='v',color='w',mfc=INK,ms=10,label='Sell short'),L([],[],color=BL,lw=2.2,marker='o',label='Winning trade, ends at exit'),L([],[],color=OR,lw=2.2,marker='o',label='Losing trade, ends at stop'),L([],[],color=INK,lw=1,ls=(0,(1,1.6)),label='Stop when the trade opened'),av and L([],[],color=INK,lw=1.2,ls=(0,(4,2)),label="Day's average price")] if k]
    f.legend(handles=leg(),loc='upper center',ncol=6,frameon=False,bbox_to_anchor=(.5,.945),columnspacing=1.2,fontsize=9.5); save(f,'fig4_examples')
    for sid,w in EX:
        f,a=plt.subplots(figsize=(8,3.9)); tr=panel(a,sid,w,True); a.set_ylabel('Normal days from entry'); a.set_xlabel('UK time, '+pd.Timestamp(tr.opened,unit='s').strftime('%-d %B %Y')); H=leg('stretch' in sid); H=[k for k in H if k.get_label() not in ('Sell short' if tr.side>0 else 'Buy','Losing trade, ends at stop' if w else 'Winning trade, ends at exit')]; f.legend(handles=H,loc='lower center',ncol=4,frameon=False,bbox_to_anchor=(.5,-.09)); save(f,'ex_'+sid)
if __name__=='__main__': curve(); years(); systems(); examples()
