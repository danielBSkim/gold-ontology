"""Results tables of the paper: win rate, reward to risk, profit factor and the rest, for the portfolio and for every system."""
import os; WORK=os.environ.get('MOMENTUM_WORK','data/momentum_portfolio/work')   # broker prices and results stay here, never on GitHub
import pandas as pd,numpy as np,itertools
S,Y=pd.read_pickle(WORK+'/prac2_full.pkl'); P,_,P15,_=pd.read_pickle(WORK+'/pracport.pkl'); A=[c for c in P if 'swing' not in c]; sh=lambda z:z.mean()/z.std()*252**.5
NM=dict(ustec='Nasdaq 100',us500='S&P 500',us30='Dow',us2000='Russell 2000',de40='DAX',gold='Gold',btc='Bitcoin',eurusd='EUR/USD',usdjpy='USD/JPY',gbpusd='GBP/USD',eurjpy='EUR/JPY',gbpjpy='GBP/JPY',usdchf='USD/CHF')
FM=dict(avgprice_stretch='stretch',squeeze_breakout='squeeze breakout',big_bar='big candle',streak='four in a row',boll_ride='band ride',open_range='opening range',breakout='breakout'); PER={'16':('2016','2023'),'24':('2024','2026')}
KEEP=[i for i,(y,*_) in enumerate(Y) if y['2024':].sum()>0]; R=lambda i,a,b:Y[i][0][a:b][Y[i][1][a:b]>0]/S[i]['cfg']['stp']; NDY=lambda i,a,b:Y[i][0][a:b][Y[i][1][a:b]>0]
scale=lambda ix:10/(P[[A[i] for i in ix]].sum(axis=1)[:'2023'].std()*252**.5)
dd=lambda y:(y.cumsum().cummax().clip(lower=0)-y.cumsum()).max(); run=lambda x:max((len(list(g)) for k,g in itertools.groupby(x) if k),default=0)
def stats(r,w):   # r: results in R (stop distances), w: results in normal days (what the portfolio sizes on)
    W,L=w[w>0],w[w<0]; rr=W.mean()/-L.mean(); return dict(n=len(w),win=(w>0).mean()*100,rr=rr,be=100/(1+rr),pf=W.sum()/-L.sum(),aw=r[r>0].mean(),al=r[r<0].mean(),avgR=r.mean(),sumR=r.sum())
def system(i,per,sc): a,b=PER[per]; y=Y[i][0][a:b]; return dict(name=f"{NM[S[i]['m']]}, {FM[S[i]['fam']]}",**stats(R(i,a,b),NDY(i,a,b)),ret=y.sum()*sc,sr=sh(y),dd=dd(y)*sc,streak=run(NDY(i,a,b)<0))
def port(ix,per):
    a,b=PER[per]; q=P[[A[i] for i in ix]].sum(axis=1)[a:b]*scale(ix); mo=q.resample('ME').sum(); d=q[q!=0]; W=(b=='2026' and 3) or 8
    return dict(name=f'All {len(ix)}',**stats(pd.concat([R(i,a,b) for i in ix]),pd.concat([NDY(i,a,b) for i in ix])),ret=q.sum(),yr=q.mean()*252,sr=sh(q),dd=dd(q),months=(mo>0).mean()*100,worstday=q.min(),bestday=q.max(),worstmonth=mo.min(),bestmonth=mo.max(),losedays=run(d<0),windays=(d>0).mean()*100,perweek=sum(len(R(i,a,b)) for i in ix)/len(q)*5)
def md(per):
    a18=list(range(18)); sc=scale(a18); rows=sorted([system(i,per,sc) for i in a18],key=lambda x:-x['ret']); p=port(a18,per); T=['| System | Trades | Win rate | Reward to risk | Profit factor | Average trade | Total | Return | Sharpe | Largest drawdown |','|:---------------|--:|--:|--:|--:|--:|--:|--:|--:|--:|']
    f=lambda x,b='':f"| {b}{x['name']}{b} | {b}{x['n']:,}{b} | {b}{x['win']:.0f}%{b} | {b}{x['rr']:.2f}{b} | {b}{x['pf']:.2f}{b} | {b}{x['avgR']:+.2f}R{b} | {b}{x['sumR']:+,.0f}R{b} | {b}{x['ret']:+.1f}%{b} | {b}{x['sr']:.2f}{b} | {b}{x['dd']:.1f}%{b} |"
    return '\n'.join(T+[f(x) for x in rows]+[f(dict(p,name='All 18 together'),'**')])
if __name__=='__main__':
    print(md('24')); print(md('16')); 
    for ix in(range(18),KEEP):
        for p in('16','24'): print({k:(round(v,3) if not isinstance(v,str) else v) for k,v in port(list(ix),p).items()})
    for x in sorted([system(i,'24',scale(KEEP)) for i in KEEP],key=lambda x:-x['ret']): print(x['name'],x['n'],round(x['win']),round(x['rr'],2),round(x['be']),round(x['pf'],2),round(x['avgR'],2),round(x['ret']*100),round(x['dd']*100),x['streak'])
